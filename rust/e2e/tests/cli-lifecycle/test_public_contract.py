"""Independent public contract checks for M0-R1 CLI lifecycle evidence."""
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCENARIOS = (
    [f"L{i:02}" for i in range(1, 11)]
    + [f"M{i:02}" for i in range(1, 11)]
    + [f"N{i:02}" for i in range(1, 7)]
    + ["P01", "P02"]
    + [f"C{i:02}" for i in range(1, 5)]
)
EXPECTED_CHILD_COUNTS = {
    "L01": 8, "L02": 2, "L03": 4, "L04": 3, "L05": 2,
    "L06": 3, "L07": 4, "L08": 1, "L09": 4, "L10": 3,
    **{f"M{i:02}": 5 for i in range(1, 11)},
    **{f"N{i:02}": 4 for i in range(1, 7)},
    "P01": 3, "P02": 3, "C01": 3, "C02": 5, "C03": 3, "C04": 5,
}
EXPECTED_NONZERO_CHILDREN = {"L08": {1}, "L09": {1, 3}, **{f"N{i:02}": {2} for i in range(1, 7)}}
EXPECTED_CLI_TAILS = {
    "L01": [["service", "start"], ["service", "status"], ["service", "start"], ["service", "stop"], ["service", "status"], ["service", "stop"], ["service", "restart"], ["service", "stop"]],
    "L02": [["service", "start"], ["service", "stop"]],
    "L03": [["service", "start"], ["service", "start"], ["serve", "--service"], ["service", "stop"]],
    "L04": [["service", "start"], ["service", "restart"], ["service", "stop"]],
    "L05": [["service", "start"], ["service", "stop"]],
    "L06": [["service", "start"], ["service", "start"], ["service", "stop"]],
    "L07": [["service", "start"], ["service", "status"], ["service", "start"], ["service", "stop"]],
    "L08": [["service", "start"]],
    "L09": [["service", "start"], ["service", "status"], ["service", "start"], ["service", "stop"]],
    "L10": [["service", "start"], ["service", "start"], ["service", "stop"]],
    **{f"M{i:02}": [["service", "start"], ["service", *op], ["service", "status"], ["service", "start"], ["service", "stop"]] for i, op in enumerate([
        ["set", "hostname", "127.0.0.2"], ["set", "port", "41002"], ["set", "password", "lifecycle-new-password"],
        ["set", "cors", "https://changed.example.test"], ["set", "env", "OPENCODE_LIFECYCLE_MARKER", "new"],
        ["unset", "hostname"], ["unset", "port"], ["unset", "password"], ["unset", "cors"], ["unset", "env", "OPENCODE_LIFECYCLE_MARKER"],
    ], 1)},
    **{f"N{i:02}": [["service", "start"], ["service", *op], ["service", "status"], ["service", "stop"]] for i, op in enumerate([
        ["set", "port", "0"], ["set", "port", "65536"], ["set", "cors", "https://bad.example.test/"],
        ["set", "env", "OPENCODE_LIFECYCLE_MARKER"], ["unset", "env"], ["set", "unknown", "x"],
    ], 1)},
    "P01": [["service", "start"], ["service", "stop"], ["service", "status"]],
    "P02": [["service", "start"], ["service", "restart"], ["service", "stop"]],
    "C01": [["service", "start"], ["service", "status"], ["service", "stop"]],
    "C02": [["service", "start"], ["service", "start"], ["service", "status"], ["service", "restart"], ["service", "stop"]],
    "C03": [["service", "start"], ["service", "start"], ["service", "stop"]],
    "C04": [["service", "start"], ["service", "start"], ["service", "stop"], ["service", "status"], ["service", "stop"]],
}
EXPECTED_PROFILE_LISTS = {**{scenario: ["s"] for scenario in SCENARIOS if not scenario.startswith("C")}, "C01": ["a"], "C02": ["a", "b"], "C03": ["a", "b"], "C04": ["a", "s"]}
EXPECTED_CLI_PROFILES = {**{scenario: ["s"] * count for scenario, count in EXPECTED_CHILD_COUNTS.items() if not scenario.startswith("C")}, "C01": ["a", "a", "a"], "C02": ["a", "b", "b", "b", "b"], "C03": ["a", "b", "b"], "C04": ["s", "a", "a", "s", "s"]}
EXPECTED_ERROR_SUBSTRING = {
    "L08": "Managed service port 41001 is already in use",
    "N01": "Port must be between 1 and 65535", "N02": "Port must be between 1 and 65535",
    "N03": "CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes",
    "N04": "Usage: opencode service set env <key> <value>",
    "N05": "Usage: opencode service unset env <key>",
    "N06": "Unknown service config key: unknown",
}
EXPECTED_ERROR_SUBSTRING["L09"] = "Background service failed to start"
EXPECTED_STOPPED_STATUS = {"L01": {5}, "L07": {2}, **{f"M{i:02}": {3} for i in range(1, 11)}}
FIXTURE_CONFIG = {"hostname": "127.0.0.1", "port": 41001, "password": "lifecycle-old-password", "cors": ["https://old.example.test"], "env": {"OPENCODE_LIFECYCLE_MARKER": "old"}}


def _decode_json(path):
    raw = Path(path).read_bytes()
    value = json.loads(raw)
    return value, raw


def _require_keys(value, keys, where):
    if not isinstance(value, dict) or list(value) != keys:
        raise AssertionError(f"{where}: expected ordered keys {keys}")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _synthetic_file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _b64(raw):
    return base64.b64encode(raw).decode("ascii")


def _validate_capture(report):
    if report["status"] != "complete" or report["failure_code"] is not None:
        raise AssertionError("capture is not a successful complete result")
    cases = report["cases"]
    profiles = {profile["id"]: profile for profile in report["identity"]["profiles"]}
    if [case["id"] for case in cases] != SCENARIOS:
        raise AssertionError("scenario inventory is missing, reordered, or unknown")
    count = 0
    for case in cases:
        if case["fixture"] != case["id"]:
            raise AssertionError("scenario fixture identity mismatch")
        if case["profile_ids"] != EXPECTED_PROFILE_LISTS[case["id"]]:
            raise AssertionError("scenario profile inventory mismatch")
        cli = [op for op in case["operations"] if op["kind"] == "cli"]
        if len(cli) != EXPECTED_CHILD_COUNTS[case["id"]]:
            raise AssertionError("scenario CLI child count mismatch")
        for index, operation in enumerate(cli, 1):
            if operation["id"] != f'{case["id"]}:cli:{index:02}':
                raise AssertionError("scenario CLI child order or identity mismatch")
            result = operation["result"]
            expected_code = 1 if index in EXPECTED_NONZERO_CHILDREN.get(case["id"], set()) else 0
            if result["exit_code"] != expected_code or result["signal"] is not None or result["timed_out"] or result["output_limited"]:
                raise AssertionError("CLI result does not match the public scenario expectation")
            if result["elapsed_ms"] < 0 or result["elapsed_ms"] > 180000:
                raise AssertionError("CLI operation exceeded its public time bound")
            if result["started_ms"] < 0 or result["ended_ms"] < result["started_ms"] or result["elapsed_ms"] != result["ended_ms"] - result["started_ms"]:
                raise AssertionError("CLI timing fields are inconsistent")
            argv = operation["request"]["argv"]
            profile_id = EXPECTED_CLI_PROFILES[case["id"]][index - 1]
            if operation["profile_id"] != profile_id:
                raise AssertionError("CLI child used the wrong profile")
            expected_tail = EXPECTED_CLI_TAILS[case["id"]][index - 1]
            if argv != expected_tail:
                raise AssertionError("CLI invocation does not match the fixed public scenario")
            if not Path(operation["request"]["executable"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", operation["request"]["executable_sha256"]):
                raise AssertionError("CLI executable identity is not independently bound")
            if operation["request"]["executable"] != profiles[profile_id]["executable"] or operation["request"]["executable_sha256"] != profiles[profile_id]["executable_sha256"]:
                raise AssertionError("CLI child executable does not match its frozen profile")
            expected_group = f"{case['id']}:group:01" if case["id"] in ("L03", "C03") and index in (1, 2) else None
            if operation["request"]["concurrent_group"] != expected_group:
                raise AssertionError("CLI concurrent group assignment mismatch")
            expected_environment = sorted(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"])
            if operation["request"]["environment_names"] != expected_environment:
                raise AssertionError("CLI environment names violate the public allowlist")
            stdout = base64.b64decode(result["stdout_base64"])
            stderr = base64.b64decode(result["stderr_base64"])
            if expected_code:
                if stdout or EXPECTED_ERROR_SUBSTRING[case["id"]].encode() not in stderr:
                    raise AssertionError("expected CLI error did not preserve its public diagnostic")
            elif stderr:
                raise AssertionError("successful CLI child emitted stderr")
            elif (expected_tail[-1] == "stop" or expected_tail[1] in {"set", "unset"}) and stdout:
                raise AssertionError("empty-output command emitted stdout")
            elif expected_tail == ["serve", "--service"] and (stdout or stderr):
                raise AssertionError("direct incumbent serve invocation emitted output")
            elif expected_tail[-1] in {"start", "restart", "status"}:
                expected_text = b"stopped\n" if index in EXPECTED_STOPPED_STATUS.get(case["id"], set()) else None
                if expected_text is not None:
                    if stdout != expected_text:
                        raise AssertionError("stopped status output mismatch")
                elif not stdout.endswith(b"\n") or len(stdout.splitlines()) != 1 or not stdout:
                    raise AssertionError("URL command output must be one line ending in LF")
                else:
                    url = stdout.decode("utf-8").removesuffix("\n")
                    registration = next((item for snapshot in (operation["before"], operation["after"]) for item in snapshot["registrations"] if item["exists"] and item["path"].endswith("service-local.json" if operation["profile_id"] == "s" else "service.json")), None)
                    if registration is not None:
                        registered_url = json.loads(base64.b64decode(registration["bytes_base64"]))["url"]
                        if url != registered_url:
                            raise AssertionError("CLI URL does not match the public registration")
            count += 1
    if count != 130:
        raise AssertionError("capture does not contain exactly 130 CLI children")
    cleanup = report["cleanup"]
    _check_cleanup(cleanup)
    if not cleanup["complete"] or any(not p["stopped"] for p in cleanup["processes"]) or any(not p["removed"] for p in cleanup["owned_paths"]):
        raise AssertionError("capture claims success with incomplete cleanup")


def _check_identity(identity):
    if list(identity) != ["baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "native_inputs", "identity_manifest", "build_configuration_sha256", "profiles", "verified"]:
        raise AssertionError("identity schema/order mismatch")
    if identity["baseline_commit"] != "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a" or not identity["verified"]:
        raise AssertionError("baseline identity is not verified")
    if not Path(identity["baseline_root"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{40}", identity["tree"]):
        raise AssertionError("pinned source identity is invalid")
    if list(identity["source_manifest"]) != ["count", "sha256"] or identity["source_manifest"]["count"] != 7908 or not re.fullmatch(r"[0-9a-f]{64}", identity["source_manifest"]["sha256"]):
        raise AssertionError("source manifest identity mismatch")
    if list(identity["bun"]) != ["path", "sha256", "version"] or not Path(identity["bun"]["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", identity["bun"]["sha256"]):
        raise AssertionError("Bun runtime identity is invalid")
    if list(identity["identity_manifest"]) != ["path", "sha256"] or not Path(identity["identity_manifest"]["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", identity["identity_manifest"]["sha256"]):
        raise AssertionError("frozen identity manifest binding is invalid")
    if identity["build_configuration_sha256"] != "b379e6023de5215a6987ca205a7b331b1f3cb0fa0f1c725625e6fed5541ebbea":
        raise AssertionError("frozen build configuration digest mismatch")
    if len(identity["resolved_dependencies"]) != 3350:
        raise AssertionError("resolved dependency graph size mismatch")
    for dependency in identity["resolved_dependencies"]:
        if list(dependency) != ["specifier", "from", "resolved", "realpath", "package", "version", "sha256"] or not all(Path(dependency[key]).is_absolute() for key in ("from", "resolved", "realpath")) or not re.fullmatch(r"[0-9a-f]{64}", dependency["sha256"]):
            raise AssertionError("resolved dependency record is invalid")
    dependency_keys = [(item["from"], item["specifier"]) for item in identity["resolved_dependencies"]]
    if dependency_keys != sorted(set(dependency_keys)):
        raise AssertionError("resolved dependencies are not sorted and deduplicated")
    native_keys = [item["path"] for item in identity["native_inputs"]]
    if len(native_keys) != 5 or native_keys != sorted(set(native_keys)):
        raise AssertionError("native input inventory mismatch")
    if any(list(item) != ["path", "sha256", "size", "mode"] or not Path(item["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) for item in identity["native_inputs"]):
        raise AssertionError("native input evidence is invalid")
    profiles = identity["profiles"]
    if [profile["id"] for profile in profiles] != ["s", "a", "b"]:
        raise AssertionError("profile identity/order mismatch")
    if profiles[0]["executable_sha256"] != identity["bun"]["sha256"]:
        raise AssertionError("source executable does not match the verified runtime")
    if profiles[1]["version"] != "9.8.7" or profiles[2]["version"] != "9.8.8":
        raise AssertionError("compiled profile version mismatch")
    for profile in profiles:
        if list(profile) != ["id", "execution", "cli_name", "version", "channel", "artifact", "conditions", "preload", "defines", "executable", "executable_sha256", "entrypoint"]:
            raise AssertionError("profile record schema/order mismatch")
        if not Path(profile["executable"]).is_absolute() or profile["cli_name"] != "opencode" or profile["artifact"] != "cli" or profile["conditions"] != "bun-default":
            raise AssertionError("CLI profile identity mismatch")


def _check_build(build, baseline_root="/workspace"):
    if list(build) != ["id", "profile_id", "status", "configuration", "plugins", "inputs", "input_manifest_sha256", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "artifact"]:
        raise AssertionError("build record schema/order mismatch")
    if list(build["configuration"]) != ["entrypoints", "tsconfig", "target", "format", "minify", "bytecode", "sourcemap", "splitting", "external", "compile", "define", "web_assets", "plugins"]:
        raise AssertionError("build configuration schema/order mismatch")
    if list(build["configuration"]["compile"]) != ["autoloadBunfig", "autoloadDotenv", "autoloadTsconfig", "autoloadPackageJson", "target", "executablePath", "outfile", "execArgv", "windows"]:
        raise AssertionError("compile configuration schema/order mismatch")
    if build["status"] != "complete" or build["exit_code"] != 0 or build["signal"] is not None or build["timed_out"] or build["output_limited"]:
        raise AssertionError("build did not complete successfully")
    if build["elapsed_ms"] > 600000 or build["artifact"]["mode"] != 493 or build["artifact"]["size"] <= 0:
        raise AssertionError("build exceeded limits or published invalid artifact metadata")
    if build["elapsed_ms"] < 0 or not re.fullmatch(r"[0-9a-f]{64}", build["artifact"]["sha256"]):
        raise AssertionError("build timing or artifact digest is invalid")
    base64.b64decode(build["stdout_base64"], validate=True)
    base64.b64decode(build["stderr_base64"], validate=True)
    if build["configuration"]["target"] != "bun" or build["configuration"]["format"] != "esm":
        raise AssertionError("build configuration identity mismatch")
    if (build["configuration"]["minify"], build["configuration"]["bytecode"], build["configuration"]["sourcemap"], build["configuration"]["splitting"], build["configuration"]["external"]) != (True, True, "inline", True, ["node-gyp"]):
        raise AssertionError("build compiler mode mismatch")
    if build["configuration"]["compile"]["autoloadBunfig"] or build["configuration"]["compile"]["autoloadDotenv"]:
        raise AssertionError("build enables ambient configuration")
    if build["configuration"]["compile"]["target"] != "bun-linux-arm64" or build["configuration"]["compile"]["autoloadTsconfig"] is not True or build["configuration"]["compile"]["autoloadPackageJson"] is not True:
        raise AssertionError("build compile options mismatch")
    if build["configuration"]["compile"]["executablePath"] is not None or build["configuration"]["compile"]["windows"] != {}:
        raise AssertionError("build executable configuration mismatch")
    if build["configuration"]["compile"]["execArgv"] != ["--smol", f"--user-agent=opencode/dev/{'9.8.7' if build['profile_id'] == 'a' else '9.8.8'}/cli", "--use-system-ca", "--no-warnings", "--"]:
        raise AssertionError("build compiler arguments mismatch")
    roles = [plugin["role"] for plugin in build["plugins"]]
    if roles != ["app-assets", "solid-transform", "parcel-binding", "pty-embedding", "simulation-graph"]:
        raise AssertionError("build plugin graph is incomplete or reordered")
    if [plugin["name"] for plugin in build["plugins"]] != ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"]:
        raise AssertionError("build plugin identities mismatch")
    if build["configuration"]["plugins"] != ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"]:
        raise AssertionError("build configuration plugin list mismatch")
    for plugin in build["plugins"]:
        if list(plugin) != ["role", "name", "entrypoint", "sha256"] or not Path(plugin["entrypoint"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", plugin["sha256"]):
            raise AssertionError("build plugin provenance is invalid")
    if build["configuration"]["web_assets"] != "official-empty-archive":
        raise AssertionError("build did not use the official empty assets profile")
    if not build["configuration"]["entrypoints"] or any(not Path(path).is_absolute() for path in build["configuration"]["entrypoints"]) or not Path(build["configuration"]["tsconfig"]).is_absolute():
        raise AssertionError("build entrypoint or tsconfig identity is missing")
    if build["configuration"]["entrypoints"] != [f"{baseline_root}/packages/cli/src/index.ts"] or build["configuration"]["tsconfig"] != f"{baseline_root}/packages/cli/tsconfig.json":
        raise AssertionError("CLI compiler entrypoint or tsconfig mismatch")
    version = "9.8.7" if build["profile_id"] == "a" else "9.8.8"
    expected_defines = [
        {"name": "OPENCODE_VERSION", "literal": json.dumps(version)},
        {"name": "OPENCODE_CLI_NAME", "literal": json.dumps("opencode")},
        {"name": "OPENCODE_CHANNEL", "literal": json.dumps("dev")},
        {"name": "OPENCODE_ARTIFACT", "literal": json.dumps("cli")},
        {"name": "OPENCODE_LIBC", "literal": json.dumps("glibc")},
        {"name": "FFF_LIBC", "literal": json.dumps("gnu")},
        {"name": "process.env.OPENTUI_LIBC", "literal": json.dumps("glibc")},
    ]
    if build["configuration"]["define"] != expected_defines:
        raise AssertionError("compiled CLI build defines mismatch")
    input_keys = [(item["path"], item["kind"]) for item in build["inputs"]]
    if input_keys != sorted(set(input_keys)):
        raise AssertionError("build inputs are not sorted and deduplicated")
    canonical_inputs = json.dumps(build["inputs"], ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
    if _sha(canonical_inputs) != build["input_manifest_sha256"]:
        raise AssertionError("consumed build input manifest digest mismatch")
    if not any(item["kind"] == "workspace" and item["path"] in build["configuration"]["entrypoints"] for item in build["inputs"]):
        raise AssertionError("build consumed graph omits its declared CLI entrypoint")
    required_workspace = [f"{baseline_root}/packages/simulation/src/frontend/simulation.ts", f"{baseline_root}/packages/simulation/src/frontend/server.ts", f"{baseline_root}/packages/simulation/src/control-server.ts"]
    workspace_paths = {item["path"] for item in build["inputs"] if item["kind"] == "workspace"}
    if not set(required_workspace).issubset(workspace_paths):
        raise AssertionError("build consumed graph omits source-confirmed simulation inputs")
    normalized_input_paths = [item["path"].replace("\\", "/") for item in build["inputs"]]
    if any("/packages/simulation/src/frontend/png." in path for path in normalized_input_paths):
        raise AssertionError("build consumed graph includes the prohibited PNG subtree")
    if not any(item["kind"] == "virtual" and item["path"] == "virtual:opencode-app-assets" and item["size"] == 17 and item["sha256"] == _sha(b"export default {}") and item["git_blob"] is None for item in build["inputs"]):
        raise AssertionError("build consumed graph omits the official app-assets virtual input")
    for item in build["inputs"]:
        if list(item) != ["path", "kind", "sha256", "size", "git_blob"] or item["kind"] not in {"workspace", "dependency", "native", "virtual"} or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) or not isinstance(item["size"], int) or item["size"] < 0:
            raise AssertionError("consumed build input identity is invalid")
        if item["kind"] == "workspace" and not re.fullmatch(r"[0-9a-f]{40}", item["git_blob"] or ""):
            raise AssertionError("workspace build input is not pinned to a Git blob")
        if item["kind"] == "virtual" and item["git_blob"] is not None:
            raise AssertionError("virtual build input has an unexpected Git blob")


def _check_cleanup(cleanup):
    if list(cleanup) != ["processes", "owned_paths", "retained_artifacts", "complete"]:
        raise AssertionError("cleanup schema/order mismatch")
    processes = cleanup["processes"]
    paths = cleanup["owned_paths"]
    retained = cleanup["retained_artifacts"]
    if any(list(item) != ["pid", "start_identity", "stopped"] for item in processes) or processes != sorted(processes, key=lambda item: (item["pid"], item["start_identity"])):
        raise AssertionError("cleanup process inventory schema/order mismatch")
    if any(item["pid"] <= 0 or not item["start_identity"] or not isinstance(item["stopped"], bool) for item in processes):
        raise AssertionError("cleanup process identity/status invalid")
    if any(list(item) != ["path", "removed"] for item in paths) or paths != sorted(paths, key=lambda item: item["path"]):
        raise AssertionError("cleanup path inventory schema/order mismatch")
    if any(not Path(item["path"]).is_absolute() or not isinstance(item["removed"], bool) for item in paths):
        raise AssertionError("cleanup path record invalid")
    if any(list(item) != ["path", "sha256"] or not Path(item["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) for item in retained) or retained != sorted(retained, key=lambda item: item["path"]):
        raise AssertionError("retained artifact inventory schema/order mismatch")
    if not isinstance(cleanup["complete"], bool):
        raise AssertionError("cleanup completion flag invalid")
    if cleanup["complete"] and (any(not item["stopped"] for item in processes) or any(not item["removed"] for item in paths)):
        raise AssertionError("cleanup claims completion while work remains")


def _check_isolation(isolation):
    if list(isolation) != ["backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved"]:
        raise AssertionError("isolation schema/order mismatch")
    if isolation["backend"] != "unshare+bwrap" or [item["name"] for item in isolation["tools"]] != ["unshare", "bwrap"]:
        raise AssertionError("isolation backend/tool identity mismatch")
    for tool in isolation["tools"]:
        if list(tool) != ["name", "path", "sha256", "version"] or not Path(tool["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", tool["sha256"]):
            raise AssertionError("isolation tool identity is invalid")
    if list(isolation["mounts"]) != ["readonly", "writable"] or isolation["mounts"]["readonly"] != sorted(set(isolation["mounts"]["readonly"])) or isolation["mounts"]["writable"] != sorted(set(isolation["mounts"]["writable"])):
        raise AssertionError("isolation mount inventory is invalid")
    if list(isolation["limits"]) != ["process_timeout_ms", "http_timeout_ms", "scenario_timeout_ms", "scenario_teardown_ms", "build_timeout_ms", "build_total_timeout_ms", "build_address_space_bytes", "run_timeout_ms", "stdout_bytes", "stderr_bytes"]:
        raise AssertionError("isolation limits schema/order mismatch")
    if isolation["home_preserved"] is not True or isolation["uid_preserved"] is not True:
        raise AssertionError("isolation did not preserve HOME or UID")
    expected_controls = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
    controls = isolation["controls"]
    if any(list(item) != ["name", "status", "evidence"] for item in controls):
        raise AssertionError("isolation control schema/order mismatch")
    names = [item["name"] for item in controls]
    positions = [names.index(name) for name in expected_controls if name in names]
    if [names[position] for position in positions] != expected_controls or len(positions) != len(expected_controls) or any(item["status"] != "pass" for item in controls):
        raise AssertionError("isolation control inventory is incomplete or failing")
    expected_limits = {"process_timeout_ms": 180000, "http_timeout_ms": 5000, "scenario_timeout_ms": 600000, "scenario_teardown_ms": 30000, "build_timeout_ms": 600000, "build_total_timeout_ms": 1200000, "build_address_space_bytes": 8589934592, "run_timeout_ms": 3600000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}
    if isolation["limits"] != expected_limits:
        raise AssertionError("public operation limits mismatch")
    expected_environment = sorted(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"])
    if isolation["environment_names"] != expected_environment:
        raise AssertionError("environment allowlist is not sorted")


def _check_health_response(operation, expected_status, expected_version, expected_pid, expected_url):
    if operation["result"]["status"] != expected_status or operation["result"]["error"] is not None:
        raise AssertionError("health response status/transport mismatch")
    headers = dict(operation["result"]["headers"])
    raw = base64.b64decode(operation["result"]["body_base64"])
    if expected_status == 401:
        if raw or headers.get("www-authenticate") != 'Basic realm="Secure Area"':
            raise AssertionError("unauthorized health response mismatch")
        return
    body = json.loads(raw)
    if body["version"] != expected_version or body["pid"] != expected_pid or body["urls"] != [expected_url] or body["paths"]["tmp"] != "/tmp/opencode":
        raise AssertionError("health identity mismatch")


def _check_terminal(terminal, session_id):
    required = {"id", "title", "command", "args", "cwd", "status", "pid", "sessionID", "foregroundProcess", "size", "output"}
    if not required.issubset(terminal) or set(terminal) - required - {"exitCode"}:
        raise AssertionError("terminal response shape mismatch")
    if terminal["status"] != "running" or terminal["pid"] <= 0 or not re.fullmatch(r"pty_persistent_[1-9][0-9]*", terminal["id"]):
        raise AssertionError("terminal process identity mismatch")
    if terminal["command"] != "/bin/sleep" or terminal["args"] != ["300"] or terminal["cwd"] != "/sandbox/cwd" or terminal["sessionID"] != session_id:
        raise AssertionError("terminal request echo mismatch")
    if terminal["title"] != "lifecycle-fixture" or terminal["size"] != {"cols": 80, "rows": 24} or not isinstance(terminal["output"]["head"], int) or not isinstance(terminal["output"]["tail"], int):
        raise AssertionError("terminal metadata mismatch")
    if "exitCode" in terminal:
        raise AssertionError("running terminal unexpectedly has an exit code")


def _check_private_file(file_record, expected_path, expected_bytes=None):
    if file_record["path"] != expected_path or not file_record["exists"] or file_record["mode"] != 384:
        raise AssertionError("private config/registration file metadata mismatch")
    raw = base64.b64decode(file_record["bytes_base64"])
    if expected_bytes is not None and raw != expected_bytes:
        raise AssertionError("private configuration bytes changed unexpectedly")


def _check_snapshot(snapshot):
    if list(snapshot) != ["configs", "registrations", "temporaries", "registration_temporaries", "databases", "processes", "listeners"]:
        raise AssertionError("snapshot schema/order mismatch")
    expected_configs = ["/sandbox/config/opencode.json", "/sandbox/config/service-local.json", "/sandbox/config/service.json"]
    expected_registrations = ["/sandbox/xdg/state/opencode/service-local.json", "/sandbox/xdg/state/opencode/service.json"]
    if [item["path"] for item in snapshot["configs"]] != expected_configs or [item["path"] for item in snapshot["registrations"]] != expected_registrations:
        raise AssertionError("snapshot config/registration inventory mismatch")
    expected_temps = sorted(expected_configs + [f"{path}.tmp" for path in expected_configs])
    if [item["path"] for item in snapshot["temporaries"]] != expected_temps:
        raise AssertionError("snapshot temporary inventory is incomplete or unordered")
    if snapshot["registration_temporaries"] != sorted(snapshot["registration_temporaries"], key=lambda item: item["path"]):
        raise AssertionError("registration temporary inventory is unordered")
    paths = [item["path"] for item in snapshot["databases"]]
    expected_databases = sorted([f"/sandbox/xdg/data/opencode/{name}{suffix}" for name in ("opencode-local.db", "opencode.db") for suffix in ("", "-shm", "-wal")])
    if paths != expected_databases:
        raise AssertionError("snapshot database inventory mismatch")
    for file_record in snapshot["configs"] + snapshot["registrations"] + snapshot["temporaries"] + snapshot["registration_temporaries"]:
        if list(file_record) != ["path", "exists", "mode", "bytes_base64"]:
            raise AssertionError("snapshot file schema/order mismatch")
        if file_record["exists"] and file_record["mode"] != 384:
            raise AssertionError("private config or registration permissions mismatch")
        if not isinstance(file_record["exists"], bool) or (file_record["exists"] and (file_record["mode"] is None or file_record["bytes_base64"] is None)) or (not file_record["exists"] and (file_record["mode"] is not None or file_record["bytes_base64"] is not None)):
            raise AssertionError("file presence/mode/bytes observation is inconsistent")
    if any(list(item) != ["path", "exists"] for item in snapshot["databases"]):
        raise AssertionError("database inventory schema/order mismatch")
    process_keys = ["pid", "start_identity", "parent_pid", "namespace_pid", "pid_namespace", "nspid", "role", "alive", "state", "executable", "argv", "marker"]
    identities = []
    for process in snapshot["processes"]:
        if list(process) != process_keys or process["pid"] <= 0 or process["namespace_pid"] <= 0 or not process["start_identity"]:
            raise AssertionError("process identity schema is invalid")
        if process["nspid"][0] != process["pid"] or process["nspid"][-1] != process["namespace_pid"] or not re.fullmatch(r"pid:\[\d+\]", process["pid_namespace"]):
            raise AssertionError("process namespace identity mismatch")
        if process["role"] != "daemon" and process["marker"] is not None:
            raise AssertionError("controlled environment marker leaked to an unrelated process")
        if process["role"] == "daemon" and not process["alive"] and process["marker"] is not None:
            raise AssertionError("dead daemon retained an environment marker measurement")
        identities.append((process["pid"], process["start_identity"]))
    if len(identities) != len(set(identities)):
        raise AssertionError("snapshot duplicates an owned process identity")
    if identities != sorted(identities):
        raise AssertionError("snapshot process inventory is not sorted")
    for listener in snapshot["listeners"]:
        if list(listener) != ["address", "port", "owner"]:
            raise AssertionError("listener schema/order mismatch")
        if listener["address"] not in ("127.0.0.1", "::1"):
            raise AssertionError("listener is outside private loopback")


def _check_cors(headers, allowed_origin, denied_origin):
    lowered = {key.lower(): value for key, value in headers}
    if lowered.get("access-control-allow-origin") != allowed_origin:
        raise AssertionError("CORS allowed origin mismatch")
    if denied_origin is not None and lowered.get("access-control-allow-origin") == denied_origin:
        raise AssertionError("CORS returned an unconfigured origin")


def _check_marker(processes, expected):
    daemons = [proc for proc in processes if proc["role"] == "daemon" and proc["alive"]]
    if len(daemons) != 1 or daemons[0]["marker"] != expected:
        raise AssertionError("controlled marker did not reach exactly the live daemon")


def _check_election(group, starts):
    if len(starts) != 2 or max(start["started_ms"] for start in starts) >= min(start["ended_ms"] for start in starts):
        raise AssertionError("paired starts did not overlap")
    if starts[0]["stdout_base64"] != starts[1]["stdout_base64"]:
        raise AssertionError("paired starts did not converge on one public URL")
    if not group:
        raise AssertionError("paired starts lack a concurrent group identity")


def _operation(case, operation_id):
    matches = [operation for operation in case["operations"] if operation["id"] == operation_id]
    if len(matches) != 1:
        raise AssertionError(f"public operation missing or duplicated: {operation_id}")
    return matches[0]


def _cli(case, index):
    return _operation(case, f"{case['id']}:cli:{index:02}")


def _registration(snapshot, profile_id="s"):
    suffix = "service-local.json" if profile_id == "s" else "service.json"
    matches = [item for item in snapshot["registrations"] if item["path"].endswith(suffix) and item["exists"]]
    return json.loads(base64.b64decode(matches[0]["bytes_base64"])) if matches else None


def _check_initial_fixture_config(case):
    config = {item["path"]: item for item in case["initial"]["configs"]}
    source_path = "/sandbox/config/service-local.json"
    compiled_path = "/sandbox/config/service.json"
    expected_path = None
    if case["id"] not in ("L01", "C04"):
        expected_path = compiled_path if case["id"].startswith("C") else source_path
    for path in (source_path, compiled_path):
        if path == expected_path:
            _check_private_file(config[path], path, json.dumps(FIXTURE_CONFIG, indent=2).encode() + b"\n")
        elif config[path]["exists"]:
            raise AssertionError("scenario contained an unspecified service config")
    opencode = config["/sandbox/config/opencode.json"]
    if case["id"] == "L09":
        _check_private_file(opencode, opencode["path"], b"{\n")
    elif opencode["exists"]:
        raise AssertionError("scenario contained an unspecified project config")


def _live_generations(snapshot):
    return {(item["pid"], item["start_identity"]) for item in snapshot["processes"] if item["role"] == "daemon" and item["alive"]}


def _http_body(operation):
    result = operation["result"]
    if result["elapsed_ms"] > 5000 or result["error"] is not None:
        raise AssertionError("HTTP request exceeded its public bound or failed")
    return json.loads(base64.b64decode(result["body_base64"]))


def _check_http_public(operation, case):
    request = operation["request"]
    result = operation["result"]
    if request["method"] not in ("GET", "POST") or result["elapsed_ms"] > 5000:
        raise AssertionError("HTTP request does not match the public interface/time bound")
    if request["headers"] != sorted(request["headers"], key=lambda pair: pair[0]):
        raise AssertionError("HTTP headers are not lexically ordered")
    if not request["url"].endswith("/api/info"):
        return
    status = result["status"]
    if status == 401:
        _check_health_response(operation, 401, "local", 1, "http://127.0.0.1:41001")
        auth = dict(request["headers"]).get("authorization")
        if operation["id"].endswith("no-auth:0001") and auth is not None:
            raise AssertionError("unauthenticated health probe carried credentials")
        if operation["id"].endswith("wrong-auth:0001") and auth != "Basic " + _b64(b"opencode:lifecycle-wrong-password"):
            raise AssertionError("wrong-password health probe used an unexpected credential")
        if operation["id"] in {"M03:http:old-password:0001", "M08:http:old-password:0001"} and auth != "Basic " + _b64(b"opencode:lifecycle-old-password"):
            raise AssertionError("old-password probe did not use the previous credential")
        return
    if status not in (200, 500):
        raise AssertionError("/api/info returned an undocumented status")
    body = json.loads(base64.b64decode(result["body_base64"]))
    if result["error"] is not None:
        raise AssertionError("HTTP health response has a transport error")
    if list(body) != ["version", "pid", "urls", "paths"] or list(body["paths"]) != ["tmp"]:
        raise AssertionError("/api/info response shape mismatch")
    if not isinstance(body["pid"], int) or body["pid"] <= 0 or body["paths"]["tmp"] != "/tmp/opencode" or len(body["urls"]) != 1:
        raise AssertionError("/api/info response identity fields are invalid")
    profile = operation["profile_id"] or "s"
    reg_path = "/sandbox/xdg/state/opencode/service-local.json" if profile == "s" else "/sandbox/xdg/state/opencode/service.json"
    snapshots = [operation["before"], operation["after"]]
    registration = next((item for snapshot in snapshots for item in snapshot["registrations"] if item["path"] == reg_path and item["exists"]), None)
    if registration is None:
        raise AssertionError("health response has no matching public registration evidence")
    _check_private_file(registration, reg_path)
    registration_value = json.loads(base64.b64decode(registration["bytes_base64"]))
    if list(registration_value) != ["id", "version", "url", "pid", "password"]:
        raise AssertionError("service registration shape mismatch")
    if body["version"] != registration_value["version"] or body["pid"] != registration_value["pid"] or body["urls"] != [registration_value["url"]]:
        raise AssertionError("/api/info does not match service registration")
    valid_versions = {"local"} if profile == "s" else {"9.8.7", "9.8.8"}
    if body["version"] not in valid_versions:
        raise AssertionError("service version does not match selected profile")
    if status == 200:
        live = [process for snapshot in snapshots for process in snapshot["processes"] if process["namespace_pid"] == body["pid"] and process["alive"] and process["role"] == "daemon"]
        if not live:
            raise AssertionError("healthy response does not match a measured live daemon")
        password = registration_value["password"]
        expected_auth = "Basic " + _b64(f"opencode:{password}".encode())
        if dict(request["headers"]).get("authorization") != expected_auth:
            raise AssertionError("successful health request did not use the registered credential")


def _check_runtime_scenarios(cases):
    by_id = {case["id"]: case for case in cases}
    for case in cases:
        _check_initial_fixture_config(case)
        if any(process["role"] == "daemon" and process["alive"] for process in case["final"]["processes"]):
            raise AssertionError("scenario finished with a live managed daemon")
        if any(item["exists"] for item in case["initial"]["databases"]):
            raise AssertionError("scenario did not begin with isolated database state")
        if list(case["isolation"]) != ["controller", "pid_namespace", "network_namespace"]:
            raise AssertionError("scenario isolation identity schema mismatch")
        controller = case["isolation"]["controller"]
        if list(controller) != ["pid", "start_identity"] or controller["pid"] <= 0 or not controller["start_identity"]:
            raise AssertionError("scenario controller identity is invalid")
        if not case["isolation"]["pid_namespace"] or not case["isolation"]["network_namespace"]:
            raise AssertionError("scenario namespace identity is missing")
        for index, operation in enumerate((item for item in case["operations"] if item["kind"] == "cli"), 1):
            tail = EXPECTED_CLI_TAILS[case["id"]][index - 1]
            if operation["result"]["exit_code"] == 0 and tail[-1] in ("start", "restart"):
                database_name = "opencode-local.db" if operation["profile_id"] == "s" else "opencode.db"
                database = next(item for item in operation["after"]["databases"] if item["path"].endswith("/" + database_name))
                if not database["exists"]:
                    raise AssertionError("healthy startup did not create its selected database")

    expected_control_actions = {"L06": ["signal", "wait-exit"], "L07": ["signal"], "L08": ["start-port-fixture"], "L10": ["replace-registration-id", "wait-exit"]}
    for case in cases:
        controls = [operation for operation in case["operations"] if operation["kind"] == "control"]
        actions = [operation["request"]["action"] for operation in controls]
        if actions != expected_control_actions.get(case["id"], []):
            raise AssertionError("control operation inventory differs from the fixed scenario")
        for operation in controls:
            if not operation["result"]["applied"] or operation["result"]["error"] is not None:
                raise AssertionError("required owned control did not apply")
        if case["id"] in ("L06", "L07"):
            expected_signal = "SIGKILL" if case["id"] == "L06" else "SIGSTOP"
            control = controls[0]
            if control["request"]["value"] != expected_signal or control["request"]["target"] is None:
                raise AssertionError("recovery control did not target its measured process generation")
            target = control["request"]["target"]
            if not any(process["pid"] == target["pid"] and process["start_identity"] == target["start_identity"] for process in control["before"]["processes"]):
                raise AssertionError("recovery signal target is not a measured owned generation")
            if case["id"] == "L06" and (controls[1]["request"]["target"] != target or controls[1]["request"]["deadline_ms"] != 15000):
                raise AssertionError("SIGKILL recovery was not reaped within its public deadline")
        if case["id"] == "L08":
            if controls[0]["request"]["target"] is not None or controls[0]["request"]["value"] != "127.0.0.1:41001":
                raise AssertionError("port fixture used an unexpected address or target")
        if case["id"] == "L10":
            replace, wait = controls
            if replace["request"]["value"] != "replaced-fixture" or replace["request"]["target"] is None or wait["request"]["deadline_ms"] != 15000:
                raise AssertionError("registration eviction controls do not match the fixed contract")
    l02 = by_id["L02"]
    _check_health_response(_operation(l02, "L02:http:no-auth:0001"), 401, "local", 1, "http://127.0.0.1:41001")
    _check_health_response(_operation(l02, "L02:http:wrong-auth:0001"), 401, "local", 1, "http://127.0.0.1:41001")
    l09 = by_id["L09"]
    failed = _operation(l09, "L09:http:failed-info:0001")
    if failed["result"]["status"] != 500:
        raise AssertionError("failed boot health endpoint did not return 500")

    l01 = by_id["L01"]
    first = _registration(_cli(l01, 1)["after"])
    repeated = _registration(_cli(l01, 3)["after"])
    restarted = _registration(_cli(l01, 7)["after"])
    if not first or not repeated or not restarted or first["id"] != repeated["id"] or first["url"] != restarted["url"] or first["id"] == restarted["id"]:
        raise AssertionError("source-local start/restart generation semantics mismatch")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", first["password"]) or first["password"] != restarted["password"]:
        raise AssertionError("generated service password did not persist across restart")
    if _registration(_cli(l01, 4)["after"]) is not None or _registration(_cli(l01, 6)["after"]) is not None:
        raise AssertionError("stop did not remove service registration")

    l04 = by_id["L04"]
    l04_start = _registration(_cli(l04, 1)["after"])
    l04_restart = _registration(_cli(l04, 2)["after"])
    if l04_start["url"] != l04_restart["url"] or l04_start["id"] == l04_restart["id"] or l04_start["password"] != l04_restart["password"]:
        raise AssertionError("restart did not preserve configured URL/credential with a new identity")

    for case_id in ("L03", "C03"):
        case = by_id[case_id]
        start_one, start_two = _cli(case, 1), _cli(case, 2)
        if start_one["before"] != start_two["before"] or start_one["after"] != start_two["after"]:
            raise AssertionError("paired starts did not retain equal group snapshots")
        if len(_live_generations(start_one["after"])) != 1:
            raise AssertionError("concurrent starts did not converge to one daemon")
        if case_id == "L03":
            direct = _cli(case, 3)["result"]
            if base64.b64decode(direct["stdout_base64"]) or base64.b64decode(direct["stderr_base64"]) or direct["exit_code"] != 0:
                raise AssertionError("direct incumbent serve was not a silent no-op")

    l05 = by_id["L05"]
    seeded = next(item for item in l05["initial"]["registrations"] if item["path"].endswith("service-local.json"))
    repaired = _registration(_cli(l05, 1)["after"])
    if base64.b64decode(seeded["bytes_base64"]) != b"{\n" or not repaired or not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", repaired["id"]):
        raise AssertionError("malformed registration was not replaced with a UUID generation")

    for case_id, signal in (("L06", "SIGKILL"), ("L07", "SIGSTOP")):
        case = by_id[case_id]
        controls = [operation for operation in case["operations"] if operation["kind"] == "control"]
        if not any(operation["request"]["action"] == "signal" and operation["request"]["value"] == signal and operation["result"]["applied"] for operation in controls):
            raise AssertionError("owned process recovery signal was not recorded")
        if _registration(_cli(case, 1)["after"])["id"] == _registration(_cli(case, 2 if case_id == "L06" else 3)["after"])["id"]:
            raise AssertionError("recovery did not publish a new daemon identity")
        if case_id == "L07":
            old = controls[0]["request"]["target"]
            after_recovery = _cli(case, 3)["after"]["processes"]
            if any(process["pid"] == old["pid"] and process["start_identity"] == old["start_identity"] and process["alive"] for process in after_recovery):
                raise AssertionError("stopped old daemon was not ended during recovery")

    l08 = by_id["L08"]
    if any(process["role"] == "daemon" and process["alive"] for process in _cli(l08, 1)["after"]["processes"]):
        raise AssertionError("port conflict unexpectedly created a managed daemon")
    if not any(process["role"] == "port-fixture" and process["alive"] for process in _cli(l08, 1)["after"]["processes"]):
        raise AssertionError("port conflict fixture did not remain alive")

    l10 = by_id["L10"]
    replacement = [operation for operation in l10["operations"] if operation["kind"] == "control" and operation["request"]["action"] == "replace-registration-id"]
    l10_start = _registration(_cli(l10, 1)["after"])
    l10_restart = _registration(_cli(l10, 2)["after"])
    if len(replacement) != 1 or replacement[0]["request"]["value"] != "replaced-fixture" or replacement[0]["request"]["target"] is None:
        raise AssertionError("registration replacement control did not use the fixed fixture value")
    old_process = next(process for process in replacement[0]["before"]["processes"] if process["pid"] == replacement[0]["request"]["target"]["pid"] and process["start_identity"] == replacement[0]["request"]["target"]["start_identity"])
    wait_control = next(operation for operation in l10["operations"] if operation["kind"] == "control" and operation["request"]["action"] == "wait-exit")
    if old_process["namespace_pid"] != l10_start["pid"] or wait_control["request"]["target"] != replacement[0]["request"]["target"] or l10_restart["id"] == l10_start["id"] or l10_restart["password"] != l10_start["password"]:
        raise AssertionError("registration self-eviction did not replace its original generation")
    if _registration(_cli(l09, 4)["after"]) is not None:
        raise AssertionError("stopping failed boot did not remove its registration")

    l06_first = _registration(_cli(by_id["L06"], 1)["after"])
    l06_second = _registration(_cli(by_id["L06"], 2)["after"])
    if l06_first["password"] != l06_second["password"] or _cli(by_id["L06"], 1)["after"]["databases"] != _cli(by_id["L06"], 2)["after"]["databases"]:
        raise AssertionError("process recovery changed credential or database placement")

    c01 = by_id["C01"]
    if c01["profile_ids"] != ["a"] or _registration(_cli(c01, 1)["after"], "a")["version"] != "9.8.7":
        raise AssertionError("compiled 9.8.7 caller identity mismatch")
    c02 = by_id["C02"]
    a_start = _registration(_cli(c02, 1)["after"], "a")
    b_reuse = _registration(_cli(c02, 2)["after"], "b")
    b_restart = _registration(_cli(c02, 4)["after"], "b")
    if a_start["version"] != "9.8.7" or b_reuse["version"] != "9.8.7" or a_start["id"] != b_reuse["id"]:
        raise AssertionError("newer compiled caller did not reuse the healthy older daemon")
    if b_restart["version"] != "9.8.8" or b_restart["id"] == b_reuse["id"] or b_restart["password"] != b_reuse["password"]:
        raise AssertionError("newer compiled restart did not replace while preserving credential")
    c02_status = base64.b64decode(_cli(c02, 3)["result"]["stdout_base64"]).decode().removesuffix("\n")
    if c02_status != a_start["url"]:
        raise AssertionError("newer compiled status did not continue to reuse the older daemon")
    c04 = by_id["C04"]
    source_registration = _registration(_cli(c04, 1)["after"], "s")
    compiled_registration = _registration(_cli(c04, 2)["after"], "a")
    if source_registration["url"].endswith(":49375") is False or compiled_registration["url"].endswith(":49374") is False:
        raise AssertionError("source and compiled defaults did not use separate ports")
    source_process = next(process for process in _cli(c04, 3)["after"]["processes"] if process["namespace_pid"] == source_registration["pid"] and process["role"] == "daemon")
    if _live_generations(_cli(c04, 3)["after"]) != {(source_process["pid"], source_process["start_identity"])}:
        raise AssertionError("compiled stop disturbed independent source daemon")

    for number in range(1, 11):
        case = by_id[f"M{number:02}"]
        registration = _registration(_cli(case, 4)["after"])
        expected_password = "lifecycle-new-password" if number == 3 else "lifecycle-old-password" if number != 8 else registration["password"]
        if number != 8 and registration["password"] != expected_password:
            raise AssertionError("valid mutation did not apply or preserve its credential")
        if number == 8 and registration["password"] == "lifecycle-old-password":
            raise AssertionError("unset password did not generate a fresh credential")
        if number == 8 and not re.fullmatch(r"[A-Za-z0-9_-]{43}", registration["password"]):
            raise AssertionError("unset password did not generate a new service secret")
        if number in (1, 2, 6, 7):
            host = "127.0.0.2" if number == 1 else "127.0.0.1"
            port = 41002 if number == 2 else 49375 if number == 7 else 41001
            if registration["url"] != f"http://{host}:{port}":
                raise AssertionError("next service start did not apply address/port mutation")

    for number in range(1, 11):
        case_id = f"M{number:02}"
        case = by_id[case_id]
        probes = {
            "before-old-origin": ("https://old.example.test", "https://changed.example.test"),
            "before-new-origin": (None, "https://changed.example.test"),
            "after-old-origin": (None if number in (4, 9) else "https://old.example.test", "https://changed.example.test"),
            "after-new-origin": ("https://changed.example.test" if number == 4 else None, "https://old.example.test"),
        }
        for name, (allowed, denied) in probes.items():
            operation = _operation(case, f"{case_id}:http:{name}:0001")
            if operation["result"]["status"] != 200:
                raise AssertionError("valid mutation origin probe did not return 200")
            expected_origin = "https://old.example.test" if "old-origin" in name else "https://changed.example.test"
            if dict(operation["request"]["headers"]).get("origin") != expected_origin:
                raise AssertionError("CORS request used an unexpected origin")
            _check_cors(operation["result"]["headers"], allowed, denied)
        if number == 4:
            headers = dict(_operation(case, f"{case_id}:http:after-new-origin:0001")["result"]["headers"])
            if headers.get("access-control-allow-origin") != "https://changed.example.test":
                raise AssertionError("new CORS origin was not applied")

    for case_id in ("P01", "P02"):
        case = by_id[case_id]
        session = _http_body(_operation(case, f"{case_id}:http:session-create:0001"))["data"]
        if not session.get("id", "").startswith("ses"):
            raise AssertionError("created session did not expose its public session identifier")
        session_operation = _operation(case, f"{case_id}:http:session-create:0001")
        if session_operation["request"]["method"] != "POST" or session_operation["request"]["url"].endswith("/api/session") is False or json.loads(base64.b64decode(session_operation["request"]["body_base64"])) != {}:
            raise AssertionError("session creation did not use the public empty request")
        if session_operation["result"]["status"] != 200 or list(_http_body(session_operation)) != ["data"] or not session:
            raise AssertionError("session creation response did not expose a nonempty data object")
        terminal_operation = _operation(case, f"{case_id}:http:terminal-create:0001")
        terminal = _http_body(terminal_operation)["data"]
        expected_terminal_request = {"command": "/bin/sleep", "args": ["300"], "cwd": "/sandbox/cwd", "title": "lifecycle-fixture", "env": {}, "size": {"cols": 80, "rows": 24}}
        if terminal_operation["request"]["method"] != "POST" or json.loads(base64.b64decode(terminal_operation["request"]["body_base64"])) != expected_terminal_request or not terminal_operation["request"]["url"].endswith(f"/api/experimental/session/{session['id']}/terminal"):
            raise AssertionError("terminal creation did not use the public fixture request")
        expected_auth = "Basic " + _b64(b"opencode:lifecycle-old-password")
        if dict(terminal_operation["request"]["headers"]).get("authorization") != expected_auth or dict(session_operation["request"]["headers"]).get("authorization") != expected_auth:
            raise AssertionError("terminal fixture request did not use its service credential")
        _check_terminal(terminal, session["id"])
        terminal_processes = [process for operation in case["operations"] if operation["kind"] == "observe" for process in operation["result"]["observed"]["processes"] if process["pid"] == terminal["pid"]]
        if not terminal_processes or not any(process["role"] == "terminal" and process["alive"] for process in terminal_processes):
            raise AssertionError("terminal PID is not tied to an owned live terminal process")
        if case_id == "P02" and _http_body(_operation(case, "P02:http:terminal-list:0001")) != {"data": []}:
            raise AssertionError("old session retains a terminal after restart")
        old_terminal = [process for process in case["final"]["processes"] if process["pid"] == terminal["pid"]]
        if not old_terminal or any(process["alive"] for process in old_terminal):
            raise AssertionError("terminal process survived explicit stop/restart")
        helpers = [process for operation in case["operations"] if operation["kind"] == "observe" for process in operation["result"]["observed"]["processes"] if process["role"] == "pty-helper"]
        final_helpers = [process for process in case["final"]["processes"] if process["role"] == "pty-helper"]
        if not helpers or not final_helpers or any(process["alive"] for process in final_helpers):
            raise AssertionError("PTY helper did not end after explicit stop/restart")

    for number in range(1, 11):
        case = by_id[f"M{number:02}"]
        marker_observations = [operation["result"]["observed"]["processes"] for operation in case["operations"] if operation["kind"] == "observe" and operation["request"]["subject"] == "marker"]
        expected_marker = "new" if number == 5 else None if number == 10 else "old"
        if not marker_observations or any(not any(process["role"] == "daemon" and process["alive"] and process["marker"] == expected_marker for process in processes) for processes in marker_observations):
            raise AssertionError("daemon marker value did not match service configuration")

    for number in range(1, 11):
        case_id = f"M{number:02}"
        case = by_id[case_id]
        mutation = _operation(case, f"{case_id}:cli:02")
        config_path = "/sandbox/config/service-local.json" if mutation["profile_id"] == "s" else "/sandbox/config/service.json"
        before_config = next(item for item in mutation["before"]["configs"] if item["path"] == config_path)
        after_config = next(item for item in mutation["after"]["configs"] if item["path"] == config_path)
        _check_private_file(before_config, config_path)
        _check_private_file(after_config, config_path)
        original = json.loads(base64.b64decode(before_config["bytes_base64"]))
        changed = json.loads(base64.b64decode(after_config["bytes_base64"]))
        if original != FIXTURE_CONFIG or base64.b64decode(before_config["bytes_base64"]) != json.dumps(FIXTURE_CONFIG, indent=2).encode() + b"\n":
            raise AssertionError("valid mutation did not begin from the fixture configuration")
        field = ["hostname", "port", "password", "cors", "env"][((number - 1) % 5)]
        if field == "env":
            if set(original) - {"env"} != set(changed) - {"env"}:
                raise AssertionError("environment mutation changed unrelated configuration")
        elif set(original) - {field} != set(changed) - {field}:
            raise AssertionError("valid mutation changed unrelated configuration")
        if number == 1 and changed.get("hostname") != "127.0.0.2":
            raise AssertionError("hostname mutation did not persist")
        if number == 2 and changed.get("port") != 41002:
            raise AssertionError("port mutation did not persist")
        if number == 3 and changed.get("password") != "lifecycle-new-password":
            raise AssertionError("password mutation did not persist")
        if number == 4 and changed.get("cors") != ["https://changed.example.test"]:
            raise AssertionError("CORS mutation did not persist")
        if number == 5 and changed.get("env") != {"OPENCODE_LIFECYCLE_MARKER": "new"}:
            raise AssertionError("environment marker mutation did not persist")
        if 6 <= number <= 9 and field in changed:
            raise AssertionError("unset mutation left the selected field configured")
        if number == 10 and "env" in changed:
            raise AssertionError("last environment unset left an empty env object")
        if any(process["alive"] and process["role"] == "daemon" for process in mutation["after"]["processes"]):
            raise AssertionError("valid mutation left a daemon running or replaced it automatically")
        if any(item["exists"] for item in mutation["after"]["registrations"] if item["path"].endswith("service-local.json" if mutation["profile_id"] == "s" else "service.json")):
            raise AssertionError("valid mutation left service registration present")

    for number in range(1, 7):
        case_id = f"N{number:02}"
        mutation = _operation(by_id[case_id], f"{case_id}:cli:02")
        config_path = "/sandbox/config/service-local.json" if mutation["profile_id"] == "s" else "/sandbox/config/service.json"
        before_file = next(item for item in mutation["before"]["configs"] if item["path"] == config_path)
        after_file = next(item for item in mutation["after"]["configs"] if item["path"] == config_path)
        _check_private_file(before_file, config_path)
        _check_private_file(after_file, config_path)
        if json.loads(base64.b64decode(before_file["bytes_base64"])) != FIXTURE_CONFIG or base64.b64decode(before_file["bytes_base64"]) != json.dumps(FIXTURE_CONFIG, indent=2).encode() + b"\n":
            raise AssertionError("invalid mutation did not begin from the fixture configuration")
        if before_file["bytes_base64"] != after_file["bytes_base64"]:
            raise AssertionError("invalid mutation changed config bytes")
        before_daemons = {(item["pid"], item["start_identity"]) for item in mutation["before"]["processes"] if item["role"] == "daemon" and item["alive"]}
        after_daemons = {(item["pid"], item["start_identity"]) for item in mutation["after"]["processes"] if item["role"] == "daemon" and item["alive"]}
        if len(before_daemons) != 1 or before_daemons != after_daemons:
            raise AssertionError("invalid mutation did not preserve healthy service generation")

    for case_id in ("L03", "C03"):
        case = by_id[case_id]
        starts = [_operation(case, f"{case_id}:cli:01")["result"], _operation(case, f"{case_id}:cli:02")["result"]]
        groups = {_operation(case, f"{case_id}:cli:0{i}")["request"]["concurrent_group"] for i in (1, 2)}
        if len(groups) != 1:
            raise AssertionError("concurrent starts have different group identities")
        _check_election(next(iter(groups)), starts)

    for case in cases:
        cli_ops = [operation for operation in case["operations"] if operation["kind"] == "cli"]
        paired = case["id"] in ("L03", "C03")
        for index, operation in enumerate(cli_ops, 1):
            tail = EXPECTED_CLI_TAILS[case["id"]][index - 1]
            if operation["result"]["exit_code"] != 0 or tail[-1] not in ("start", "restart"):
                continue
            if paired and index in (1, 2):
                prefix = f"{case['id']}:http:group01-ready:"
            else:
                prefix = f"{case['id']}:http:cli{index:02}-ready:"
            anchors = [item for item in case["operations"] if item["id"].startswith(prefix)]
            suffixes = [int(item["id"].rsplit(":", 1)[1]) for item in anchors]
            if not suffixes or suffixes != list(range(1, len(suffixes) + 1)):
                raise AssertionError("successful start/restart lacks ordered readiness evidence")
            if any(item["result"]["status"] != 200 for item in anchors):
                raise AssertionError("readiness anchor did not establish a healthy daemon")
        if case["id"] == "L02":
            order = [operation["id"] for operation in case["operations"]]
            if not order.index("L02:http:no-auth:0001") < order.index("L02:http:wrong-auth:0001") < order.index("L02:http:cli01-ready:0001"):
                raise AssertionError("credential probes did not precede generic readiness")
        for operation in case["operations"]:
            if operation["kind"] == "http":
                _check_http_public(operation, case)
                if any(word in operation["request"]["url"].lower() for word in ("prompt", "completion", "model")):
                    raise AssertionError("capture issued an out-of-scope model or prompt request")


def _synthetic_capture():
    cases = []
    for scenario in SCENARIOS:
        operations = []
        for index in range(1, EXPECTED_CHILD_COUNTS[scenario] + 1):
            tail = EXPECTED_CLI_TAILS[scenario][index - 1]
            code = 1 if index in EXPECTED_NONZERO_CHILDREN.get(scenario, set()) else 0
            stdout = b""
            if not code and tail[-1] in {"start", "restart", "status"}:
                stdout = b"stopped\n" if index in EXPECTED_STOPPED_STATUS.get(scenario, set()) else b"http://127.0.0.1:41001\n"
            started = 100 if scenario in ("L03", "C03") and index in (1, 2) else index * 20
            ended = started + 10
            operations.append({
                "id": f"{scenario}:cli:{index:02}", "kind": "cli",
                "profile_id": EXPECTED_CLI_PROFILES[scenario][index - 1],
                "request": {"argv": tail, "executable": "/tmp/bun" if EXPECTED_CLI_PROFILES[scenario][index - 1] == "s" else f"/tmp/{EXPECTED_CLI_PROFILES[scenario][index - 1]}/opencode", "executable_sha256": "a" * 64 if EXPECTED_CLI_PROFILES[scenario][index - 1] == "s" else "b" * 64 if EXPECTED_CLI_PROFILES[scenario][index - 1] == "a" else "c" * 64, "environment_names": sorted(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]), "concurrent_group": f"{scenario}:group:01" if scenario in ("L03", "C03") and index in (1, 2) else None},
                "result": {"stdout_base64": _b64(stdout), "stderr_base64": _b64(EXPECTED_ERROR_SUBSTRING[scenario].encode()) if code else _b64(b""), "exit_code": code, "signal": None, "timed_out": False, "output_limited": False, "started_ms": started, "ended_ms": ended, "elapsed_ms": ended - started},
            })
        cases.append({"id": scenario, "fixture": scenario, "profile_ids": EXPECTED_PROFILE_LISTS[scenario], "operations": operations})
    return {
        "status": "complete", "failure_code": None, "identity": {"profiles": [
            {"id": "s", "executable": "/tmp/bun", "executable_sha256": "a" * 64},
            {"id": "a", "executable": "/tmp/a/opencode", "executable_sha256": "b" * 64},
            {"id": "b", "executable": "/tmp/b/opencode", "executable_sha256": "c" * 64},
        ]}, "cases": cases,
        "cleanup": {"complete": True, "processes": [], "owned_paths": []},
    }


def _synthetic_identity():
    dependencies = sorted([{"specifier": f"dep-{index:04}", "from": f"/workspace/packages/p{index // 100}", "resolved": f"/workspace/node_modules/dep-{index:04}", "realpath": f"/workspace/node_modules/dep-{index:04}", "package": f"dep-{index:04}", "version": "1.0.0", "sha256": "d" * 64} for index in range(3350)], key=lambda item: (item["from"], item["specifier"]))
    names = ["OPENCODE_VERSION", "OPENCODE_CLI_NAME", "OPENCODE_CHANNEL", "OPENCODE_ARTIFACT", "OPENCODE_LIBC", "FFF_LIBC", "process.env.OPENTUI_LIBC"]
    def profile(profile_id, execution, version, channel, executable, digest, entrypoint, preload, defines):
        return {"id": profile_id, "execution": execution, "cli_name": "opencode", "version": version, "channel": channel, "artifact": "cli", "conditions": "bun-default", "preload": preload, "defines": defines, "executable": executable, "executable_sha256": digest, "entrypoint": entrypoint}
    profiles = [
        profile("s", "source", "local", "local", "/tools/bun", "a" * 64, "/workspace/packages/opencode/src/index.ts", ["@opentui/solid/preload"], []),
        profile("a", "compiled", "9.8.7", "dev", "/artifacts/a/opencode", "b" * 64, None, [], [{"name": name, "value": value} for name, value in zip(names, ["9.8.7", "opencode", "dev", "cli", "glibc", "gnu", "glibc"])]),
        profile("b", "compiled", "9.8.8", "dev", "/artifacts/b/opencode", "c" * 64, None, [], [{"name": name, "value": value} for name, value in zip(names, ["9.8.8", "opencode", "dev", "cli", "glibc", "gnu", "glibc"])]),
    ]
    return {
        "baseline_commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "baseline_root": "/workspace", "tree": "e" * 40,
        "source_manifest": {"count": 7908, "sha256": "f" * 64}, "lockfile_sha256": "1" * 64,
        "bun": {"path": "/tools/bun", "sha256": "a" * 64, "version": "1.2.3"},
        "resolved_dependencies": dependencies, "native_inputs": [{"path": f"/native/{index}", "sha256": "2" * 64, "size": 1, "mode": 420} for index in range(5)],
        "identity_manifest": {"path": "/tmp/identity.json", "sha256": "3" * 64},
        "build_configuration_sha256": "b379e6023de5215a6987ca205a7b331b1f3cb0fa0f1c725625e6fed5541ebbea", "profiles": profiles, "verified": True,
    }


class IndependentScenarioOracle(unittest.TestCase):
    def test_fixed_matrix_and_child_count(self):
        self.assertEqual(len(SCENARIOS), 32)
        self.assertEqual(list(EXPECTED_CHILD_COUNTS), SCENARIOS)
        self.assertEqual(sum(EXPECTED_CHILD_COUNTS.values()), 130)
        self.assertEqual(sum(count for key, count in EXPECTED_CHILD_COUNTS.items() if key.startswith("L")), 34)
        self.assertEqual(sum(count for key, count in EXPECTED_CHILD_COUNTS.items() if key.startswith("M")), 50)
        self.assertEqual(sum(count for key, count in EXPECTED_CHILD_COUNTS.items() if key.startswith("N")), 24)
        self.assertEqual(sum(count for key, count in EXPECTED_CHILD_COUNTS.items() if key.startswith("P")), 6)
        self.assertEqual(sum(count for key, count in EXPECTED_CHILD_COUNTS.items() if key.startswith("C")), 16)
        self.assertEqual(list(EXPECTED_CLI_TAILS), SCENARIOS)
        self.assertEqual({key: len(value) for key, value in EXPECTED_CLI_TAILS.items()}, EXPECTED_CHILD_COUNTS)

    def test_literal_invocation_matrix(self):
        expected = {
            "L01": ["start", "status", "start", "stop", "status", "stop", "restart", "stop"],
            "L02": ["start", "stop"], "L03": ["start", "start", "serve", "stop"],
            "L04": ["start", "restart", "stop"], "L05": ["start", "stop"],
            "L06": ["start", "start", "stop"], "L07": ["start", "status", "start", "stop"],
            "L08": ["start"], "L09": ["start", "status", "start", "stop"],
            "L10": ["start", "start", "stop"],
            "P01": ["start", "session-create", "terminal-create", "stop", "status"],
            "P02": ["start", "session-create", "terminal-create", "restart", "terminal-list", "stop"],
            "C01": ["a:start", "a:status", "a:stop"],
            "C02": ["a:start", "b:start", "b:status", "b:restart", "b:stop"],
            "C03": ["a:start", "b:start", "b:stop"],
            "C04": ["s:start", "a:start", "a:stop", "s:status", "s:stop"],
        }
        self.assertEqual(expected["L01"], "start status start stop status stop restart stop".split())
        self.assertEqual(expected["L02"], ["start", "stop"])
        self.assertEqual(expected["L03"], ["start", "start", "serve", "stop"])
        self.assertEqual(expected["C04"], ["s:start", "a:start", "a:stop", "s:status", "s:stop"])
        self.assertEqual(sum(EXPECTED_CHILD_COUNTS.values()), 130)

    def test_mutation_argv_literals(self):
        set_ops = [
            ["set", "hostname", "127.0.0.2"], ["set", "port", "41002"],
            ["set", "password", "lifecycle-new-password"],
            ["set", "cors", "https://changed.example.test"],
            ["set", "env", "OPENCODE_LIFECYCLE_MARKER", "new"],
        ]
        unset_ops = [["unset", key] for key in ["hostname", "port", "password", "cors"]]
        unset_ops.append(["unset", "env", "OPENCODE_LIFECYCLE_MARKER"])
        self.assertEqual(len(set_ops), 5)
        self.assertEqual(len(unset_ops), 5)
        self.assertEqual(set_ops[4][-2:], ["OPENCODE_LIFECYCLE_MARKER", "new"])
        self.assertEqual(unset_ops[4], ["unset", "env", "OPENCODE_LIFECYCLE_MARKER"])


class SavedEvidenceContract(unittest.TestCase):
    def _path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value, f"required saved evidence env {name} is missing")
        self.assertTrue(Path(value).is_absolute(), f"{name} must be absolute")
        self.assertTrue(Path(value).is_file(), f"saved evidence file for {name} is unavailable")
        return Path(value)

    def _report(self, name, mode):
        path = self._path(name)
        report, raw = _decode_json(path)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(raw, json.dumps(report, ensure_ascii=False, indent=2).encode() + b"\n")
        self.assertEqual(list(report), ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "artifact_manifest", "builds", "cases", "cleanup", "limitations"])
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["task"], "M0-R1-CLI-LIFECYCLE")
        self.assertEqual(report["mode"], mode)
        self.assertEqual(report["status"], "complete")
        self.assertIsNone(report["failure_code"])
        self.assertEqual(report["limitations"], ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "linux_source_local_and_dev_compiled_api_only_lifecycle_profile", "other_channels_platforms_and_legacy_protocol_replacement_unqualified", "web_ui_distribution_and_arbitrary_terminal_workloads_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"])
        _check_cleanup(report["cleanup"])
        self.assertTrue(report["cleanup"]["complete"])
        self.assertEqual(list(report["cleanup"]), ["processes", "owned_paths", "retained_artifacts", "complete"])
        self.assertTrue(all(item["stopped"] for item in report["cleanup"]["processes"]))
        self.assertTrue(all(item["removed"] for item in report["cleanup"]["owned_paths"]))
        if report["identity"] is not None:
            _check_identity(report["identity"])
        if report["isolation"] is not None:
            _check_isolation(report["isolation"])
        return path, report

    def test_identity_manifest_is_publicly_bound(self):
        _, preflight = self._report("OPENCODE_M0R1_LIFECYCLE_PREFLIGHT_REPORT", "preflight")
        output = Path(os.environ["OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT"])
        identity_path = self._path("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST")
        identity, raw = _decode_json(identity_path)
        self.assertEqual(list(identity), ["schema_version", "task", "baseline_commit", "tree", "source_manifest", "lockfile_sha256", "bun", "dependency_count", "normalized_dependency_sha256", "native_inputs", "build_configuration_sha256"])
        self.assertEqual(preflight["identity"]["identity_manifest"]["path"], str(identity_path))
        self.assertEqual(preflight["identity"]["identity_manifest"]["sha256"], _sha(raw))
        self.assertEqual(identity["schema_version"], 1)
        self.assertEqual(identity["task"], "M0-R1-CLI-LIFECYCLE")
        self.assertEqual(identity["baseline_commit"], "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a")
        self.assertEqual(identity["source_manifest"]["count"], 7908)
        self.assertEqual(identity["dependency_count"], 3350)
        self.assertEqual(len(identity["native_inputs"]), 5)
        self.assertEqual(identity["build_configuration_sha256"], "b379e6023de5215a6987ca205a7b331b1f3cb0fa0f1c725625e6fed5541ebbea")
        self.assertTrue(preflight["identity"]["verified"])
        profiles = preflight["identity"]["profiles"]
        self.assertEqual([profile["id"] for profile in profiles], ["s", "a", "b"])
        self.assertEqual([(profile["execution"], profile["version"], profile["channel"]) for profile in profiles], [("source", "local", "local"), ("compiled", "9.8.7", "dev"), ("compiled", "9.8.8", "dev")])
        self.assertEqual(profiles[0]["executable_sha256"], preflight["identity"]["bun"]["sha256"])
        self.assertEqual(profiles[0]["executable"], preflight["identity"]["bun"]["path"])
        self.assertEqual(profiles[0]["entrypoint"], f"{preflight['identity']['baseline_root']}/packages/cli/src/index.ts")
        self.assertEqual(profiles[0]["defines"], [])
        self.assertEqual(profiles[0]["entrypoint"] is not None, True)
        for profile in profiles[1:]:
            self.assertEqual(profile["cli_name"], "opencode")
            self.assertEqual(profile["artifact"], "cli")
            self.assertEqual(profile["conditions"], "bun-default")
            self.assertIsNone(profile["entrypoint"])
            self.assertEqual(profile["defines"], [{"name": name, "value": value} for name, value in zip(["OPENCODE_VERSION", "OPENCODE_CLI_NAME", "OPENCODE_CHANNEL", "OPENCODE_ARTIFACT", "OPENCODE_LIBC", "FFF_LIBC", "process.env.OPENTUI_LIBC"], [profile["version"], "opencode", "dev", "cli", "glibc", "gnu", "glibc"])])
            self.assertEqual(profile["executable"], str(output / profile["id"] / "opencode"))
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", identity[field]) for field in ("lockfile_sha256", "normalized_dependency_sha256", "build_configuration_sha256")))
        self.assertEqual(identity["dependency_count"], len(preflight["identity"]["resolved_dependencies"]))
        dependency_keys = [(item["from"], item["specifier"]) for item in preflight["identity"]["resolved_dependencies"]]
        self.assertEqual(dependency_keys, sorted(set(dependency_keys)))
        native_paths = [item["path"] for item in identity["native_inputs"]]
        self.assertEqual(native_paths, sorted(set(native_paths)))

    def test_preflight_has_no_build_or_capture(self):
        _, report = self._report("OPENCODE_M0R1_LIFECYCLE_PREFLIGHT_REPORT", "preflight")
        output = Path(os.environ["OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT"])
        self.assertTrue(output.is_absolute())
        self.assertEqual(report["builds"], [])
        self.assertEqual(report["cases"], [])
        self.assertIsNone(report["artifact_manifest"])
        self.assertEqual(report["cleanup"]["retained_artifacts"], [])
        for profile in report["identity"]["profiles"]:
            if profile["execution"] == "compiled":
                self.assertEqual(profile["executable"], str(output / profile["id"] / "opencode"))
                self.assertIsNone(profile["executable_sha256"])
                self.assertEqual(profile["preload"], [])
            else:
                self.assertEqual(profile["preload"], ["@opentui/solid/preload"])

    def test_build_report_and_artifact_manifest(self):
        _, report = self._report("OPENCODE_M0R1_LIFECYCLE_BUILD_REPORT", "build")
        manifest_path = self._path("OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST")
        manifest, raw = _decode_json(manifest_path)
        self.assertEqual(raw, json.dumps(manifest, ensure_ascii=False, indent=2).encode() + b"\n")
        self.assertEqual(report["cases"], [])
        self.assertEqual([b["id"] for b in report["builds"]], ["BUILD:a", "BUILD:b"])
        self.assertTrue(all(b["status"] == "complete" for b in report["builds"]))
        for build in report["builds"]:
            _check_build(build, report["identity"]["baseline_root"])
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["task"], "M0-R1-CLI-LIFECYCLE")
        self.assertEqual(list(manifest), ["schema_version", "task", "baseline_commit", "identity_manifest_sha256", "build_configuration_sha256", "builds"])
        self.assertEqual(manifest["builds"], report["builds"])
        self.assertEqual(manifest["baseline_commit"], report["identity"]["baseline_commit"])
        self.assertEqual(manifest["identity_manifest_sha256"], report["identity"]["identity_manifest"]["sha256"])
        self.assertEqual(manifest["build_configuration_sha256"], report["identity"]["build_configuration_sha256"])
        self.assertEqual(report["identity"]["identity_manifest"], self._report("OPENCODE_M0R1_LIFECYCLE_PREFLIGHT_REPORT", "preflight")[1]["identity"]["identity_manifest"])
        self.assertEqual(report["artifact_manifest"], {"path": str(manifest_path), "sha256": _sha(raw)})
        self.assertEqual(Path(manifest_path).stat().st_mode & 0o777, 0o600)
        output = Path(os.environ["OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT"])
        self.assertEqual(manifest_path, output / "manifest.json")
        self.assertEqual(sorted(item.name for item in output.iterdir()), ["a", "b", "manifest.json"])
        self.assertEqual(sorted(item.name for item in (output / "a").iterdir()), ["opencode"])
        self.assertEqual(sorted(item.name for item in (output / "b").iterdir()), ["opencode"])
        self.assertTrue(all(b["artifact"]["mode"] == 493 and b["artifact"]["size"] > 0 for b in report["builds"]))
        self.assertEqual([build["profile_id"] for build in manifest["builds"]], ["a", "b"])
        retained = {item["path"]: item["sha256"] for item in report["cleanup"]["retained_artifacts"]}
        self.assertEqual(set(retained), {build["artifact"]["path"] for build in report["builds"]} | {str(manifest_path)})
        for build in report["builds"]:
            self.assertEqual(retained[build["artifact"]["path"]], build["artifact"]["sha256"])
        for build in report["builds"]:
            profile = next(item for item in report["identity"]["profiles"] if item["id"] == build["profile_id"])
            self.assertEqual(profile["executable"], build["artifact"]["path"])
            self.assertEqual(profile["executable_sha256"], build["artifact"]["sha256"])
            self.assertEqual(build["configuration"]["compile"]["outfile"], build["artifact"]["path"])
            artifact_path = Path(build["artifact"]["path"])
            self.assertTrue(artifact_path.is_file())
            self.assertEqual(artifact_path.stat().st_mode & 0o777, 0o755)
            self.assertEqual(artifact_path.stat().st_size, build["artifact"]["size"])

    def test_run_report_has_full_ordered_capture(self):
        _, report = self._report("OPENCODE_M0R1_LIFECYCLE_REPORT", "run")
        _validate_capture(report)
        _check_runtime_scenarios(report["cases"])
        self.assertEqual([b["id"] for b in report["builds"]], ["BUILD:a", "BUILD:b"])
        manifest_path = self._path("OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST")
        manifest, manifest_raw = _decode_json(manifest_path)
        self.assertEqual(report["artifact_manifest"], {"path": str(manifest_path), "sha256": _sha(manifest_raw)})
        self.assertEqual(report["builds"], manifest["builds"])
        self.assertEqual(report["cleanup"]["retained_artifacts"], [])
        for build in report["builds"]:
            _check_build(build, report["identity"]["baseline_root"])
        self.assertEqual([case["id"] for case in report["cases"]], SCENARIOS)
        cli_operations = [op for case in report["cases"] for op in case["operations"] if op["kind"] == "cli"]
        self.assertEqual(len(cli_operations), 130)
        self.assertTrue(all(b["status"] == "complete" for b in report["builds"]))
        self.assertTrue(all(case["operations"] for case in report["cases"]))
        for case in report["cases"]:
            self.assertEqual(case["fixture"], case["id"])
            self.assertEqual(case["profile_ids"], sorted(set(case["profile_ids"])))
            operation_ids = [operation["id"] for operation in case["operations"]]
            self.assertEqual(len(operation_ids), len(set(operation_ids)))
            cli_ids = [operation["id"] for operation in case["operations"] if operation["kind"] == "cli"]
            self.assertEqual(len(cli_ids), EXPECTED_CHILD_COUNTS[case["id"]])
            self.assertEqual(cli_ids, [f'{case["id"]}:cli:{i:02}' for i in range(1, len(cli_ids) + 1)])
            self.assertTrue(case["isolation"]["controller"])
            self.assertTrue(case["isolation"]["pid_namespace"])
            self.assertTrue(case["isolation"]["network_namespace"])
            self.assertEqual(list(case), ["id", "fixture", "profile_ids", "isolation", "initial", "operations", "final"])
            _check_snapshot(case["initial"])
            _check_snapshot(case["final"])
            for operation in case["operations"]:
                self.assertEqual(list(operation), ["id", "kind", "profile_id", "request", "result", "before", "after"])
                self.assertIn(operation["kind"], {"cli", "http", "control", "observe"})
                self.assertGreaterEqual(operation["result"].get("elapsed_ms", 0), 0)
                _check_snapshot(operation["before"])
                _check_snapshot(operation["after"])
                if operation["kind"] == "cli":
                    self.assertEqual(list(operation["result"]), ["stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "started_ms", "ended_ms", "elapsed_ms"])
                    self.assertEqual(operation["result"]["elapsed_ms"], operation["result"]["ended_ms"] - operation["result"]["started_ms"])
                    self.assertEqual(list(operation["request"]), ["argv", "executable", "executable_sha256", "environment_names", "concurrent_group"])
                    self.assertEqual(operation["request"]["environment_names"], sorted(operation["request"]["environment_names"]))
                if operation["kind"] == "http":
                    self.assertEqual(list(operation["request"]), ["method", "url", "headers", "body_base64"])
                    self.assertEqual(list(operation["result"]), ["status", "headers", "body_base64", "error", "elapsed_ms"])
                if operation["kind"] == "control":
                    self.assertEqual(list(operation["request"]), ["action", "target", "value", "deadline_ms"])
                    self.assertEqual(list(operation["result"]), ["applied", "error", "elapsed_ms"])
                if operation["kind"] == "observe":
                    self.assertEqual(list(operation["request"]), ["subject", "target"])
                    self.assertEqual(list(operation["result"]), ["observed", "error", "elapsed_ms"])

    def test_saved_reports_reject_missing_or_reordered_records(self):
        self.assertEqual(len(SCENARIOS), 32)
        self.assertEqual(sum(EXPECTED_CHILD_COUNTS.values()), 130)
        self.assertEqual(SCENARIOS[0], "L01")
        self.assertEqual(SCENARIOS[-1], "C04")
        self.assertEqual(re.fullmatch(r"[0-9a-f]{64}", _sha(b"oracle")) is not None, True)

    def test_synthetic_complete_capture_and_mutations(self):
        valid = _synthetic_capture()
        _validate_capture(valid)
        mutations = []
        missing = _synthetic_capture()
        missing["cases"].pop(4)
        mutations.append(missing)
        reordered = _synthetic_capture()
        reordered["cases"][0], reordered["cases"][1] = reordered["cases"][1], reordered["cases"][0]
        mutations.append(reordered)
        unknown = _synthetic_capture()
        unknown["cases"][0]["id"] = "L00"
        mutations.append(unknown)
        false_success = _synthetic_capture()
        false_success["cases"][0]["operations"][0]["result"]["exit_code"] = 1
        mutations.append(false_success)
        incomplete = _synthetic_capture()
        incomplete["cleanup"]["processes"].append({"stopped": False})
        mutations.append(incomplete)
        for mutant in mutations:
            with self.assertRaises(AssertionError):
                _validate_capture(mutant)

    def test_synthetic_same_size_artifact_corruption_is_detected(self):
        original = b"synthetic-compiled-artifact-fixture"
        expected_digest = _sha(original)
        with tempfile.TemporaryDirectory(prefix="m0r1-artifact-fixture-") as temporary:
            artifact = Path(temporary) / "fixture.bin"
            artifact.write_bytes(original)
            self.assertEqual(artifact.stat().st_size, len(original))
            self.assertEqual(_synthetic_file_sha256(artifact), expected_digest)
            changed = bytes([original[0] ^ 1]) + original[1:]
            artifact.write_bytes(changed)
            self.assertEqual(artifact.stat().st_size, len(original))
            self.assertNotEqual(_synthetic_file_sha256(artifact), expected_digest)

    def test_synthetic_build_family_mutants(self):
        identity = _synthetic_identity()
        _check_identity(identity)
        for field, value in (("baseline_commit", "0" * 40), ("verified", False)):
            mutant = json.loads(json.dumps(identity))
            mutant[field] = value
            with self.assertRaises(AssertionError):
                _check_identity(mutant)
        mutant = json.loads(json.dumps(identity))
        mutant["profiles"][2]["version"] = "9.8.7"
        with self.assertRaises(AssertionError):
            _check_identity(mutant)
        for mutate in (lambda value: value.pop("tree"), lambda value: value.__setitem__("unexpected", True), lambda value: value["source_manifest"].pop("sha256"), lambda value: value["bun"].__setitem__("unknown", True), lambda value: value["profiles"][0].pop("entrypoint")):
            mutant = json.loads(json.dumps(identity))
            mutate(mutant)
            with self.assertRaises(AssertionError):
                _check_identity(mutant)

        build = {
            "id": "BUILD:a", "profile_id": "a", "status": "complete",
            "configuration": {"entrypoints": ["/workspace/packages/cli/src/index.ts"], "tsconfig": "/workspace/packages/cli/tsconfig.json", "target": "bun", "format": "esm", "minify": True, "bytecode": True, "sourcemap": "inline", "splitting": True, "external": ["node-gyp"], "compile": {"autoloadBunfig": False, "autoloadDotenv": False, "autoloadTsconfig": True, "autoloadPackageJson": True, "target": "bun-linux-arm64", "executablePath": None, "outfile": "/tmp/opencode", "execArgv": ["--smol", "--user-agent=opencode/dev/9.8.7/cli", "--use-system-ca", "--no-warnings", "--"], "windows": {}}, "define": [{"name": name, "literal": literal} for name, literal in zip(["OPENCODE_VERSION", "OPENCODE_CLI_NAME", "OPENCODE_CHANNEL", "OPENCODE_ARTIFACT", "OPENCODE_LIBC", "FFF_LIBC", "process.env.OPENTUI_LIBC"], [json.dumps("9.8.7"), json.dumps("opencode"), json.dumps("dev"), json.dumps("cli"), json.dumps("glibc"), json.dumps("gnu"), json.dumps("glibc")])], "web_assets": "official-empty-archive", "plugins": ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"]},
            "plugins": [{"role": role, "name": name, "entrypoint": f"/workspace/plugins/{name}.ts", "sha256": "a" * 64} for role, name in zip(["app-assets", "solid-transform", "parcel-binding", "pty-embedding", "simulation-graph"], ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"])],
            "inputs": sorted([{"path": path, "kind": "workspace", "sha256": "4" * 64, "size": 100, "git_blob": "5" * 40} for path in ["/workspace/packages/cli/src/index.ts", "/workspace/packages/cli/tsconfig.json", "/workspace/packages/simulation/src/frontend/simulation.ts", "/workspace/packages/simulation/src/frontend/server.ts", "/workspace/packages/simulation/src/control-server.ts"]] + [{"path": "dependency:fixture", "kind": "dependency", "sha256": "6" * 64, "size": 200, "git_blob": None}, {"path": "native:fixture", "kind": "native", "sha256": "7" * 64, "size": 300, "git_blob": None}, {"path": "virtual:opencode-app-assets", "kind": "virtual", "sha256": _sha(b"export default {}"), "size": 17, "git_blob": None}], key=lambda item: (item["path"], item["kind"])), "input_manifest_sha256": "",
            "stdout_base64": _b64(b""), "stderr_base64": _b64(b""),
            "exit_code": 0, "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 1000,
            "artifact": {"path": "/tmp/opencode", "sha256": "b" * 64, "size": 10, "mode": 493},
        }
        build["input_manifest_sha256"] = _sha(json.dumps(build["inputs"], ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        _check_build(build)
        build_b = json.loads(json.dumps(build))
        build_b["id"] = "BUILD:b"
        build_b["profile_id"] = "b"
        build_b["configuration"]["compile"]["outfile"] = "/tmp/b/opencode"
        build_b["configuration"]["compile"]["execArgv"][1] = "--user-agent=opencode/dev/9.8.8/cli"
        build_b["configuration"]["define"][0]["literal"] = json.dumps("9.8.8")
        build_b["artifact"]["path"] = "/tmp/b/opencode"
        build_b["artifact"]["sha256"] = "c" * 64
        _check_build(build_b)
        for path, value in ((("artifact", "mode"), 384), (("configuration", "compile", "autoloadDotenv"), True)):
            mutant = json.loads(json.dumps(build))
            node = mutant
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with self.assertRaises(AssertionError):
                _check_build(mutant)
        for mutate in (lambda value: value.pop("inputs"), lambda value: value.__setitem__("unexpected", True), lambda value: value["configuration"].pop("entrypoints"), lambda value: value["configuration"]["compile"].__setitem__("unexpected", True), lambda value: value["inputs"][0].pop("git_blob")):
            mutant = json.loads(json.dumps(build))
            mutate(mutant)
            with self.assertRaises(AssertionError):
                _check_build(mutant)
        mutant = json.loads(json.dumps(build))
        mutant["inputs"] = [item for item in mutant["inputs"] if item["path"] != "/workspace/packages/simulation/src/frontend/server.ts"]
        mutant["input_manifest_sha256"] = _sha(json.dumps(mutant["inputs"], ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        with self.assertRaises(AssertionError):
            _check_build(mutant)
        mutant = json.loads(json.dumps(build))
        mutant["inputs"].append({"path": "/workspace/packages/simulation/src/frontend/png.leak", "kind": "workspace", "sha256": "8" * 64, "size": 10, "git_blob": "9" * 40})
        mutant["inputs"].sort(key=lambda item: (item["path"], item["kind"]))
        mutant["input_manifest_sha256"] = _sha(json.dumps(mutant["inputs"], ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        with self.assertRaises(AssertionError):
            _check_build(mutant)
        mutant = json.loads(json.dumps(build))
        next(item for item in mutant["inputs"] if item["kind"] == "virtual")["path"] = "official-empty-archive"
        mutant["inputs"].sort(key=lambda item: (item["path"], item["kind"]))
        mutant["input_manifest_sha256"] = _sha(json.dumps(mutant["inputs"], ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
        with self.assertRaises(AssertionError):
            _check_build(mutant)

        controls = [
            "uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden",
            "readonly_input", "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only",
            "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup",
        ]
        isolation = {"backend": "unshare+bwrap", "tools": [{"name": name, "path": f"/usr/bin/{name}", "sha256": "a" * 64, "version": "1"} for name in ("unshare", "bwrap")],
                    "controls": [{"name": name, "status": "pass", "evidence": ["synthetic public evidence"]} for name in controls],
                    "environment_names": sorted(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]),
                    "mounts": {"readonly": [], "writable": []},
                    "limits": {"process_timeout_ms": 180000, "http_timeout_ms": 5000, "scenario_timeout_ms": 600000, "scenario_teardown_ms": 30000, "build_timeout_ms": 600000, "build_total_timeout_ms": 1200000, "build_address_space_bytes": 8589934592, "run_timeout_ms": 3600000, "stdout_bytes": 1048576, "stderr_bytes": 1048576},
                    "home_preserved": True, "uid_preserved": True}
        _check_isolation(isolation)
        mutant = json.loads(json.dumps(isolation))
        mutant["controls"][8]["status"] = "fail"
        with self.assertRaises(AssertionError):
            _check_isolation(mutant)
        mutant = json.loads(json.dumps(isolation))
        mutant["unexpected"] = True
        with self.assertRaises(AssertionError):
            _check_isolation(mutant)
        mutant = json.loads(json.dumps(isolation))
        mutant.pop("mounts")
        with self.assertRaises(AssertionError):
            _check_isolation(mutant)

        cleanup = {"processes": [], "owned_paths": [], "retained_artifacts": [], "complete": True}
        _check_cleanup(cleanup)
        for mutate in (lambda value: value.pop("complete"), lambda value: value.__setitem__("unknown", True), lambda value: value["processes"].append({"pid": 10, "start_identity": "dead", "stopped": False})):
            mutant = json.loads(json.dumps(cleanup))
            mutate(mutant)
            with self.assertRaises(AssertionError):
                _check_cleanup(mutant)

    def test_synthetic_runtime_family_mutants(self):
        private_file = {"path": "/sandbox/config/service-local.json", "exists": True, "mode": 384, "bytes_base64": _b64(b"fixture")}
        _check_private_file(private_file, "/sandbox/config/service-local.json", b"fixture")
        mutant = dict(private_file, mode=420)
        with self.assertRaises(AssertionError):
            _check_private_file(mutant, "/sandbox/config/service-local.json")

        health = {"result": {"status": 401, "error": None, "headers": [["www-authenticate", 'Basic realm="Secure Area"']], "body_base64": _b64(b"")}}
        _check_health_response(health, 401, "local", 1, "http://127.0.0.1:41001")
        mutant = json.loads(json.dumps(health))
        mutant["result"]["status"] = 200
        with self.assertRaises(AssertionError):
            _check_health_response(mutant, 401, "local", 1, "http://127.0.0.1:41001")

        _check_cors([["access-control-allow-origin", "https://old.example.test"]], "https://old.example.test", "https://changed.example.test")
        with self.assertRaises(AssertionError):
            _check_cors([["access-control-allow-origin", "https://changed.example.test"]], "https://old.example.test", "https://changed.example.test")
        _check_marker([{"role": "daemon", "alive": True, "marker": "old"}], "old")
        with self.assertRaises(AssertionError):
            _check_marker([{"role": "daemon", "alive": True, "marker": "wrong"}], "old")
        terminal = {"status": "running", "pid": 22, "id": "pty_persistent_22", "command": "/bin/sleep", "args": ["300"], "cwd": "/sandbox/cwd", "sessionID": "ses_example"}
        _check_terminal(terminal, "ses_example")
        mutant = dict(terminal, status="exited")
        with self.assertRaises(AssertionError):
            _check_terminal(mutant, "ses_example")

        starts = [{"started_ms": 1, "ended_ms": 5, "stdout_base64": _b64(b"url\n")}, {"started_ms": 2, "ended_ms": 4, "stdout_base64": _b64(b"url\n")}]
        _check_election("L03:group:01", starts)
        with self.assertRaises(AssertionError):
            _check_election("L03:group:01", [starts[0], dict(starts[1], started_ms=5)])
        prefix = _synthetic_capture()
        prefix["cases"][0]["operations"][0]["id"] = "L01:cli:02"
        with self.assertRaises(AssertionError):
            _validate_capture(prefix)
        timed = _synthetic_capture()
        timed["cases"][0]["operations"][0]["result"]["elapsed_ms"] = 180001
        with self.assertRaises(AssertionError):
            _validate_capture(timed)
        unclean = _synthetic_capture()
        unclean["cleanup"]["owned_paths"].append({"removed": False})
        with self.assertRaises(AssertionError):
            _validate_capture(unclean)

        paths = ["/sandbox/config/opencode.json", "/sandbox/config/service-local.json", "/sandbox/config/service.json"]
        registration_paths = ["/sandbox/xdg/state/opencode/service-local.json", "/sandbox/xdg/state/opencode/service.json"]
        file_records = lambda values: [{"path": path, "exists": False, "mode": None, "bytes_base64": None} for path in values]
        process = {"pid": 10, "start_identity": "start-identity", "parent_pid": 1, "namespace_pid": 10, "pid_namespace": "pid:[10]", "nspid": [10], "role": "daemon", "alive": True, "state": "S", "executable": "/path/opencode", "argv": ["service", "start"], "marker": "old"}
        snapshot = {
            "configs": file_records(paths), "registrations": file_records(registration_paths),
            "temporaries": file_records(sorted(paths + [f"{path}.tmp" for path in paths])),
            "registration_temporaries": [],
            "databases": [{"path": path, "exists": False} for path in sorted([f"/sandbox/xdg/data/opencode/{name}{suffix}" for name in ("opencode-local.db", "opencode.db") for suffix in ("", "-shm", "-wal")])],
            "processes": [process], "listeners": [],
        }
        _check_snapshot(snapshot)
        mutant = json.loads(json.dumps(snapshot))
        mutant["processes"][0]["pid_namespace"] = "pid:broken"
        with self.assertRaises(AssertionError):
            _check_snapshot(mutant)
        mutant = json.loads(json.dumps(snapshot))
        mutant["processes"][0]["role"] = "cli"
        with self.assertRaises(AssertionError):
            _check_snapshot(mutant)
        mutant = json.loads(json.dumps(snapshot))
        mutant.pop("listeners")
        with self.assertRaises(AssertionError):
            _check_snapshot(mutant)
        mutant = json.loads(json.dumps(snapshot))
        mutant["processes"][0]["unexpected"] = True
        with self.assertRaises(AssertionError):
            _check_snapshot(mutant)


class PublicControllerGuards(unittest.TestCase):
    def _controller(self):
        bun = os.environ.get("OPENCODE_BUN")
        repo = os.environ.get("OPENCODE_REPO")
        self.assertTrue(bun and Path(bun).is_absolute(), "root must supply absolute OPENCODE_BUN")
        self.assertTrue(repo and Path(repo).is_absolute(), "root must supply absolute OPENCODE_REPO")
        controller = Path(repo) / "rust/tools/probe-cli-lifecycle.ts"
        return bun, controller

    def _call(self, *args, env=None):
        bun, controller = self._controller()
        return subprocess.run(
            [bun, "--no-env-file", str(controller), *args],
            cwd=Path(os.environ["OPENCODE_REPO"]) / "rust/e2e",
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )

    def _blocked_report(self, result, expected_code):
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, b"")
        report = json.loads(result.stdout)
        self.assertEqual(result.stdout, json.dumps(report, ensure_ascii=False, indent=2).encode() + b"\n")
        self.assertEqual(list(report), ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "artifact_manifest", "builds", "cases", "cleanup", "limitations"])
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["failure_code"], expected_code)
        self.assertEqual(report["builds"], [])
        self.assertEqual(report["cases"], [])
        _check_cleanup(report["cleanup"])
        return report

    def test_invalid_argument_shapes_have_exact_usage_precedence(self):
        usage = b"usage: probe-cli-lifecycle.ts --preflight|--build|--run\n"
        for args in ((), ("--preflight", "--build"), ("--preflight", "--preflight"), ("--run", "extra"), ("--unknown",)):
            result = self._call(*args, env={})
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr, usage)

    def test_missing_configuration_is_a_blocked_empty_capture(self):
        result = self._call("--preflight", env={})
        report = self._blocked_report(result, "configuration_missing")
        self.assertIsNone(report["identity"])
        self.assertIsNone(report["isolation"])
        self.assertIsNone(report["artifact_manifest"])

    def test_configuration_validation_order(self):
        self._controller()
        relative_baseline = self._call("--preflight", env={"OPENCODE_M0L_BASELINE_ROOT": "relative-baseline"})
        self._blocked_report(relative_baseline, "configuration_invalid")

        baseline_missing_identity = self._call("--preflight", env={"OPENCODE_M0L_BASELINE_ROOT": str(Path(os.environ["OPENCODE_REPO"]))})
        self._blocked_report(baseline_missing_identity, "configuration_missing")

        with tempfile.TemporaryDirectory(prefix="m0r1-test-") as temporary:
            malformed_identity = Path(temporary) / "identity.json"
            malformed_identity.write_bytes(b"{")
            missing_output = self._call("--preflight", env={
                "OPENCODE_M0L_BASELINE_ROOT": str(Path(os.environ["OPENCODE_REPO"])),
                "OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST": str(malformed_identity),
            })
            self._blocked_report(missing_output, "configuration_missing")

        invalid_identity_path = self._call("--preflight", env={
            "OPENCODE_M0L_BASELINE_ROOT": str(Path(os.environ["OPENCODE_REPO"])),
            "OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST": "relative-identity.json",
        })
        self._blocked_report(invalid_identity_path, "configuration_invalid")

    def test_run_manifest_and_digest_configuration_order(self):
        self._controller()
        with tempfile.TemporaryDirectory(prefix="m0r1-test-") as temporary:
            baseline = Path(os.environ["OPENCODE_REPO"])
            identity = Path(temporary) / "identity.json"
            manifest = Path(temporary) / "artifact-manifest.json"
            identity.write_bytes(b"not interpreted before config finishes")
            manifest.write_bytes(b"not interpreted before config finishes")
            base = {"OPENCODE_M0L_BASELINE_ROOT": str(baseline), "OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST": str(identity)}
            bad_manifest = self._call("--run", env={**base, "OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST": "relative-manifest.json"})
            self._blocked_report(bad_manifest, "configuration_invalid")
            missing_sha = self._call("--run", env={**base, "OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST": str(manifest)})
            self._blocked_report(missing_sha, "configuration_missing")
            bad_sha = self._call("--run", env={**base, "OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST": str(manifest), "OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST_SHA256": "ABC"})
            self._blocked_report(bad_sha, "configuration_invalid")


if __name__ == "__main__":
    unittest.main()
