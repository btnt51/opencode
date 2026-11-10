"""Authored public-contract examples for CLI plugin semantic adjudication."""

import base64
import json
import unittest

from semantics import validate_case


CONFIGS = [
    "/sandbox/config/opencode.json",
    "/sandbox/config/opencode.jsonc",
    "/sandbox/config/.opencode/opencode.json",
    "/sandbox/config/.opencode/opencode.jsonc",
    "/sandbox/config/cli.json",
]


def encoded(raw):
    return base64.b64encode(raw).decode("ascii")


def snapshot(files=None, extra_paths=()):
    files = files or {}
    paths = sorted(set(CONFIGS + ["/sandbox/markers/s.json", *extra_paths]))
    return {"files": [
        {
            "path": path,
            "mode": 0o600 if path in files else None,
            "bytes_base64": encoded(files[path]) if path in files else None,
            "sha256": "0" * 64 if path in files else None,
        }
        for path in paths
    ]}


def capture(capture_id, argv, before, after, stdout, stderr=b"", status=0, extra_paths=()):
    return {
        "id": capture_id,
        "argv": argv,
        "stdout_base64": encoded(stdout),
        "stderr_base64": encoded(stderr),
        "exit_code": status,
        "signal": None,
        "timed_out": False,
        "output_limited": False,
        "before": snapshot(before, extra_paths),
        "after": snapshot(after, extra_paths),
    }


def fixture(case_id, argv, packages=None, marker_paths=None, steps=None, repositories=None):
    return {
        "case_id": case_id,
        "config_files": CONFIGS,
        "marker_files": marker_paths or (["/sandbox/markers/s.json"] if packages else []),
        "packages": packages or [],
        "steps": steps or [{"id": f"{case_id}-01", "argv": argv, "advance_before": None}],
        "repositories": repositories or [],
    }


def list_output(rows):
    id_width = max(len("ID"), *(len(row[0]) for row in rows))
    version_width = max(len("VERSION"), *(len(row[1]) for row in rows))
    lines = ["ID".ljust(id_width) + "  " + "VERSION".ljust(version_width) + "  SOURCE"]
    lines.extend(row[0].ljust(id_width) + "  " + row[1].ljust(version_width) + "  " + row[2] for row in rows)
    return ("\n".join(lines) + "\n").encode()


class SemanticContractTests(unittest.TestCase):
    def test_plugin_help_must_not_mutate_configuration(self):
        item = fixture("P01", ["plugin"])
        before = {}
        report_case = {"id": "P01", "steps": [capture("P01-01", ["plugin"], before, before, b"opencode plugin\nUsage\n")]}
        validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot({CONFIGS[0]: b'{"plugins":[]}\n'})
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot(before)
        report_case["steps"][0]["stdout_base64"] = encoded(b"opencode plugin")
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)


    def test_unsupported_target_uses_declared_diagnostic_and_failure_status(self):
        item = fixture("A05", ["plugin", "add", "./local"])
        report_case = {"id": "A05", "steps": [capture(
            "A05-01", ["plugin", "add", "./local"], {}, {}, b"",
            b"Plugin target must be an npm registry package or Git package specifier\n", 1,
        )]}
        validate_case(item, report_case)

        report_case["steps"][0]["exit_code"] = 0
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_empty_list_has_the_public_empty_message(self):
        item = fixture("L01", ["plugin", "list"])
        report_case = {"id": "L01", "steps": [capture("L01-01", ["plugin", "list"], {}, {}, b"No plugins found\n")]}
        validate_case(item, report_case)

        report_case["steps"][0]["stdout_base64"] = encoded(b"ID  VERSION  SOURCE\n")
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_server_add_records_frozen_options_in_canonical_setup_marker(self):
        target = "git+file:///sandbox/git/s#" + "a" * 40
        package = {
            "key": "S", "name": "fixture-server", "id": "fixture.server", "runtime": "server",
            "target": target, "preparation": "cold", "repository_key": "S", "version": "a" * 40,
            "revision": "a" * 40, "options": {}, "server_path": None, "tui_directory": None,
        }
        steps = [
            {"id": "A01-01", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "A01-02", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "A01-03", "argv": ["plugin", "list"], "advance_before": None},
        ]
        item = fixture("A01", ["plugin", "add", target], [package], steps=steps)
        after_config = {CONFIGS[0]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        marker = json.dumps({"id": "fixture.server", "revision": "a", "options": {}}, indent=2).encode() + b"\n"
        after = {**after_config, "/sandbox/markers/s.json": marker}
        message = f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode()
        rows = ["fixture.server", "a" * 7, target]
        report_case = {"id": "A01", "steps": [
            capture("A01-01", steps[0]["argv"], {}, after, message),
            capture("A01-02", steps[1]["argv"], after, after, f'Plugin "{target}" is already configured in {CONFIGS[0]}\n'.encode()),
            capture("A01-03", steps[2]["argv"], after, after, list_output([rows])),
        ]}
        validate_case(item, report_case)

        broken = dict(after)
        broken["/sandbox/markers/s.json"] = json.dumps({"id": "fixture.server", "revision": "a", "options": {"wrong": True}}, indent=2).encode() + b"\n"
        report_case["steps"][0]["after"] = snapshot(broken)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_server_add_uses_precedence_and_preserves_jsonc_and_unrelated_values(self):
        target = "git+file:///sandbox/git/s#" + "a" * 40
        package = {
            "key": "S", "name": "fixture-server", "id": "fixture.server", "runtime": "server",
            "target": target, "preparation": "cold", "repository_key": "S", "version": "a" * 40,
            "revision": "a" * 40, "options": {}, "server_path": None, "tui_directory": None,
        }
        item = fixture("C02", ["plugin", "add", target], [package])
        before = {path: b'// retained comment\n{"plugins":["keep"],"setting":true}\n' for path in CONFIGS[:4]}
        after = dict(before)
        after[CONFIGS[0]] = f'// retained comment\n{{"plugins":["keep",{json.dumps(target)}],"setting":true}}\n'.encode()
        report_case = {"id": "C02", "steps": [capture(
            "C02-01", ["plugin", "add", target], before, after,
            f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode(),
        )]}
        validate_case(item, report_case)

        bad_marker = {**after, "/sandbox/markers/s.json": json.dumps({"id": "fixture.server", "revision": "a", "options": {"wrong": True}}, indent=2).encode() + b"\n"}
        report_case["steps"][0]["after"] = snapshot(bad_marker)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot(after)

        changed_wrong_path = dict(after)
        changed_wrong_path[CONFIGS[1]] = b'{"plugins":["keep"]}\n'
        report_case["steps"][0]["after"] = snapshot(changed_wrong_path)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_c01_add_only_may_finish_without_setup_marker(self):
        target = "git+file:///sandbox/git/s#" + "a" * 40
        package = {"key": "S", "name": "fixture-server", "id": "fixture.server", "runtime": "server", "target": target, "preparation": "cold", "repository_key": "S", "version": "a" * 40, "revision": "a" * 40, "options": {}, "server_path": None, "tui_directory": None}
        step = {"id": "C01-01-01", "argv": ["plugin", "add", target], "advance_before": None}
        item = fixture("C01-01", step["argv"], [package], steps=[step])
        after = {CONFIGS[0]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        report_case = {"id": "C01-01", "steps": [capture(
            step["id"], step["argv"], {}, after,
            f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode(),
        )]}
        validate_case(item, report_case)

    def test_remove_all_server_and_cli_matches_while_preserving_jsonc(self):
        target = "fixture-remove@1.0.0"
        item = fixture("R02", ["plugin", "remove", target])
        server = f'// server comment\n{{"plugins":[{json.dumps(target)},{{"package":{json.dumps(target)},"options":{{"keep":true}}}},"server-keep"],"setting":1}}\n'.encode()
        cli = f'/* cli comment */ {{"plugins":[{json.dumps(target)},"cli-keep"]}}\n'.encode()
        before = {CONFIGS[0]: server, CONFIGS[4]: cli}
        after = {CONFIGS[0]: b'// server comment\n{"plugins":["server-keep"],"setting":1}\n', CONFIGS[4]: b'/* cli comment */ {"plugins":["cli-keep"]}\n'}
        report_case = {"id": "R02", "steps": [capture(
            "R02-01", ["plugin", "remove", target], before, after,
            f'Plugin "{target}" removed from {CONFIGS[0]}, {CONFIGS[4]}\n'.encode(),
        )]}
        validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot({CONFIGS[0]: b'{"plugins":[],"setting":1}\n', CONFIGS[4]: after[CONFIGS[4]]})
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_local_inventory_rows_have_exact_column_padding_and_paths(self):
        packages = [
            {"key": "J", "name": "fixture-javascript", "id": "fixture.javascript", "runtime": "server", "target": "/sandbox/fixtures/j", "preparation": "cold", "repository_key": None, "version": "local", "revision": None, "options": {"tag": "js"}, "server_path": "/sandbox/fixtures/j/server.js", "tui_directory": None},
            {"key": "TS", "name": "fixture-typescript", "id": "fixture.typescript", "runtime": "server", "target": "/sandbox/fixtures/ts", "preparation": "cold", "repository_key": None, "version": "local", "revision": None, "options": {"tag": "ts"}, "server_path": "/sandbox/fixtures/ts/server.ts", "tui_directory": None},
        ]
        item = fixture("L02", ["plugin", "list"], packages, ["/sandbox/markers/j.json", "/sandbox/markers/ts.json"])
        markers = {
            "/sandbox/markers/j.json": json.dumps({"id": "fixture.javascript", "revision": "a", "options": {"tag": "js"}}, indent=2).encode() + b"\n",
            "/sandbox/markers/ts.json": json.dumps({"id": "fixture.typescript", "revision": "a", "options": {"tag": "ts"}}, indent=2).encode() + b"\n",
        }
        rows = [
            ("fixture.javascript", "local", "/sandbox/fixtures/j/server.js"),
            ("fixture.typescript", "local", "/sandbox/fixtures/ts/server.ts"),
        ]
        report_case = {"id": "L02", "steps": [capture("L02-01", ["plugin", "list"], markers, markers, list_output(rows), extra_paths=item["marker_files"])]}
        validate_case(item, report_case)

        output = list_output(rows)
        report_case["steps"][0]["stdout_base64"] = encoded(output[:-1])
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][0]["stdout_base64"] = encoded(output.replace(b"\n", b"\r\n"))
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][0]["stdout_base64"] = encoded(list_output(rows).replace(b"fixture.javascript  local", b"fixture.javascript local"))
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_current_outdated_update_a_to_b_keeps_target_and_changes_installed_revision(self):
        target = "git+file:///sandbox/git/s#moving"
        revision_a = "a" * 40
        revision_b = "b" * 40
        package = {
            "key": "S", "name": "fixture-server", "id": "fixture.server", "runtime": "server",
            "target": target, "preparation": "cold", "repository_key": "S", "version": revision_a,
            "revision": revision_a, "options": {}, "server_path": None, "tui_directory": None,
        }
        args = ["plugin", "add", target]
        steps = [
            {"id": f"U01-{index:02}", "argv": argv, "advance_before": {"repository_key": "S", "from": revision_a, "to": revision_b} if index == 3 else None}
            for index, argv in enumerate((args, ["plugin", "check", target], ["plugin", "check", target], ["plugin", "update", target], ["plugin", "check", target], ["plugin", "list"]), 1)
        ]
        item = fixture("U01", args, [package], steps=steps, repositories=[{"key": "S", "revision_a": revision_a, "revision_b": revision_b}])
        config_a = {CONFIGS[0]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        marker_a = json.dumps({"id": "fixture.server", "revision": "a", "options": {}}, indent=2).encode() + b"\n"
        marker_b = json.dumps({"id": "fixture.server", "revision": "b", "options": {}}, indent=2).encode() + b"\n"
        installed_a = {**config_a, "/sandbox/markers/s.json": marker_a}
        installed_b = {**config_a, "/sandbox/markers/s.json": marker_b}
        current_a = f"Server\n  fixture.server {revision_a[:7]} (current)\n".encode()
        outdated_a = f"Server\n  fixture.server {revision_a[:7]} (update available)\n".encode()
        current_b = f"Server\n  fixture.server {revision_b[:7]} (current)\n".encode()
        report_case = {"id": "U01", "steps": [
            capture("U01-01", steps[0]["argv"], {}, installed_a, f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode()),
            capture("U01-02", steps[1]["argv"], installed_a, installed_a, current_a),
            capture("U01-03", steps[2]["argv"], installed_a, installed_a, outdated_a),
            capture("U01-04", steps[3]["argv"], installed_a, installed_b, b'Updated Server plugin "fixture.server"\n'),
            capture("U01-05", steps[4]["argv"], installed_b, installed_b, current_b),
            capture("U01-06", steps[5]["argv"], installed_b, installed_b, list_output([("fixture.server", revision_b[:7], target)])),
        ]}
        validate_case(item, report_case)

        report_case["steps"][3]["after"] = snapshot(installed_a)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][3]["after"] = snapshot({**installed_b, CONFIGS[0]: json.dumps({"plugins": [target + "-rewritten"]}, indent=2).encode() + b"\n"})
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_tui_add_and_list_never_evaluate_tui_entrypoint(self):
        target = "git+file:///sandbox/git/t#" + "c" * 40
        package = {"key": "T", "name": "fixture-tui", "id": None, "runtime": "tui", "target": target, "preparation": "cold", "repository_key": "T", "version": "c" * 40, "revision": "c" * 40, "options": {}, "server_path": None, "tui_directory": "/sandbox/git/t"}
        steps = [
            {"id": "A02-01", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "A02-02", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "A02-03", "argv": ["plugin", "list"], "advance_before": None},
        ]
        item = fixture("A02", steps[0]["argv"], [package], ["/sandbox/markers/t-tui.json"], steps)
        cli = {CONFIGS[4]: json.dumps({"$schema": "https://opencode.ai/v2/cli.json", "plugins": [target]}, indent=2).encode() + b"\n"}
        add_message = f'TUI plugin "{target}" installed and added to {CONFIGS[4]}\n'.encode()
        row = [("-", "c" * 7, target)]
        report_case = {"id": "A02", "steps": [
            capture("A02-01", steps[0]["argv"], {}, cli, add_message, extra_paths=item["marker_files"]),
            capture("A02-02", steps[1]["argv"], cli, cli, add_message, extra_paths=item["marker_files"]),
            capture("A02-03", steps[2]["argv"], cli, cli, list_output(row), extra_paths=item["marker_files"]),
        ]}
        validate_case(item, report_case)

        evaluated = {**cli, "/sandbox/markers/t-tui.json": b'{"evaluated":true}\n'}
        report_case["steps"][0]["after"] = snapshot(evaluated, item["marker_files"])
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        invalid_cli = {CONFIGS[4]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        report_case["steps"][0]["after"] = snapshot(invalid_cli, item["marker_files"])
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        existing = {CONFIGS[4]: b'// keep this comment\n{"$schema":"https://opencode.ai/v2/cli.json","plugins":[],"setting":true}\n'}
        added = {CONFIGS[4]: b'// keep this comment\n{"$schema":"https://opencode.ai/v2/cli.json","plugins":["' +
                 target.encode() + b'"],"setting":true}\n'}
        report_case = {"id": "A02", "steps": [
            capture("A02-01", steps[0]["argv"], existing, added,
                    f'TUI plugin "{target}" installed and added to {CONFIGS[4]}\n'.encode(),
                    extra_paths=item["marker_files"]),
            capture("A02-02", steps[1]["argv"], added, added,
                    f'TUI plugin "{target}" installed and added to {CONFIGS[4]}\n'.encode(),
                    extra_paths=item["marker_files"]),
            capture("A02-03", steps[2]["argv"], added, added, list_output([("-", "c" * 7, target)]),
                    extra_paths=item["marker_files"]),
        ]}
        validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot({CONFIGS[4]: added[CONFIGS[4]].replace(b"// keep this comment\n", b"")},
                                                     item["marker_files"])
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_dual_add_allows_valid_server_activation_and_inventory_requires_marker(self):
        target = "git+file:///sandbox/git/d#" + "d" * 40
        package = {"key": "D", "name": "fixture-dual", "id": "fixture.dual", "runtime": "dual", "target": target, "preparation": "cold", "repository_key": "D", "version": "d" * 40, "revision": "d" * 40, "options": {}, "server_path": None, "tui_directory": None}
        steps = [
            {"id": "A03-01", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "A03-02", "argv": ["plugin", "list"], "advance_before": None},
        ]
        marker_paths = ["/sandbox/markers/d.json", "/sandbox/markers/d-tui.json"]
        item = fixture("A03", steps[0]["argv"], [package], marker_paths, steps)
        config = {CONFIGS[0]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        marker = json.dumps({"id": "fixture.dual", "revision": "a", "options": {}}, indent=2).encode() + b"\n"
        activated = {**config, "/sandbox/markers/d.json": marker}
        row = [("fixture.dual", "d" * 7, target)]
        report_case = {"id": "A03", "steps": [
            capture("A03-01", steps[0]["argv"], {}, activated, f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode(), extra_paths=marker_paths),
            capture("A03-02", steps[1]["argv"], activated, activated, list_output(row), extra_paths=marker_paths),
        ]}
        validate_case(item, report_case)

        bad_marker = {**config, "/sandbox/markers/d.json": json.dumps({"id": "fixture.dual", "revision": "b", "options": {}}, indent=2).encode() + b"\n"}
        report_case["steps"][0]["after"] = snapshot(bad_marker, marker_paths)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][0]["after"] = snapshot(activated, marker_paths)
        report_case["steps"][1]["after"] = snapshot(config, marker_paths)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][1]["after"] = snapshot({**activated, "/sandbox/markers/d-tui.json": b'{"evaluated":true}\n'}, marker_paths)
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_builtin_list_with_empty_external_fixture_rejects_external_rows(self):
        steps = [
            {"id": "L04-01", "argv": ["plugin", "list"], "advance_before": None},
            {"id": "L04-02", "argv": ["plugin", "list", "--builtin"], "advance_before": None},
        ]
        item = fixture("L04", steps[0]["argv"], steps=steps)
        report_case = {"id": "L04", "steps": [
            capture("L04-01", steps[0]["argv"], {}, {}, b"No plugins found\n"),
            capture("L04-02", steps[1]["argv"], {}, {}, list_output([("opencode.plan", "-", "builtin")])),
        ]}
        validate_case(item, report_case)

        report_case["steps"][1]["stdout_base64"] = encoded(list_output([("external-plugin", "1.0.0", "registry-target"), ("opencode.plan", "-", "builtin")]))
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_failed_definition_uses_dash_version_in_list_and_omits_revision_on_check(self):
        target = "git+file:///sandbox/git/f#" + "f" * 40
        package = {"key": "F", "name": "fixture-invalid", "id": None, "runtime": "invalid",
                   "target": target, "preparation": "cold", "repository_key": None, "version": None,
                   "revision": "f" * 40, "options": {}, "server_path": None, "tui_directory": None}
        steps = [
            {"id": "E01-01", "argv": ["plugin", "add", target], "advance_before": None},
            {"id": "E01-02", "argv": ["plugin", "list"], "advance_before": None},
            {"id": "E01-03", "argv": ["plugin", "check", target], "advance_before": None},
        ]
        item = fixture("E01", steps[0]["argv"], [package], steps=steps)
        configured = {CONFIGS[0]: json.dumps({"plugins": [target]}, indent=2).encode() + b"\n"}
        report_case = {"id": "E01", "steps": [
            capture("E01-01", steps[0]["argv"], {}, configured,
                    f'Plugin "{target}" installed and added to {CONFIGS[0]}\n'.encode()),
            capture("E01-02", steps[1]["argv"], configured, configured,
                    list_output([("-", "-", target)])),
            capture("E01-03", steps[2]["argv"], configured, configured,
                    f"Server\n  {target} (check failed)\n".encode(), status=1),
        ]}
        validate_case(item, report_case)

        report_case["steps"][1]["stdout_base64"] = encoded(list_output([("-", "f" * 7, target)]))
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

        report_case["steps"][1]["stdout_base64"] = encoded(list_output([("-", "-", target)]))
        report_case["steps"][2]["stdout_base64"] = encoded(f"Server\n  {target} {'f' * 7} (check failed)\n".encode())
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)

    def test_dash_version_rows_allow_id_column_padding(self):
        packages = [
            {"key": "J", "name": "long-server", "id": "fixture.substantially.long.identifier", "runtime": "server",
             "target": "/sandbox/fixtures/long", "preparation": "cold", "repository_key": None,
             "version": None, "revision": None, "options": {}, "server_path": "/sandbox/fixtures/long/server.js",
             "tui_directory": None},
            {"key": "TS", "name": "short-server", "id": "x", "runtime": "server",
             "target": "/sandbox/fixtures/short", "preparation": "cold", "repository_key": None,
             "version": None, "revision": None, "options": {}, "server_path": "/sandbox/fixtures/short/server.js",
             "tui_directory": None},
        ]
        item = fixture("L02", ["plugin", "list"], packages,
                       ["/sandbox/markers/j.json", "/sandbox/markers/ts.json"])
        markers = {
            "/sandbox/markers/j.json": json.dumps({"id": packages[0]["id"], "revision": "a", "options": {}}, indent=2).encode() + b"\n",
            "/sandbox/markers/ts.json": json.dumps({"id": packages[1]["id"], "revision": "a", "options": {}}, indent=2).encode() + b"\n",
        }
        rows = [(packages[0]["id"], "-", packages[0]["server_path"]),
                (packages[1]["id"], "-", packages[1]["server_path"])]
        report_case = {"id": "L02", "steps": [capture("L02-01", ["plugin", "list"], markers, markers,
                                                               list_output(rows), extra_paths=item["marker_files"])]}
        validate_case(item, report_case)

        report_case["steps"][0]["stdout_base64"] = encoded(list_output([(rows[0][0], "", rows[0][2]), rows[1]]))
        with self.assertRaises(AssertionError):
            validate_case(item, report_case)


if __name__ == "__main__":
    unittest.main()
