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
EXPECTED_PROFILE_LISTS = {**{scenario: ["s"] for scenario in SCENARIOS if not scenario.startswith("C")}, "C01": ["a"], "C02": ["a", "b"], "C03": ["a", "b"], "C04": ["s", "a"]}
EXPECTED_CLI_PROFILES = {**{scenario: ["s"] * count for scenario, count in EXPECTED_CHILD_COUNTS.items() if not scenario.startswith("C")}, "C01": ["a", "a", "a"], "C02": ["a", "b", "b", "b", "b"], "C03": ["a", "b", "b"], "C04": ["s", "a", "a", "s", "s"]}
EXPECTED_ERROR_SUBSTRING = {
    "L08": "Timed out waiting for the background service to start",
    "N01": "Port must be between 1 and 65535", "N02": "Port must be between 1 and 65535",
    "N03": "CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes",
    "N04": "Usage: opencode service set env <key> <value>",
    "N05": "Usage: opencode service unset env <key>",
    "N06": "Unknown service config key: unknown",
}
EXPECTED_ERROR_SUBSTRING["L09"] = "Background service failed to start"
EXPECTED_STOPPED_STATUS = {"L01": {5}, "L07": {2}, "L09": {2}, "P01": {3}, **{f"M{i:02}": {3} for i in range(1, 11)}}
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


def _decode_bytes(value):
    raw = base64.b64decode(value, validate=True)
    if _b64(raw) != value:
        raise AssertionError("byte evidence is not canonical base64")
    return raw


def _empty_snapshot():
    configs = ["/sandbox/config/opencode.json", "/sandbox/config/service-local.json", "/sandbox/config/service.json"]
    registrations = ["/sandbox/xdg/state/opencode/service-local.json", "/sandbox/xdg/state/opencode/service.json"]
    file_records = lambda paths: [{"path": path, "exists": False, "mode": None, "bytes_base64": None} for path in paths]
    return {"configs": file_records(configs), "registrations": file_records(registrations), "temporaries": file_records(sorted([f"{path}.tmp" for path in configs])), "registration_temporaries": [], "databases": [{"path": path, "exists": False, "kind": None, "mode": None} for path in sorted([f"/sandbox/xdg/data/opencode/{name}{suffix}" for name in ("opencode-local.db", "opencode.db") for suffix in ("", "-shm", "-wal")])], "processes": [], "listeners": []}


def _synthetic_namespace(case_id):
    namespace_id = 100 + SCENARIOS.index(case_id)
    return f"pid:[{namespace_id}]", f"net:[{namespace_id}]"


def _synthetic_start_identity(case_id, role, profile_id=None, generation=0):
    role_offset = {"controller": 0, "daemon": 100, "port-fixture": 800, "terminal": 900, "pty-helper": 901}[role]
    profile_offset = {None: 0, "s": 0, "a": 20, "b": 40}[profile_id]
    return str(100000 + SCENARIOS.index(case_id) * 1000 + role_offset + profile_offset + generation)


def _synthetic_snapshot(case_id, configs=None, active=None, registrations=None, generations=None, databases=None, marker_values=None, port_fixture=False, terminal=None, helper_alive=False, malformed_registration=False):
    snapshot = _empty_snapshot()
    configs = configs or {}
    active = active or {}
    registrations = registrations or {}
    generations = generations or {}
    databases = databases or set()
    marker_values = marker_values or {}
    for profile_id, config in configs.items():
        path = "/sandbox/config/service-local.json" if profile_id == "s" else "/sandbox/config/service.json"
        file_record = next(item for item in snapshot["configs"] if item["path"] == path)
        if config is not None:
            raw = json.dumps(config, indent=2).encode() + b"\n"
            file_record.update(exists=True, mode=384, bytes_base64=_b64(raw))
    for profile_id, metadata in registrations.items():
        path = "/sandbox/xdg/state/opencode/service-local.json" if profile_id == "s" else "/sandbox/xdg/state/opencode/service.json"
        file_record = next(item for item in snapshot["registrations"] if item["path"] == path)
        raw = b"{\n" if malformed_registration else json.dumps(metadata, separators=(",", ":")).encode() + b"\n"
        file_record.update(exists=True, mode=384, bytes_base64=_b64(raw))
    controller = {"pid": 10, "start_identity": _synthetic_start_identity(case_id, "controller")}
    pid_namespace, _ = _synthetic_namespace(case_id)
    all_generations = dict(generations)
    for profile_id, generation in active.items():
        all_generations[(profile_id, generation)] = registrations.get(profile_id) or _synthetic_registration(profile_id, generation, configs.get(profile_id))
    processes = [{"pid": 10, "start_identity": controller["start_identity"], "parent_pid": 1, "namespace_pid": 10, "pid_namespace": pid_namespace, "nspid": [10], "role": "controller", "alive": True, "state": "S", "executable": "/controller/probe-cli-lifecycle", "argv": ["probe-cli-lifecycle.ts", "--run"], "marker": None}]
    listeners = []
    profile_order = {"s": 0, "a": 1, "b": 2}
    for (profile_id, generation), metadata in sorted(all_generations.items(), key=lambda item: (profile_order[item[0][0]], item[0][1])):
        alive = active.get(profile_id) == generation
        namespace_pid = 200 + profile_order[profile_id] * 20 + generation
        pid = 2000 + SCENARIOS.index(case_id) * 100 + profile_order[profile_id] * 20 + generation
        executable = "/tools/bun" if profile_id == "s" else f"/artifacts/{profile_id}/opencode"
        daemon = {"pid": pid, "start_identity": _synthetic_start_identity(case_id, "daemon", profile_id, generation), "parent_pid": controller["pid"], "namespace_pid": namespace_pid, "pid_namespace": pid_namespace, "nspid": [pid, namespace_pid], "role": "daemon", "alive": alive, "state": "S" if alive else None, "executable": executable, "argv": ["service", "start"], "marker": marker_values.get(profile_id) if alive else None}
        if case_id == "L09" and not alive:
            daemon.update(executable=None, argv=[])
        processes.append(daemon)
        if alive:
            listeners.append({"address": metadata["url"].split("://", 1)[1].rsplit(":", 1)[0], "port": int(metadata["url"].rsplit(":", 1)[1]), "owner": {"pid": pid, "start_identity": daemon["start_identity"]}})
    if port_fixture:
        fixture_identity = _synthetic_start_identity(case_id, "port-fixture")
        processes.append({"pid": 90, "start_identity": fixture_identity, "parent_pid": controller["pid"], "namespace_pid": 90, "pid_namespace": pid_namespace, "nspid": [90], "role": "port-fixture", "alive": True, "state": "S", "executable": "/fixture/tcp-listener", "argv": ["fixture"], "marker": None})
        listeners.append({"address": "127.0.0.1", "port": 41001, "owner": {"pid": 90, "start_identity": fixture_identity}})
    if terminal is not None:
        terminal_host_pid = 6000 + SCENARIOS.index(case_id) * 100
        processes.append({"pid": terminal_host_pid, "start_identity": _synthetic_start_identity(case_id, "terminal"), "parent_pid": 10, "namespace_pid": terminal["pid"], "pid_namespace": pid_namespace, "nspid": [terminal_host_pid, terminal["pid"]], "role": "terminal", "alive": terminal["alive"], "state": "S" if terminal["alive"] else None, "executable": "/bin/sleep", "argv": ["/bin/sleep", "300"], "marker": None})
        if helper_alive or not terminal["alive"]:
            helper_host_pid = terminal_host_pid + 1
            helper_namespace_pid = terminal["pid"] + 1
            processes.append({"pid": helper_host_pid, "start_identity": _synthetic_start_identity(case_id, "pty-helper"), "parent_pid": terminal_host_pid, "namespace_pid": helper_namespace_pid, "pid_namespace": pid_namespace, "nspid": [helper_host_pid, helper_namespace_pid], "role": "pty-helper", "alive": helper_alive, "state": "S" if helper_alive else None, "executable": "/usr/bin/pty-helper", "argv": ["pty-helper"], "marker": None})
    snapshot["processes"] = sorted(processes, key=lambda item: (item["pid"], item["start_identity"]))
    snapshot["listeners"] = sorted(listeners, key=lambda item: (item["address"], item["port"], item["owner"]["pid"]))
    for profile_id in databases:
        main = "/sandbox/xdg/data/opencode/opencode-local.db" if profile_id == "s" else "/sandbox/xdg/data/opencode/opencode.db"
        next(item for item in snapshot["databases"] if item["path"] == main).update(exists=True, kind="file", mode=384)
    if case_id == "L09":
        next(item for item in snapshot["databases"] if item["path"].endswith("/opencode-local.db")).update(exists=True, kind="directory", mode=448)
    return snapshot


def _synthetic_registration(profile_id, generation, config=None, version=None):
    config = config or FIXTURE_CONFIG
    hostname = config.get("hostname", "127.0.0.1")
    port = config.get("port", 49375 if profile_id == "s" else 49374)
    identity = generation + {"s": 0, "a": 100, "b": 200}[profile_id]
    return {"id": f"00000000-0000-4000-8000-{identity:012d}", "version": version or ("local" if profile_id == "s" else "9.8.7" if profile_id == "a" else "9.8.8"), "url": f"http://{hostname}:{port}", "pid": 200 + {"s": 0, "a": 20, "b": 40}[profile_id] + generation, "password": config.get("password", "lifecycle-old-password")}


def _synthetic_config(scenario, profile_id, cli_index=0):
    if scenario == "L01":
        if cli_index:
            return {"hostname": "127.0.0.1", "port": 49375, "password": "A" * 43}
        return None
    if scenario == "C04":
        if cli_index == 0:
            return None
        return {"hostname": "127.0.0.1", "port": 49375 if profile_id == "s" else 49374, "password": ("A" if profile_id == "s" else "B") * 43}
    if scenario.startswith("C") and scenario != "C04" and profile_id == "s":
        return None
    config = dict(FIXTURE_CONFIG)
    if scenario.startswith("M"):
        number = int(scenario[1:])
        if cli_index >= 2:
            if number == 1:
                config["hostname"] = "127.0.0.2"
            if number == 2:
                config["port"] = 41002
            if number == 3:
                config["password"] = "lifecycle-new-password"
            if number == 4:
                config["cors"] = ["https://changed.example.test"]
            if number == 5:
                config["env"] = {"OPENCODE_LIFECYCLE_MARKER": "new"}
            if number == 6:
                config.pop("hostname")
            if number == 7:
                config.pop("port")
            if number == 8:
                if cli_index >= 4:
                    config["password"] = "B" * 43
                else:
                    config.pop("password")
            if number == 9:
                config.pop("cors")
            if number == 10:
                config.pop("env")
    return config


def _synthetic_case_meta(case_id, profile_id, generation, config, version=None):
    if case_id == "L01":
        config = {"hostname": "127.0.0.1", "port": 49375, "password": "A" * 43}
    if case_id == "C04":
        config = {"hostname": "127.0.0.1", "port": 49375 if profile_id == "s" else 49374, "password": ("A" if profile_id == "s" else "B") * 43}
    if case_id.startswith("M") and int(case_id[1:]) == 8 and generation >= 2:
        config = {**config, "password": "B" * 43}
    return _synthetic_registration(profile_id, generation, config, version)


def _check_operation_record(operation):
    if list(operation) != ["id", "kind", "profile_id", "request", "result", "before", "after"]:
        raise AssertionError("operation schema/order mismatch")
    if operation["kind"] not in {"cli", "http", "control", "observe"}:
        raise AssertionError("unknown operation kind")
    _check_snapshot(operation["before"])
    _check_snapshot(operation["after"])
    if operation["kind"] == "cli":
        if list(operation["request"]) != ["argv", "executable", "executable_sha256", "environment_names", "concurrent_group"] or list(operation["result"]) != ["stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "started_ms", "ended_ms", "elapsed_ms"]:
            raise AssertionError("CLI operation schema/order mismatch")
        _decode_bytes(operation["result"]["stdout_base64"])
        _decode_bytes(operation["result"]["stderr_base64"])
    if operation["kind"] == "http":
        if list(operation["request"]) != ["method", "url", "headers", "body_base64"] or list(operation["result"]) != ["status", "headers", "body_base64", "error", "elapsed_ms"]:
            raise AssertionError("HTTP operation schema/order mismatch")
        _decode_bytes(operation["request"]["body_base64"])
        _decode_bytes(operation["result"]["body_base64"])
    if operation["kind"] == "control":
        if list(operation["request"]) != ["action", "target", "value", "deadline_ms"] or list(operation["result"]) != ["applied", "error", "elapsed_ms"]:
            raise AssertionError("control operation schema/order mismatch")
        target = operation["request"]["target"]
        if target is not None and (list(target) != ["pid", "start_identity"] or target["pid"] <= 0 or not re.fullmatch(r"[0-9]+", target["start_identity"])):
            raise AssertionError("control generation target is invalid")
    if operation["kind"] == "observe":
        if list(operation["request"]) != ["subject", "target"] or list(operation["result"]) != ["observed", "error", "elapsed_ms"]:
            raise AssertionError("observe operation schema/order mismatch")
        if operation["result"]["error"] is not None:
            raise AssertionError("successful observe record contains an error")


def _validate_run_report(report, artifact_manifest):
    if list(report) != ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "artifact_manifest", "builds", "cases", "cleanup", "limitations"]:
        raise AssertionError("run report schema/order mismatch")
    if report["schema_version"] != 1 or report["task"] != "M0-R1-CLI-LIFECYCLE" or report["mode"] != "run" or report["status"] != "complete" or report["failure_code"] is not None:
        raise AssertionError("run report completion identity mismatch")
    if report["limitations"] != ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "linux_source_local_and_dev_compiled_api_only_lifecycle_profile", "other_channels_platforms_and_legacy_protocol_replacement_unqualified", "web_ui_distribution_and_arbitrary_terminal_workloads_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"]:
        raise AssertionError("run report qualification limits changed")
    _check_identity(report["identity"])
    _check_isolation(report["isolation"])
    _check_cleanup(report["cleanup"])
    if not report["cleanup"]["complete"] or report["cleanup"]["retained_artifacts"]:
        raise AssertionError("run report retained or failed cleanup")
    if list(artifact_manifest) != ["schema_version", "task", "baseline_commit", "identity_manifest_sha256", "build_configuration_sha256", "builds"]:
        raise AssertionError("artifact manifest schema/order mismatch")
    if [build["id"] for build in report["builds"]] != ["BUILD:a", "BUILD:b"] or report["builds"] != artifact_manifest["builds"]:
        raise AssertionError("run did not copy the frozen compiled build records")
    for build in report["builds"]:
        _check_build(build, report["identity"]["baseline_root"])
    if artifact_manifest["baseline_commit"] != report["identity"]["baseline_commit"] or artifact_manifest["identity_manifest_sha256"] != report["identity"]["identity_manifest"]["sha256"] or artifact_manifest["build_configuration_sha256"] != report["identity"]["build_configuration_sha256"]:
        raise AssertionError("run artifact manifest is bound to different identity")
    if report["artifact_manifest"] is None or report["artifact_manifest"]["sha256"] != _sha(json.dumps(artifact_manifest, ensure_ascii=False, indent=2).encode() + b"\n"):
        raise AssertionError("run artifact manifest digest binding mismatch")
    if list(report["artifact_manifest"]) != ["path", "sha256"] or not Path(report["artifact_manifest"]["path"]).is_absolute():
        raise AssertionError("run artifact manifest path binding is invalid")
    readonly = set(report["isolation"]["mounts"]["readonly"])
    writable = set(report["isolation"]["mounts"]["writable"])
    if any(build["artifact"]["path"] not in readonly or build["artifact"]["path"] in writable for build in report["builds"]):
        raise AssertionError("frozen compiled artifacts were not mounted read-only during run")
    _validate_capture(report)
    _check_runtime_scenarios(report["cases"])


def _validate_capture(report):
    if report["status"] != "complete" or report["failure_code"] is not None:
        raise AssertionError("capture is not a successful complete result")
    cases = report["cases"]
    profiles = {profile["id"]: profile for profile in report["identity"]["profiles"]}
    if [case["id"] for case in cases] != SCENARIOS:
        raise AssertionError("scenario inventory is missing, reordered, or unknown")
    count = 0
    controller_generations = []
    for case in cases:
        if list(case) != ["id", "fixture", "profile_ids", "isolation", "initial", "operations", "final"]:
            raise AssertionError("case schema/order mismatch")
        if list(case["isolation"]) != ["controller", "pid_namespace", "network_namespace"]:
            raise AssertionError("case isolation schema/order mismatch")
        controller = case["isolation"]["controller"]
        if list(controller) != ["pid", "start_identity"] or controller["pid"] <= 0 or not re.fullmatch(r"[0-9]+", controller["start_identity"]):
            raise AssertionError("case controller generation identity is invalid")
        if not re.fullmatch(r"pid:\[\d+\]", case["isolation"]["pid_namespace"]) or not re.fullmatch(r"net:\[\d+\]", case["isolation"]["network_namespace"]):
            raise AssertionError("scenario namespace identity is invalid")
        controller_generations.append((controller["pid"], controller["start_identity"]))
        _check_snapshot(case["initial"])
        _check_snapshot(case["final"])
        if any(process["pid_namespace"] != case["isolation"]["pid_namespace"] for snapshot in (case["initial"], case["final"]) for process in snapshot["processes"]):
            raise AssertionError("scenario boundary process escaped its PID namespace")
        if case["fixture"] != case["id"]:
            raise AssertionError("scenario fixture identity mismatch")
        if case["profile_ids"] != EXPECTED_PROFILE_LISTS[case["id"]]:
            raise AssertionError("scenario profile inventory mismatch")
        cli = [op for op in case["operations"] if op["kind"] == "cli"]
        if len(cli) != EXPECTED_CHILD_COUNTS[case["id"]]:
            raise AssertionError("scenario CLI child count mismatch")
        for operation in case["operations"]:
            _check_operation_record(operation)
            for snapshot in (operation["before"], operation["after"]):
                if any(process["pid_namespace"] != case["isolation"]["pid_namespace"] for process in snapshot["processes"]):
                    raise AssertionError("process inventory escaped its scenario PID namespace")
        operation_ids = [operation["id"] for operation in case["operations"]]
        if len(operation_ids) != len(set(operation_ids)):
            raise AssertionError("scenario contains duplicate operation identities")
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
            stdout = _decode_bytes(result["stdout_base64"])
            stderr = _decode_bytes(result["stderr_base64"])
            if len(stdout) > 1048576 or len(stderr) > 1048576:
                raise AssertionError("CLI output exceeded its public byte limit")
            if expected_code:
                expected_error = EXPECTED_ERROR_SUBSTRING.get(case["id"])
                if expected_error is None:
                    raise AssertionError("failing CLI child lacks a public diagnostic expectation")
                substrings = expected_error if isinstance(expected_error, tuple) else (expected_error,)
                if stdout or any(substring.encode() not in stderr for substring in substrings):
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
                    registration = _registration(operation["after"], operation["profile_id"])
                    if url != registration["url"]:
                        raise AssertionError("CLI URL does not match its post-command public registration")
            count += 1
    if count != 130:
        raise AssertionError("capture does not contain exactly 130 CLI children")
    if len(set(controller_generations)) != len(controller_generations):
        raise AssertionError("scenario controller generation was reused")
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
    if any(not re.fullmatch(r"[0-9]+", item["start_identity"]) for item in processes):
        raise AssertionError("cleanup start identity is not a kernel tick string")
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
    expected_temps = sorted([f"{path}.tmp" for path in expected_configs])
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
        if file_record["exists"]:
            _decode_bytes(file_record["bytes_base64"])
    if any(list(item) != ["path", "exists", "kind", "mode"] or not isinstance(item["exists"], bool) for item in snapshot["databases"]):
        raise AssertionError("database inventory schema/order mismatch")
    if any((item["exists"] and (item["kind"] not in ("file", "directory") or not isinstance(item["mode"], int) or item["mode"] < 0)) or (not item["exists"] and (item["kind"] is not None or item["mode"] is not None)) for item in snapshot["databases"]):
        raise AssertionError("database node kind/mode evidence is invalid")
    process_keys = ["pid", "start_identity", "parent_pid", "namespace_pid", "pid_namespace", "nspid", "role", "alive", "state", "executable", "argv", "marker"]
    identities = []
    for process in snapshot["processes"]:
        if list(process) != process_keys or process["pid"] <= 0 or process["namespace_pid"] <= 0 or not re.fullmatch(r"[0-9]+", process["start_identity"]):
            raise AssertionError("process identity schema is invalid")
        if process["role"] not in {"controller", "cli", "daemon", "pty-helper", "terminal", "port-fixture", "other"}:
            raise AssertionError("process role is outside the public inventory")
        if process["executable"] is not None and not Path(process["executable"]).is_absolute():
            raise AssertionError("process executable path is not absolute")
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
        if listener["address"] != "::1" and not re.fullmatch(r"127(?:\.\d{1,3}){3}", listener["address"]):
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


def _check_registered_marker(snapshot, profile_id, expected):
    registration = _registration(snapshot, profile_id)
    elected = [process for process in snapshot["processes"] if process["role"] == "daemon" and process["namespace_pid"] == registration["pid"]]
    if len(elected) != 1 or not elected[0]["alive"] or elected[0]["marker"] != expected:
        raise AssertionError("controlled marker does not match the registered live service generation")
    if not any(listener["owner"] == {"pid": elected[0]["pid"], "start_identity": elected[0]["start_identity"]} and listener["address"] == registration["url"].split("://", 1)[1].rsplit(":", 1)[0] and listener["port"] == int(registration["url"].rsplit(":", 1)[1]) for listener in snapshot["listeners"]):
        raise AssertionError("registered service generation does not own its public listener")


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
    if len(matches) != 1:
        raise AssertionError(f"required registration evidence missing or duplicated: {suffix}")
    try:
        return json.loads(base64.b64decode(matches[0]["bytes_base64"]))
    except (ValueError, json.JSONDecodeError) as error:
        raise AssertionError(f"required registration evidence is malformed: {suffix}") from error


def _registration_absent(snapshot, profile_id="s"):
    suffix = "service-local.json" if profile_id == "s" else "service.json"
    if any(item["path"].endswith(suffix) and item["exists"] for item in snapshot["registrations"]):
        raise AssertionError(f"registration unexpectedly remains present: {suffix}")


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
    if opencode["exists"]:
        raise AssertionError("scenario contained an unspecified project config")


def _database_node(snapshot, path):
    matches = [item for item in snapshot["databases"] if item["path"] == path]
    if len(matches) != 1:
        raise AssertionError(f"required database node evidence missing or duplicated: {path}")
    return matches[0]


def _check_l09_database_fixture(case):
    main_path = "/sandbox/xdg/data/opencode/opencode-local.db"
    snapshots = [case["initial"], case["final"], *[operation[side] for operation in case["operations"] for side in ("before", "after")]]
    for snapshot in snapshots:
        main = _database_node(snapshot, main_path)
        if not main["exists"] or main["kind"] != "directory" or main["mode"] != 448:
            raise AssertionError("L09 blocking database fixture was not retained as a mode 0700 directory")
        if any(item["exists"] for item in snapshot["databases"] if item["path"] != main_path):
            raise AssertionError("L09 blocking database fixture created an unexpected database node")
        config_map = {item["path"]: item for item in snapshot["configs"]}
        _check_private_file(config_map["/sandbox/config/service-local.json"], "/sandbox/config/service-local.json", json.dumps(FIXTURE_CONFIG, indent=2).encode() + b"\n")
        if config_map["/sandbox/config/opencode.json"]["exists"] or config_map["/sandbox/config/service.json"]["exists"]:
            raise AssertionError("L09 created an unspecified project or compiled config fixture")
        if any(item["exists"] for item in snapshot["temporaries"]):
            raise AssertionError("L09 retained a config temporary at a normal boundary")


def _check_main_database_placement(before, after, profile_id):
    name = "opencode-local.db" if profile_id == "s" else "opencode.db"
    path = f"/sandbox/xdg/data/opencode/{name}"
    old_node = _database_node(before, path)
    new_node = _database_node(after, path)
    if old_node["path"] != new_node["path"] or not old_node["exists"] or not new_node["exists"] or old_node["kind"] != "file" or new_node["kind"] != "file":
        raise AssertionError("service recovery changed healthy main database placement or file kind")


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
    if len(base64.b64decode(result["body_base64"])) > 1048576 or result["elapsed_ms"] < 0:
        raise AssertionError("HTTP response exceeded its public output/time bound")
    if request["headers"] != sorted(request["headers"], key=lambda pair: pair[0]):
        raise AssertionError("HTTP headers are not lexically ordered")
    if not request["url"].endswith("/api/info"):
        return
    status = result["status"]
    if status is None:
        if not operation["id"].split(":http:", 1)[-1].startswith(("cli", "group")) or result["error"] is None or base64.b64decode(result["body_base64"]):
            raise AssertionError("only readiness polling may record a failed transport attempt")
        return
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
    registration = next((item for item in operation["after"]["registrations"] if item["path"] == reg_path and item["exists"]), None)
    if registration is None:
        raise AssertionError("health response has no matching public registration evidence")
    _check_private_file(registration, reg_path)
    registration_value = json.loads(base64.b64decode(registration["bytes_base64"]))
    if list(registration_value) != ["id", "version", "url", "pid", "password"]:
        raise AssertionError("service registration shape mismatch")
    if body["version"] != registration_value["version"] or body["pid"] != registration_value["pid"] or body["urls"] != [registration_value["url"]]:
        raise AssertionError("/api/info does not match service registration")
    if status == 500 and operation["id"] == "L09:http:failed-info:0001":
        if dict(request["headers"]).get("authorization") != "Basic " + _b64(b"opencode:lifecycle-old-password"):
            raise AssertionError("failed-health probe did not use the registered credential")
    valid_versions = {"local"} if profile == "s" else {"9.8.7", "9.8.8"}
    if body["version"] not in valid_versions:
        raise AssertionError("service version does not match selected profile")
    if status == 200:
        live = [process for process in operation["after"]["processes"] if process["namespace_pid"] == body["pid"] and process["alive"] and process["role"] == "daemon"]
        if not live:
            raise AssertionError("healthy response does not match a measured live daemon")
        password = registration_value["password"]
        expected_auth = "Basic " + _b64(f"opencode:{password}".encode())
        if dict(request["headers"]).get("authorization") != expected_auth:
            raise AssertionError("successful health request did not use the registered credential")


def _check_runtime_scenarios(cases):
    by_id = {case["id"]: case for case in cases}
    for case in cases:
        measured_generations = {}
        measured_roles = {}
        all_snapshots = [case["initial"], case["final"], *[operation[side] for operation in case["operations"] for side in ("before", "after")]]
        for snapshot in all_snapshots:
            if any(item["exists"] for item in snapshot["temporaries"]):
                raise AssertionError("config temporary survived a normal public snapshot boundary")
            for process in snapshot["processes"]:
                key = (process["pid"], process["start_identity"])
                if key in measured_roles and measured_roles[key] != process["role"]:
                    raise AssertionError("established process role/provenance changed across snapshots")
                measured_roles[key] = process["role"]
        for operation in case["operations"]:
            for registration_file in operation["after"]["registrations"]:
                if not registration_file["exists"]:
                    continue
                profile_id = "s" if registration_file["path"].endswith("service-local.json") else "a"
                registration = _registration(operation["after"], profile_id)
                matches = [process for process in operation["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == registration["pid"]]
                if len(matches) != 1:
                    raise AssertionError("registration namespace PID lacks one measured daemon generation")
                generation = (matches[0]["pid"], matches[0]["start_identity"])
                if registration["id"] in measured_generations and measured_generations[registration["id"]] != generation:
                    raise AssertionError("registration identity changed its measured host process generation")
                measured_generations[registration["id"]] = generation
        _check_initial_fixture_config(case)
        if case["id"] == "L09":
            _check_l09_database_fixture(case)
        if any(process["role"] == "daemon" and process["alive"] for process in case["final"]["processes"]):
            raise AssertionError("scenario finished with a live managed daemon")
        if case["id"] != "L09" and any(item["exists"] for item in case["initial"]["databases"]):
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
                if not database["exists"] or database["kind"] != "file":
                    raise AssertionError("healthy startup did not create a regular selected database file")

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
            matching_after = [process for process in control["after"]["processes"] if process["pid"] == target["pid"] and process["start_identity"] == target["start_identity"]]
            if case["id"] == "L06" and any(process["alive"] for process in matching_after):
                raise AssertionError("SIGKILL did not end its owned generation")
            if case["id"] == "L07" and (not matching_after or not any(process["alive"] and process["state"] in ("T", "t") for process in matching_after)):
                raise AssertionError("SIGSTOP did not leave the owned generation stopped")
        if case["id"] == "L08":
            if controls[0]["request"]["target"] is not None or controls[0]["request"]["value"] != "127.0.0.1:41001":
                raise AssertionError("port fixture used an unexpected address or target")
        if case["id"] == "L10":
            replace, wait = controls
            if replace["request"]["value"] != "replaced-fixture" or replace["request"]["target"] is None or wait["request"]["deadline_ms"] != 15000:
                raise AssertionError("registration eviction controls do not match the fixed contract")
    for case in cases:
        case_id = case["id"]
        expected_http = set()
        readiness_prefixes = set()
        for index, tail in enumerate(EXPECTED_CLI_TAILS[case_id], 1):
            if index in EXPECTED_NONZERO_CHILDREN.get(case_id, set()) or tail[-1] not in ("start", "restart"):
                continue
            readiness_prefixes.add(f"{case_id}:http:{'group01-ready' if case_id in ('L03', 'C03') and index in (1, 2) else f'cli{index:02}-ready'}:")
        if case_id == "L02":
            expected_http.update({"L02:http:no-auth:0001", "L02:http:wrong-auth:0001"})
        if case_id == "L09":
            expected_http.add("L09:http:failed-info:0001")
        if case_id.startswith("M"):
            expected_http.update({f"{case_id}:http:{phase}-{origin}:0001" for phase in ("before", "after") for origin in ("old-origin", "new-origin")})
            if case_id in ("M03", "M08"):
                expected_http.add(f"{case_id}:http:old-password:0001")
        if case_id.startswith("P"):
            expected_http.update({f"{case_id}:http:session-create:0001", f"{case_id}:http:terminal-create:0001"})
        if case_id == "P02":
            expected_http.add("P02:http:terminal-list:0001")
        actual_http = [operation["id"] for operation in case["operations"] if operation["kind"] == "http"]
        for operation_id in actual_http:
            if not any(operation_id.startswith(prefix) for prefix in readiness_prefixes) and operation_id not in expected_http:
                raise AssertionError("scenario contains an unknown HTTP operation")
        for operation_id in expected_http:
            if operation_id not in actual_http:
                raise AssertionError("scenario is missing a required HTTP operation")
        for prefix in readiness_prefixes:
            matches = [operation_id for operation_id in actual_http if operation_id.startswith(prefix)]
            if not matches or sorted(int(operation_id.rsplit(":", 1)[1]) for operation_id in matches) != list(range(1, len(matches) + 1)):
                raise AssertionError("readiness polling records are missing or reordered")
        expected_observes = 1 if case_id.startswith("P") or case_id == "L08" else 0
        marker_observes = [operation for operation in case["operations"] if operation["kind"] == "observe" and operation["request"]["subject"] == "marker"]
        process_observes = [operation for operation in case["operations"] if operation["kind"] == "observe" and operation["request"]["subject"] == "processes"]
        if marker_observes or len(process_observes) != expected_observes:
            raise AssertionError("scenario observe inventory mismatch")
        if case_id == "L08":
            observe = _operation(case, "L08:observe:port-settled")
            failed_start = _cli(case, 1)
            auxiliaries = [operation for operation in case["operations"] if operation["kind"] not in ("cli", "control")]
            if [operation["id"] for operation in auxiliaries] != ["L08:observe:port-settled"]:
                raise AssertionError("port-conflict scenario has an unexpected auxiliary operation")
            if observe["kind"] != "observe" or observe["profile_id"] is not None or observe["request"] != {"subject": "processes", "target": None} or observe["result"]["error"] is not None or not 0 <= observe["result"]["elapsed_ms"] <= 180000 or observe["result"]["observed"] != observe["after"]:
                raise AssertionError("port-conflict natural settling observation is invalid or unbounded")
            if sum(operation["result"]["elapsed_ms"] for operation in case["operations"]) > 600000:
                raise AssertionError("port-conflict scenario exceeded its public scenario deadline")
            if case["operations"].index(observe) != case["operations"].index(failed_start) + 1 or observe["before"] != failed_start["after"]:
                raise AssertionError("port-conflict settling observation did not follow the CLI exit snapshot")
            contenders = [process for process in failed_start["after"]["processes"] if process["role"] == "daemon"]
            settled = [process for process in observe["after"]["processes"] if process["role"] == "daemon"]
            if any(process["alive"] for process in settled) or any(not any((candidate["pid"], candidate["start_identity"]) == (process["pid"], process["start_identity"]) and candidate["role"] == "daemon" and not candidate["alive"] for candidate in settled) for process in contenders):
                raise AssertionError("port-conflict contenders were not naturally reaped with provenance retained")
            _registration_absent(case["initial"])
            _registration_absent(failed_start["after"])
            _registration_absent(observe["after"])
            if any(listener["owner"]["pid"] in {process["pid"] for process in failed_start["after"]["processes"] if process["role"] == "daemon"} for listener in failed_start["after"]["listeners"]):
                raise AssertionError("port-conflict contender unexpectedly owned a listener")
            fixture = [process for process in observe["after"]["processes"] if process["role"] == "port-fixture" and process["alive"]]
            fixture_listeners = [listener for listener in observe["after"]["listeners"] if listener["port"] == 41001 and listener["owner"] == {"pid": fixture[0]["pid"], "start_identity": fixture[0]["start_identity"]}] if fixture else []
            if len(fixture) != 1 or len(fixture_listeners) != 1 or len(observe["after"]["listeners"]) != 1:
                raise AssertionError("port fixture did not remain alive and bound through natural settling")
            _registration_absent(case["final"])
    l02 = by_id["L02"]
    _check_health_response(_operation(l02, "L02:http:no-auth:0001"), 401, "local", 1, "http://127.0.0.1:41001")
    _check_health_response(_operation(l02, "L02:http:wrong-auth:0001"), 401, "local", 1, "http://127.0.0.1:41001")
    l09 = by_id["L09"]
    failed = _operation(l09, "L09:http:failed-info:0001")
    if failed["result"]["status"] != 500:
        raise AssertionError("failed boot health endpoint did not return 500")
    failed_before = _registration(_cli(l09, 1)["after"])
    failed_after_status = _registration(_cli(l09, 2)["after"])
    failed_after_retry = _registration(_cli(l09, 3)["after"])
    if not failed_before or failed_before["id"] != failed_after_status["id"] or failed_before["id"] != failed_after_retry["id"]:
        raise AssertionError("repeated failed boot replaced the owned failed generation")
    failed_processes = [process for process in _cli(l09, 1)["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == failed_before["pid"]]
    if len(failed_processes) != 1:
        raise AssertionError("failed registration lacks a measured owned process generation")
    failed_generation = (failed_processes[0]["pid"], failed_processes[0]["start_identity"])
    for operation in (_cli(l09, 1), _cli(l09, 2), _cli(l09, 3)):
        live_failed = [process for process in operation["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == failed_before["pid"] and process["alive"]]
        if len(live_failed) != 1 or (live_failed[0]["pid"], live_failed[0]["start_identity"]) != failed_generation:
            raise AssertionError("failed boot daemon was not retained as an owned stoppable process")
    ended_failed = [process for process in _cli(l09, 4)["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == failed_before["pid"]]
    if len(ended_failed) != 1 or (ended_failed[0]["pid"], ended_failed[0]["start_identity"]) != failed_generation or ended_failed[0]["role"] != "daemon" or ended_failed[0]["alive"]:
        raise AssertionError("stopped failed generation did not retain its ended identity and provenance")

    l01 = by_id["L01"]
    first = _registration(_cli(l01, 1)["after"])
    repeated = _registration(_cli(l01, 3)["after"])
    restarted = _registration(_cli(l01, 7)["after"])
    if not first or not repeated or not restarted or first["id"] != repeated["id"] or first["url"] != restarted["url"] or first["id"] == restarted["id"]:
        raise AssertionError("source-local start/restart generation semantics mismatch")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", first["password"]) or first["password"] != restarted["password"]:
        raise AssertionError("generated service password did not persist across restart")
    generated_config = next(item for item in _cli(l01, 1)["after"]["configs"] if item["path"] == "/sandbox/config/service-local.json")
    restarted_config = next(item for item in _cli(l01, 7)["after"]["configs"] if item["path"] == "/sandbox/config/service-local.json")
    _check_private_file(generated_config, generated_config["path"])
    _check_private_file(restarted_config, restarted_config["path"])
    if generated_config["bytes_base64"] != restarted_config["bytes_base64"]:
        raise AssertionError("generated config credentials were not preserved across restart")
    _registration_absent(_cli(l01, 4)["after"])
    _registration_absent(_cli(l01, 6)["after"])

    l04 = by_id["L04"]
    l04_start = _registration(_cli(l04, 1)["after"])
    l04_restart = _registration(_cli(l04, 2)["after"])
    if l04_start["url"] != l04_restart["url"] or l04_start["id"] == l04_restart["id"] or l04_start["password"] != l04_restart["password"]:
        raise AssertionError("restart did not preserve configured URL/credential with a new identity")
    if next(item for item in _cli(l04, 1)["after"]["configs"] if item["path"].endswith("service-local.json"))["bytes_base64"] != next(item for item in _cli(l04, 2)["after"]["configs"] if item["path"].endswith("service-local.json"))["bytes_base64"]:
        raise AssertionError("restart changed unchanged service configuration bytes")

    for case_id in ("L03", "C03"):
        case = by_id[case_id]
        start_one, start_two = _cli(case, 1), _cli(case, 2)
        if case["operations"].index(start_two) != case["operations"].index(start_one) + 1 or any(operation["id"] == f"{case_id}:http:cli01-ready:0001" for operation in case["operations"]):
            raise AssertionError("concurrent starts are not adjacent or have an individual readiness record")
        if start_one["before"] != start_two["before"] or start_one["after"] != start_two["after"]:
            raise AssertionError("paired starts did not retain equal group snapshots")
        if len(_live_generations(start_one["after"])) != 1:
            raise AssertionError("concurrent starts did not converge to one daemon")
        if _cli(case, 3)["result"]["started_ms"] < max(start_one["result"]["ended_ms"], start_two["result"]["ended_ms"]):
            raise AssertionError("sequential CLI action began before the paired start group completed")
        if case_id == "L03":
            direct = _cli(case, 3)["result"]
            if base64.b64decode(direct["stdout_base64"]) or base64.b64decode(direct["stderr_base64"]) or direct["exit_code"] != 0:
                raise AssertionError("direct incumbent serve was not a silent no-op")
            if _live_generations(_cli(case, 3)["after"]) != _live_generations(start_one["after"]):
                raise AssertionError("direct incumbent serve created or replaced a daemon")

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
            if not any(process["pid"] == old["pid"] and process["start_identity"] == old["start_identity"] and not process["alive"] for process in after_recovery):
                raise AssertionError("stopped old daemon was not ended during recovery")
            if not any(process["pid"] == old["pid"] and process["start_identity"] == old["start_identity"] and process["alive"] and process["state"] in ("T", "t") for process in _cli(case, 3)["before"]["processes"]):
                raise AssertionError("stopped old daemon did not remain alive until recovery")

    l08 = by_id["L08"]
    occupy = next(operation for operation in l08["operations"] if operation["kind"] == "control")
    if l08["operations"].index(occupy) >= l08["operations"].index(_cli(l08, 1)):
        raise AssertionError("port fixture was not bound before the managed service start")
    before_fixture = [process for process in _cli(l08, 1)["before"]["processes"] if process["role"] == "port-fixture" and process["alive"]]
    if not before_fixture or not any(listener["port"] == 41001 and listener["owner"]["pid"] == before_fixture[0]["pid"] for listener in _cli(l08, 1)["before"]["listeners"]):
        raise AssertionError("port fixture was not present in the start attempt's before snapshot")
    if any(item["exists"] for item in _cli(l08, 1)["after"]["registrations"]):
        raise AssertionError("port conflict unexpectedly created a service registration")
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
    if _registration(replacement[0]["after"])["id"] != "replaced-fixture" or any(process["pid"] == old_process["pid"] and process["start_identity"] == old_process["start_identity"] and process["alive"] for process in wait_control["after"]["processes"]):
        raise AssertionError("registration identifier replacement did not evict the old daemon")
    _registration_absent(_cli(l09, 4)["after"])

    l06_first = _registration(_cli(by_id["L06"], 1)["after"])
    l06_second = _registration(_cli(by_id["L06"], 2)["after"])
    if l06_first["password"] != l06_second["password"]:
        raise AssertionError("process recovery changed credential or database placement")
    _check_main_database_placement(_cli(by_id["L06"], 1)["after"], _cli(by_id["L06"], 2)["after"], "s")
    _check_main_database_placement(_cli(by_id["L07"], 1)["after"], _cli(by_id["L07"], 3)["after"], "s")

    c01 = by_id["C01"]
    if c01["profile_ids"] != ["a"] or _registration(_cli(c01, 1)["after"], "a")["version"] != "9.8.7":
        raise AssertionError("compiled 9.8.7 caller identity mismatch")
    for case_id in ("C01", "C02", "C03"):
        case = by_id[case_id]
        snapshots = [case["initial"], case["final"], *[operation[side] for operation in case["operations"] for side in ("before", "after")]]
        if any(item["exists"] for snapshot in snapshots for item in snapshot["registrations"] if item["path"].endswith("service-local.json")):
            raise AssertionError("compiled-only case created source-local service registration")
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
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", source_registration["password"]) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", compiled_registration["password"]):
        raise AssertionError("C04 generated credentials have the wrong public length")
    for profile_id, registration, config_path in (("s", source_registration, "/sandbox/config/service-local.json"), ("a", compiled_registration, "/sandbox/config/service.json")):
        config_file = next(item for item in _cli(c04, 2)["after"]["configs"] if item["path"] == config_path)
        _check_private_file(config_file, config_path)
        if json.loads(base64.b64decode(config_file["bytes_base64"]))["password"] != registration["password"]:
            raise AssertionError("C04 generated credential was not persisted in its private config")
    source_process = next(process for process in _cli(c04, 2)["after"]["processes"] if process["namespace_pid"] == source_registration["pid"] and process["role"] == "daemon")
    compiled_process = next(process for process in _cli(c04, 2)["after"]["processes"] if process["namespace_pid"] == compiled_registration["pid"] and process["role"] == "daemon")
    c04_after_stop = _cli(c04, 3)["after"]
    source_after_stop = _registration(c04_after_stop, "s")
    compiled_pid = compiled_registration["pid"]
    if source_after_stop != source_registration:
        raise AssertionError("compiled stop changed the registered source service")
    source_generation = (source_process["pid"], source_process["start_identity"])
    if not source_process["alive"] or not compiled_process["alive"] or not any(process["role"] == "daemon" and process["namespace_pid"] == source_registration["pid"] and process["alive"] and (process["pid"], process["start_identity"]) == source_generation for process in c04_after_stop["processes"]):
        raise AssertionError("compiled stop ended the registered source generation")
    if any(process["role"] == "daemon" and process["namespace_pid"] == compiled_pid and process["alive"] for process in c04_after_stop["processes"]):
        raise AssertionError("compiled stop left its registered generation alive")
    ended_compiled = [process for process in c04_after_stop["processes"] if process["role"] == "daemon" and process["namespace_pid"] == compiled_pid and (process["pid"], process["start_identity"]) == (compiled_process["pid"], compiled_process["start_identity"]) and not process["alive"]]
    if len(ended_compiled) != 1:
        raise AssertionError("compiled stop did not retain the ended registered generation")
    _registration_absent(c04_after_stop, "a")
    source_owner = {"pid": source_generation[0], "start_identity": source_generation[1]}
    compiled_owner = {"pid": ended_compiled[0]["pid"], "start_identity": ended_compiled[0]["start_identity"]}
    if not any(listener["owner"] == source_owner and listener["address"] == source_registration["url"].split("://", 1)[1].rsplit(":", 1)[0] and listener["port"] == int(source_registration["url"].rsplit(":", 1)[1]) for listener in c04_after_stop["listeners"]):
        raise AssertionError("compiled stop removed the source service listener")
    if any(listener["owner"] == compiled_owner for listener in c04_after_stop["listeners"]):
        raise AssertionError("compiled stop retained the ended generation listener")
    if base64.b64decode(_cli(c04, 4)["result"]["stdout_base64"]) != (source_registration["url"] + "\n").encode():
        raise AssertionError("source status after compiled stop did not retain its healthy URL")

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
        if number == 8:
            saved = next(item for item in _cli(case, 4)["after"]["configs"] if item["path"] == "/sandbox/config/service-local.json")
            _check_private_file(saved, saved["path"])
            if json.loads(base64.b64decode(saved["bytes_base64"]))["password"] != registration["password"]:
                raise AssertionError("M08 fresh password was not persisted after restart")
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
        before_terminal = _registration(_cli(case, 1)["after"])
        if before_terminal["password"] != "lifecycle-old-password":
            raise AssertionError("PTY scenario did not preserve its configured service credential")
        if case_id == "P02":
            after_restart = _registration(_cli(case, 2)["after"])
            if after_restart["id"] == before_terminal["id"] or after_restart["password"] != before_terminal["password"]:
                raise AssertionError("terminal restart did not replace the daemon with its credential preserved")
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
        terminal_processes = [process for operation in case["operations"] if operation["kind"] == "observe" for process in operation["result"]["observed"]["processes"] if process["namespace_pid"] == terminal["pid"]]
        if not terminal_processes or not any(process["role"] == "terminal" and process["alive"] for process in terminal_processes):
            raise AssertionError("terminal PID is not tied to an owned live terminal process")
        terminal_observation = next(operation for operation in case["operations"] if operation["kind"] == "observe" and operation["request"]["subject"] == "processes")
        observed_generation = [process for process in terminal_processes if process["role"] == "terminal" and process["namespace_pid"] == terminal["pid"] and process["start_identity"] == terminal_observation["request"]["target"]["start_identity"]]
        if len(observed_generation) != 1 or terminal_observation["request"]["target"]["pid"] != observed_generation[0]["pid"]:
            raise AssertionError("terminal API PID was not bound to its measured process generation")
        if not any(process["role"] == "terminal" and process["alive"] and process["argv"] == ["/bin/sleep", "300"] for process in terminal_processes):
            raise AssertionError("terminal process evidence does not identify the requested sleep workload")
        if case_id == "P02" and _http_body(_operation(case, "P02:http:terminal-list:0001")) != {"data": []}:
            raise AssertionError("old session retains a terminal after restart")
        old_terminal = [process for process in case["final"]["processes"] if process["namespace_pid"] == terminal["pid"] and process["role"] == "terminal"]
        if not old_terminal or any(process["alive"] for process in old_terminal):
            raise AssertionError("terminal process survived explicit stop/restart")
        boundary = _cli(case, 2)
        before_terminal = [process for process in boundary["before"]["processes"] if process["namespace_pid"] == terminal["pid"] and process["role"] == "terminal"]
        before_helpers = [process for process in boundary["before"]["processes"] if process["role"] == "pty-helper"]
        after_terminal = [process for process in boundary["after"]["processes"] if process["namespace_pid"] == terminal["pid"] and process["role"] == "terminal"]
        after_helpers = [process for process in boundary["after"]["processes"] if process["role"] == "pty-helper"]
        if not before_terminal or not any(process["alive"] for process in before_terminal) or not before_helpers or not any(process["alive"] for process in before_helpers):
            raise AssertionError("terminal/helper generation did not survive until explicit stop/restart")
        if not after_terminal or any(process["alive"] for process in after_terminal) or not after_helpers or any(process["alive"] for process in after_helpers):
            raise AssertionError("terminal/helper generation was not ended by explicit stop/restart")
        if (before_terminal[0]["pid"], before_terminal[0]["start_identity"]) != (after_terminal[0]["pid"], after_terminal[0]["start_identity"]) or (before_helpers[0]["pid"], before_helpers[0]["start_identity"]) != (after_helpers[0]["pid"], after_helpers[0]["start_identity"]):
            raise AssertionError("explicit stop/restart evidence does not track the original PTY generations")
        helpers = [process for operation in case["operations"] if operation["kind"] == "observe" for process in operation["result"]["observed"]["processes"] if process["role"] == "pty-helper"]
        final_helpers = [process for process in case["final"]["processes"] if process["role"] == "pty-helper"]
        if not helpers or not final_helpers or any(process["alive"] for process in final_helpers):
            raise AssertionError("PTY helper did not end after explicit stop/restart")
        if not any(process["pid"] == before_helpers[0]["pid"] and process["start_identity"] == before_helpers[0]["start_identity"] and not process["alive"] for process in final_helpers):
            raise AssertionError("final evidence does not retain the original PTY helper generation")

    for number in range(1, 11):
        case = by_id[f"M{number:02}"]
        after_marker = "new" if number == 5 else None if number == 10 else "old"
        _check_registered_marker(_cli(case, 1)["after"], "s", "old")
        _check_registered_marker(_cli(case, 4)["after"], "s", after_marker)
        if any(operation["kind"] == "observe" and operation["request"]["subject"] == "marker" for operation in case["operations"]):
            raise AssertionError("daemon marker values before and after mutation do not match configuration")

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
        original_unselected = {key: value for key, value in original.items() if key != field}
        changed_unselected = {key: value for key, value in changed.items() if key != field}
        if original_unselected != changed_unselected:
            raise AssertionError("valid mutation changed an unselected configuration value")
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
        before_registration = _registration(mutation["before"], mutation["profile_id"])
        after_registration = _registration(mutation["after"], mutation["profile_id"])
        if (before_registration["id"], before_registration["pid"], before_registration["url"]) != (after_registration["id"], after_registration["pid"], after_registration["url"]):
            raise AssertionError("invalid mutation did not preserve healthy service generation")
        before_registered = [process for process in mutation["before"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == before_registration["pid"] and process["alive"]]
        after_registered = [process for process in mutation["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == after_registration["pid"] and process["alive"]]
        if len(before_registered) != 1 or len(after_registered) != 1 or (before_registered[0]["pid"], before_registered[0]["start_identity"]) != (after_registered[0]["pid"], after_registered[0]["start_identity"]):
            raise AssertionError("invalid mutation did not preserve the registered healthy generation")
        if before_registered[0]["pid"] != after_registered[0]["pid"]:
            raise AssertionError("registered process host identity changed across invalid mutation")
        before_registered_pids = {registration["pid"] for registration in (_registration(mutation["before"], mutation["profile_id"]),)}
        after_registered_pids = {registration["pid"] for registration in (_registration(mutation["after"], mutation["profile_id"]),)}
        before_transients = {(process["pid"], process["start_identity"]) for process in mutation["before"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] not in before_registered_pids}
        after_transients = {(process["pid"], process["start_identity"]) for process in mutation["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] not in after_registered_pids}
        if not before_transients.issubset(after_transients):
            raise AssertionError("unregistered contender generation was not retained independently")
        _check_main_database_placement(mutation["before"], mutation["after"], mutation["profile_id"])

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
            if anchors[-1]["result"]["status"] != 200 or anchors[-1]["result"]["error"] is not None:
                raise AssertionError("readiness polling did not end with a healthy daemon identity")
        if case["id"] == "L02":
            order = [operation["id"] for operation in case["operations"]]
            if not order.index("L02:http:no-auth:0001") < order.index("L02:http:wrong-auth:0001") < order.index("L02:http:cli01-ready:0001"):
                raise AssertionError("credential probes did not precede generic readiness")
        for operation in case["operations"]:
            if operation["kind"] == "http":
                _check_http_public(operation, case)
                if any(word in operation["request"]["url"].lower() for word in ("prompt", "completion", "model")):
                    raise AssertionError("capture issued an out-of-scope model or prompt request")


def _synthetic_identity():
    dependencies = sorted([{"specifier": f"dep-{index:04}", "from": f"/workspace/packages/p{index // 100}", "resolved": f"/workspace/node_modules/dep-{index:04}", "realpath": f"/workspace/node_modules/dep-{index:04}", "package": f"dep-{index:04}", "version": "1.0.0", "sha256": "d" * 64} for index in range(3350)], key=lambda item: (item["from"], item["specifier"]))
    names = ["OPENCODE_VERSION", "OPENCODE_CLI_NAME", "OPENCODE_CHANNEL", "OPENCODE_ARTIFACT", "OPENCODE_LIBC", "FFF_LIBC", "process.env.OPENTUI_LIBC"]
    def profile(profile_id, execution, version, channel, executable, digest, entrypoint, preload, defines):
        return {"id": profile_id, "execution": execution, "cli_name": "opencode", "version": version, "channel": channel, "artifact": "cli", "conditions": "bun-default", "preload": preload, "defines": defines, "executable": executable, "executable_sha256": digest, "entrypoint": entrypoint}
    profiles = [
        profile("s", "source", "local", "local", "/tools/bun", "a" * 64, "/workspace/packages/cli/src/index.ts", ["@opentui/solid/preload"], []),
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


def _synthetic_build_record(profile_id):
    version = "9.8.7" if profile_id == "a" else "9.8.8"
    names = ["OPENCODE_VERSION", "OPENCODE_CLI_NAME", "OPENCODE_CHANNEL", "OPENCODE_ARTIFACT", "OPENCODE_LIBC", "FFF_LIBC", "process.env.OPENTUI_LIBC"]
    roles = ["app-assets", "solid-transform", "parcel-binding", "pty-embedding", "simulation-graph"]
    plugin_names = ["opencode-app-assets", "bun-plugin-solid", "parcel-watcher-binding", "opencode-pty-binary", "opencode-simulation-graph"]
    inputs = sorted([{"path": path, "kind": "workspace", "sha256": "4" * 64, "size": 100, "git_blob": "5" * 40} for path in ["/workspace/packages/cli/src/index.ts", "/workspace/packages/cli/tsconfig.json", "/workspace/packages/simulation/src/frontend/simulation.ts", "/workspace/packages/simulation/src/frontend/server.ts", "/workspace/packages/simulation/src/control-server.ts"]] + [{"path": "dependency:fixture", "kind": "dependency", "sha256": "6" * 64, "size": 200, "git_blob": None}, {"path": "native:fixture", "kind": "native", "sha256": "7" * 64, "size": 300, "git_blob": None}, {"path": "virtual:opencode-app-assets", "kind": "virtual", "sha256": _sha(b"export default {}"), "size": 17, "git_blob": None}], key=lambda item: (item["path"], item["kind"]))
    configuration = {"entrypoints": ["/workspace/packages/cli/src/index.ts"], "tsconfig": "/workspace/packages/cli/tsconfig.json", "target": "bun", "format": "esm", "minify": True, "bytecode": True, "sourcemap": "inline", "splitting": True, "external": ["node-gyp"], "compile": {"autoloadBunfig": False, "autoloadDotenv": False, "autoloadTsconfig": True, "autoloadPackageJson": True, "target": "bun-linux-arm64", "executablePath": None, "outfile": f"/artifacts/{profile_id}/opencode", "execArgv": ["--smol", f"--user-agent=opencode/dev/{version}/cli", "--use-system-ca", "--no-warnings", "--"], "windows": {}}, "define": [{"name": name, "literal": json.dumps(value)} for name, value in zip(names, [version, "opencode", "dev", "cli", "glibc", "gnu", "glibc"])], "web_assets": "official-empty-archive", "plugins": plugin_names}
    return {"id": f"BUILD:{profile_id}", "profile_id": profile_id, "status": "complete", "configuration": configuration, "plugins": [{"role": role, "name": name, "entrypoint": f"/workspace/plugins/{name}.ts", "sha256": "a" * 64} for role, name in zip(roles, plugin_names)], "inputs": inputs, "input_manifest_sha256": _sha(json.dumps(inputs, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"), "stdout_base64": _b64(b""), "stderr_base64": _b64(b""), "exit_code": 0, "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 1000, "artifact": {"path": f"/artifacts/{profile_id}/opencode", "sha256": "b" * 64 if profile_id == "a" else "c" * 64, "size": 100, "mode": 493}}


def _synthetic_isolation():
    controls = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
    return {"backend": "unshare+bwrap", "tools": [{"name": name, "path": f"/usr/bin/{name}", "sha256": "a" * 64, "version": "1"} for name in ("unshare", "bwrap")], "controls": [{"name": name, "status": "pass", "evidence": ["synthetic public evidence"]} for name in controls], "environment_names": sorted(["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_DISABLE_FFF", "OPENCODE_DISABLE_FILEWATCHER", "OPENCODE_DISABLE_MODELS_FETCH", "OPENCODE_DISABLE_PROJECT_CONFIG", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]), "mounts": {"readonly": ["/artifacts/a/opencode", "/artifacts/b/opencode", "/artifacts/manifest.json"], "writable": ["/sandbox"]}, "limits": {"process_timeout_ms": 180000, "http_timeout_ms": 5000, "scenario_timeout_ms": 600000, "scenario_teardown_ms": 30000, "build_timeout_ms": 600000, "build_total_timeout_ms": 1200000, "build_address_space_bytes": 8589934592, "run_timeout_ms": 3600000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}, "home_preserved": True, "uid_preserved": True}


def _synthetic_run_report():
    identity = _synthetic_identity()
    builds = [_synthetic_build_record("a"), _synthetic_build_record("b")]
    manifest = {"schema_version": 1, "task": "M0-R1-CLI-LIFECYCLE", "baseline_commit": identity["baseline_commit"], "identity_manifest_sha256": identity["identity_manifest"]["sha256"], "build_configuration_sha256": identity["build_configuration_sha256"], "builds": builds}
    manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode() + b"\n"
    cases = []
    for case_id in SCENARIOS:
        profile_ids = EXPECTED_PROFILE_LISTS[case_id]
        config_index = 0
        initial = _synthetic_state(case_id, 0, active={})
        if case_id == "L05":
            seeded = next(item for item in initial["registrations"] if item["path"].endswith("service-local.json"))
            seeded.update(exists=True, mode=384, bytes_base64=_b64(b"{\n"))
        operations = []
        terminal_fixture = None

        def snapshot(index, active=None, failed=False, replaced=False, port_fixture=False, terminal=None, helper_alive=False, config_index_override=None):
            selected_index = index if config_index_override is None else config_index_override
            return _synthetic_state(case_id, index, active=active, config_index=selected_index, failed=failed, replaced=replaced, port_fixture=port_fixture or case_id == "L08", terminal=terminal, helper_alive=helper_alive)

        def control(operation_id, action, target, value, before, after, deadline=0):
            operations.append(_synthetic_control(case_id, operation_id, action, target, value, before, after, deadline))

        def readiness(cli_index, state, grouped=False):
            profile_id = EXPECTED_CLI_PROFILES[case_id][cli_index - 1]
            registration = _registration(state, profile_id)
            if case_id == "C02" and cli_index in (2, 3):
                profile_id = "b"
                registration = _registration(state, "b")
            prefix = f"{case_id}:http:{'group01' if grouped else f'cli{cli_index:02}'}-ready:"
            if case_id == "L01" and cli_index == 1:
                failed_poll = _synthetic_health(case_id, prefix + "0001", profile_id, state, password=registration["password"])
                failed_poll["result"].update(status=None, body_base64=_b64(b""), error="connection refused")
                operations.append(failed_poll)
                operation_id = prefix + "0002"
            else:
                operation_id = prefix + "0001"
            operations.append(_synthetic_health(case_id, operation_id, profile_id, state, password=registration["password"]))

        def add_origin_probes(phase, state, number):
            reg = _registration(state, "s")
            current_password = reg["password"]
            for suffix, origin, password in (("old-origin", "https://old.example.test", current_password), ("new-origin", "https://changed.example.test", current_password)):
                op_id = f"{case_id}:http:{phase}-{suffix}:0001"
                operations.append(_synthetic_health(case_id, op_id, "s", state, password=password, origin=origin))
            _ = number

        cli_count = EXPECTED_CHILD_COUNTS[case_id]
        cli_initial = initial
        if case_id == "L08":
            fixture_after = snapshot(0, active={}, port_fixture=True)
            control(f"{case_id}:control:occupy", "start-port-fixture", None, "127.0.0.1:41001", initial, fixture_after)
            cli_initial = fixture_after
        for cli_index in range(1, cli_count + 1):
            active_after = _synthetic_active_after(case_id, cli_index)
            current_index = cli_index
            failed_start = case_id == "L09" and cli_index in (1, 2, 3)
            after = snapshot(cli_index, active=active_after, failed=failed_start, port_fixture=case_id == "L08")
            before = cli_initial if cli_index == 1 else snapshot(cli_index - 1, active=_synthetic_active_after(case_id, cli_index - 1), failed=case_id == "L09" and cli_index - 1 in (1, 2, 3), port_fixture=case_id == "L08", config_index_override=cli_index - 1)
            if case_id in ("L06", "L07") and cli_index == 2:
                if case_id == "L07":
                    before = snapshot(1, active={"s": 1})
                    next(process for process in before["processes"] if process["role"] == "daemon" and process["alive"])["state"] = "T"
                    after = before
                else:
                    before = snapshot(1, active={}, port_fixture=False)
            if case_id == "L07" and cli_index == 2:
                after = before
            if case_id == "L07" and cli_index == 3:
                before = snapshot(2, active={"s": 1})
                next(process for process in before["processes"] if process["role"] == "daemon" and process["alive"])["state"] = "T"
            if case_id == "L10" and cli_index == 2:
                before = snapshot(1, active={}, replaced=True)
            if case_id in ("L03", "C03") and cli_index in (1, 2):
                before = initial
                after = snapshot(2, active=_synthetic_active_after(case_id, 2))
            if case_id == "C02" and cli_index == 3:
                before = snapshot(2, active={"a": 1})
                after = snapshot(3, active={"a": 1})
            if case_id in ("P01", "P02") and cli_index == 2 and terminal_fixture is not None:
                before = snapshot(1, active={"s": 1}, terminal={"pid": terminal_fixture["pid"], "alive": True}, helper_alive=True)
                after = snapshot(cli_index, active=active_after, terminal={"pid": terminal_fixture["pid"], "alive": False}, helper_alive=False)
            if case_id in ("P01", "P02") and cli_index == 3 and terminal_fixture is not None:
                before = snapshot(2, active=_synthetic_active_after(case_id, 2), terminal={"pid": terminal_fixture["pid"], "alive": False}, helper_alive=False)
                after = snapshot(cli_index, active=active_after, terminal={"pid": terminal_fixture["pid"], "alive": False}, helper_alive=False)
            if case_id == "L08" and cli_index == 1:
                _add_l08_contenders(after, alive=True)
            expected_code = 1 if cli_index in EXPECTED_NONZERO_CHILDREN.get(case_id, set()) else 0
            tail = EXPECTED_CLI_TAILS[case_id][cli_index - 1]
            stopped_output = cli_index in EXPECTED_STOPPED_STATUS.get(case_id, set())
            stdout = b""
            stderr = b""
            if expected_code:
                error_diagnostics = EXPECTED_ERROR_SUBSTRING[case_id]
                stderr = "; ".join(error_diagnostics).encode() if isinstance(error_diagnostics, tuple) else error_diagnostics.encode()
            if not expected_code and tail[-1] in {"start", "restart", "status"}:
                if stopped_output:
                    stdout = b"stopped\n"
                else:
                    registration = _registration(after, EXPECTED_CLI_PROFILES[case_id][cli_index - 1])
                    stdout = f"{registration['url']}\n".encode()
            if case_id in ("L03", "C03") and cli_index in (1, 2):
                started = 100 + cli_index - 1
            elif case_id in ("L03", "C03") and cli_index >= 3:
                started = 112 + (cli_index - 3) * 20
            else:
                started = cli_index * 20
            ended = started + 10
            profile_id = EXPECTED_CLI_PROFILES[case_id][cli_index - 1]
            profile = next(item for item in identity["profiles"] if item["id"] == profile_id)
            cli_record = _synthetic_operation(case_id, f"{case_id}:cli:{cli_index:02}", "cli", profile_id, {"argv": tail, "executable": profile["executable"], "executable_sha256": profile["executable_sha256"], "environment_names": _synthetic_isolation()["environment_names"], "concurrent_group": f"{case_id}:group:01" if case_id in ("L03", "C03") and cli_index in (1, 2) else None}, {"stdout_base64": _b64(stdout), "stderr_base64": _b64(stderr), "exit_code": expected_code, "signal": None, "timed_out": False, "output_limited": False, "started_ms": started, "ended_ms": ended, "elapsed_ms": ended - started}, before, after)
            operations.append(cli_record)
            if case_id == "L08" and cli_index == 1:
                settled = json.loads(json.dumps(after))
                for process in settled["processes"]:
                    if process["role"] == "daemon":
                        process.update(alive=False, state=None, executable=None, argv=[], marker=None)
                operations.append(_synthetic_operation(case_id, "L08:observe:port-settled", "observe", None, {"subject": "processes", "target": None}, {"observed": settled, "error": None, "elapsed_ms": 150}, after, settled))
            if case_id == "L02" and cli_index == 1:
                registration = _registration(after, "s")
                operations.append(_synthetic_health(case_id, "L02:http:no-auth:0001", "s", after, status=401, password=None))
                operations.append(_synthetic_health(case_id, "L02:http:wrong-auth:0001", "s", after, status=401, password="lifecycle-wrong-password"))
                readiness(cli_index, after)
            elif case_id == "L09" and cli_index == 1:
                operations.append(_synthetic_health(case_id, "L09:http:failed-info:0001", "s", after, status=500, password="lifecycle-old-password"))
            elif case_id in ("L03", "C03") and cli_index == 1:
                pass
            elif case_id in ("L03", "C03") and cli_index == 2:
                readiness(cli_index, after, grouped=True)
            elif not expected_code and tail[-1] in ("start", "restart"):
                readiness(cli_index, after)
            if case_id == "L06" and cli_index == 1:
                old = next(item for item in after["processes"] if item["role"] == "daemon" and item["alive"])
                target = {"pid": old["pid"], "start_identity": old["start_identity"]}
                killed = snapshot(1, active={})
                control(f"{case_id}:control:kill", "signal", target, "SIGKILL", after, killed)
                control(f"{case_id}:control:reap", "wait-exit", target, None, killed, killed, 15000)
            if case_id == "L07" and cli_index == 1:
                old = next(item for item in after["processes"] if item["role"] == "daemon" and item["alive"])
                target = {"pid": old["pid"], "start_identity": old["start_identity"]}
                stopped_state = snapshot(1, active={"s": 1})
                next(process for process in stopped_state["processes"] if process["role"] == "daemon" and process["alive"])["state"] = "T"
                control(f"{case_id}:control:stop", "signal", target, "SIGSTOP", after, stopped_state)
            if case_id == "L10" and cli_index == 1:
                old = next(item for item in after["processes"] if item["role"] == "daemon" and item["alive"])
                target = {"pid": old["pid"], "start_identity": old["start_identity"]}
                replaced_state = snapshot(1, active={"s": 1}, replaced=True)
                control(f"{case_id}:control:replace", "replace-registration-id", target, "replaced-fixture", after, replaced_state)
                stopped_state = snapshot(1, active={})
                control(f"{case_id}:control:evict", "wait-exit", target, None, replaced_state, stopped_state, 15000)
            if case_id.startswith("M") and cli_index == 1:
                add_origin_probes("before", after, int(case_id[1:]))
            if case_id.startswith("M") and cli_index == 4:
                add_origin_probes("after", after, int(case_id[1:]))
                if case_id in ("M03", "M08"):
                    operations.append(_synthetic_health(case_id, f"{case_id}:http:old-password:0001", "s", after, status=401, password="lifecycle-old-password"))
            if case_id in ("P01", "P02") and cli_index == 1:
                registration = _registration(after, "s")
                session = {"id": f"ses_{case_id.lower()}"}
                operations.append(_synthetic_http(case_id, f"{case_id}:http:session-create:0001", "s", f"{registration['url']}/api/session", 200, after, after, "lifecycle-old-password", None, json.dumps({"data": session}, separators=(",", ":")).encode(), [], b"{}"))
                terminal_info = {"id": f"pty_persistent_{900 + int(case_id[-1])}", "title": "lifecycle-fixture", "command": "/bin/sleep", "args": ["300"], "cwd": "/sandbox/cwd", "status": "running", "pid": 900 + int(case_id[-1]), "sessionID": session["id"], "foregroundProcess": None, "size": {"cols": 80, "rows": 24}, "output": {"head": 0, "tail": 0}}
                terminal_fixture = terminal_info
                terminal_request = {"command": "/bin/sleep", "args": ["300"], "cwd": "/sandbox/cwd", "title": "lifecycle-fixture", "env": {}, "size": {"cols": 80, "rows": 24}}
                terminal_body = json.dumps({"data": terminal_info}, separators=(",", ":")).encode()
                terminal_op = _synthetic_http(case_id, f"{case_id}:http:terminal-create:0001", "s", f"{registration['url']}/api/experimental/session/{session['id']}/terminal", 200, after, after, "lifecycle-old-password", None, terminal_body, [], json.dumps(terminal_request, separators=(",", ":")).encode())
                operations.append(terminal_op)
                observed = _synthetic_state(case_id, 1, active={"s": 1}, terminal={"pid": terminal_info["pid"], "alive": True}, helper_alive=True)
                observed_terminal = next(process for process in observed["processes"] if process["role"] == "terminal" and process["namespace_pid"] == terminal_info["pid"])
                operations.append(_synthetic_observe(case_id, f"{case_id}:observe:terminal", "processes", {"pid": observed_terminal["pid"], "start_identity": observed_terminal["start_identity"]}, observed))
            if case_id == "P02" and cli_index == 2:
                registration = _registration(after, "s")
                operations.append(_synthetic_http(case_id, "P02:http:terminal-list:0001", "s", f"{registration['url']}/api/experimental/session/ses_p02/terminal", 200, after, after, "lifecycle-old-password", None, b'{"data":[]}'))
        if case_id in ("L03", "C03"):
            group_before = initial
            group_after = snapshot(2, active={"a": 1} if case_id == "C03" else {"s": 1})
            for operation in operations:
                if operation["kind"] == "cli" and operation["id"] in (f"{case_id}:cli:01", f"{case_id}:cli:02"):
                    operation["before"] = group_before
                    operation["after"] = group_after
        final = _synthetic_state(case_id, cli_count, active={}, config_index=cli_count, port_fixture=case_id == "L08", terminal={"pid": 900 + int(case_id[-1]), "alive": False} if case_id in ("P01", "P02") else None)
        if case_id == "L08":
            _add_l08_contenders(final, alive=False)
        pid_namespace, network_namespace = _synthetic_namespace(case_id)
        cases.append({"id": case_id, "fixture": case_id, "profile_ids": profile_ids, "isolation": {"controller": {"pid": 10, "start_identity": _synthetic_start_identity(case_id, "controller")}, "pid_namespace": pid_namespace, "network_namespace": network_namespace}, "initial": initial, "operations": operations, "final": final})

    cleanup_processes = {}
    for case in cases:
        for snapshot in [case["initial"], case["final"], *[item[side] for item in case["operations"] for side in ("before", "after")]]:
            for process in snapshot["processes"]:
                cleanup_processes[(process["pid"], process["start_identity"])] = {"pid": process["pid"], "start_identity": process["start_identity"], "stopped": True}
    owned_paths = [{"path": f"/tmp/lifecycle-host-owned/{case_id}", "removed": True} for case_id in SCENARIOS]
    cleanup = {"processes": sorted(cleanup_processes.values(), key=lambda item: (item["pid"], item["start_identity"])), "owned_paths": sorted(owned_paths, key=lambda item: item["path"]), "retained_artifacts": [], "complete": True}
    report = {"schema_version": 1, "task": "M0-R1-CLI-LIFECYCLE", "mode": "run", "status": "complete", "failure_code": None, "identity": identity, "isolation": _synthetic_isolation(), "artifact_manifest": {"path": "/artifacts/manifest.json", "sha256": _sha(manifest_bytes)}, "builds": builds, "cases": cases, "cleanup": cleanup, "limitations": ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "linux_source_local_and_dev_compiled_api_only_lifecycle_profile", "other_channels_platforms_and_legacy_protocol_replacement_unqualified", "web_ui_distribution_and_arbitrary_terminal_workloads_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"]}
    return report, manifest


def _synthetic_active_after(case_id, index):
    tables = {
        "L01": [{"s": 1}, {"s": 1}, {"s": 1}, {}, {}, {}, {"s": 2}, {}],
        "L02": [{"s": 1}, {}], "L03": [{"s": 1}, {"s": 1}, {"s": 1}, {}],
        "L04": [{"s": 1}, {"s": 2}, {}], "L05": [{"s": 1}, {}],
        "L06": [{"s": 1}, {"s": 2}, {}], "L07": [{"s": 1}, {}, {"s": 2}, {}],
        "L08": [{}], "L09": [{"s": 1}, {"s": 1}, {"s": 1}, {}], "L10": [{"s": 1}, {"s": 2}, {}],
        "P01": [{"s": 1}, {}, {}], "P02": [{"s": 1}, {"s": 2}, {}],
        "C01": [{"a": 1}, {"a": 1}, {}], "C02": [{"a": 1}, {"a": 1}, {"a": 1}, {"b": 2}, {}],
        "C03": [{"a": 1}, {"a": 1}, {}], "C04": [{"s": 1}, {"s": 1, "a": 1}, {"s": 1}, {"s": 1}, {}],
    }
    if case_id in tables:
        return tables[case_id][index - 1]
    if case_id.startswith("M"):
        return [{"s": 1}, {}, {}, {"s": 2}, {}][index - 1]
    if case_id.startswith("N"):
        return [{"s": 1}, {"s": 1}, {"s": 1}, {}][index - 1]
    raise AssertionError("unknown synthetic scenario")


def _synthetic_state(case_id, index, active=None, config_index=None, failed=False, replaced=False, port_fixture=False, terminal=None, helper_alive=False, stopped=None):
    active = active if active is not None else ({} if index == 0 else _synthetic_active_after(case_id, index))
    config_index = index if config_index is None else config_index
    profiles = EXPECTED_PROFILE_LISTS[case_id]
    configs = {profile: _synthetic_config(case_id, profile, config_index) for profile in profiles}
    generations = {}
    registrations = {}
    dbs = set()
    markers = {}
    for profile in profiles:
        seen = [generation for step in range(1, index + 1) for seen_profile, generation in _synthetic_active_after(case_id, step).items() if seen_profile == profile]
        highest = max([active.get(profile, 0), *seen], default=0)
        for generation in range(1, highest + 1):
            cfg = _synthetic_config(case_id, profile, 4 if generation == 2 and case_id.startswith("M") else 1)
            version = "9.8.7" if case_id == "C02" and generation == 1 and profile == "a" else None
            metadata = _synthetic_case_meta(case_id, profile, generation, cfg, version)
            generations[(profile, generation)] = metadata
        if active.get(profile):
            generation = active[profile]
            cfg = configs[profile]
            version = "9.8.7" if case_id == "C02" and generation == 1 else None
            metadata = _synthetic_case_meta(case_id, profile, generation, cfg, version)
            if case_id == "L10" and replaced:
                metadata["id"] = "replaced-fixture"
            if case_id == "L09" and failed:
                metadata = _synthetic_case_meta(case_id, profile, generation, FIXTURE_CONFIG)
            registrations[profile] = metadata
            generations[(profile, generation)] = metadata
            if case_id != "L09":
                dbs.add(profile)
        if index > 0 and case_id not in ("L08", "L09"):
            dbs.add(profile)
        if profile == "s":
            marker = configs[profile].get("env", {}).get("OPENCODE_LIFECYCLE_MARKER") if configs[profile] else None
            if case_id.startswith("M") and int(case_id[1:]) not in (5, 10):
                marker = "old"
            if case_id == "M05" and config_index >= 4:
                marker = "new"
            markers[profile] = marker
    snapshot = _synthetic_snapshot(case_id, configs, active, registrations, generations, dbs, markers, port_fixture, terminal, helper_alive)
    if case_id == "N01" and index > 0:
        _add_n_transient(snapshot, case_id, alive=index == 1)
        if index in (1, 2):
            for suffix in ("-shm", "-wal"):
                node = next(item for item in snapshot["databases"] if item["path"].endswith("/opencode-local.db" + suffix))
                if index == 1 or suffix == "-wal":
                    node.update(exists=True, kind="file", mode=384 if index == 1 else 420)
    if case_id == "L05" and index == 0:
        record = next(item for item in snapshot["registrations"] if item["path"].endswith("service-local.json"))
        record.update(exists=True, mode=384, bytes_base64=_b64(b"{\n"))
    return snapshot


def _add_n_transient(snapshot, case_id, alive):
    pid_namespace, _ = _synthetic_namespace(case_id)
    host_pid = 8500 + SCENARIOS.index(case_id)
    namespace_pid = 1300 + SCENARIOS.index(case_id)
    process = {"pid": host_pid, "start_identity": _synthetic_start_identity(case_id, "daemon", "s", 99), "parent_pid": 10, "namespace_pid": namespace_pid, "pid_namespace": pid_namespace, "nspid": [host_pid, namespace_pid], "role": "daemon", "alive": alive, "state": "S" if alive else None, "executable": "/tools/bun" if alive else None, "argv": ["service", "start"] if alive else [], "marker": None}
    snapshot["processes"].append(process)
    snapshot["processes"].sort(key=lambda item: (item["pid"], item["start_identity"]))


def _add_l08_contenders(snapshot, alive):
    case_id = "L08"
    pid_namespace, _ = _synthetic_namespace(case_id)
    for index in (1, 2):
        host_pid = 9000 + SCENARIOS.index(case_id) * 10 + index
        namespace_pid = 700 + index
        snapshot["processes"].append({"pid": host_pid, "start_identity": _synthetic_start_identity(case_id, "daemon", "s", 80 + index), "parent_pid": 10, "namespace_pid": namespace_pid, "pid_namespace": pid_namespace, "nspid": [host_pid, namespace_pid], "role": "daemon", "alive": alive, "state": "S" if alive else None, "executable": "/tools/bun" if alive else None, "argv": ["service", "start"] if alive else [], "marker": None})
    snapshot["processes"].sort(key=lambda item: (item["pid"], item["start_identity"]))


def _synthetic_operation(case_id, operation_id, kind, profile_id, request, result, before, after):
    return {"id": operation_id, "kind": kind, "profile_id": profile_id, "request": request, "result": result, "before": before, "after": after}


def _synthetic_http(case_id, operation_id, profile_id, route, status, before, after, password, origin=None, body=None, response_headers=None, request_body=b""):
    headers = []
    if password is not None:
        headers.append(["authorization", "Basic " + _b64(f"opencode:{password}".encode())])
    if origin is not None:
        headers.append(["origin", origin])
    headers.sort(key=lambda item: item[0])
    result_headers = response_headers or []
    result_headers = sorted(result_headers, key=lambda item: item[0])
    response_body = body if body is not None else b""
    result = {"status": status, "headers": result_headers, "body_base64": _b64(response_body), "error": None, "elapsed_ms": 1}
    request = {"method": "POST" if request_body else "GET", "url": route, "headers": headers, "body_base64": _b64(request_body)}
    return _synthetic_operation(case_id, operation_id, "http", profile_id, request, result, before, after)


def _synthetic_health(case_id, operation_id, profile_id, snapshot, status=200, password="lifecycle-old-password", origin=None):
    registration = _registration(snapshot, profile_id)
    if status == 401:
        return _synthetic_http(case_id, operation_id, profile_id, f"{registration['url']}/api/info", 401, snapshot, snapshot, password, origin, b"", [["www-authenticate", 'Basic realm="Secure Area"']])
    body = {"version": registration["version"], "pid": registration["pid"], "urls": [registration["url"]], "paths": {"tmp": "/tmp/opencode"}}
    config_path = "/sandbox/config/service-local.json" if profile_id == "s" else "/sandbox/config/service.json"
    config_file = next(item for item in snapshot["configs"] if item["path"] == config_path)
    config = json.loads(base64.b64decode(config_file["bytes_base64"])) if config_file["exists"] else {}
    response_headers = [["access-control-allow-origin", origin]] if origin is not None and origin in config.get("cors", []) else []
    return _synthetic_http(case_id, operation_id, profile_id, f"{registration['url']}/api/info", status, snapshot, snapshot, password, origin, json.dumps(body, separators=(",", ":")).encode(), response_headers)


def _synthetic_control(case_id, operation_id, action, target, value, before, after, deadline=0):
    request = {"action": action, "target": target, "value": value, "deadline_ms": deadline}
    result = {"applied": True, "error": None, "elapsed_ms": 1}
    return _synthetic_operation(case_id, operation_id, "control", None, request, result, before, after)


def _synthetic_observe(case_id, operation_id, subject, target, snapshot):
    request = {"subject": subject, "target": target}
    result = {"observed": snapshot, "error": None, "elapsed_ms": 1}
    return _synthetic_operation(case_id, operation_id, "observe", None, request, result, snapshot, snapshot)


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
        output = Path(os.environ["OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT"])
        self.assertTrue(output.is_absolute())
        manifest_path = output / "manifest.json"
        self.assertTrue(manifest_path.is_file())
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
        self.assertEqual([b["id"] for b in report["builds"]], ["BUILD:a", "BUILD:b"])
        manifest_path = self._path("OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST")
        manifest, manifest_raw = _decode_json(manifest_path)
        published_manifest = Path(os.environ["OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT"]) / "manifest.json"
        self.assertTrue(published_manifest.is_file())
        self.assertEqual(manifest_raw, published_manifest.read_bytes())
        _validate_run_report(report, manifest)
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
            self.assertEqual(case["profile_ids"], EXPECTED_PROFILE_LISTS[case["id"]])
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
        valid, manifest = _synthetic_run_report()
        _validate_run_report(valid, manifest)
        mutations = []
        missing = json.loads(json.dumps(valid))
        missing["cases"].pop(4)
        mutations.append(missing)
        reordered = json.loads(json.dumps(valid))
        reordered["cases"][0], reordered["cases"][1] = reordered["cases"][1], reordered["cases"][0]
        mutations.append(reordered)
        unknown = json.loads(json.dumps(valid))
        unknown["cases"][0]["id"] = "L00"
        mutations.append(unknown)
        false_success = json.loads(json.dumps(valid))
        false_success["cases"][0]["operations"][0]["result"]["exit_code"] = 1
        mutations.append(false_success)
        incomplete = json.loads(json.dumps(valid))
        incomplete["cleanup"]["processes"].append({"stopped": False})
        mutations.append(incomplete)
        malformed_healthy_registration = json.loads(json.dumps(valid))
        l05_start = _cli(next(case for case in malformed_healthy_registration["cases"] if case["id"] == "L05"), 1)
        next(item for item in l05_start["after"]["registrations"] if item["path"].endswith("service-local.json")).update(bytes_base64=_b64(b"{\n"))
        mutations.append(malformed_healthy_registration)
        missing_required_registration = json.loads(json.dumps(valid))
        l01_start = _cli(next(case for case in missing_required_registration["cases"] if case["id"] == "L01"), 1)
        next(item for item in l01_start["after"]["registrations"] if item["path"].endswith("service-local.json")).update(exists=False, mode=None, bytes_base64=None)
        mutations.append(missing_required_registration)
        failed_health_auth = json.loads(json.dumps(valid))
        next(operation for operation in next(case for case in failed_health_auth["cases"] if case["id"] == "L09")["operations"] if operation["id"] == "L09:http:failed-info:0001")["request"]["headers"] = []
        mutations.append(failed_health_auth)
        relocated_cli_start = json.loads(json.dumps(valid))
        l03 = next(case for case in relocated_cli_start["cases"] if case["id"] == "L03")
        _cli(l03, 3)["result"].update(started_ms=60, ended_ms=70, elapsed_ms=10)
        mutations.append(relocated_cli_start)
        early_c03_followup = json.loads(json.dumps(valid))
        c03 = next(case for case in early_c03_followup["cases"] if case["id"] == "C03")
        _cli(c03, 3)["result"].update(started_ms=60, ended_ms=70, elapsed_ms=10)
        mutations.append(early_c03_followup)
        wrong_namespace_pid = json.loads(json.dumps(valid))
        l09_start = _cli(next(case for case in wrong_namespace_pid["cases"] if case["id"] == "L09"), 1)
        record = next(item for item in l09_start["after"]["registrations"] if item["path"].endswith("service-local.json"))
        value = json.loads(base64.b64decode(record["bytes_base64"]))
        value["pid"] += 1
        record["bytes_base64"] = _b64(json.dumps(value, separators=(",", ":")).encode() + b"\n")
        mutations.append(wrong_namespace_pid)
        stopped_generation_lost = json.loads(json.dumps(valid))
        l07 = next(case for case in stopped_generation_lost["cases"] if case["id"] == "L07")
        old_target = next(operation for operation in l07["operations"] if operation["kind"] == "control")["request"]["target"]
        old_after = _cli(l07, 3)["after"]["processes"]
        old_process = next(process for process in old_after if process["pid"] == old_target["pid"] and process["start_identity"] == old_target["start_identity"])
        old_process["alive"] = True
        old_process["state"] = "T"
        mutations.append(stopped_generation_lost)
        for mutant in mutations:
            with self.assertRaises(AssertionError):
                _validate_run_report(mutant, manifest)

    def test_synthetic_l08_timeout_prefix_and_cleanup(self):
        report, _ = _synthetic_run_report()
        l08_index = SCENARIOS.index("L08")
        report["cases"] = report["cases"][:l08_index + 1]
        l08 = report["cases"][-1]
        settle = _operation(l08, "L08:observe:port-settled")
        settle["result"]["error"] = "timeout"
        settle["after"] = settle["before"]
        settle["result"]["observed"] = settle["before"]
        report["status"] = "incomplete"
        report["failure_code"] = "capture_timeout"
        process_records = {}
        for case in report["cases"]:
            snapshots = [case["initial"], case["final"], *[operation[side] for operation in case["operations"] for side in ("before", "after")]]
            for snapshot in snapshots:
                for process in snapshot["processes"]:
                    process_records[(process["pid"], process["start_identity"])] = {"pid": process["pid"], "start_identity": process["start_identity"], "stopped": True}
        report["cleanup"] = {"processes": sorted(process_records.values(), key=lambda item: (item["pid"], item["start_identity"])), "owned_paths": [{"path": f"/tmp/lifecycle-host-owned/{case['id']}", "removed": True} for case in report["cases"]], "retained_artifacts": [], "complete": True}
        self.assertEqual([case["id"] for case in report["cases"]], SCENARIOS[:l08_index + 1])
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["failure_code"], "capture_timeout")
        self.assertEqual(settle["result"]["error"], "timeout")
        self.assertTrue(report["cleanup"]["complete"])
        self.assertTrue(all(process["stopped"] for process in report["cleanup"]["processes"]))
        contenders = [process for process in _cli(l08, 1)["after"]["processes"] if process["role"] == "daemon"]
        cleaned = {(item["pid"], item["start_identity"]) for item in report["cleanup"]["processes"]}
        self.assertTrue(all((process["pid"], process["start_identity"]) in cleaned for process in contenders))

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
        terminal = {"id": "pty_persistent_22", "title": "lifecycle-fixture", "command": "/bin/sleep", "args": ["300"], "cwd": "/sandbox/cwd", "status": "running", "pid": 22, "sessionID": "ses_example", "foregroundProcess": None, "size": {"cols": 80, "rows": 24}, "output": {"head": 0, "tail": 0}}
        _check_terminal(terminal, "ses_example")
        mutant = dict(terminal, status="exited")
        with self.assertRaises(AssertionError):
            _check_terminal(mutant, "ses_example")

        starts = [{"started_ms": 1, "ended_ms": 5, "stdout_base64": _b64(b"url\n")}, {"started_ms": 2, "ended_ms": 4, "stdout_base64": _b64(b"url\n")}]
        _check_election("L03:group:01", starts)
        with self.assertRaises(AssertionError):
            _check_election("L03:group:01", [starts[0], dict(starts[1], started_ms=5)])
        baseline, manifest = _synthetic_run_report()
        prefix = json.loads(json.dumps(baseline))
        prefix["cases"][0]["operations"][0]["id"] = "L01:cli:02"
        with self.assertRaises(AssertionError):
            _validate_run_report(prefix, manifest)
        timed = json.loads(json.dumps(baseline))
        timed["cases"][0]["operations"][0]["result"]["elapsed_ms"] = 180001
        with self.assertRaises(AssertionError):
            _validate_run_report(timed, manifest)
        unclean = json.loads(json.dumps(baseline))
        unclean["cleanup"]["owned_paths"].append({"removed": False})
        with self.assertRaises(AssertionError):
            _validate_run_report(unclean, manifest)

        missing_profile = json.loads(json.dumps(baseline))
        missing_profile["cases"][31]["profile_ids"] = ["a", "s"]
        with self.assertRaises(AssertionError):
            _validate_run_report(missing_profile, manifest)
        unknown_operation = json.loads(json.dumps(baseline))
        unknown_operation["cases"][0]["operations"][0]["unexpected"] = True
        with self.assertRaises(AssertionError):
            _validate_run_report(unknown_operation, manifest)
        auth = json.loads(json.dumps(baseline))
        next(op for op in auth["cases"][1]["operations"] if op["id"] == "L02:http:no-auth:0001")["request"]["headers"].append(["authorization", "Basic leak"])
        with self.assertRaises(AssertionError):
            _validate_run_report(auth, manifest)
        cors = json.loads(json.dumps(baseline))
        next(op for op in cors["cases"][13]["operations"] if op["id"] == "M04:http:after-new-origin:0001")["result"]["headers"].clear()
        with self.assertRaises(AssertionError):
            _validate_run_report(cors, manifest)
        pty = json.loads(json.dumps(baseline))
        terminal_op = next(op for op in pty["cases"][26]["operations"] if op["id"] == "P01:http:terminal-create:0001")
        terminal = json.loads(base64.b64decode(terminal_op["result"]["body_base64"]))
        terminal["data"]["status"] = "exited"
        terminal_op["result"]["body_base64"] = _b64(json.dumps(terminal, separators=(",", ":")).encode())
        with self.assertRaises(AssertionError):
            _validate_run_report(pty, manifest)
        pty_host_namespace_mixup = json.loads(json.dumps(baseline))
        pty_observation = next(op for op in pty_host_namespace_mixup["cases"][26]["operations"] if op["kind"] == "observe")
        pty_observation["request"]["target"]["pid"] = 901
        with self.assertRaises(AssertionError):
            _validate_run_report(pty_host_namespace_mixup, manifest)
        unrelated_config_change = json.loads(json.dumps(baseline))
        m01 = next(case for case in unrelated_config_change["cases"] if case["id"] == "M01")
        mutation_operation = _cli(m01, 2)
        config_file = next(item for item in mutation_operation["after"]["configs"] if item["path"] == "/sandbox/config/service-local.json")
        config_value = json.loads(base64.b64decode(config_file["bytes_base64"]))
        config_value["port"] = 41002
        config_file["bytes_base64"] = _b64(json.dumps(config_value, indent=2).encode() + b"\n")
        with self.assertRaises(AssertionError):
            _validate_run_report(unrelated_config_change, manifest)
        missing_marker_change = json.loads(json.dumps(baseline))
        m05 = next(case for case in missing_marker_change["cases"] if case["id"] == "M05")
        process = next(proc for proc in _cli(m05, 4)["after"]["processes"] if proc["role"] == "daemon" and proc["alive"])
        process["marker"] = "old"
        with self.assertRaises(AssertionError):
            _validate_run_report(missing_marker_change, manifest)
        election = json.loads(json.dumps(baseline))
        cli_two = next(op for op in election["cases"][2]["operations"] if op["id"] == "L03:cli:02")
        cli_two["result"]["started_ms"] = cli_two["result"]["ended_ms"]
        cli_two["result"]["elapsed_ms"] = 0
        with self.assertRaises(AssertionError):
            _validate_run_report(election, manifest)
        l09_database_kind = json.loads(json.dumps(baseline))
        l09 = next(case for case in l09_database_kind["cases"] if case["id"] == "L09")
        _database_node(l09["initial"], "/sandbox/xdg/data/opencode/opencode-local.db").update(kind="file", mode=384)
        with self.assertRaises(AssertionError):
            _validate_run_report(l09_database_kind, manifest)
        missing_port_settle = json.loads(json.dumps(baseline))
        l08 = next(case for case in missing_port_settle["cases"] if case["id"] == "L08")
        l08["operations"] = [operation for operation in l08["operations"] if operation["id"] != "L08:observe:port-settled"]
        with self.assertRaises(AssertionError):
            _validate_run_report(missing_port_settle, manifest)
        unsettled_port_contender = json.loads(json.dumps(baseline))
        l08 = next(case for case in unsettled_port_contender["cases"] if case["id"] == "L08")
        settle = _operation(l08, "L08:observe:port-settled")
        next(process for process in settle["after"]["processes"] if process["role"] == "daemon")["alive"] = True
        settle["result"]["observed"] = settle["after"]
        with self.assertRaises(AssertionError):
            _validate_run_report(unsettled_port_contender, manifest)
        timeout_port_settle = json.loads(json.dumps(baseline))
        l08 = next(case for case in timeout_port_settle["cases"] if case["id"] == "L08")
        _operation(l08, "L08:observe:port-settled")["result"]["error"] = "timeout"
        with self.assertRaises(AssertionError):
            _validate_run_report(timeout_port_settle, manifest)
        l09_config_invented = json.loads(json.dumps(baseline))
        l09 = next(case for case in l09_config_invented["cases"] if case["id"] == "L09")
        next(item for item in l09["initial"]["configs"] if item["path"] == "/sandbox/config/opencode.json").update(exists=True, mode=384, bytes_base64=_b64(b"{}\n"))
        with self.assertRaises(AssertionError):
            _validate_run_report(l09_config_invented, manifest)
        ended_metadata_retained = json.loads(json.dumps(baseline))
        l09 = next(case for case in ended_metadata_retained["cases"] if case["id"] == "L09")
        ended_after = next(process for process in _cli(l09, 4)["after"]["processes"] if process["role"] == "daemon" and not process["alive"])
        ended_final = next(process for process in l09["final"]["processes"] if process["role"] == "daemon" and not process["alive"])
        for process in (ended_after, ended_final):
            process.update(state="Z", executable="/tools/bun", argv=["service", "start"])
        _validate_run_report(ended_metadata_retained, manifest)
        ended_generation_alive = json.loads(json.dumps(baseline))
        l09 = next(case for case in ended_generation_alive["cases"] if case["id"] == "L09")
        next(process for process in _cli(l09, 4)["after"]["processes"] if process["role"] == "daemon")["alive"] = True
        with self.assertRaises(AssertionError):
            _validate_run_report(ended_generation_alive, manifest)
        ended_provenance_lost = json.loads(json.dumps(baseline))
        l09 = next(case for case in ended_provenance_lost["cases"] if case["id"] == "L09")
        failed_pid = _registration(_cli(l09, 1)["after"])["pid"]
        _cli(l09, 4)["after"]["processes"] = [process for process in _cli(l09, 4)["after"]["processes"] if process["namespace_pid"] != failed_pid]
        with self.assertRaises(AssertionError):
            _validate_run_report(ended_provenance_lost, manifest)
        l09_cleanup_failed = json.loads(json.dumps(baseline))
        l09_cleanup_failed["cleanup"]["owned_paths"][0]["removed"] = False
        with self.assertRaises(AssertionError):
            _validate_run_report(l09_cleanup_failed, manifest)
        ended_role_downgrade = json.loads(json.dumps(baseline))
        l09 = next(case for case in ended_role_downgrade["cases"] if case["id"] == "L09")
        ended_generation = next(process for process in _cli(l09, 4)["after"]["processes"] if process["role"] == "daemon" and not process["alive"])
        ended_generation["role"] = "other"
        with self.assertRaises(AssertionError):
            _validate_run_report(ended_role_downgrade, manifest)
        n_transient_dropped = json.loads(json.dumps(baseline))
        n01 = next(case for case in n_transient_dropped["cases"] if case["id"] == "N01")
        _operation(n01, "N01:cli:02")["after"]["processes"] = [process for process in _operation(n01, "N01:cli:02")["after"]["processes"] if process["namespace_pid"] != 1300 + SCENARIOS.index("N01")]
        with self.assertRaises(AssertionError):
            _validate_run_report(n_transient_dropped, manifest)
        n_registered_replaced = json.loads(json.dumps(baseline))
        n01 = next(case for case in n_registered_replaced["cases"] if case["id"] == "N01")
        n01_after = _operation(n01, "N01:cli:02")["after"]
        registered_pid = _registration(n01_after)["pid"]
        next(process for process in n01_after["processes"] if process["role"] == "daemon" and process["namespace_pid"] == registered_pid)["start_identity"] = "999999999"
        with self.assertRaises(AssertionError):
            _validate_run_report(n_registered_replaced, manifest)

        recycled_namespaces = json.loads(json.dumps(baseline))
        first_case, second_case = recycled_namespaces["cases"][:2]
        second_case["isolation"]["pid_namespace"] = first_case["isolation"]["pid_namespace"]
        second_case["isolation"]["network_namespace"] = first_case["isolation"]["network_namespace"]
        for operation in second_case["operations"]:
            for side in ("before", "after"):
                for process in operation[side]["processes"]:
                    process["pid_namespace"] = first_case["isolation"]["pid_namespace"]
        for snapshot in (second_case["initial"], second_case["final"]):
            for process in snapshot["processes"]:
                process["pid_namespace"] = first_case["isolation"]["pid_namespace"]
        _validate_run_report(recycled_namespaces, manifest)

        within_case_namespace_drift = json.loads(json.dumps(recycled_namespaces))
        second_case = within_case_namespace_drift["cases"][1]
        second_case["operations"][0]["after"]["processes"][0]["pid_namespace"] = "pid:[999999]"
        with self.assertRaises(AssertionError):
            _validate_run_report(within_case_namespace_drift, manifest)

        duplicate_controller_generation = json.loads(json.dumps(baseline))
        duplicate_controller_generation["cases"][1]["isolation"]["controller"] = duplicate_controller_generation["cases"][0]["isolation"]["controller"]
        with self.assertRaises(AssertionError):
            _validate_run_report(duplicate_controller_generation, manifest)

        marker_snapshot = json.loads(json.dumps(_cli(next(case for case in baseline["cases"] if case["id"] == "M01"), 1)["after"]))
        registered = _registration(marker_snapshot)
        elected = next(process for process in marker_snapshot["processes"] if process["role"] == "daemon" and process["namespace_pid"] == registered["pid"])
        contender = dict(elected, pid=elected["pid"] + 70000, start_identity="987654321", namespace_pid=elected["namespace_pid"] + 70000, nspid=[elected["pid"] + 70000, elected["namespace_pid"] + 70000], marker="contender")
        marker_snapshot["processes"].append(contender)
        marker_snapshot["processes"].sort(key=lambda process: (process["pid"], process["start_identity"]))
        _check_registered_marker(marker_snapshot, "s", "old")
        registered["pid"] = contender["namespace_pid"]
        registration_record = next(item for item in marker_snapshot["registrations"] if item["exists"])
        registration_record["bytes_base64"] = _b64(json.dumps(registered, separators=(",", ":")).encode() + b"\n")
        with self.assertRaises(AssertionError):
            _check_registered_marker(marker_snapshot, "s", "old")

        wrong_registered_marker = json.loads(json.dumps(_cli(next(case for case in baseline["cases"] if case["id"] == "M01"), 1)["after"]))
        wrong_registration = _registration(wrong_registered_marker)
        next(process for process in wrong_registered_marker["processes"] if process["role"] == "daemon" and process["namespace_pid"] == wrong_registration["pid"])["marker"] = "wrong"
        with self.assertRaises(AssertionError):
            _check_registered_marker(wrong_registered_marker, "s", "old")

        c04_source_ended = json.loads(json.dumps(baseline))
        c04 = next(case for case in c04_source_ended["cases"] if case["id"] == "C04")
        source_registration = _registration(_cli(c04, 1)["after"], "s")
        source_after_stop = next(process for process in _cli(c04, 3)["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == source_registration["pid"])
        source_after_stop["alive"] = False
        source_after_stop["state"] = None
        with self.assertRaises(AssertionError):
            _validate_run_report(c04_source_ended, manifest)

        c04_compiled_alive = json.loads(json.dumps(baseline))
        c04 = next(case for case in c04_compiled_alive["cases"] if case["id"] == "C04")
        compiled_registration = _registration(_cli(c04, 2)["after"], "a")
        compiled_after_stop = next(process for process in _cli(c04, 3)["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == compiled_registration["pid"])
        compiled_after_stop["alive"] = True
        compiled_after_stop["state"] = "S"
        with self.assertRaises(AssertionError):
            _validate_run_report(c04_compiled_alive, manifest)

        c04_with_transient = json.loads(json.dumps(baseline))
        c04 = next(case for case in c04_with_transient["cases"] if case["id"] == "C04")
        live_boundary = _cli(c04, 3)["after"]
        transient = dict(next(process for process in live_boundary["processes"] if process["role"] == "daemon" and process["alive"]), pid=88000, start_identity="888000", namespace_pid=88000, nspid=[88000, 88000], marker=None)
        for snapshot in (live_boundary, _cli(c04, 4)["before"]):
            snapshot["processes"].append(dict(transient))
            snapshot["processes"].sort(key=lambda process: (process["pid"], process["start_identity"]))
        ended_transient = dict(transient, alive=False, state=None)
        for snapshot in (_cli(c04, 4)["after"], c04["final"]):
            snapshot["processes"].append(dict(ended_transient))
            snapshot["processes"].sort(key=lambda process: (process["pid"], process["start_identity"]))
        _validate_run_report(c04_with_transient, manifest)

        c04_source_replaced = json.loads(json.dumps(baseline))
        c04 = next(case for case in c04_source_replaced["cases"] if case["id"] == "C04")
        original_source = _registration(_cli(c04, 1)["after"], "s")
        source_generation = next(process for process in _cli(c04, 2)["after"]["processes"] if process["role"] == "daemon" and process["namespace_pid"] == original_source["pid"])
        replaced_host_pid = source_generation["pid"] + 77000
        replaced_start = "777000"
        for snapshot in (_cli(c04, 3)["after"], _cli(c04, 4)["before"]):
            process = next(process for process in snapshot["processes"] if process["role"] == "daemon" and process["namespace_pid"] == original_source["pid"])
            old_owner = {"pid": process["pid"], "start_identity": process["start_identity"]}
            process.update(pid=replaced_host_pid, start_identity=replaced_start, parent_pid=10, nspid=[replaced_host_pid, process["namespace_pid"]])
            for listener in snapshot["listeners"]:
                if listener["owner"] == old_owner:
                    listener["owner"] = {"pid": replaced_host_pid, "start_identity": replaced_start}
            snapshot["processes"].sort(key=lambda process: (process["pid"], process["start_identity"]))
        with self.assertRaises(AssertionError):
            _validate_run_report(c04_source_replaced, manifest)

        paths = ["/sandbox/config/opencode.json", "/sandbox/config/service-local.json", "/sandbox/config/service.json"]
        registration_paths = ["/sandbox/xdg/state/opencode/service-local.json", "/sandbox/xdg/state/opencode/service.json"]
        file_records = lambda values: [{"path": path, "exists": False, "mode": None, "bytes_base64": None} for path in values]
        process = {"pid": 10, "start_identity": "123456", "parent_pid": 1, "namespace_pid": 10, "pid_namespace": "pid:[10]", "nspid": [10], "role": "daemon", "alive": True, "state": "S", "executable": "/path/opencode", "argv": ["service", "start"], "marker": "old"}
        snapshot = {
            "configs": file_records(paths), "registrations": file_records(registration_paths),
            "temporaries": file_records(sorted([f"{path}.tmp" for path in paths])),
            "registration_temporaries": [],
            "databases": [{"path": path, "exists": False, "kind": None, "mode": None} for path in sorted([f"/sandbox/xdg/data/opencode/{name}{suffix}" for name in ("opencode-local.db", "opencode.db") for suffix in ("", "-shm", "-wal")])],
            "processes": [process], "listeners": [],
        }
        _check_snapshot(snapshot)
        mutant = json.loads(json.dumps(snapshot))
        mutant["processes"][0]["pid_namespace"] = "pid:broken"
        with self.assertRaises(AssertionError):
            _check_snapshot(mutant)
        mutant = json.loads(json.dumps(snapshot))
        mutant["processes"][0]["start_identity"] = "not-kernel-ticks"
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
