"""Independent public-contract checks for M0-R1-CLI-SERVICE v1.1.

These tests consume saved public reports. They never start a capture.
"""

import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unittest


CHANNELS = ("latest", "dev", "beta", "next", "local", "prod", "feature/a", "feature?a")
CURRENT = ("service.json", "service.json", "service.json", "service.json", "service-local.json", "service-prod.json", "service-feature-a.json", "service-feature-a.json")
DATABASE = ("opencode.db", "opencode.db", "opencode.db", "opencode.db", "opencode-local.db", "opencode.db", "opencode-feature-a.db", "opencode-feature-a.db")
ELIGIBLE = ("dev", "beta", "next", "prod", "feature/a", "feature?a")
CONFIG_ROOT = "/sandbox/config"
STATE_ROOT = "/sandbox/xdg/state/opencode"
DATA_ROOT = "/sandbox/xdg/data/opencode"
USAGE = b"usage: probe-cli-service.ts --preflight|--run\n"
ENV_NAMES = ["HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "PATH", "PWD", "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"]
LIMITATIONS = ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "selected_channel_migration_and_nonspawning_service_profile_only", "healthy_discovery_and_service_lifecycle_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"]
CONTROL_NAMES = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_denied", "ipv6_denied", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
EXPECTED_DEPENDENCY_COUNT = 152
EXPECTED_DEPENDENCY_DIGEST = "1aa1b9d670e2f6e51997845e3c6c7241dfdfedf3319d7ec4f0efdd0a7875c80d"


def legacy(channel):
    digest = hashlib.sha1(channel.encode("utf-8")).hexdigest()
    return "service-" + digest + ".json"


def profiles():
    return ["p%02d" % (index + 1) for index in range(8)]


def canonical_json(path):
    raw = Path(path).read_bytes()
    value = json.loads(raw)
    if raw != (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"):
        raise AssertionError("report is not canonical UTF-8 JSON with final LF")
    return value


def expect_keys(value, keys, where):
    if not isinstance(value, dict) or list(value) != keys:
        raise AssertionError("%s key order/schema mismatch" % where)


def assert_report_shell(report, mode):
    expect_keys(report, ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "cases", "cleanup", "limitations"], "report")
    if report["schema_version"] != 1 or report["task"] != "M0-R1-CLI-SERVICE" or report["mode"] != mode:
        raise AssertionError("report identity mismatch")
    if not isinstance(report["cases"], list):
        raise AssertionError("report cases must be an array")
    if report["status"] not in ("complete", "blocked", "incomplete"):
        raise AssertionError("invalid status")
    if report["limitations"] != LIMITATIONS:
        raise AssertionError("limitations mismatch")
    cleanup = report["cleanup"]
    expect_keys(cleanup, ["processes", "owned_paths", "complete"], "cleanup")
    if not isinstance(cleanup["complete"], bool):
        raise AssertionError("cleanup.complete must be boolean")
    if not isinstance(cleanup["processes"], list) or not isinstance(cleanup["owned_paths"], list):
        raise AssertionError("cleanup collections missing")
    if [item.get("pid") for item in cleanup["processes"]] != sorted(item.get("pid") for item in cleanup["processes"]):
        raise AssertionError("cleanup process ordering mismatch")
    if [item.get("path") for item in cleanup["owned_paths"]] != sorted(item.get("path") for item in cleanup["owned_paths"]):
        raise AssertionError("cleanup path ordering mismatch")
    for process in cleanup["processes"]:
        expect_keys(process, ["pid", "start_identity", "stopped"], "cleanup process")
        if not isinstance(process["pid"], int) or process["pid"] <= 0 or not isinstance(process["start_identity"], str) or not isinstance(process["stopped"], bool):
            raise AssertionError("cleanup process generation mismatch")
    for owned in cleanup["owned_paths"]:
        expect_keys(owned, ["path", "removed"], "cleanup path")
        if not os.path.isabs(owned["path"]) or not isinstance(owned["removed"], bool):
            raise AssertionError("cleanup path record mismatch")
    if report["status"] == "complete" and (any(not process["stopped"] for process in cleanup["processes"]) or any(not owned["removed"] for owned in cleanup["owned_paths"])):
        raise AssertionError("complete report contains uncleaned owned resources")
    if report["status"] == "complete" and cleanup["complete"] is not True:
        raise AssertionError("complete report must have complete cleanup")


def assert_manifest_identity(report, manifest):
    expect_keys(manifest, ["schema_version", "task", "baseline_commit", "tree", "source_manifest", "lockfile_sha256", "bun", "dependency_count", "normalized_dependency_sha256"], "manifest")
    if manifest["schema_version"] != 1 or manifest["task"] != "M0-R1-CLI-SERVICE":
        raise AssertionError("manifest identity mismatch")
    identity = report["identity"]
    expect_keys(identity, ["baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "build_profiles", "verified"], "identity")
    for key in ("baseline_commit", "tree", "source_manifest", "lockfile_sha256", "bun"):
        if identity[key] != manifest[key]:
            raise AssertionError("frozen identity mismatch: " + key)
    deps = identity["resolved_dependencies"]
    if not isinstance(deps, list) or not isinstance(manifest["dependency_count"], int) or manifest["dependency_count"] <= 0 or len(deps) != manifest["dependency_count"]:
        raise AssertionError("dependency count mismatch")
    normalized = json.dumps(deps, ensure_ascii=False, separators=(",", ":")) + "\n"
    root = identity["baseline_root"]
    normalized = normalized.replace(root, "B")
    if hashlib.sha256(normalized.encode("utf-8")).hexdigest() != manifest["normalized_dependency_sha256"]:
        raise AssertionError("normalized dependency identity mismatch")
    if identity["verified"] is not True:
        raise AssertionError("identity not verified")
    if not os.path.isabs(identity["baseline_root"]):
        raise AssertionError("baseline root must be absolute")
    if identity["tree"] and not re.fullmatch(r"[0-9a-f]{40}", identity["tree"]):
        raise AssertionError("baseline tree identity malformed")
    if not re.fullmatch(r"[0-9a-f]{64}", identity["lockfile_sha256"]):
        raise AssertionError("lockfile digest malformed")
    expect_keys(identity["source_manifest"], ["count", "sha256"], "source manifest")
    if identity["source_manifest"]["count"] != 7908 or not re.fullmatch(r"[0-9a-f]{64}", identity["source_manifest"]["sha256"]):
        raise AssertionError("source manifest identity malformed")
    expect_keys(identity["bun"], ["path", "sha256", "version"], "Bun identity")
    if not os.path.isabs(identity["bun"]["path"]) or not re.fullmatch(r"[0-9a-f]{64}", identity["bun"]["sha256"]) or not identity["bun"]["version"]:
        raise AssertionError("Bun identity malformed")
    dependency_keys = ["specifier", "from", "resolved", "realpath", "package", "version", "sha256"]
    for dependency in deps:
        expect_keys(dependency, dependency_keys, "dependency identity")
        if not all(isinstance(dependency[key], str) and dependency[key] for key in dependency_keys if key != "version"):
            raise AssertionError("dependency identity field missing")
        if dependency["version"] is None:
            if not (dependency["resolved"].startswith(identity["baseline_root"] + os.sep) and dependency["realpath"].startswith(identity["baseline_root"] + os.sep)):
                raise AssertionError("external dependency version cannot be null")
        elif not isinstance(dependency["version"], str) or not dependency["version"]:
            raise AssertionError("dependency version malformed")


def assert_frozen_dependency_manifest(manifest):
    if manifest["dependency_count"] != EXPECTED_DEPENDENCY_COUNT or manifest["normalized_dependency_sha256"] != EXPECTED_DEPENDENCY_DIGEST:
        raise AssertionError("frozen dependency manifest anchor mismatch")
        if not all(os.path.isabs(dependency[key]) for key in ("from", "resolved", "realpath")) or not re.fullmatch(r"[0-9a-f]{64}", dependency["sha256"]):
            raise AssertionError("dependency path/digest malformed")


def assert_isolation(report):
    isolation = report["isolation"]
    expect_keys(isolation, ["backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved"], "isolation")
    if isolation["home_preserved"] is not True or isolation["uid_preserved"] is not True:
        raise AssertionError("HOME/UID preservation not verified")
    if isolation["backend"] != "unshare+bwrap" or [tool.get("name") for tool in isolation["tools"]] != ["unshare", "bwrap"]:
        raise AssertionError("isolation backend/tool order mismatch")
    for tool in isolation["tools"]:
        expect_keys(tool, ["name", "path", "sha256", "version"], "isolation tool")
        if not os.path.isabs(tool["path"]) or not re.fullmatch(r"[0-9a-f]{64}", tool["sha256"]) or not tool["version"]:
            raise AssertionError("isolation tool identity malformed")
    if isolation["environment_names"] != ENV_NAMES:
        raise AssertionError("isolation environment allowlist mismatch")
    if [item.get("name") for item in isolation["controls"]] != CONTROL_NAMES or any(item.get("status") != "pass" for item in isolation["controls"]):
        raise AssertionError("isolation control evidence incomplete")
    for control in isolation["controls"]:
        expect_keys(control, ["name", "status", "evidence"], "isolation control")
        if not isinstance(control["evidence"], list) or not control["evidence"]:
            raise AssertionError("isolation control evidence missing")
    expect_keys(isolation["mounts"], ["readonly", "writable"], "mounts")
    for field in ("readonly", "writable"):
        paths = isolation["mounts"][field]
        if paths != sorted(paths) or any(not os.path.isabs(path) for path in paths):
            raise AssertionError("mount path list invalid")
    expect_keys(isolation["limits"], ["process_timeout_ms", "stdout_bytes", "stderr_bytes"], "limits")
    if isolation["limits"] != {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}:
        raise AssertionError("process capture bounds mismatch")


def expected_define_argv(channel):
    return ["--define", 'OPENCODE_VERSION:"9.8.7"', "--define", 'OPENCODE_CLI_NAME:"opencode"', "--define", 'OPENCODE_CHANNEL:"%s"' % channel, "--define", 'OPENCODE_ARTIFACT:"cli"']


def assert_profiles(identity):
    actual = identity["build_profiles"]
    if len(actual) != 8:
        raise AssertionError("expected eight build profiles")
    keys = ["id", "cli_name", "version", "channel", "artifact", "conditions", "preload", "defines", "define_argv", "bun_config", "tsconfig", "node_modules"]
    for i, profile in enumerate(actual):
        expect_keys(profile, keys, "build profile")
        channel = CHANNELS[i]
        if (profile["id"], profile["cli_name"], profile["version"], profile["channel"], profile["artifact"], profile["conditions"], profile["preload"]) != ("p%02d" % (i + 1), "opencode", "9.8.7", channel, "cli", "bun-default", ["@opentui/solid/preload"]):
            raise AssertionError("build profile value mismatch")
        if profile["define_argv"] != expected_define_argv(channel):
            raise AssertionError("build define argv mismatch")
        if profile["defines"] != [{"name": "OPENCODE_VERSION", "value": "9.8.7"}, {"name": "OPENCODE_CLI_NAME", "value": "opencode"}, {"name": "OPENCODE_CHANNEL", "value": channel}, {"name": "OPENCODE_ARTIFACT", "value": "cli"}]:
            raise AssertionError("build defines mismatch")
        root = identity.get("baseline_root", "")
        for field, filename, effective in (("bun_config", "bunfig.toml", "/sandbox/cwd/bunfig.toml"), ("tsconfig", "tsconfig.json", "/sandbox/cwd/tsconfig.json")):
            config = profile[field]
            expect_keys(config, ["source", "effective", "sha256"], "build config")
            if config["source"] != root + "/packages/cli/" + filename or config["effective"] != effective or not re.fullmatch(r"[0-9a-f]{64}", config["sha256"]):
                raise AssertionError("build config identity mismatch")
        modules = profile["node_modules"]
        expect_keys(modules, ["source", "effective", "readonly"], "node_modules mount")
        if modules != {"source": root + "/packages/cli/node_modules", "effective": "/sandbox/cwd/node_modules", "readonly": True}:
            raise AssertionError("node_modules mount mismatch")


def case_ids():
    result = []
    for p in range(1, 9):
        result.extend("A%02d-%d" % (p, row) for row in range(1, 5))
    result.extend("B%02d-%d" % (p, row) for p in range(1, 7) for row in range(1, 7))
    result.extend(["B07", "B08"])
    result.extend("C%02d-1" % p for p in range(1, 9))
    result.extend(["C09", "C10", "C11"])
    result.extend("C%02d-%d" % (p, row) for p in range(12, 18) for row in range(1, 9))
    result.extend("C%02d-%d" % (p, row) for p in range(18, 21) for row in range(1, 6))
    result.extend("D%02d-%d" % (p, row) for p in range(1, 9) for row in range(1, 3))
    result.append("D09")
    result.extend(["E01", "E02", "E03", "E04"])
    return result


def expected_config_inventory(channels, scenario_id=None):
    names = {"service.json"}
    for channel in channels:
        i = CHANNELS.index(channel)
        names.add(CURRENT[i])
        if channel in ELIGIBLE:
            names.add(legacy(channel))
    if scenario_id == "B07":
        names.add(legacy("latest"))
    if scenario_id == "B08":
        names.add(legacy("local"))
    return sorted(CONFIG_ROOT + "/" + name for name in names)


def expected_registration_inventory(channels):
    names = {"service.json"}
    for channel in channels:
        names.add(CURRENT[CHANNELS.index(channel)])
        if channel in ELIGIBLE:
            names.add(legacy(channel))
    return sorted(STATE_ROOT + "/" + name for name in names)


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def snapshot_files(snapshot, field):
    return {item["path"]: (base64.b64decode(item["bytes_base64"], validate=True) if item["exists"] else None) for item in snapshot[field]}


def assert_scenario_state(case):
    cid = case["id"]
    first = case["steps"][0]["before"]
    last = case["steps"][-1]["after"]
    before = snapshot_files(first, "configs")
    after = snapshot_files(last, "configs")
    if cid.startswith("A"):
        i = int(cid[1:3]) - 1
        current = CONFIG_ROOT + "/" + CURRENT[i]
        row = int(cid[-1])
        if row in (1, 3, 4) and before[current] is not None:
            raise AssertionError("A expected initially absent configuration")
        if row == 2 and before[current] != canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}}):
            raise AssertionError("A fixture bytes mismatch")
        if row in (1, 4) and after[current] is not None:
            raise AssertionError("A unexpected configuration write")
        if row == 2 and after[current] != before[current]:
            raise AssertionError("A getter changed configuration")
        if row == 3:
            secret = base64.b64decode(case["steps"][2]["stdout_base64"], validate=True).decode().rstrip("\n")
            if after[current] != canonical({"hostname": "written.example.test", "password": secret}):
                raise AssertionError("A generated password persistence/order mismatch")
        return
    if cid.startswith("B"):
        channel = "latest" if cid == "B07" else "local" if cid == "B08" else ELIGIBLE[int(cid[1:3]) - 1]
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = CONFIG_ROOT + "/" + legacy(channel)
        row = 0 if cid in ("B07", "B08") else int(cid[-1])
        if before[source] is None:
            raise AssertionError("B legacy seed missing")
        if after[source] != before[source]:
            raise AssertionError("B migration modified its source")
        expected_legacy = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
        expected_bad = b"{\n"
        if row in (1, 6):
            retained_unknown = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}, "unknown": "retained-on-disk"})
            expected_current = expected_legacy if row == 1 else retained_unknown
            if before[source] != expected_current or after[current] != expected_current:
                raise AssertionError("B valid legacy copy mismatch")
        elif row == 2:
            if after[current] != canonical({"hostname": "current.example.test"}):
                raise AssertionError("B current config precedence mismatch")
        elif row == 3 or row == 4 or row == 0:
            if after[current] is not None:
                raise AssertionError("B invalid/ineligible legacy unexpectedly copied")
        elif row == 5:
            if before[current] != expected_bad or after[current] != expected_bad:
                raise AssertionError("B corrupt current file was not preserved")
        return
    if cid.startswith("D"):
        if before != after:
            raise AssertionError("D stop modified configuration inventory")


def json_with_keys(pairs):
    return (json.dumps(dict(pairs), ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def registration(identifier, pid, version="9.8.7"):
    fields = [("id", identifier)]
    if version is not None:
        fields.append(("version", version))
    fields.extend([("url", "http://127.0.0.1:9"), ("pid", pid), ("password", "service-fixture-secret")])
    return json_with_keys(fields)


def scenario_states(case):
    cid = case["id"]
    config = {path: None for path in snapshot_files(case["steps"][0]["before"], "configs")}
    regs = {path: None for path in snapshot_files(case["steps"][0]["before"], "registrations")}
    channels = [CHANNELS[profiles().index(step["profile_id"])] for step in case["steps"]]
    if cid.startswith("A"):
        index = int(cid[1:3]) - 1
        current = CONFIG_ROOT + "/" + CURRENT[index]
        if int(cid[-1]) == 2:
            config[current] = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
    elif cid.startswith("B"):
        channel = channels[0]
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = CONFIG_ROOT + "/" + legacy(channel)
        row = 0 if cid in ("B07", "B08") else int(cid[-1])
        full = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
        if row == 1:
            config[source] = full
        elif row == 2:
            config[source] = full
            config[current] = canonical({"hostname": "current.example.test"})
        elif row == 3:
            config[source] = b"{\n"
        elif row == 4:
            invalid = {"hostname": "127.0.0.2", "port": 0, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}}
            config[source] = canonical(invalid)
        elif row == 5:
            config[source] = full
            config[current] = b"{\n"
        elif row == 6:
            config[source] = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}, "unknown": "retained-on-disk"})
        elif row == 0:
            config[source] = full
    elif cid.startswith("C"):
        n = int(cid[1:3])
        channel = channels[0]
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = STATE_ROOT + "/" + legacy(channel)
        att = case["steps"][0]["pid_attestation"]
        pid = att["fixture"]["namespace_pid"] if att else 0
        if n == 9:
            regs[current] = b"{\n"
        elif n in (10, 11):
            regs[current] = registration("fixture-h", 0 if n == 10 else pid)
        elif 12 <= n <= 17:
            group = n - 12
            row = int(cid.split("-")[1])
            versions = ["9.8.7", None, "7.0.0", "0.0.0-%s-123" % channel, "0.0.0-%s-123.4" % channel, "0.0.0-%s-123x" % channel, "0.0.0-%s-123.4.5" % channel, "0.0.0-%s-" % channel]
            regs[source] = registration("fixture-h", pid, versions[row - 1])
        elif 18 <= n <= 20:
            row = int(cid.split("-")[1])
            shared = STATE_ROOT + "/service.json"
            regs[shared] = registration("fixture-j", pid)
            if row == 1:
                pass
            elif row in (2, 3):
                version = "9.8.7" if row == 2 else "7.0.0"
                regs[source] = registration("fixture-h", pid, version)
            elif row == 4:
                regs[source] = registration("fixture-h", pid)
                regs[current] = b"{\n"
            else:
                regs[source] = registration("fixture-h", pid)
                regs[current] = registration("fixture-k", pid, "7.0.0")
    elif cid.startswith("D"):
        n = int(cid[1:3])
        channel = channels[0]
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        if n <= 8 and int(cid[-1]) == 2:
            regs[current] = b"{\n"
        elif n == 9:
            regs[current] = registration("fixture-h", 0)
    elif cid.startswith("E"):
        if cid == "E01":
            pass
        elif cid == "E02":
            pass
    return config, regs


def mutate_case_state(case, step_index, config, regs):
    cid = case["id"]
    channels = [CHANNELS[profiles().index(step["profile_id"])] for step in case["steps"]]
    if cid.startswith("A"):
        index = int(cid[1:3]) - 1
        current = CONFIG_ROOT + "/" + CURRENT[index]
        row = int(cid[-1])
        if row == 3 and step_index == 0:
            config[current] = canonical({"hostname": "written.example.test"})
        if row == 3 and step_index == 2:
            secret = base64.b64decode(case["steps"][2]["stdout_base64"], validate=True).decode().rstrip("\n")
            config[current] = canonical({"hostname": "written.example.test", "password": secret})
    elif cid.startswith("B"):
        channel = channels[0]
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = CONFIG_ROOT + "/" + legacy(channel)
        row = 0 if cid in ("B07", "B08") else int(cid[-1])
        if row in (1, 6):
            config[current] = config[source]
    elif cid.startswith("C"):
        n = int(cid[1:3])
        channel = channels[0]
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = STATE_ROOT + "/" + legacy(channel)
        if 12 <= n <= 17:
            row = int(cid.split("-")[1])
            if row in (1, 4, 5):
                regs[current] = regs[source]
        elif 18 <= n <= 20:
            row = int(cid.split("-")[1])
            shared = STATE_ROOT + "/service.json"
            if row == 1:
                regs[current] = regs[shared]
            elif row == 2:
                regs[current] = regs[source]
            elif row == 3:
                regs[current] = regs[shared]
    elif cid.startswith("E"):
        setters = {"E01": {0: ("service.json", "first.example.test"), 2: ("service.json", "second.example.test")}, "E02": {0: ("service-feature-a.json", "collision.example.test")}, "E03": {0: ("service-prod.json", "prod.example.test")}}
        if step_index in setters.get(cid, {}):
            filename, hostname = setters[cid][step_index]
            config[CONFIG_ROOT + "/" + filename] = canonical({"hostname": hostname})
        if cid == "E04" and step_index == 0:
            secret = base64.b64decode(case["steps"][0]["stdout_base64"], validate=True).decode().rstrip("\n")
            config[CONFIG_ROOT + "/service.json"] = canonical({"password": secret})


def assert_outputs(case):
    cid = case["id"]
    outputs = [base64.b64decode(step["stdout_base64"], validate=True) for step in case["steps"]]
    empty = b""
    obj = b"{}\n"
    if cid.startswith("A"):
        row = int(cid[-1])
        if row == 1:
            expected = [obj]
        elif row == 2:
            expected = [canonical({"hostname": "127.0.0.2", "port": 4098, "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})]
        elif row == 3:
            self_values = outputs
            if self_values[0:2] != [empty, b"written.example.test\n"]:
                raise AssertionError("A row-three set/get output mismatch")
            if not re.fullmatch(rb"[A-Za-z0-9_-]{43}\n", self_values[2]) or self_values[3] != self_values[2]:
                raise AssertionError("A generated password shape/stability mismatch")
            if self_values[4] != canonical({"hostname": "written.example.test"}):
                raise AssertionError("A password redaction output mismatch")
            return
        else:
            i = int(cid[1:3]) - 1
            expected = [(DATA_ROOT + "/" + DATABASE[i] + "\n").encode()]
        if outputs != expected:
            raise AssertionError("A scenario stdout mismatch")
        return
    if cid.startswith("B"):
        row = 0 if cid in ("B07", "B08") else int(cid[-1])
        expected = [canonical({"hostname": "127.0.0.2", "port": 4098, "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})] if row in (1, 6) else [canonical({"hostname": "current.example.test"})] if row == 2 else [obj]
        if outputs != expected:
            raise AssertionError("B migration stdout mismatch")
        return
    if cid.startswith("C"):
        if outputs != [b"stopped\n"]:
            raise AssertionError("C status output mismatch")
        return
    if cid.startswith("D"):
        if outputs != [empty]:
            raise AssertionError("D stop output mismatch")
        return
    if cid == "E01":
        expected = [empty, b"first.example.test\n", empty, b"second.example.test\n"]
    elif cid == "E02":
        expected = [empty, b"collision.example.test\n", b"\n"]
    elif cid == "E03":
        expected = [empty, b"\n", b"\n"]
    else:
        if outputs[0] != outputs[1] or not re.fullmatch(rb"[A-Za-z0-9_-]{43}\n", outputs[0]):
            raise AssertionError("E password secret shape/stability mismatch")
        if outputs[2:] != [obj, outputs[0]]:
            raise AssertionError("E password shared-channel/redaction mismatch")
        return
    if outputs != expected:
        raise AssertionError("E shared configuration output mismatch")


def expected_argv(case_id):
    if case_id.startswith("A"):
        row = int(case_id[-1])
        if row in (1, 2):
            return [["service", "get"]]
        if row == 3:
            return [["service", "set", "hostname", "written.example.test"], ["service", "get", "hostname"], ["service", "get", "password"], ["service", "get", "password"], ["service", "get"]]
        return [["debug", "paths", "db"]]
    if case_id.startswith("B"):
        return [["service", "get"]]
    if case_id.startswith("C"):
        return [["service", "status"]]
    if case_id.startswith("D"):
        return [["service", "stop"]]
    return {
        "E01": [["service", "set", "hostname", "first.example.test"], ["service", "get", "hostname"], ["service", "set", "hostname", "second.example.test"], ["service", "get", "hostname"]],
        "E02": [["service", "set", "hostname", "collision.example.test"], ["service", "get", "hostname"], ["service", "get", "hostname"]],
        "E03": [["service", "set", "hostname", "prod.example.test"], ["service", "get", "hostname"], ["service", "get", "hostname"]],
        "E04": [["service", "get", "password"], ["service", "get", "password"], ["service", "get"], ["service", "get", "password"]],
    }[case_id]


def expected_profiles(case_id):
    if case_id.startswith("A"):
        return ["p%02d" % int(case_id[1:3])] * len(expected_argv(case_id))
    if case_id.startswith("B"):
        if case_id == "B07":
            return ["p01"]
        if case_id == "B08":
            return ["p05"]
        return ["p%02d" % (int(case_id[1:3]) + 1 if int(case_id[1:3]) <= 3 else int(case_id[1:3]) + 2)]
    if case_id.startswith("C"):
        n = int(case_id[1:3])
        profile = n if n <= 8 else 5 if n <= 11 else (n - 10 if n <= 14 else n - 9 if n <= 17 else n - 12)
        return ["p%02d" % profile]
    if case_id.startswith("D"):
        n = int(case_id[1:3])
        return ["p05" if n == 9 else "p%02d" % n]
    return {"E01": ["p01", "p02", "p03", "p04"], "E02": ["p07", "p08", "p06"], "E03": ["p06", "p05", "p01"], "E04": ["p03", "p02", "p04", "p01"]}[case_id]


def assert_snapshot(snapshot, expected_configs, expected_regs):
    expect_keys(snapshot, ["configs", "registrations", "temporaries", "database_file_exists"], "snapshot")
    if snapshot["database_file_exists"] is not False:
        raise AssertionError("database unexpectedly present")
    for field, expected in (("configs", expected_configs), ("registrations", expected_regs)):
        records = snapshot[field]
        paths = [item.get("path") for item in records]
        if paths != expected:
            raise AssertionError("%s inventory paths mismatch" % field)
        for item in records:
            expect_keys(item, ["path", "exists", "mode", "bytes_base64"], "snapshot item")
            if item["exists"]:
                if item["mode"] != 384 or not isinstance(item["bytes_base64"], str):
                    raise AssertionError("existing fixture mode/bytes mismatch")
            elif item["mode"] is not None or item["bytes_base64"] is not None:
                raise AssertionError("absent snapshot entry has content")
    temporary_paths = sorted(path + ".tmp" for path in expected_configs)
    temporary = snapshot["temporaries"]
    if [item.get("path") for item in temporary] != temporary_paths:
        raise AssertionError("temporary inventory mismatch")
    for item in temporary:
        expect_keys(item, ["path", "exists", "mode", "bytes_base64"], "temporary item")
        if item["exists"]:
            raise AssertionError("temporary file exists at observation boundary")


def assert_pid_attestation(attestation):
    if attestation is None:
        return
    expect_keys(attestation, ["role", "controller", "lineage", "fixture", "before", "after"], "PID attestation")
    if attestation["role"] != "namespace-wrapper" or not attestation["lineage"]:
        raise AssertionError("PID ownership role/lineage mismatch")
    expect_keys(attestation["controller"], ["pid", "start_identity"], "PID controller")
    if not isinstance(attestation["controller"]["pid"], int) or attestation["controller"]["pid"] <= 0 or not re.fullmatch(r"[0-9]+", attestation["controller"]["start_identity"]):
        raise AssertionError("PID controller generation invalid")
    fixture = attestation["fixture"]
    expect_keys(fixture, ["host_pid", "start_identity", "namespace_pid", "pid_namespace", "nspid"], "PID fixture")
    if fixture["namespace_pid"] <= 0 or fixture["host_pid"] <= 0 or not re.fullmatch(r"pid:\[[0-9]+\]", fixture["pid_namespace"]):
        raise AssertionError("PID fixture identity invalid")
    if not fixture["nspid"] or any(not isinstance(pid, int) or pid <= 0 for pid in fixture["nspid"]):
        raise AssertionError("PID namespace lineage invalid")
    if fixture["nspid"][0] != fixture["host_pid"] or fixture["nspid"][-1] != fixture["namespace_pid"]:
        raise AssertionError("PID namespace endpoints mismatch")
    previous = attestation["controller"]["pid"]
    for link in attestation["lineage"]:
        expect_keys(link, ["pid", "start_identity", "parent_pid"], "PID lineage link")
        if link["parent_pid"] != previous or link["pid"] <= 0 or not re.fullmatch(r"[0-9]+", link["start_identity"]):
            raise AssertionError("PID ownership lineage mismatch")
        previous = link["pid"]
    if previous != fixture["host_pid"] or not re.fullmatch(r"[0-9]+", fixture["start_identity"]):
        raise AssertionError("PID fixture generation mismatch")
    if attestation["lineage"][-1]["start_identity"] != fixture["start_identity"]:
        raise AssertionError("final lineage generation differs from fixture generation")
    for boundary in (attestation["before"], attestation["after"]):
        expect_keys(boundary, ["alive", "start_identity", "pid_namespace", "nspid"], "PID boundary")
        if boundary["alive"] is not True or boundary["start_identity"] != fixture["start_identity"] or boundary["pid_namespace"] != fixture["pid_namespace"] or boundary["nspid"] != fixture["nspid"]:
            raise AssertionError("PID attestation boundary mismatch")


def assert_attestation_presence(attestation, has_valid_seed):
    if has_valid_seed != (attestation is not None):
        raise AssertionError("PID attestation presence does not match valid registration seeds")


def assert_modeled_step(case):
    config, regs = scenario_states(case)
    step = case["steps"][0]
    if snapshot_files(step["before"], "configs") != config or snapshot_files(step["before"], "registrations") != regs:
        raise AssertionError("synthetic scenario seed does not match public fixture")
    mutate_case_state(case, 0, config, regs)
    if snapshot_files(step["after"], "configs") != config or snapshot_files(step["after"], "registrations") != regs:
        raise AssertionError("synthetic scenario result does not match public behavior")


def assert_modeled_case(case):
    config, regs = scenario_states(case)
    for index, step in enumerate(case["steps"]):
        if snapshot_files(step["before"], "configs") != config or snapshot_files(step["before"], "registrations") != regs:
            raise AssertionError("synthetic scenario boundary mismatch")
        mutate_case_state(case, index, config, regs)
        if snapshot_files(step["after"], "configs") != config or snapshot_files(step["after"], "registrations") != regs:
            raise AssertionError("synthetic scenario state transition mismatch")


def synthetic_snapshot(config_paths, registration_paths):
    def records(paths):
        return [{"path": path, "exists": False, "mode": None, "bytes_base64": None} for path in paths]
    return {"configs": records(config_paths), "registrations": records(registration_paths), "temporaries": records([path + ".tmp" for path in config_paths]), "database_file_exists": False}


def snapshot_from_states(template, config, regs):
    result = copy.deepcopy(template)
    for field, state in (("configs", config), ("registrations", regs)):
        result[field] = [{"path": path, "exists": value is not None, "mode": 384 if value is not None else None, "bytes_base64": base64.b64encode(value).decode("ascii") if value is not None else None} for path, value in state.items()]
    return result


def synthetic_attestation():
    return {"role": "namespace-wrapper", "controller": {"pid": 101, "start_identity": "120"}, "lineage": [{"pid": 102, "start_identity": "123", "parent_pid": 101}], "fixture": {"host_pid": 102, "start_identity": "123", "namespace_pid": 202, "pid_namespace": "pid:[4026533000]", "nspid": [102, 202]}, "before": {"alive": True, "start_identity": "123", "pid_namespace": "pid:[4026533000]", "nspid": [102, 202]}, "after": {"alive": True, "start_identity": "123", "pid_namespace": "pid:[4026533000]", "nspid": [102, 202]}}


def literal_attestation(index):
    host = 20000 + index
    namespace = 30000 + index
    generation = str(50000 + index)
    pidns = "pid:[4026533000]"
    nspid = [host, namespace]
    return {"role": "namespace-wrapper", "controller": {"pid": 101, "start_identity": "120"}, "lineage": [{"pid": host, "start_identity": generation, "parent_pid": 101}], "fixture": {"host_pid": host, "start_identity": generation, "namespace_pid": namespace, "pid_namespace": pidns, "nspid": nspid}, "before": {"alive": True, "start_identity": generation, "pid_namespace": pidns, "nspid": nspid}, "after": {"alive": True, "start_identity": generation, "pid_namespace": pidns, "nspid": nspid}}


def literal_output(case_id, row, step_index):
    safe_f = canonical({"hostname": "127.0.0.2", "port": 4098, "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
    if case_id.startswith("A"):
        if row == 1:
            return b"{}\n"
        if row == 2:
            return safe_f
        if row == 3:
            return [b"", b"written.example.test\n", b"R" * 43 + b"\n", b"R" * 43 + b"\n", canonical({"hostname": "written.example.test"})][step_index]
        index = int(case_id[1:3]) - 1
        return (DATA_ROOT + "/" + DATABASE[index] + "\n").encode()
    if case_id.startswith("B"):
        return safe_f if row in (1, 6) else canonical({"hostname": "current.example.test"}) if row == 2 else b"{}\n"
    if case_id.startswith("C"):
        return b"stopped\n"
    if case_id.startswith("D"):
        return b""
    return {"E01": [b"", b"first.example.test\n", b"", b"second.example.test\n"], "E02": [b"", b"collision.example.test\n", b"\n"], "E03": [b"", b"\n", b"\n"], "E04": [b"R" * 43 + b"\n", b"R" * 43 + b"\n", b"{}\n", b"R" * 43 + b"\n"]}[case_id][step_index]


def literal_seed(case_id, config, regs, channel, pid):
    if case_id.startswith("A"):
        if int(case_id[-1]) == 2:
            config[CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]] = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
    elif case_id.startswith("B"):
        row = 0 if case_id in ("B07", "B08") else int(case_id[-1])
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = CONFIG_ROOT + "/" + legacy(channel)
        full = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
        if row in (1, 2):
            config[source] = full
        if row == 2:
            config[current] = canonical({"hostname": "current.example.test"})
        if row == 3:
            config[source] = b"{\n"
        if row == 4:
            config[source] = canonical({"hostname": "127.0.0.2", "port": 0, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
        if row == 5:
            config[source] = full
            config[current] = b"{\n"
        if row == 6:
            config[source] = canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}, "unknown": "retained-on-disk"})
        if row == 0:
            config[source] = full
    elif case_id.startswith("C"):
        number = int(case_id[1:3])
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = STATE_ROOT + "/" + legacy(channel)
        if number == 9:
            regs[current] = b"{\n"
        elif number in (10, 11):
            regs[current] = registration("fixture-h", 0 if number == 10 else pid)
        elif 12 <= number <= 17:
            row = int(case_id.split("-")[1])
            version = ("9.8.7", None, "7.0.0", "0.0.0-%s-123" % channel, "0.0.0-%s-123.4" % channel, "0.0.0-%s-123x" % channel, "0.0.0-%s-123.4.5" % channel, "0.0.0-%s-" % channel)[row - 1]
            regs[source] = registration("fixture-h", pid, version)
        elif 18 <= number <= 20:
            row = int(case_id.split("-")[1])
            regs[STATE_ROOT + "/service.json"] = registration("fixture-j", pid)
            if row in (2, 3, 4, 5):
                regs[source] = registration("fixture-h", pid, "7.0.0" if row == 3 else "9.8.7")
            if row == 4:
                regs[current] = b"{\n"
            if row == 5:
                regs[current] = registration("fixture-k", pid, "7.0.0")
    elif case_id.startswith("D"):
        number = int(case_id[1:3])
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        if number <= 8 and int(case_id[-1]) == 2:
            regs[current] = b"{\n"
        if number == 9:
            regs[current] = registration("fixture-h", 0)


def literal_transition(case_id, row, step_index, config, regs, channel, outputs):
    if case_id.startswith("A") and row == 3:
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        if step_index == 0:
            config[current] = canonical({"hostname": "written.example.test"})
        if step_index == 2:
            config[current] = canonical({"hostname": "written.example.test", "password": "R" * 43})
    if case_id.startswith("B"):
        current = CONFIG_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = CONFIG_ROOT + "/" + legacy(channel)
        if row in (1, 6):
            config[current] = config[source]
    if case_id.startswith("C"):
        number = int(case_id[1:3])
        current = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
        source = STATE_ROOT + "/" + legacy(channel)
        row_number = int(case_id.split("-")[1]) if "-" in case_id else 0
        if 12 <= number <= 17 and row_number in (1, 4, 5):
            regs[current] = regs[source]
        if 18 <= number <= 20:
            selected = {1: regs[STATE_ROOT + "/service.json"], 2: regs[source], 3: regs[STATE_ROOT + "/service.json"]}.get(row_number)
            if selected is not None:
                regs[current] = selected
    if case_id.startswith("E"):
        set_values = {"E01": {0: ("service.json", "first.example.test"), 2: ("service.json", "second.example.test")}, "E02": {0: ("service-feature-a.json", "collision.example.test")}, "E03": {0: ("service-prod.json", "prod.example.test")}}
        if step_index in set_values.get(case_id, {}):
            filename, hostname = set_values[case_id][step_index]
            config[CONFIG_ROOT + "/" + filename] = canonical({"hostname": hostname})
        if case_id == "E04" and step_index == 0:
            config[CONFIG_ROOT + "/service.json"] = canonical({"password": "R" * 43})


def literal_build_profiles(root):
    result = []
    for index, channel in enumerate(CHANNELS, 1):
        defines = [{"name": "OPENCODE_VERSION", "value": "9.8.7"}, {"name": "OPENCODE_CLI_NAME", "value": "opencode"}, {"name": "OPENCODE_CHANNEL", "value": channel}, {"name": "OPENCODE_ARTIFACT", "value": "cli"}]
        result.append({"id": "p%02d" % index, "cli_name": "opencode", "version": "9.8.7", "channel": channel, "artifact": "cli", "conditions": "bun-default", "preload": ["@opentui/solid/preload"], "defines": defines, "define_argv": expected_define_argv(channel), "bun_config": {"source": root + "/packages/cli/bunfig.toml", "effective": "/sandbox/cwd/bunfig.toml", "sha256": "1" * 64}, "tsconfig": {"source": root + "/packages/cli/tsconfig.json", "effective": "/sandbox/cwd/tsconfig.json", "sha256": "2" * 64}, "node_modules": {"source": root + "/packages/cli/node_modules", "effective": "/sandbox/cwd/node_modules", "readonly": True}})
    return result


def literal_complete_report():
    root = "/sandbox/literal-baseline"
    bun = {"path": "/usr/bin/bun", "sha256": "c" * 64, "version": "1.4.2"}
    dependency = {"specifier": "pkg", "from": root + "/packages/cli", "resolved": root + "/node_modules/pkg/index.js", "realpath": root + "/node_modules/pkg/index.js", "package": "pkg", "version": "1.0.0", "sha256": "a" * 64}
    source_manifest = {"count": 7908, "sha256": "b" * 64}
    profile_list = literal_build_profiles(root)
    identity = {"baseline_commit": "commit", "baseline_root": root, "tree": "d" * 40, "source_manifest": source_manifest, "lockfile_sha256": "e" * 64, "bun": bun, "resolved_dependencies": [dependency], "build_profiles": profile_list, "verified": True}
    controls = [{"name": name, "status": "pass", "evidence": ["synthetic public fixture"]} for name in CONTROL_NAMES]
    isolation = {"backend": "unshare+bwrap", "tools": [{"name": "unshare", "path": "/usr/bin/unshare", "sha256": "1" * 64, "version": "2.41.5"}, {"name": "bwrap", "path": "/usr/bin/bwrap", "sha256": "2" * 64, "version": "0.12.0"}], "controls": controls, "environment_names": ENV_NAMES, "mounts": {"readonly": ["/sandbox/baseline", "/sandbox/cwd"], "writable": ["/sandbox/state"]}, "limits": {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}, "home_preserved": True, "uid_preserved": True}
    cases = []
    cleanup_processes = []
    for case_index, case_id in enumerate(case_ids(), 1):
        step_profiles = expected_profiles(case_id)
        channels = [CHANNELS[profiles().index(profile)] for profile in step_profiles]
        config = {path: None for path in expected_config_inventory(channels, case_id)}
        regs = {path: None for path in expected_registration_inventory(channels)}
        is_valid_pid_fixture = case_id == "C11" or case_id.startswith(("C12-", "C13-", "C14-", "C15-", "C16-", "C17-", "C18-", "C19-", "C20-"))
        attestation = literal_attestation(case_index) if is_valid_pid_fixture else None
        namespace_pid = attestation["fixture"]["namespace_pid"] if attestation else 0
        literal_seed(case_id, config, regs, channels[0], namespace_pid)
        if attestation:
            fixture = attestation["fixture"]
            cleanup_processes.append({"pid": fixture["host_pid"], "start_identity": fixture["start_identity"], "stopped": True})
        argv_list = expected_argv(case_id)
        steps = []
        for step_index, (profile_id, argv) in enumerate(zip(step_profiles, argv_list)):
            before = snapshot_from_states(synthetic_snapshot(list(config), list(regs)), config, regs)
            output = literal_output(case_id, int(case_id[-1]) if case_id[-1].isdigit() else 0, step_index)
            literal_transition(case_id, int(case_id[-1]) if case_id[-1].isdigit() else 0, step_index, config, regs, channels[0], output)
            after = snapshot_from_states(synthetic_snapshot(list(config), list(regs)), config, regs)
            steps.append({"id": case_id + ":" + str(step_index + 1), "profile_id": profile_id, "define_argv": expected_define_argv(CHANNELS[profiles().index(profile_id)]), "argv": argv, "environment_names": ENV_NAMES, "qualification": "unproven", "pid_attestation": attestation, "before": before, "stdout_base64": base64.b64encode(output).decode("ascii"), "stderr_base64": "", "exit_code": 0, "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 1, "after": after})
        union = sorted(set(step_profiles), key=profiles().index)
        cases.append({"id": case_id, "fixture": case_id, "profile_ids": union, "environment_delta": {}, "steps": steps})
    cleanup = {"processes": sorted(cleanup_processes, key=lambda item: item["pid"]), "owned_paths": [], "complete": True}
    return {"schema_version": 1, "task": "M0-R1-CLI-SERVICE", "mode": "run", "status": "complete", "failure_code": None, "identity": identity, "isolation": isolation, "cases": cases, "cleanup": cleanup, "limitations": LIMITATIONS}


def assert_run_matrix(report):
    cases = report["cases"]
    if [case.get("id") for case in cases] != case_ids():
        raise AssertionError("ordered scenario matrix mismatch")
    child_total = 0
    for case in cases:
        expect_keys(case, ["id", "fixture", "profile_ids", "environment_delta", "steps"], "scenario")
        if case["fixture"] != case["id"] or case["environment_delta"] != {}:
            raise AssertionError("scenario fixture/environment mismatch")
        if not isinstance(case["steps"], list):
            raise AssertionError("scenario steps missing")
        exact_argv = expected_argv(case["id"])
        exact_profiles = expected_profiles(case["id"])
        if len(case["steps"]) != len(exact_argv):
            raise AssertionError("scenario child count mismatch: " + case["id"])
        child_total += len(case["steps"])
        actual_profile_ids = list(dict.fromkeys(step.get("profile_id") for step in case["steps"]))
        actual_profile_ids.sort(key=profiles().index)
        if case["profile_ids"] != actual_profile_ids:
            raise AssertionError("scenario profile union mismatch")
        if case["id"] in ("E01", "E02", "E03", "E04"):
            expected = {"E01": ["p01", "p02", "p03", "p04"], "E02": ["p07", "p08", "p06"], "E03": ["p06", "p05", "p01"], "E04": ["p03", "p02", "p04", "p01"]}[case["id"]]
            if [step["profile_id"] for step in case["steps"]] != expected:
                raise AssertionError("shared-profile scenario sequence mismatch")
        channels = [CHANNELS[profiles().index(pid)] for pid in case["profile_ids"]]
        config_paths = expected_config_inventory(channels, case["id"])
        registration_paths = expected_registration_inventory(channels)
        config_state, registration_state = scenario_states(case)
        valid_seed = case["id"] == "C11" or case["id"].startswith(("C12-", "C13-", "C14-", "C15-", "C16-", "C17-", "C18-", "C19-", "C20-"))
        fixture_pid = None
        for n, step in enumerate(case["steps"], 1):
            expect_keys(step, ["id", "profile_id", "define_argv", "argv", "environment_names", "qualification", "pid_attestation", "before", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "after"], "step")
            if step["id"] != case["id"] + ":" + str(n):
                raise AssertionError("step ID mismatch")
            if step["argv"] != exact_argv[n - 1]:
                raise AssertionError("public CLI argv mismatch")
            if step["profile_id"] != exact_profiles[n - 1]:
                raise AssertionError("scenario profile association mismatch")
            profile_index = profiles().index(step["profile_id"])
            if step["define_argv"] != expected_define_argv(CHANNELS[profile_index]):
                raise AssertionError("step/profile define argv mismatch")
            if step["environment_names"] != ENV_NAMES:
                raise AssertionError("environment name allowlist mismatch")
            if step["qualification"] != "unproven":
                raise AssertionError("qualification must remain unproven")
            assert_pid_attestation(step["pid_attestation"])
            assert_attestation_presence(step["pid_attestation"], valid_seed)
            if step["pid_attestation"] is not None:
                fixture_pid = step["pid_attestation"]["fixture"]
            if step["exit_code"] != 0 or step["signal"] is not None or step["timed_out"] or step["output_limited"]:
                raise AssertionError("child outcome mismatch")
            if not isinstance(step["elapsed_ms"], int) or step["elapsed_ms"] < 0:
                raise AssertionError("elapsed time invalid")
            stdout = base64.b64decode(step["stdout_base64"], validate=True)
            stderr = base64.b64decode(step["stderr_base64"], validate=True)
            if stderr:
                raise AssertionError("child stderr must be empty")
            if n > 1 and step["before"] != case["steps"][n - 2]["after"]:
                raise AssertionError("scenario snapshots are not continuous")
            assert_snapshot(step["before"], config_paths, registration_paths)
            assert_snapshot(step["after"], config_paths, registration_paths)
            if snapshot_files(step["before"], "configs") != config_state or snapshot_files(step["before"], "registrations") != registration_state:
                raise AssertionError("scenario seeded/current snapshot bytes mismatch")
            mutate_case_state(case, n - 1, config_state, registration_state)
            if snapshot_files(step["after"], "configs") != config_state or snapshot_files(step["after"], "registrations") != registration_state:
                raise AssertionError("scenario post-step snapshot bytes mismatch")
            if step["after"]["database_file_exists"] is not False:
                raise AssertionError("database file exists")
        assert_outputs(case)
        assert_scenario_state(case)
        if fixture_pid is not None:
            matching = [p for p in report["cleanup"]["processes"] if p["pid"] == fixture_pid["host_pid"] and p["start_identity"] == fixture_pid["start_identity"] and p["stopped"] is True]
            if not matching:
                raise AssertionError("fixture PID generation missing from completed cleanup")
    if child_total != 207:
        raise AssertionError("CLI child count mismatch")


class PublicContractTests(unittest.TestCase):
    def test_independent_full_matrix_positive(self):
        report = literal_complete_report()
        dependency = report["identity"]["resolved_dependencies"]
        normalized = json.dumps(dependency, ensure_ascii=False, separators=(",", ":")).replace(report["identity"]["baseline_root"], "B") + "\n"
        manifest = {"schema_version": 1, "task": "M0-R1-CLI-SERVICE", "baseline_commit": report["identity"]["baseline_commit"], "tree": report["identity"]["tree"], "source_manifest": report["identity"]["source_manifest"], "lockfile_sha256": report["identity"]["lockfile_sha256"], "bun": report["identity"]["bun"], "dependency_count": len(dependency), "normalized_dependency_sha256": hashlib.sha256(normalized.encode()).hexdigest()}
        assert_report_shell(report, "run")
        assert_manifest_identity(report, manifest)
        assert_profiles(report["identity"])
        assert_isolation(report)
        assert_run_matrix(report)

        bad = copy.deepcopy(report)
        bad["cleanup"]["processes"][0]["stopped"] = False
        with self.assertRaises(AssertionError):
            assert_report_shell(bad, "run")
        bad = copy.deepcopy(report)
        bad["cleanup"]["owned_paths"] = [{"path": "/sandbox/owned", "removed": False}]
        with self.assertRaises(AssertionError):
            assert_report_shell(bad, "run")

        def reject_matrix(mutated):
            with self.assertRaises(AssertionError):
                assert_run_matrix(mutated)

        bad = copy.deepcopy(report)
        a01_row2 = next(case for case in bad["cases"] if case["id"] == "A01-2")
        service_config = next(item for item in a01_row2["steps"][0]["before"]["configs"] if item["path"] == CONFIG_ROOT + "/service.json")
        service_config["mode"] = "0600"
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        b06 = next(case for case in bad["cases"] if case["id"] == "B06-6")
        copied = next(item for item in b06["steps"][0]["after"]["configs"] if item["path"] == CONFIG_ROOT + "/service-feature-a.json")
        copied["bytes_base64"] = base64.b64encode(canonical({"hostname": "127.0.0.2", "port": 4098, "password": "m0r1-fixture-password", "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})).decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        b07 = next(case for case in bad["cases"] if case["id"] == "B07")
        b07["steps"][0]["before"]["configs"] = [item for item in b07["steps"][0]["before"]["configs"] if item["path"] != CONFIG_ROOT + "/" + legacy("latest")]
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        a3 = next(case for case in bad["cases"] if case["id"] == "A01-3")
        a3["steps"][2]["stdout_base64"] = base64.b64encode(b"R" * 43).decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        a3 = next(case for case in bad["cases"] if case["id"] == "A01-3")
        a3["steps"][2]["stdout_base64"] = base64.b64encode(b"R" * 43 + b"\n\n").decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        a3 = next(case for case in bad["cases"] if case["id"] == "A01-3")
        a3["steps"][0]["pid_attestation"] = literal_attestation(900)
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c12 = next(case for case in bad["cases"] if case["id"] == "C12-1")
        source = STATE_ROOT + "/" + legacy("dev")
        source_record = next(item for item in c12["steps"][0]["before"]["registrations"] if item["path"] == source)
        source_record["bytes_base64"] = base64.b64encode(registration("fixture-k", 30012)).decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c12 = next(case for case in bad["cases"] if case["id"] == "C12-1")
        destination = STATE_ROOT + "/service.json"
        destination_record = next(item for item in c12["steps"][0]["after"]["registrations"] if item["path"] == destination)
        destination_record["exists"], destination_record["mode"], destination_record["bytes_base64"] = False, None, None
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c12 = next(case for case in bad["cases"] if case["id"] == "C12-1")
        destination_record = next(item for item in c12["steps"][0]["after"]["registrations"] if item["path"] == destination)
        destination_record["bytes_base64"] = base64.b64encode(registration("fixture-j", 30012)).decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c20 = next(case for case in bad["cases"] if case["id"] == "C20-5")
        destination = STATE_ROOT + "/service-feature-a.json"
        destination_record = next(item for item in c20["steps"][0]["after"]["registrations"] if item["path"] == destination)
        destination_record["bytes_base64"] = base64.b64encode(registration("fixture-h", 30020)).decode()
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c12 = next(case for case in bad["cases"] if case["id"] == "C12-1")
        c12["steps"][0]["pid_attestation"]["lineage"][-1]["start_identity"] = "different-generation"
        reject_matrix(bad)
        bad = copy.deepcopy(report)
        c12 = next(case for case in bad["cases"] if case["id"] == "C12-1")
        c12["steps"][0]["pid_attestation"]["after"]["start_identity"] = "different-generation"
        reject_matrix(bad)

    def test_independent_literal_anchors_and_mutations(self):
        literal_channels = ("latest", "dev", "beta", "next", "local", "prod", "feature/a", "feature?a")
        literal_files = ("service.json", "service.json", "service.json", "service.json", "service-local.json", "service-prod.json", "service-feature-a.json", "service-feature-a.json")
        literal_databases = ("opencode.db", "opencode.db", "opencode.db", "opencode.db", "opencode-local.db", "opencode.db", "opencode-feature-a.db", "opencode-feature-a.db")
        self.assertEqual(CHANNELS, literal_channels)
        self.assertEqual(CURRENT, literal_files)
        self.assertEqual(DATABASE, literal_databases)
        self.assertEqual(len(case_ids()), 165)
        self.assertEqual(len(set(case_ids())), 165)
        for index, channel in enumerate(literal_channels):
            args = expected_define_argv(channel)
            self.assertEqual(args[5], 'OPENCODE_CHANNEL:"%s"' % channel)
            case = {"id": "A%02d-4" % (index + 1), "steps": [{"stdout_base64": base64.b64encode((DATA_ROOT + "/" + literal_databases[index] + "\n").encode()).decode()}]}
            assert_outputs(case)
            case["steps"][0]["stdout_base64"] = base64.b64encode(b"/wrong/db\n").decode()
            with self.assertRaises(AssertionError):
                assert_outputs(case)

        safe_f = canonical({"hostname": "127.0.0.2", "port": 4098, "cors": ["https://one.example.test"], "env": {"A": "alpha", "B": "beta"}})
        for channel_index in range(6):
            for row in range(1, 7):
                cid = "B%02d-%d" % (channel_index + 1, row)
                expected = safe_f if row in (1, 6) else canonical({"hostname": "current.example.test"}) if row == 2 else b"{}\n"
                case = {"id": cid, "steps": [{"stdout_base64": base64.b64encode(expected).decode()}]}
                assert_outputs(case)
                case["steps"][0]["stdout_base64"] = base64.b64encode(b"mutated\n").decode()
                with self.assertRaises(AssertionError):
                    assert_outputs(case)
        for cid in ("B07", "B08"):
            case = {"id": cid, "steps": [{"stdout_base64": base64.b64encode(b"{}\n").decode()}]}
            assert_outputs(case)

        for cid in [value for value in case_ids() if value.startswith("C")]:
            case = {"id": cid, "steps": [{"stdout_base64": base64.b64encode(b"stopped\n").decode()}]}
            assert_outputs(case)
            case["steps"][0]["stdout_base64"] = base64.b64encode(b"running\n").decode()
            with self.assertRaises(AssertionError):
                assert_outputs(case)
        for cid in [value for value in case_ids() if value.startswith("D")]:
            case = {"id": cid, "steps": [{"stdout_base64": ""}]}
            assert_outputs(case)
            case["steps"][0]["stdout_base64"] = base64.b64encode(b"stopped\n").decode()
            with self.assertRaises(AssertionError):
                assert_outputs(case)

        for channel in literal_channels:
            config_paths = expected_config_inventory([channel])
            reg_paths = expected_registration_inventory([channel])
            synthetic = synthetic_snapshot(config_paths, reg_paths)
            assert_snapshot(synthetic, config_paths, reg_paths)
            bad = copy.deepcopy(synthetic)
            bad["configs"][0]["path"] += ".mutated"
            with self.assertRaises(AssertionError):
                assert_snapshot(bad, config_paths, reg_paths)

        generated = "z" * 43
        a3 = {"id": "A01-3", "steps": [{"stdout_base64": base64.b64encode(b"").decode()}, {"stdout_base64": base64.b64encode(b"written.example.test\n").decode()}, {"stdout_base64": base64.b64encode((generated + "\n").encode()).decode()}, {"stdout_base64": base64.b64encode((generated + "\n").encode()).decode()}, {"stdout_base64": base64.b64encode(canonical({"hostname": "written.example.test"})).decode()}]}
        assert_outputs(a3)
        a3["steps"][3]["stdout_base64"] = base64.b64encode(("x" * 43 + "\n").encode()).decode()
        with self.assertRaises(AssertionError):
            assert_outputs(a3)

        secret = "A" * 43
        for cid, outputs in (("E01", [b"", b"first.example.test\n", b"", b"second.example.test\n"]), ("E02", [b"", b"collision.example.test\n", b"\n"]), ("E03", [b"", b"\n", b"\n"]), ("E04", [(secret + "\n").encode(), (secret + "\n").encode(), b"{}\n", (secret + "\n").encode()])):
            case = {"id": cid, "steps": [{"stdout_base64": base64.b64encode(value).decode()} for value in outputs]}
            assert_outputs(case)
            case["steps"][-1]["stdout_base64"] = base64.b64encode(b"changed\n").decode()
            with self.assertRaises(AssertionError):
                assert_outputs(case)

        attestation = synthetic_attestation()
        assert_pid_attestation(attestation)
        bad_attestation = copy.deepcopy(attestation)
        bad_attestation["lineage"][0]["parent_pid"] = 999
        with self.assertRaises(AssertionError):
            assert_pid_attestation(bad_attestation)
        bad_generation = copy.deepcopy(attestation)
        bad_generation["lineage"][-1]["start_identity"] = "124"
        with self.assertRaises(AssertionError):
            assert_pid_attestation(bad_generation)
        assert_attestation_presence(None, False)
        assert_attestation_presence(attestation, True)
        with self.assertRaises(AssertionError):
            assert_attestation_presence(attestation, False)

        cleanup = {"processes": [{"pid": 102, "start_identity": "123", "stopped": True}], "owned_paths": [{"path": "/tmp/public-fixture", "removed": True}], "complete": True}
        report_shell = {"schema_version": 1, "task": "M0-R1-CLI-SERVICE", "mode": "run", "status": "complete", "failure_code": None, "identity": None, "isolation": None, "cases": [], "cleanup": cleanup, "limitations": LIMITATIONS}
        assert_report_shell(report_shell, "run")
        bad_shell = copy.deepcopy(report_shell)
        bad_shell["cleanup"]["owned_paths"][0]["removed"] = False
        with self.assertRaises(AssertionError):
            assert_report_shell(bad_shell, "run")
        bad_shell = copy.deepcopy(report_shell)
        bad_shell["cleanup"]["processes"][0]["stopped"] = False
        with self.assertRaises(AssertionError):
            assert_report_shell(bad_shell, "run")
        bad_shell = copy.deepcopy(report_shell)
        bad_shell["cleanup"]["complete"] = False
        with self.assertRaises(AssertionError):
            assert_report_shell(bad_shell, "run")

        root = "/sandbox/public-baseline"
        dependency = {"specifier": "pkg", "from": root + "/packages/cli", "resolved": root + "/node_modules/pkg/index.js", "realpath": root + "/node_modules/pkg/index.js", "package": "pkg", "version": "1.0.0", "sha256": "a" * 64}
        normalized = json.dumps([dependency], ensure_ascii=False, separators=(",", ":")).replace(root, "B") + "\n"
        source_manifest = {"count": 7908, "sha256": "b" * 64}
        bun = {"path": "/usr/bin/bun", "sha256": "c" * 64, "version": "1.4.2"}
        manifest = {"schema_version": 1, "task": "M0-R1-CLI-SERVICE", "baseline_commit": "commit", "tree": "d" * 40, "source_manifest": source_manifest, "lockfile_sha256": "e" * 64, "bun": bun, "dependency_count": 1, "normalized_dependency_sha256": hashlib.sha256(normalized.encode()).hexdigest()}
        identity = {"baseline_commit": "commit", "baseline_root": root, "tree": "d" * 40, "source_manifest": source_manifest, "lockfile_sha256": "e" * 64, "bun": bun, "resolved_dependencies": [dependency], "build_profiles": [], "verified": True}
        assert_manifest_identity({"identity": identity}, manifest)
        bad_manifest = copy.deepcopy(manifest)
        bad_manifest["normalized_dependency_sha256"] = "f" * 64
        with self.assertRaises(AssertionError):
            assert_manifest_identity({"identity": identity}, bad_manifest)

        synthetic_profiles = []
        for index, channel in enumerate(literal_channels, 1):
            define_pairs = [("OPENCODE_VERSION", "9.8.7"), ("OPENCODE_CLI_NAME", "opencode"), ("OPENCODE_CHANNEL", channel), ("OPENCODE_ARTIFACT", "cli")]
            synthetic_profiles.append({"id": "p%02d" % index, "cli_name": "opencode", "version": "9.8.7", "channel": channel, "artifact": "cli", "conditions": "bun-default", "preload": ["@opentui/solid/preload"], "defines": [{"name": name, "value": value} for name, value in define_pairs], "define_argv": expected_define_argv(channel), "bun_config": {"source": root + "/packages/cli/bunfig.toml", "effective": "/sandbox/cwd/bunfig.toml", "sha256": "1" * 64}, "tsconfig": {"source": root + "/packages/cli/tsconfig.json", "effective": "/sandbox/cwd/tsconfig.json", "sha256": "2" * 64}, "node_modules": {"source": root + "/packages/cli/node_modules", "effective": "/sandbox/cwd/node_modules", "readonly": True}})
        synthetic_identity = {"baseline_root": root, "build_profiles": synthetic_profiles}
        assert_profiles(synthetic_identity)
        for index in range(8):
            bad_profiles = copy.deepcopy(synthetic_identity)
            bad_profiles["build_profiles"][index]["define_argv"][5] = 'OPENCODE_CHANNEL:"mutated"'
            with self.assertRaises(AssertionError):
                assert_profiles(bad_profiles)

        channels = ["dev", "beta", "next", "prod", "feature/a", "feature?a"]
        pid = attestation["fixture"]["namespace_pid"]
        for channel_index, channel in enumerate(channels):
            profile = ("p02", "p03", "p04", "p06", "p07", "p08")[channel_index]
            for row, version in enumerate(("9.8.7", None, "7.0.0", "0.0.0-%s-123" % channel, "0.0.0-%s-123.4" % channel, "0.0.0-%s-123x" % channel, "0.0.0-%s-123.4.5" % channel, "0.0.0-%s-" % channel), 1):
                cid = "C%02d-%d" % (12 + channel_index, row)
                cp = expected_config_inventory([channel])
                rp = expected_registration_inventory([channel])
                before = synthetic_snapshot(cp, rp)
                case = {"id": cid, "steps": [{"profile_id": profile, "pid_attestation": attestation, "before": before, "after": copy.deepcopy(before), "stdout_base64": base64.b64encode(b"stopped\n").decode()}]}
                initial_config, initial_regs = scenario_states(case)
                source = STATE_ROOT + "/" + legacy(channel)
                expected_seed = registration("fixture-h", pid, version)
                self.assertEqual(initial_regs[source], expected_seed)
                case["steps"][0]["before"] = snapshot_from_states(before, initial_config, initial_regs)
                after_config = copy.deepcopy(initial_config)
                after_regs = copy.deepcopy(initial_regs)
                mutate_case_state(case, 0, after_config, after_regs)
                case["steps"][0]["after"] = snapshot_from_states(before, after_config, after_regs)
                assert_modeled_step(case)
                bad = copy.deepcopy(case)
                seed_index = next(index for index, item in enumerate(bad["steps"][0]["before"]["registrations"]) if item["path"] == source)
                bad["steps"][0]["before"]["registrations"][seed_index]["bytes_base64"] = base64.b64encode(registration("fixture-h", pid, "mutated-version")).decode()
                with self.assertRaises(AssertionError):
                    assert_modeled_step(bad)
                if channel_index == 0 and row == 1:
                    destination = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
                    missing = copy.deepcopy(case)
                    dest_index = next(index for index, item in enumerate(missing["steps"][0]["after"]["registrations"]) if item["path"] == destination)
                    missing["steps"][0]["after"]["registrations"][dest_index] = {"path": destination, "exists": False, "mode": None, "bytes_base64": None}
                    with self.assertRaises(AssertionError):
                        assert_modeled_step(missing)
                    wrong_copy = copy.deepcopy(case)
                    dest_index = next(index for index, item in enumerate(wrong_copy["steps"][0]["after"]["registrations"]) if item["path"] == destination)
                    wrong_copy["steps"][0]["after"]["registrations"][dest_index]["bytes_base64"] = base64.b64encode(registration("fixture-j", pid)).decode()
                    with self.assertRaises(AssertionError):
                        assert_modeled_step(wrong_copy)
                    wrong_source = copy.deepcopy(case)
                    wrong_source["steps"][0]["before"]["registrations"][seed_index]["bytes_base64"] = base64.b64encode(registration("fixture-k", pid)).decode()
                    with self.assertRaises(AssertionError):
                        assert_modeled_step(wrong_source)

        for group, channel in zip((18, 19, 20), ("prod", "feature/a", "feature?a")):
            profile = {"prod": "p06", "feature/a": "p07", "feature?a": "p08"}[channel]
            for row in range(1, 6):
                cid = "C%02d-%d" % (group, row)
                cp = expected_config_inventory([channel])
                rp = expected_registration_inventory([channel])
                blank = synthetic_snapshot(cp, rp)
                case = {"id": cid, "steps": [{"profile_id": profile, "pid_attestation": attestation, "before": blank, "after": copy.deepcopy(blank), "stdout_base64": base64.b64encode(b"stopped\n").decode()}]}
                initial_config, initial_regs = scenario_states(case)
                case["steps"][0]["before"] = snapshot_from_states(blank, initial_config, initial_regs)
                after_config = copy.deepcopy(initial_config)
                after_regs = copy.deepcopy(initial_regs)
                mutate_case_state(case, 0, after_config, after_regs)
                case["steps"][0]["after"] = snapshot_from_states(blank, after_config, after_regs)
                assert_modeled_step(case)
                bad = copy.deepcopy(case)
                path = STATE_ROOT + "/service.json"
                index = next(i for i, item in enumerate(bad["steps"][0]["before"]["registrations"]) if item["path"] == path)
                bad["steps"][0]["before"]["registrations"][index]["bytes_base64"] = base64.b64encode(registration("fixture-h", pid)).decode()
                with self.assertRaises(AssertionError):
                    assert_modeled_step(bad)
                if row in (1, 2, 3):
                    destination = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
                    missing = copy.deepcopy(case)
                    dest_index = next(i for i, item in enumerate(missing["steps"][0]["after"]["registrations"]) if item["path"] == destination)
                    missing["steps"][0]["after"]["registrations"][dest_index] = {"path": destination, "exists": False, "mode": None, "bytes_base64": None}
                    with self.assertRaises(AssertionError):
                        assert_modeled_step(missing)
                if row == 5:
                    destination = STATE_ROOT + "/" + CURRENT[CHANNELS.index(channel)]
                    overwrite = copy.deepcopy(case)
                    dest_index = next(i for i, item in enumerate(overwrite["steps"][0]["after"]["registrations"]) if item["path"] == destination)
                    overwrite["steps"][0]["after"]["registrations"][dest_index]["bytes_base64"] = base64.b64encode(registration("fixture-h", pid)).decode()
                    with self.assertRaises(AssertionError):
                        assert_modeled_step(overwrite)

        e_profiles = {"E01": ["p01", "p02", "p03", "p04"], "E02": ["p07", "p08", "p06"], "E03": ["p06", "p05", "p01"], "E04": ["p03", "p02", "p04", "p01"]}
        e_outputs = {"E01": [b"", b"first.example.test\n", b"", b"second.example.test\n"], "E02": [b"", b"collision.example.test\n", b"\n"], "E03": [b"", b"\n", b"\n"], "E04": [(secret + "\n").encode(), (secret + "\n").encode(), b"{}\n", (secret + "\n").encode()]}
        for cid, pids in e_profiles.items():
            channels = [CHANNELS[profiles().index(profile)] for profile in pids]
            cp = expected_config_inventory(channels)
            rp = expected_registration_inventory(channels)
            blank = synthetic_snapshot(cp, rp)
            case = {"id": cid, "steps": [{"profile_id": profile, "pid_attestation": None, "before": copy.deepcopy(blank), "after": copy.deepcopy(blank), "stdout_base64": base64.b64encode(output).decode()} for profile, output in zip(pids, e_outputs[cid])]}
            config, regs = scenario_states(case)
            for index, step in enumerate(case["steps"]):
                step["before"] = snapshot_from_states(blank, config, regs)
                mutate_case_state(case, index, config, regs)
                step["after"] = snapshot_from_states(blank, config, regs)
            assert_modeled_case(case)
            assert_outputs(case)
            bad = copy.deepcopy(case)
            for index in range(len(bad["steps"])):
                changed = copy.deepcopy(bad)
                observed = next(item for item in changed["steps"][index]["after"]["configs"] if item["exists"])
                observed["bytes_base64"] = base64.b64encode(b"altered\n").decode()
                with self.assertRaises(AssertionError):
                    assert_modeled_case(changed)

    def test_argument_negatives(self):
        bun = os.environ.get("OPENCODE_BUN")
        repo = os.environ.get("OPENCODE_REPO")
        if not bun or not repo:
            self.fail("required public CLI operation inputs unavailable")
        controller = str(Path(repo) / "rust/tools/probe-cli-service.ts")
        cases = [[], ["--unknown"], ["--run", "--preflight"], ["--preflight", "--run"], ["--run", "--run"], ["--run", "extra"], ["--help"], ["--output", "x"]]
        safe = {key: value for key, value in os.environ.items() if key in ("HOME", "PATH", "LANG", "LC_ALL", "NO_COLOR", "TERM")}
        for args in cases:
            result = subprocess.run([bun, "--no-env-file", controller, *args], env=safe, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(result.stderr, USAGE)

    def test_configuration_negative_modes(self):
        bun = os.environ.get("OPENCODE_BUN")
        repo = os.environ.get("OPENCODE_REPO")
        if not bun or not repo:
            self.fail("required public CLI operation inputs unavailable")
        controller = str(Path(repo) / "rust/tools/probe-cli-service.ts")
        with __import__("tempfile").TemporaryDirectory(prefix="m0r1-cli-service-test-") as temp:
            missing = str(Path(temp) / "absent")
            file_path = Path(temp) / "not-directory"
            file_path.write_text("x")
            for mode in ("--preflight", "--run"):
                for value, expected in ((None, "configuration_missing"), ("", "configuration_missing"), ("relative", "configuration_invalid"), (missing, "configuration_invalid"), (str(file_path), "configuration_invalid")):
                    env = {key: val for key, val in os.environ.items() if key in ("HOME", "PATH", "LANG", "LC_ALL", "NO_COLOR", "TERM")}
                    if value is not None:
                        env["OPENCODE_M0L_BASELINE_ROOT"] = value
                    result = subprocess.run([bun, "--no-env-file", controller, mode], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stderr, b"")
                    report = json.loads(result.stdout)
                    assert_report_shell(report, "preflight" if mode == "--preflight" else "run")
                    self.assertEqual(report["status"], "blocked")
                    self.assertEqual(report["failure_code"], expected)
                    self.assertIsNone(report["identity"])
                    self.assertIsNone(report["isolation"])
                    self.assertEqual(report["cases"], [])
                    self.assertEqual(report["cleanup"], {"processes": [], "owned_paths": [], "complete": True})

    def test_saved_preflight_report(self):
        preflight_path = os.environ.get("OPENCODE_M0R1_SERVICE_PREFLIGHT_REPORT")
        manifest_path = os.environ.get("OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST")
        if not preflight_path or not manifest_path:
            self.fail("saved preflight report or frozen identity manifest unavailable")
        manifest = canonical_json(manifest_path)
        assert_frozen_dependency_manifest(manifest)
        preflight = canonical_json(preflight_path)
        assert_report_shell(preflight, "preflight")
        if preflight["status"] != "complete" or preflight["failure_code"] is not None or preflight["cases"]:
            self.fail("saved preflight evidence is incomplete")
        assert_manifest_identity(preflight, manifest)
        assert_isolation(preflight)
        assert_profiles(preflight["identity"])

    def test_saved_run_report_and_mutations(self):
        run_path = os.environ.get("OPENCODE_M0R1_SERVICE_REPORT")
        manifest_path = os.environ.get("OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST")
        if not run_path or not manifest_path:
            self.fail("saved run report or frozen identity manifest unavailable")
        manifest = canonical_json(manifest_path)
        assert_frozen_dependency_manifest(manifest)
        run = canonical_json(run_path)
        assert_report_shell(run, "run")
        assert_manifest_identity(run, manifest)
        assert_isolation(run)
        assert_profiles(run["identity"])
        assert_run_matrix(run)
        if run["status"] != "complete" or run["failure_code"] is not None or run["cleanup"]["complete"] is not True:
            self.fail("saved run is not a complete, cleaned capture")

        # Independent single-field mutations must be rejected by the public oracle.
        mutants = []
        changed = copy.deepcopy(run)
        changed["cases"][0]["id"] = "A00-1"
        mutants.append((lambda value: assert_run_matrix(value), changed))
        changed = copy.deepcopy(run)
        changed["cases"][0], changed["cases"][1] = changed["cases"][1], changed["cases"][0]
        mutants.append((lambda value: assert_run_matrix(value), changed))
        changed = copy.deepcopy(run)
        changed["identity"]["build_profiles"][6]["define_argv"][5] = 'OPENCODE_CHANNEL:"feature?a"'
        mutants.append((lambda value: assert_profiles(value["identity"]), changed))
        changed = copy.deepcopy(run)
        item = changed["cases"][0]["steps"][0]["before"]["configs"][0]
        item["path"] = item["path"] + ".wrong"
        mutants.append((lambda value: assert_run_matrix(value), changed))
        changed = copy.deepcopy(run)
        changed["cases"][0]["steps"][0]["stdout_base64"] = base64.b64encode(b"wrong\n").decode("ascii")
        mutants.append((lambda value: assert_run_matrix(value), changed))
        changed = copy.deepcopy(run)
        changed["cleanup"]["owned_paths"].append({"path": "/sandbox/extra", "removed": False})
        mutants.append((lambda value: assert_report_shell(value, "run"), changed))
        for validate, mutant in mutants:
            with self.assertRaises(AssertionError):
                validate(mutant)


if __name__ == "__main__":
    unittest.main()
