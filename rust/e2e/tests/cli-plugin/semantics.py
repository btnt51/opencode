"""Public CLI-plugin behavior checks over captured evidence only."""

import base64
import json
import re


CONFIG_ORDER = (
    "/sandbox/config/opencode.json",
    "/sandbox/config/opencode.jsonc",
    "/sandbox/config/.opencode/opencode.json",
    "/sandbox/config/.opencode/opencode.jsonc",
)
CLI_CONFIG = "/sandbox/config/cli.json"


def _need(condition, message):
    if not condition:
        raise AssertionError(message)


def _text(value, label):
    try:
        return base64.b64decode(value, validate=True).decode("utf-8")
    except Exception as error:
        raise AssertionError(f"{label}: invalid UTF-8 base64 capture") from error


def _bytes(value, label):
    try:
        return base64.b64decode(value, validate=True)
    except Exception as error:
        raise AssertionError(f"{label}: invalid base64 capture") from error


def _files(snapshot):
    return {item["path"]: item for item in snapshot["files"]}


def _content(snapshot, path):
    item = _files(snapshot)[path]
    if item["bytes_base64"] is None:
        return None
    return _bytes(item["bytes_base64"], path)


def _selected_config(snapshot):
    files = _files(snapshot)
    return next((path for path in CONFIG_ORDER if files[path]["bytes_base64"] is not None), CONFIG_ORDER[0])


def _strip_jsonc(source):
    out = []
    index = 0
    quoted = False
    escaped = False
    while index < len(source):
        char = source[index]
        if quoted:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            index += 1
            continue
        if char == '"':
            quoted = True
            out.append(char)
            index += 1
            continue
        if source.startswith("//", index):
            end = source.find("\n", index)
            index = len(source) if end < 0 else end
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            _need(end >= 0, "captured JSONC has an unterminated comment")
            index = end + 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def _jsonc(raw, label):
    try:
        return json.loads(_remove_trailing_commas(_strip_jsonc(raw.decode("utf-8"))))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AssertionError(f"{label}: captured configuration is not valid JSON/JSONC") from error


def _remove_trailing_commas(source):
    out = []
    quoted = False
    escaped = False
    index = 0
    while index < len(source):
        char = source[index]
        if quoted:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            index += 1
            continue
        if char == '"':
            quoted = True
            out.append(char)
            index += 1
            continue
        if char == ",":
            lookahead = index + 1
            while lookahead < len(source) and source[lookahead].isspace():
                lookahead += 1
            if lookahead < len(source) and source[lookahead] in "]}":
                index += 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def _comments(raw):
    source = raw.decode("utf-8")
    found = []
    index = 0
    quoted = False
    escaped = False
    while index < len(source):
        char = source[index]
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            index += 1
            continue
        if char == '"':
            quoted = True
            index += 1
            continue
        if source.startswith("//", index):
            end = source.find("\n", index)
            end = len(source) if end < 0 else end
            found.append(source[index:end])
            index = end
            continue
        if source.startswith("/*", index):
            end = source.find("*/", index + 2)
            _need(end >= 0, "captured JSONC has an unterminated comment")
            found.append(source[index : end + 2])
            index = end + 2
            continue
        index += 1
    return found


def _match_target(entry, target):
    if entry == target:
        return True
    return isinstance(entry, dict) and entry.get("package") == target


def _plugins(raw, label):
    value = _jsonc(raw, label)
    _need(isinstance(value, dict), f"{label}: configuration root is not an object")
    plugins = value.get("plugins", [])
    _need(isinstance(plugins, list), f"{label}: plugins is not an array")
    return plugins


def _capture_text(capture, channel):
    return _text(capture[f"{channel}_base64"], f"{capture['id']} {channel}")


def _result(capture, stdout=None, status=0, stderr_empty=True):
    actual = _capture_text(capture, "stdout")
    stderr = _capture_text(capture, "stderr")
    _need(capture["exit_code"] == status, f"{capture['id']}: expected exit {status}, got {capture['exit_code']}")
    for channel, value in (("stdout", actual), ("stderr", stderr)):
        if value:
            _need(value.endswith("\n"), f"{capture['id']}: {channel} message must end with LF")
    if stdout is not None:
        _need(actual == stdout, f"{capture['id']}: stdout differs from public expectation")
    if stderr_empty:
        _need(stderr == "", f"{capture['id']}: expected empty stderr")
    return actual, stderr


def _contains(capture, channel, *parts):
    value = _capture_text(capture, channel)
    for part in parts:
        _need(part in value, f"{capture['id']}: {channel} lacks required public text {part!r}")
    return value


def _changed(before, after):
    left = _files(before)
    right = _files(after)
    return {path for path in left if left[path] != right[path]}


def _assert_configs_equal(before, after, label):
    for path in (*CONFIG_ORDER, CLI_CONFIG):
        _need(_content(before, path) == _content(after, path), f"{label}: read/failed operation changed {path}")


def _same_except(before, after, allowed):
    changed = _changed(before, after)
    _need(changed <= set(allowed), f"snapshot changed unexpected paths: {sorted(changed - set(allowed))}")


def _assert_comment_preservation(before, after, paths):
    for path in paths:
        old = _content(before, path)
        new = _content(after, path)
        if old is not None and new is not None:
            for comment in _comments(old):
                _need(comment in _comments(new), f"{path}: existing JSONC comment was not preserved")


def _entry_present(snapshot, path, target):
    raw = _content(snapshot, path)
    _need(raw is not None, f"{path}: expected configured file")
    _need(any(_match_target(item, target) for item in _plugins(raw, path)), f"{path}: expected target entry {target}")


def _entry_absent(snapshot, path, target):
    raw = _content(snapshot, path)
    if raw is None:
        return
    _need(not any(_match_target(item, target) for item in _plugins(raw, path)), f"{path}: target remains configured: {target}")


def _assert_add_preserves(before, after, path, target):
    old_raw = _content(before, path)
    new_raw = _content(after, path)
    old = {} if old_raw is None else _jsonc(old_raw, path)
    new = _jsonc(new_raw, path)
    _need(isinstance(old, dict) and isinstance(new, dict), f"{path}: expected object configuration")
    for key, value in old.items():
        if key != "plugins":
            _need(new.get(key) == value, f"{path}: unrelated configuration value {key!r} changed")
    if path == CLI_CONFIG and old_raw is None:
        _need(new.get("$schema") == "https://opencode.ai/v2/cli.json",
              f"{path}: newly created CLI configuration lacks the public schema")
    expected_keys = set(old) | {"plugins"}
    if path == CLI_CONFIG and old_raw is None:
        expected_keys.add("$schema")
    _need(set(new) == expected_keys, f"{path}: add introduced unrelated configuration keys")
    old_plugins = old.get("plugins", [])
    new_plugins = new.get("plugins", [])
    _need(isinstance(old_plugins, list) and isinstance(new_plugins, list), f"{path}: plugins must be arrays")
    _need(not any(_match_target(item, target) for item in old_plugins), f"{path}: fixture already configured target for a cold add")
    _need([item for item in new_plugins if not _match_target(item, target)] == old_plugins, f"{path}: add changed unrelated plugin entries")
    _need(sum(_match_target(item, target) for item in new_plugins) == 1, f"{path}: add did not create exactly one target entry")


def _assert_remove_preserves(before, after, path, target):
    old_raw = _content(before, path)
    new_raw = _content(after, path)
    _need(old_raw is not None and new_raw is not None, f"{path}: removal unexpectedly changed file presence")
    old = _jsonc(old_raw, path)
    new = _jsonc(new_raw, path)
    _need(isinstance(old, dict) and isinstance(new, dict), f"{path}: expected object configuration")
    for key, value in old.items():
        if key == "plugins":
            expected = [item for item in value if not _match_target(item, target)]
            _need(new.get(key, []) == expected, f"{path}: removal changed unrelated plugin entries")
        else:
            _need(new.get(key) == value, f"{path}: removal changed unrelated configuration value {key!r}")


def _marker(snapshot, path, package, revision="a"):
    raw = _content(snapshot, path)
    _need(raw is not None, f"{path}: expected server setup marker")
    actual = json.loads(raw.decode("utf-8"))
    expected = {"id": package["id"], "revision": revision, "options": package["options"]}
    _need(actual == expected, f"{path}: setup marker does not match frozen identity/options/revision")
    canonical = (json.dumps(expected, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _need(raw == canonical, f"{path}: setup marker is not canonical JSON+LF")


def _assert_tui_absent(after, package):
    if package["runtime"] not in ("tui", "dual"):
        return
    key = package["key"].lower()
    tui_path = f"/sandbox/markers/{key}-tui.json"
    if tui_path in _files(after):
        _need(_content(after, tui_path) is None, f"{tui_path}: TUI entrypoint was evaluated")


def _assert_observed_markers(fixture, capture, step_index):
    for package in fixture["packages"]:
        server_path = f"/sandbox/markers/{package['key'].lower()}.json"
        tui_path = f"/sandbox/markers/{package['key'].lower()}-tui.json"
        for boundary, snapshot in (("before", capture["before"]), ("after", capture["after"])):
            files = _files(snapshot)
            if package["runtime"] in ("server", "dual") and package["id"] and server_path in files and _content(snapshot, server_path) is not None:
                revision = "a"
                if fixture["case_id"] in ("U01", "U02") and (step_index > 4 or (step_index == 4 and boundary == "after")):
                    revision = "b"
                _marker(snapshot, server_path, package, revision)
            if package["runtime"] in ("tui", "dual") and tui_path in files:
                _need(_content(snapshot, tui_path) is None, f"{tui_path}: TUI entrypoint was evaluated")


def _list_row(package, revision=None):
    identifier = package["id"] or "-"
    version = package["version"] or "-"
    if package["runtime"] == "invalid":
        version = "-"
    elif package["repository_key"] and package["revision"]:
        version = (revision or package["revision"] or package["version"])[:7]
    if package["version"] == "local":
        version = "local"
    if package["runtime"] == "tui":
        source = package["target"] if package["repository_key"] else package["tui_directory"] or package["target"]
    elif package["runtime"] == "dual":
        source = package["target"]
    else:
        source = package["server_path"] or package["target"]
    return identifier, version, source


def _assert_list(text, packages, revisions=None, builtin=False):
    _need(text.endswith("\n") and "\r" not in text, "list output must end with LF and contain no CR bytes")
    lines = text.splitlines()
    _need(lines and lines[0].startswith("ID  "), "list output lacks the public ID/VERSION/SOURCE header")
    _need("VERSION" in lines[0] and "SOURCE" in lines[0], "list output header is incomplete")
    data = lines[1:]
    expected = sorted((_list_row(package, (revisions or {}).get(package["key"])) for package in packages), key=lambda row: (row[0], row[2]))
    parsed = []
    id_width = lines[0].index("  VERSION")
    version_start = id_width + 2
    source_start = lines[0].index("  SOURCE", version_start)
    version_width = source_start - version_start
    for line in data:
        _need(len(line) >= source_start + 3, f"list output row is not formatted in three columns: {line!r}")
        row = (line[:id_width].strip(), line[version_start:source_start].strip(), line[source_start + 2:])
        parsed.append(row)
    id_width = max(len("ID"), *(len(row[0]) for row in parsed))
    version_width = max(len("VERSION"), *(len(row[1]) for row in parsed))
    _need(lines[0] == "ID".ljust(id_width) + "  " + "VERSION".ljust(version_width) + "  SOURCE", "list header columns are not padded to data widths")
    for line, row in zip(data, parsed):
        expected_line = row[0].ljust(id_width) + "  " + row[1].ljust(version_width) + "  " + row[2]
        _need(line == expected_line, f"list row columns are not padded to data widths: {line!r}")
    _need(parsed == sorted(parsed, key=lambda row: (row[0], row[2])), "list rows are not ordered by ID then source")
    if builtin:
        for row in expected:
            _need(row in parsed, f"list output omitted expected row {row!r}")
        _need(any(row[0] == "opencode.plan" and row[2] == "builtin" for row in parsed), "--builtin output omitted opencode.plan")
        _need(all(row[1] == "-" and row[2] == "builtin" for row in parsed), "empty external-config --builtin output must contain builtin rows only with version -")
        return
    _need(parsed == expected, f"list rows differ from frozen package inventory: {parsed!r}")


def _case_by_id(manifest):
    return {fixture["case_id"]: fixture for fixture in manifest["fixtures"]}


def _expected_add(package, path):
    runtime = package["runtime"]
    if runtime == "tui":
        return f'TUI plugin "{package["target"]}" installed and added to {CLI_CONFIG}'
    return f'Plugin "{package["target"]}" installed and added to {path}'


def _check_case(case, fixture):
    case_id = fixture["case_id"]
    captures = case["steps"]
    steps = fixture["steps"]
    _need([capture["id"] for capture in captures] == [step["id"] for step in steps], f"{case_id}: capture order/IDs differ from fixture steps")
    _need([capture["argv"] for capture in captures] == [step["argv"] for step in steps], f"{case_id}: captured argv differs from frozen operation")
    package = fixture["packages"][0] if fixture["packages"] else None

    for step_index, capture in enumerate(captures, 1):
        _need(capture["signal"] is None and capture["timed_out"] is False and capture["output_limited"] is False, f"{capture['id']}: CLI result was interrupted or truncated")
        _assert_observed_markers(fixture, capture, step_index)

    if case_id == "P01":
        text, _ = _result(captures[0])
        _need("plugin" in text.lower(), "plugin group invocation did not print plugin help")
        _same_except(captures[0]["before"], captures[0]["after"], set())
        return

    if case_id.startswith("A05"):
        for capture in captures:
            _result(capture, "", status=1, stderr_empty=False)
            _contains(capture, "stderr", "Plugin target must be an npm registry package or Git package specifier")
            _same_except(capture["before"], capture["after"], set())
        return

    if case_id == "A04":
        capture = captures[0]
        _result(capture, "", status=1, stderr_empty=False)
        _contains(capture, "stderr", f"Plugin package has no server or TUI entrypoint: {package['target']}")
        _same_except(capture["before"], capture["after"], set())
        return

    if case_id == "A06":
        _, stderr = _result(captures[0], "", status=1, stderr_empty=False)
        _need(bool(stderr.strip()), "A06 requires installation-failure diagnostics")
        _same_except(captures[0]["before"], captures[0]["after"], set())
        return

    if case_id.startswith("C04-") or case_id == "R05":
        capture = captures[0]
        path = _selected_config(capture["before"])
        category = "Invalid plugins configuration:" if case_id in ("C04-04", "C04-05") else "Invalid global configuration:"
        _result(capture, "", status=1, stderr_empty=False)
        _contains(capture, "stderr", category + " " + path)
        _same_except(capture["before"], capture["after"], set())
        if case_id == "R05":
            _need(_content(capture["before"], CLI_CONFIG) == _content(capture["after"], CLI_CONFIG), "R05 changed CLI configuration after server validation failed")
        return

    if case_id == "K04":
        for capture in captures:
            target = steps[0]["argv"][-1]
            _result(capture, "", status=1, stderr_empty=False)
            _contains(capture, "stderr", f"Plugin is not configured: {target}")
            _assert_configs_equal(capture["before"], capture["after"], case_id)
        return

    if case_id == "K03":
        check, update = captures
        _result(check, status=1, stderr_empty=False)
        _contains(check, "stdout", "TUI", "fixture-uninstalled@latest", "(check failed)")
        _assert_configs_equal(check["before"], check["after"], case_id)
        _result(update, "No plugin updates available\n", status=1, stderr_empty=False)
        _contains(update, "stderr", 'Failed to check TUI plugin "fixture-uninstalled@latest":', "Package is not installed: fixture-uninstalled@latest")
        _assert_configs_equal(update["before"], update["after"], case_id)
        return

    if case_id in ("L01",):
        _result(captures[0], "No plugins found\n")
        return

    if case_id == "L04":
        _result(captures[0], "No plugins found\n")
        _assert_configs_equal(captures[0]["before"], captures[0]["after"], case_id)
        text, _ = _result(captures[1])
        _assert_configs_equal(captures[1]["before"], captures[1]["after"], case_id)
        _assert_list(text, [], builtin=True)
        return

    if case_id.startswith("C01-") or case_id == "C02":
        capture = captures[0]
        path = _selected_config(capture["before"])
        _result(capture, _expected_add(package, path) + "\n")
        _entry_present(capture["after"], path, package["target"])
        _assert_add_preserves(capture["before"], capture["after"], path, package["target"])
        _assert_comment_preservation(capture["before"], capture["after"], [path])
        changed_paths = {path}
        if package["runtime"] == "server":
            marker = f"/sandbox/markers/{package['key'].lower()}.json"
            changed_paths.add(marker)
        _same_except(capture["before"], capture["after"], changed_paths)
        return

    if case_id == "C05":
        capture = captures[0]
        _result(capture, "No plugins found\n")
        _need(capture["before"] == capture["after"], "C05 modified disk configuration despite the child content overlay")
        _assert_tui_absent(capture["after"], fixture["packages"][0])
        return

    if case_id.startswith("A") or case_id == "C03":
        if package is None:
            return
        path = CLI_CONFIG if package["runtime"] == "tui" else _selected_config(captures[0]["before"])
        if case_id == "C03":
            _result(captures[0], f'Plugin "{package["target"]}" is already configured in {path}\n')
            existing = [item for item in _plugins(_content(captures[0]["before"], path), path) if _match_target(item, package["target"])]
            _need(existing == [{"package": package["target"], "options": package["options"]}], "C03 fixture object identity/options do not match the frozen package")
            _assert_configs_equal(captures[0]["before"], captures[0]["after"], "duplicate server add")
            _result(captures[1])
            _assert_list(_capture_text(captures[1], "stdout"), [package])
            _assert_configs_equal(captures[1]["before"], captures[1]["after"], case_id)
            _marker(captures[1]["after"], f"/sandbox/markers/{package['key'].lower()}.json", package)
        else:
            _result(captures[0], _expected_add(package, path) + "\n")
            _entry_present(captures[0]["after"], path, package["target"])
            _assert_add_preserves(captures[0]["before"], captures[0]["after"], path, package["target"])
            _assert_comment_preservation(captures[0]["before"], captures[0]["after"], [path])
            changed_paths = {path}
            if package["runtime"] in ("server", "dual"):
                changed_paths.add(f"/sandbox/markers/{package['key'].lower()}.json")
            _same_except(captures[0]["before"], captures[0]["after"], changed_paths)
            _assert_tui_absent(captures[0]["after"], package)
            if len(captures) > 1 and captures[1]["argv"][1:2] == ["add"]:
                duplicate_message = _expected_add(package, path) if package["runtime"] == "tui" else f'Plugin "{package["target"]}" is already configured in {path}'
                _result(captures[1], duplicate_message + "\n")
                _need(captures[1]["before"] == captures[1]["after"],
                      "repeated admission changed the captured configuration snapshot")
                if package["runtime"] == "server":
                    _need(captures[1]["before"] == captures[1]["after"], "duplicate add changed configuration/options")
                else:
                    _entry_present(captures[1]["after"], path, package["target"])
                    _need(sum(_match_target(row, package["target"]) for row in _plugins(_content(captures[1]["after"], path), path)) == 1, "TUI repeat created a duplicate configured entry")
            if captures[-1]["argv"][1:2] == ["list"]:
                text, _ = _result(captures[-1])
                _assert_list(text, [package])
                _assert_configs_equal(captures[-1]["before"], captures[-1]["after"], case_id)
            if package["runtime"] in ("server", "dual"):
                _marker(captures[-1]["after"], f"/sandbox/markers/{package['key'].lower()}.json", package)
            _assert_tui_absent(captures[-1]["after"], package)
        return

    if case_id.startswith("R"):
        capture = captures[0]
        target = steps[0]["argv"][-1]
        config = _selected_config(capture["before"])
        server_raw = _content(capture["before"], config)
        cli_raw = _content(capture["before"], CLI_CONFIG)
        paths = [p for p, raw in ((config, server_raw), (CLI_CONFIG, cli_raw)) if raw is not None]
        had_match = any(any(_match_target(row, target) for row in _plugins(raw, p)) for p, raw in ((config, server_raw), (CLI_CONFIG, cli_raw)) if raw is not None)
        if case_id == "R01":
            _result(capture, f'Plugin "{target}" is not configured\n')
            _need(server_raw is None and _content(capture["after"], config) is None, "R01 created server config")
        else:
            expected = f'Plugin "{target}" removed from {", ".join(paths)}\n' if had_match else f'Plugin "{target}" is not configured\n'
            _result(capture, expected)
            for path in paths:
                _entry_absent(capture["after"], path, target)
                _assert_remove_preserves(capture["before"], capture["after"], path, target)
            _same_except(capture["before"], capture["after"], set(paths) if had_match else set())
            _assert_comment_preservation(capture["before"], capture["after"], paths)
        if case_id == "R03":
            _result(captures[1], f'Plugin "{target}" is not configured\n')
            _need(captures[1]["before"] == captures[1]["after"], "repeated removal changed configuration")
        return

    if case_id.startswith("L"):
        capture = captures[0]
        text, _ = _result(capture)
        _assert_configs_equal(capture["before"], capture["after"], case_id)
        if case_id == "L02":
            _assert_list(text, fixture["packages"])
            for item in fixture["packages"]:
                _marker(capture["after"], f"/sandbox/markers/{item['key'].lower()}.json", item)
            return
        if case_id == "L03":
            _assert_list(text, fixture["packages"])
            _assert_tui_absent(capture["after"], fixture["packages"][0])
            return
        _assert_list(text, fixture["packages"])
        return

    if case_id == "K01":
        _result(captures[0], "No package plugins found\n")
        _result(captures[1], "No plugin updates available\n")
        for capture in captures:
            _assert_configs_equal(capture["before"], capture["after"], case_id)
        return

    if case_id == "K02":
        expected_rows = ["Server", f"  fixture.server {package['revision'][:7]} (current)", "TUI", f"  {fixture['packages'][1]['target']} {fixture['packages'][1]['revision'][:7]} (current)"]
        _result(captures[0], "\n".join(expected_rows) + "\n")
        for capture in captures[1:3]:
            name = package["id"] if capture["argv"][-1] == package["target"] else fixture["packages"][1]["target"]
            version = package["revision"][:7] if name == package["id"] else fixture["packages"][1]["revision"][:7]
            section = "Server" if name == package["id"] else "TUI"
            _result(capture, f"{section}\n  {name} {version} (current)\n")
        _result(captures[3], "No plugin updates available\n")
        for capture in captures:
            _assert_configs_equal(capture["before"], capture["after"], case_id)
        _marker(captures[0]["after"], f"/sandbox/markers/{package['key'].lower()}.json", package)
        _assert_tui_absent(captures[0]["after"], fixture["packages"][1])
        return

    if case_id in ("U01", "U02"):
        repo = next(item for item in fixture["repositories"] if item["key"] == package["repository_key"])
        target = package["target"]
        add_path = CLI_CONFIG if package["runtime"] == "tui" else _selected_config(captures[0]["before"])
        _result(captures[0], _expected_add(package, add_path) + "\n")
        label = package["id"] or target
        section = "Server" if package["runtime"] == "server" else "TUI"
        _result(captures[1], f"{section}\n  {label} {repo['revision_a'][:7]} (current)\n")
        _result(captures[2], f"{section}\n  {label} {repo['revision_a'][:7]} (update available)\n")
        _result(captures[3], f'Updated {section} plugin "{label}"\n')
        _result(captures[4], f"{section}\n  {label} {repo['revision_b'][:7]} (current)\n")
        text, _ = _result(captures[5])
        _assert_list(text, [package], {package["key"]: repo["revision_b"]})
        marker = f"/sandbox/markers/{package['key'].lower()}.json"
        if package["runtime"] == "server":
            _marker(captures[3]["after"], marker, package, "b")
        else:
            _assert_tui_absent(captures[3]["after"], package)
        _entry_present(captures[5]["after"], add_path, target)
        for capture in captures[1:]:
            _assert_configs_equal(captures[0]["after"], capture["after"], case_id)
        _need(_content(captures[0]["after"], add_path) == _content(captures[5]["after"], add_path), f"{case_id}: update changed the configured target instead of the installed revision")
        return

    if case_id == "E01":
        target = package["target"]
        path = _selected_config(captures[0]["before"])
        _result(captures[0], _expected_add(package, path) + "\n")
        text, _ = _result(captures[1])
        _assert_list(text, [package])
        _assert_configs_equal(captures[1]["before"], captures[1]["after"], case_id)
        _result(captures[2], f"Server\n  {target} (check failed)\n", status=1)
        _assert_configs_equal(captures[2]["before"], captures[2]["after"], case_id)
        return

    _need(False, f"{case_id}: semantic case has no public adjudication")


def validate_case(fixture, case):
    """Validate one public fixture/report case pair; useful for authored examples."""
    _check_case(case, fixture)


def validate_semantics(manifest: dict, report: dict) -> None:
    """Raise AssertionError when captured CLI semantics violate the public contract."""
    fixtures = _case_by_id(manifest)
    cases = {case["id"]: case for case in report["cases"]}
    _need(len(fixtures) == 36 and len(cases) == 36, "semantic validation requires the frozen 36-case matrix")
    _need(list(fixtures) == list(cases), "report cases are not in frozen public matrix order")
    _need(sum(len(case["steps"]) for case in cases.values()) == 65, "semantic validation requires all 65 CLI captures")
    for case_id, fixture in fixtures.items():
        _check_case(cases[case_id], fixture)
