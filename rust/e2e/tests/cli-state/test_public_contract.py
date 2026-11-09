"""Public-contract checks for the M0-R1 CLI state evidence report.

These tests consume saved public JSON only. They never start an application
capture; the root operator owns the controller and capture lifecycle.
"""

import base64
import copy
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


TASK = "M0-R1-CLI-STATE"
LIMITATIONS = [
    "raw_capture_only",
    "semantic_adjudication_required",
    "thirdparty_transitive_file_content_not_fully_qualified",
    "selected_local_configuration_and_paths_profile_only",
    "rust_cli_parity_unqualified",
    "full_m0_remains_open",
]
TOP_KEYS = ["schema_version", "task", "mode", "status", "failure_code", "identity", "isolation", "cases", "cleanup", "limitations"]
STEP_KEYS = ["id", "argv", "environment_names", "qualification", "before", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "after"]
SNAPSHOT_KEYS = ["config", "temporary", "registrations", "database_file_exists"]
FILE_KEYS = ["path", "exists", "mode", "bytes_base64"]
DEFAULT_ENV_NAMES = sorted([
    "HOME", "LANG", "LC_ALL", "NO_COLOR", "OPENCODE_CONFIG_DIR", "OPENCODE_TEST_HOME", "PATH", "PWD",
    "TEMP", "TERM", "TMP", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
])
REGISTRATION_PATHS = [
    "/sandbox/xdg/state/opencode/service-local.json",
    "/sandbox/xdg/state/opencode/service.json",
]
SELECTOR_ANCHORS = [
    ("P02", ["debug", "paths", "db"], "/sandbox/xdg/data/opencode/opencode-local.db\n"),
    ("P03", ["debug", "paths", "home"], "/sandbox/test-home\n"),
    ("P04", ["debug", "paths", "data"], "/sandbox/xdg/data/opencode\n"),
    ("P05", ["debug", "paths", "config"], "/sandbox/config\n"),
    ("P06", ["debug", "paths", "cache"], "/sandbox/xdg/cache/opencode\n"),
    ("P07", ["debug", "paths", "state"], "/sandbox/xdg/state/opencode\n"),
    ("P08", ["debug", "paths", "tmp"], "/tmp/opencode\n"),
    ("P09", ["debug", "paths", "bin"], "/sandbox/xdg/cache/opencode/bin\n"),
    ("P10", ["debug", "paths", "log"], "/sandbox/xdg/data/opencode/log\n"),
    ("P11", ["debug", "paths", "repos"], "/sandbox/xdg/data/opencode/repos\n"),
]
P01_LITERAL_STDOUT = (
    "home       /sandbox/test-home\n"
    "data       /sandbox/xdg/data/opencode\n"
    "cache      /sandbox/xdg/cache/opencode\n"
    "config     /sandbox/config\n"
    "state      /sandbox/xdg/state/opencode\n"
    "tmp        /tmp/opencode\n"
    "bin        /sandbox/xdg/cache/opencode/bin\n"
    "log        /sandbox/xdg/data/opencode/log\n"
    "repos      /sandbox/xdg/data/opencode/repos\n"
    "db         /sandbox/xdg/data/opencode/opencode-local.db\n"
)
P01_PREVIOUS_WRONG_ORDER = (
    "home       /sandbox/test-home\n"
    "data       /sandbox/xdg/data/opencode\n"
    "bin        /sandbox/xdg/cache/opencode/bin\n"
    "log        /sandbox/xdg/data/opencode/log\n"
    "repos      /sandbox/xdg/data/opencode/repos\n"
    "cache      /sandbox/xdg/cache/opencode\n"
    "config     /sandbox/config\n"
    "state      /sandbox/xdg/state/opencode\n"
    "tmp        /tmp/opencode\n"
    "db         /sandbox/xdg/data/opencode/opencode-local.db\n"
)
P01_CACHE_CONFIG_SWAPPED = (
    "home       /sandbox/test-home\n"
    "data       /sandbox/xdg/data/opencode\n"
    "config     /sandbox/config\n"
    "cache      /sandbox/xdg/cache/opencode\n"
    "state      /sandbox/xdg/state/opencode\n"
    "tmp        /tmp/opencode\n"
    "bin        /sandbox/xdg/cache/opencode/bin\n"
    "log        /sandbox/xdg/data/opencode/log\n"
    "repos      /sandbox/xdg/data/opencode/repos\n"
    "db         /sandbox/xdg/data/opencode/opencode-local.db\n"
)


def _ordered(obj, keys, label):
    if not isinstance(obj, dict) or list(obj) != keys:
        raise AssertionError(f"{label}: field order/shape does not match public contract")


def _decode(value, label):
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, TypeError):
        raise AssertionError(f"{label}: invalid reversible base64") from None


def validate_report(report, mode):
    """Adjudicate report structure and observable state using public clauses."""
    _ordered(report, TOP_KEYS, "report")
    if report["schema_version"] != 1 or report["task"] != TASK or report["mode"] != mode:
        raise AssertionError("R1S01 report identity/mode")
    if report["limitations"] != LIMITATIONS:
        raise AssertionError("R1S01 limitations")
    if mode == "preflight" or report["status"] == "blocked":
        if report["cases"] != []:
            raise AssertionError("R1S01 preflight/blocked report must have no cases")
        if report["status"] == "complete":
            if report["failure_code"] is not None:
                raise AssertionError("complete preflight must have null failure code")
            _validate_identity(report["identity"])
            _validate_isolation(report["isolation"], "preflight", report["identity"])
            _validate_cleanup(report["cleanup"], "complete", 0, report["failure_code"], report["identity"])
        elif report["status"] == "blocked":
            if report["failure_code"] not in ("configuration_missing", "configuration_invalid", "baseline_unavailable", "identity_unverified", "isolation_unavailable", "isolation_failed"):
                raise AssertionError("blocked report failure code")
            _validate_cleanup(report["cleanup"], "blocked", 0, report["failure_code"], report["identity"])
        else:
            raise AssertionError("preflight status")
        return
    if report["status"] not in ("complete", "incomplete"):
        raise AssertionError("report status")
    cases = report["cases"]
    if not isinstance(cases, list):
        raise AssertionError("cases must be an array")
    expected = expected_inventory()
    if report["status"] == "complete":
        if report["failure_code"] is not None:
            raise AssertionError("complete report must have null failure code")
        if [c.get("id") for c in cases] != list(expected):
            raise AssertionError("R1S01 scenario inventory/order")
        if sum(len(c.get("steps", [])) for c in cases) != 117:
            raise AssertionError("R1S01 child observation count")
    else:
        if report["failure_code"] not in ("capture_failed", "capture_timeout", "capture_output_limit", "cleanup_failed", "internal_error"):
            raise AssertionError("incomplete report failure code")
        if not cases and report["failure_code"] not in ("cleanup_failed", "internal_error"):
            raise AssertionError("capture failure must retain an attempted case prefix")
        if cases and [c.get("id") for c in cases] != list(expected)[:len(cases)]:
            raise AssertionError("R1S02 incomplete ordered scenario prefix")
    started = 0
    for case_index, case in enumerate(cases):
        if list(case) != ["id", "fixture", "environment_delta", "steps"]:
            raise AssertionError(f"{case.get('id', 'case')}: scenario fields")
        cid = case["id"]
        if cid not in expected or case["fixture"] != expected[cid][0]:
            raise AssertionError(f"{cid}: fixture")
        if case["environment_delta"] != expected[cid][1]:
            raise AssertionError(f"{cid}: environment delta")
        if report["status"] == "complete" and len(case["steps"]) != expected[cid][2]:
            raise AssertionError(f"{cid}: child count")
        if report["status"] == "incomplete" and (not case["steps"] or len(case["steps"]) > expected[cid][2]):
            raise AssertionError(f"{cid}: incomplete child prefix")
        if report["status"] == "incomplete" and case_index < len(cases) - 1 and len(case["steps"]) != expected[cid][2]:
            raise AssertionError(f"{cid}: only the final attempted scenario may be partial")
        if not case["steps"]:
            raise AssertionError(f"{cid}: empty started scenario")
        for index, step in enumerate(case["steps"], 1):
            started += 1
            _ordered(step, STEP_KEYS, f"{cid}:{index}")
            if step["id"] != f"{cid}:{index}" or step["qualification"] != "unproven":
                raise AssertionError(f"{cid}:{index}: ID/qualification")
            if not isinstance(step["argv"], list) or any(not isinstance(arg, str) for arg in step["argv"]):
                raise AssertionError(f"{cid}:{index}: argv type")
            if step["exit_code"] is not None and (not isinstance(step["exit_code"], int) or isinstance(step["exit_code"], bool)):
                raise AssertionError(f"{cid}:{index}: exit code type")
            if step["signal"] is not None and (not isinstance(step["signal"], str) or not step["signal"]):
                raise AssertionError(f"{cid}:{index}: signal type")
            if step["environment_names"] != expected[cid][3]:
                raise AssertionError(f"{cid}:{index}: effective environment names")
            argv = _expected_argv(cid, index)
            if argv is not None and step["argv"] != argv:
                raise AssertionError(f"{cid}:{index}: public argv")
            if report["status"] == "complete" or (not step["timed_out"] and not step["output_limited"] and step["signal"] is None):
                _validate_step_result(case, index, step)
            if type(step["timed_out"]) is not bool or type(step["output_limited"]) is not bool:
                raise AssertionError(f"{cid}:{index}: capture flags")
            if report["status"] == "complete" and (step["timed_out"] or step["output_limited"] or step["signal"] is not None):
                raise AssertionError(f"{cid}:{index}: complete capture flags/signal")
            if not isinstance(step["elapsed_ms"], int) or isinstance(step["elapsed_ms"], bool) or step["elapsed_ms"] < 0:
                raise AssertionError(f"{cid}:{index}: elapsed value")
            stdout_bytes = _decode(step["stdout_base64"], f"{cid}:{index} stdout")
            stderr_bytes = _decode(step["stderr_base64"], f"{cid}:{index} stderr")
            if not step["output_limited"] and (len(stdout_bytes) > 1048576 or len(stderr_bytes) > 1048576):
                raise AssertionError(f"{cid}:{index}: output bound without limit flag")
            for snapshot in (step["before"], step["after"]):
                _ordered(snapshot, SNAPSHOT_KEYS, f"{cid}:{index} snapshot")
                allow_guard_failure = report["status"] == "incomplete" and report["failure_code"] == "capture_failed" and case_index == len(cases) - 1 and step is case["steps"][-1] and snapshot is step["after"]
                _validate_snapshot(snapshot, cid, index, allow_guard_failure)
        if all(not step["timed_out"] and not step["output_limited"] and step["signal"] is None for step in case["steps"]):
            _validate_case_state(case)
    if report["status"] == "complete" and started != 117:
        raise AssertionError("R1S01 complete child count")
    if report["status"] == "incomplete" and report["failure_code"] == "capture_timeout" and not any(step["timed_out"] for case in cases for step in case["steps"]):
        raise AssertionError("timeout failure lacks timed-out child observation")
    if report["status"] == "incomplete" and report["failure_code"] == "capture_output_limit" and not any(step["output_limited"] for case in cases for step in case["steps"]):
        raise AssertionError("output-limit failure lacks limited child observation")
    if report["status"] == "incomplete" and report["failure_code"] in ("capture_timeout", "capture_output_limit"):
        if not cases or not cases[-1]["steps"] or not (cases[-1]["steps"][-1]["timed_out"] if report["failure_code"] == "capture_timeout" else cases[-1]["steps"][-1]["output_limited"]):
            raise AssertionError("capture failure must be the final child observation")
    _validate_identity(report["identity"])
    _validate_isolation(report["isolation"], mode, report["identity"])
    _validate_cleanup(report["cleanup"], report["status"], started, report["failure_code"], report["identity"])
    if mode == "run" and cases and len(report["cleanup"]["owned_paths"]) < len(cases) + 1:
        raise AssertionError("R1S02 cleanup does not cover projection and each scenario")
    if report["failure_code"] == "cleanup_failed" and report["cleanup"]["complete"] is not False:
        raise AssertionError("cleanup failure must retain incomplete cleanup evidence")


def load_saved_report(variable):
    path = os.environ.get(variable)
    if not path:
        raise AssertionError(f"{variable}: required public evidence unavailable")
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise AssertionError(f"{variable}: required public evidence unavailable or invalid") from None


def run_negative_controller(args, config_value=None):
    repo = os.environ.get("OPENCODE_REPO")
    bun = os.environ.get("OPENCODE_BUN")
    if not repo or not bun:
        raise AssertionError("public controller operation details unavailable")
    home = os.environ.get("HOME", "")
    with tempfile.TemporaryDirectory(prefix="m0r1-state-negative-") as private:
        root = Path(private)
        env = {
            "HOME": home,
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "TMP": str(root / "tmp"),
            "TMPDIR": str(root / "tmp"),
            "TEMP": str(root / "tmp"),
            "XDG_CONFIG_HOME": str(root / "xdg-config"),
            "XDG_DATA_HOME": str(root / "xdg-data"),
            "XDG_CACHE_HOME": str(root / "xdg-cache"),
            "XDG_STATE_HOME": str(root / "xdg-state"),
        }
        if config_value is not None:
            env["OPENCODE_M0L_BASELINE_ROOT"] = config_value
        for name in ("tmp", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "cwd"):
            (root / name).mkdir()
        proc = subprocess.run(
            [bun, "--no-env-file", str(Path(repo) / "rust/tools/probe-cli-state.ts"), *args],
            cwd=root / "cwd", env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr


class ControllerSurfaceTests(unittest.TestCase):
    def test_invalid_argument_forms_have_exact_usage(self):
        usage = b"usage: probe-cli-state.ts --preflight|--run\n"
        for args in ([], ["--help"], ["--run", "--run"], ["--run", "--preflight"], ["--output", "x"]):
            with self.subTest(args=args):
                code, stdout, stderr = run_negative_controller(args)
                self.assertEqual((code, stdout, stderr), (2, b"", usage))

    def test_invalid_configuration_is_reported_without_capture(self):
        with tempfile.TemporaryDirectory(prefix="m0r1-invalid-baseline-") as private:
            code, stdout, stderr = run_negative_controller(["--preflight"], str(Path(private) / "missing"))
        self.assertEqual(code, 1)
        self.assertEqual(stderr, b"")
        report = json.loads(stdout)
        validate_report(report, "preflight")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["failure_code"], "configuration_invalid")


class SavedEvidenceTests(unittest.TestCase):
    def test_saved_preflight_report(self):
        report = load_saved_report("OPENCODE_M0R1_STATE_PREFLIGHT_REPORT")
        validate_report(report, "preflight")
        if report["status"] != "complete":
            raise AssertionError("complete saved preflight evidence required")
        self.assertTrue(report["identity"]["verified"])

    def test_saved_run_report(self):
        report = load_saved_report("OPENCODE_M0R1_STATE_REPORT")
        validate_report(report, "run")
        if report["status"] != "complete":
            raise AssertionError("complete saved run evidence required")

    def test_independent_public_clause_mutations_are_rejected(self):
        report = load_saved_report("OPENCODE_M0R1_STATE_REPORT")
        validate_report(report, "run")
        if report["status"] != "complete":
            raise AssertionError("complete saved run evidence required for isolated mutation adjudication")
        cases = {case["id"]: case for case in report["cases"]}
        mutations = {
            "identity": lambda r: r["identity"].update(baseline_commit="0"),
            "dependency_digest": lambda r: r["identity"]["resolved_dependencies"][0].update(sha256="0"),
            "inventory": lambda r: r["cases"].reverse(),
            "output": lambda r: r["cases"][0]["steps"][0].update(stdout_base64=base64.b64encode(b"wrong\n").decode()),
            "state_mode": lambda r: cases_in(r, "S04")["steps"][0]["after"]["config"].update(mode=0o644),
            "registration": lambda r: cases_in(r, "S04")["steps"][0]["after"]["registrations"][0].update(exists=True),
            "environment": lambda r: cases_in(r, "P01")["steps"][0].update(environment_names=[]),
            "cleanup": lambda r: r["cleanup"]["owned_paths"][0].update(removed=False),
            "diagnostic": lambda r: cases_in(r, "E01-get")["steps"][0].update(stderr_base64=""),
            "tool_identity": lambda r: r["isolation"]["tools"][0].update(sha256="0"),
            "control_evidence": lambda r: r["isolation"]["controls"][2].update(evidence=[]),
            "readonly_mount": lambda r: r["isolation"]["mounts"]["readonly"].remove("/sandbox/cwd/bunfig.toml"),
            "readonly_home": lambda r: r["isolation"]["mounts"]["readonly"].append(os.environ.get("HOME", "")) or r["isolation"]["mounts"]["readonly"].sort(),
            "unsupported_writable": lambda r: r["isolation"]["mounts"]["writable"].append("/etc") or r["isolation"]["mounts"]["writable"].sort(),
            "process_generation": lambda r: r["cleanup"]["processes"][0].update(start_identity="") if r["cleanup"]["processes"] else r["cleanup"].update(complete=False),
        }
        for clause, mutate in mutations.items():
            with self.subTest(clause=clause):
                candidate = copy.deepcopy(report)
                mutate(candidate)
                with self.assertRaises(AssertionError, msg=f"public mutation accepted: {clause}"):
                    validate_report(candidate, "run")


def cases_in(report, case_id):
    return next(case for case in report["cases"] if case["id"] == case_id)


def synthetic_private_home_isolation():
    control_names = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input", "ipv4_denied", "ipv6_denied", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
    return {
        "backend": "unshare+bwrap",
        "tools": [
            {"name":"unshare", "path":"/usr/bin/unshare", "sha256":"a" * 64, "version":"2.41.5"},
            {"name":"bwrap", "path":"/usr/bin/bwrap", "sha256":"b" * 64, "version":"0.12.0"},
        ],
        "controls": [{"name":name, "status":"pass", "evidence":["synthetic private-control evidence"]} for name in control_names],
        "environment_names": DEFAULT_ENV_NAMES,
        "mounts": {"readonly":["/usr/bin"], "writable":sorted([os.environ["HOME"], "/run", "/sandbox", "/tmp"])},
        "limits": {"process_timeout_ms":15000, "stdout_bytes":1048576, "stderr_bytes":1048576},
        "home_preserved":True,
        "uid_preserved":True,
    }


def _validate_snapshot(snap, cid, index, allow_guard_failure=False):
    config_path = "/sandbox/config/service-local.json"
    if cid == "P12": config_path = "/sandbox/xdg/config/opencode/service-local.json"
    if cid == "P13": config_path = "/sandbox/override-config/service-local.json"
    for name in ("config", "temporary"):
        item = snap[name]
        _ordered(item, FILE_KEYS, f"{cid}:{index} {name}")
        if not isinstance(item["exists"], bool):
            raise AssertionError(f"{cid}:{index}: {name} existence type")
        expected_path = config_path if name == "config" else config_path + ".tmp"
        if item["path"] != expected_path:
            raise AssertionError(f"{cid}:{index}: selected {name} path")
        if name == "temporary" and item["exists"]:
            raise AssertionError(f"{cid}:{index}: temporary file present at observation boundary")
        if item["exists"]:
            if item["mode"] != 0o600:
                raise AssertionError(f"{cid}:{index}: expected 0600 {name} mode")
            _decode(item["bytes_base64"], f"{cid}:{index} {name}")
        elif item["mode"] is not None or item["bytes_base64"] is not None:
            raise AssertionError(f"{cid}:{index}: absent {name} has contents/mode")
    regs = snap["registrations"]
    if len(regs) != 2 or any(list(item) != ["path", "exists"] or not isinstance(item["exists"], bool) for item in regs) or [x.get("path") for x in regs] != REGISTRATION_PATHS:
        raise AssertionError(f"{cid}:{index}: registration inventory/order")
    if any(x["exists"] for x in regs) and not allow_guard_failure:
        raise AssertionError(f"{cid}:{index}: unsafe registration")
    if snap["database_file_exists"] is not False:
        raise AssertionError(f"{cid}:{index}: database regular-file observation")


def _validate_case_state(case):
    cid = case["id"]
    if cid.startswith("P"):
        seed = None
    elif cid == "S01" or cid == "S02" or cid == "S03" or cid == "U08":
        seed = None
    elif cid == "S05": seed = b"not-json\n"
    elif cid == "S06": seed = (Path(__file__).parent / "fixtures/service-invalid-port.json").read_bytes()
    elif cid == "S07":
        value = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8")); value["password"] = ""
        seed = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    elif cid == "U06":
        value = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8")); value["env"] = {"A":"alpha"}
        seed = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    else:
        seed = (Path(__file__).parent / "fixtures/service-full.json").read_bytes()
    current = seed
    for index, step in enumerate(case["steps"], 1):
        before = step["before"]["config"]
        if current is None:
            if before["exists"] or before["mode"] is not None or before["bytes_base64"] is not None:
                raise AssertionError(f"{cid}:{index}: expected absent config before child")
        elif not before["exists"] or _decode(before["bytes_base64"], f"{cid}:{index} config before") != current:
            raise AssertionError(f"{cid}:{index}: config did not persist from prior child")
        if cid in ("S03", "S07") and index == 1:
            password = _decode(step["stdout_base64"], f"{cid}:{index} password").decode("ascii").strip()
            config = {} if cid == "S03" else json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
            config["password"] = password
            current = (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()
        elif cid.startswith("M"):
            current = _mutated_config(cid)
        elif cid.startswith("U"):
            current = _mutated_config(cid)
        after = step["after"]["config"]
        if current is None:
            if after["exists"] or after["mode"] is not None or after["bytes_base64"] is not None:
                raise AssertionError(f"{cid}:{index}: expected absent config after child")
        elif not after["exists"] or _decode(after["bytes_base64"], f"{cid}:{index} config after") != current:
            raise AssertionError(f"{cid}:{index}: config bytes/mode persistence")


def _mutated_config(cid):
    if cid.startswith("M"):
        config = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
        mutations = {
            "M01": lambda c: c.update(hostname="127.0.0.9"), "M02": lambda c: c.update(hostname=""), "M03": lambda c: c.update(port=1),
            "M04": lambda c: c.update(port=65535), "M05": lambda c: c.update(port=1000), "M06": lambda c: c.update(port=16),
            "M07": lambda c: c.update(password="m0r1-replacement"), "M08": lambda c: c.update(password=""),
            "M09": lambda c: c.update(cors=["https://two.example.test"]), "M10": lambda c: c.update(cors=["https://two.example.test", "http://127.0.0.1:8080"]),
            "M11": lambda c: c["env"].update(A="replaced"), "M12": lambda c: c["env"].update(C=""),
        }
        mutations[cid](config)
    elif cid == "U08":
        config = {}
    else:
        config = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
        removals = {"U01": ("hostname",), "U02": ("port",), "U03": ("password",), "U04": ("cors",), "U05": ("env", "A"), "U06": ("env",), "U07": ()}
        keys = removals[cid]
        if len(keys) == 1: config.pop(keys[0])
        if len(keys) == 2:
            config["env"].pop(keys[1])
            if not config["env"]: config.pop("env")
    return (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()


def _expected_argv(cid, index):
    suffixes = {
        "S01": [["get"]],
        "S02": [["get", "hostname"], ["get", "port"], ["get", "cors"], ["get", "env"], ["get", "env", "MISSING"]],
        "S03": [["get", "password"], ["get", "password"], ["get"]],
        "S04": [["get"], ["get", "hostname"], ["get", "port"], ["get", "password"], ["get", "cors"], ["get", "env"], ["get", "env", "A"], ["get", "env", "MISSING"]],
        "S05": [["get"], ["get", "port"], ["get", "env"]], "S06": [["get"], ["get", "port"], ["get", "env"]],
        "S07": [["get", "password"], ["get", "password"], ["get"]],
    }
    setters = [
        ["set", "hostname", "127.0.0.9"], ["set", "hostname", ""], ["set", "port", "1"], ["set", "port", "65535"],
        ["set", "port", "1e3"], ["set", "port", "0x10"], ["set", "password", "m0r1-replacement"], ["set", "password", ""],
        ["set", "cors", "https://two.example.test"], ["set", "cors", " https://two.example.test , http://127.0.0.1:8080 "],
        ["set", "env", "A", "replaced"], ["set", "env", "C", ""],
    ]
    for n, suffix in enumerate(setters, 1): suffixes[f"M{n:02}"] = [suffix, ["get"]]
    unsets = [["unset", "hostname"], ["unset", "port"], ["unset", "password"], ["unset", "cors"], ["unset", "env", "A"], ["unset", "env", "A"], ["unset", "env", "MISSING"], ["unset", "port"]]
    for n, suffix in enumerate(unsets, 1): suffixes[f"U{n:02}"] = [suffix, ["get"]]
    if cid in suffixes:
        return ["service", *suffixes[cid][index - 1]]
    if cid.startswith("E01-"):
        return ["service", *{"E01-get":["get","m0r1-unknown"], "E01-set":["set","m0r1-unknown","x"], "E01-unset":["unset","m0r1-unknown"]}[cid]]
    for family, operation in (("E02", "get"), ("E03", "set"), ("E04", "unset")):
        if cid.startswith(family + "-"):
            key = cid.split("-", 1)[1]
            return ["service", operation, key, "extra"] if operation == "get" or operation == "unset" else ["service", operation, key, "x", "extra"]
    if cid == "E05": return ["service", "set", "env", "A"]
    if cid == "E06": return ["service", "unset", "env"]
    values = {"zero":"0", "high":"65536", "fraction":"1.5", "text":"abc", "infinity":"Infinity"}
    if cid.startswith("E07-"): return ["service", "set", "port", values[cid[4:]]]
    cors = {"scheme":"ftp://one.example.test", "slash":"https://one.example.test/", "path":"https://one.example.test/path", "credentials":"https://u:p@one.example.test", "comma":"https://one.example.test,", "relative":"one.example.test"}
    if cid.startswith("E08-"): return ["service", "set", "cors", cors[cid[4:]]]
    path_args = ["db", "home", "data", "config", "cache", "state", "tmp", "bin", "log", "repos"]
    if cid == "P01": return ["debug", "paths"]
    if cid.startswith("P"):
        number = int(cid[1:])
        key = ("config" if number in (12,13) else "home" if number == 14 else "db" if number >= 15 else path_args[number-2])
        return ["debug", "paths", key]
    return None


def _validate_step_result(case, index, step):
    cid = case["id"]
    stdout = _decode(step["stdout_base64"], f"{cid}:{index} stdout")
    stderr = _decode(step["stderr_base64"], f"{cid}:{index} stderr")
    if cid.startswith("P"):
        expected = _expected_path_stdout(cid)
        if step["exit_code"] != 0 or stderr or stdout != expected:
            raise AssertionError(f"{cid}:{index}: path selector result")
        return
    if cid.startswith("E"):
        if step["exit_code"] != 1 or stdout:
            raise AssertionError(f"{cid}:{index}: handler rejection result")
        key = cid.split("-", 1)[1] if cid.startswith(("E02-", "E03-", "E04-")) else None
        messages = {
            "E01": "Unknown service config key: m0r1-unknown",
            "E02": f"Usage: opencode service get {key}", "E03": f"Usage: opencode service set {key} <value>",
            "E04": f"Usage: opencode service unset {key}", "E05": "Usage: opencode service set env <key> <value>",
            "E06": "Usage: opencode service unset env <key>", "E07": "Port must be between 1 and 65535",
            "E08": "CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes",
        }
        family = cid.split("-", 1)[0]
        if messages[family].encode() not in stderr:
            raise AssertionError(f"{cid}:{index}: required public diagnostic missing")
        return
    if step["exit_code"] != 0 or stderr:
        raise AssertionError(f"{cid}:{index}: successful service operation result")
    if cid in ("S01", "S05", "S06") and index == 1:
        expected = b"{}\n"
    elif cid == "S02": expected = [b"\n", b"\n", b"[]\n", b"{}\n", b"\n"][index-1]
    elif cid in ("S03", "S07") and index == 1:
        expected = stdout
        if not re.fullmatch(rb"[A-Za-z0-9_-]{43}\n", expected):
            raise AssertionError(f"{cid}:{index}: generated password shape")
    elif cid in ("S03", "S07") and index == 2:
        previous = _decode(case["steps"][0]["stdout_base64"], f"{cid}:1 stdout")
        if stdout != previous:
            raise AssertionError(f"{cid}:{index}: generated password stability")
        expected = previous
    elif cid == "S03" and index == 3:
        expected = b"{}\n"
    elif cid == "S07" and index == 3:
        public = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
        public.pop("password")
        expected = (json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode()
    elif cid == "S04":
        seed = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
        public = dict(seed)
        public.pop("password")
        expected = [(json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode(), b"127.0.0.2\n", b"4098\n", b"m0r1-fixture-password\n", (json.dumps(seed["cors"], ensure_ascii=False, indent=2) + "\n").encode(), (json.dumps(seed["env"], ensure_ascii=False, indent=2) + "\n").encode(), b"alpha\n", b"\n"][index-1]
    elif cid in ("S01", "S05", "S06") and index > 1:
        expected = [b"\n", b"{}\n"][index-2] if index < 3 else b"{}\n"
    elif cid in ("M01", "M02", "M03", "M04", "M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12", "U01", "U02", "U03", "U04", "U05", "U06", "U07", "U08"):
        if index == 1:
            expected = b""
        else:
            expected = _expected_mutation_get(cid)
    elif cid == "S01":
        expected = b"{}\n"
    else:
        expected = stdout
    if stdout != expected:
        raise AssertionError(f"{cid}:{index}: stdout bytes")


def _expected_path_stdout(cid):
    mapping = {
        "home":"/sandbox/test-home", "data":"/sandbox/xdg/data/opencode", "bin":"/sandbox/xdg/cache/opencode/bin",
        "log":"/sandbox/xdg/data/opencode/log", "repos":"/sandbox/xdg/data/opencode/repos", "cache":"/sandbox/xdg/cache/opencode",
        "config":"/sandbox/config", "state":"/sandbox/xdg/state/opencode", "tmp":"/tmp/opencode",
        "db":"/sandbox/xdg/data/opencode/opencode-local.db",
    }
    number = int(cid[1:])
    key_order = ["home", "data", "cache", "config", "state", "tmp", "bin", "log", "repos", "db"]
    if number == 1:
        return "".join(f"{key:<10} {mapping[key]}\n" for key in key_order).encode()
    if number in range(2, 12):
        selector_order = ["db", "home", "data", "config", "cache", "state", "tmp", "bin", "log", "repos"]
        return (mapping[selector_order[number-2]] + "\n").encode()
    if number == 12: value = "/sandbox/xdg/config/opencode"
    elif number == 13: value = "/sandbox/override-config"
    elif number == 14: value = os.environ.get("HOME", "")
    elif number == 15: value = "/sandbox/xdg/data/opencode/nested/custom.db"
    elif number == 16: value = "/sandbox/db/custom.db"
    elif number == 17: value = ":memory:"
    elif number in (18, 19): value = "/sandbox/xdg/data/opencode/opencode.db"
    elif number in (20, 21): value = mapping["db"]
    elif number == 22: value = "/sandbox/xdg/data/opencode/nested/custom.db"
    else: value = "/sandbox/xdg/data/opencode"
    return (value + "\n").encode()


def _expected_mutation_get(cid):
    config = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
    config.pop("password")
    changes = {
        "M01": lambda c: c.update(hostname="127.0.0.9"), "M02": lambda c: c.update(hostname=""),
        "M03": lambda c: c.update(port=1), "M04": lambda c: c.update(port=65535),
        "M05": lambda c: c.update(port=1000), "M06": lambda c: c.update(port=16),
        "M09": lambda c: c.update(cors=["https://two.example.test"]),
        "M10": lambda c: c.update(cors=["https://two.example.test", "http://127.0.0.1:8080"]),
        "M11": lambda c: c["env"].update(A="replaced"), "M12": lambda c: c["env"].update(C=""),
    }
    if cid in ("M07", "M08"):
        # Password is intentionally omitted from whole-config getter output.
        pass
    elif cid.startswith("M"):
        changes[cid](config)
    elif cid == "U01": config.pop("hostname")
    elif cid == "U02": config.pop("port")
    elif cid == "U03": pass
    elif cid == "U04": config.pop("cors")
    elif cid == "U05": config["env"].pop("A")
    elif cid == "U06": config.pop("env")
    elif cid == "U07": pass
    elif cid == "U08": config = {}
    return (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()


def _validate_identity(identity):
    if identity is None:
        raise AssertionError("R1S01 missing identity evidence")
    if identity.get("baseline_commit") != "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a":
        raise AssertionError("R1S01 pinned baseline")
    if list(identity) != ["baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "build_profile", "verified"]:
        raise AssertionError("R1S01 identity field order")
    if not Path(identity.get("baseline_root", "")).is_absolute():
        raise AssertionError("R1S01 baseline root")
    if not re.fullmatch(r"[0-9a-f]{40}", identity.get("tree", "")):
        raise AssertionError("R1S01 tree identity")
    if identity.get("source_manifest", {}).get("count") != 7908:
        raise AssertionError("R1S01 source manifest count")
    if list(identity["source_manifest"]) != ["count", "sha256"]:
        raise AssertionError("R1S01 source manifest shape")
    if not re.fullmatch(r"[0-9a-f]{64}", identity.get("source_manifest", {}).get("sha256", "")):
        raise AssertionError("R1S01 source manifest digest")
    if not re.fullmatch(r"[0-9a-f]{64}", identity.get("lockfile_sha256", "")):
        raise AssertionError("R1S01 lockfile digest")
    bun = identity.get("bun", {})
    if list(bun) != ["path", "sha256", "version"] or not Path(bun.get("path", "")).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", bun.get("sha256", "")) or bun.get("version") != "1.4.2":
        raise AssertionError("R1S01 Bun identity")
    deps = identity.get("resolved_dependencies")
    if not isinstance(deps, list) or len(deps) != 134:
        raise AssertionError("R1S01 dependency record count")
    normalized = json.dumps(deps, ensure_ascii=False, separators=(",", ":")) + "\n"
    normalized = re.sub(r'"(?:[^"]*)"', lambda m: m.group(0).replace(identity.get("baseline_root", "\0"), "B"), normalized)
    if hashlib.sha256(normalized.encode()).hexdigest() != "ba25631b1fb938482e8ac9366dc79ebaa44b0fbfb827c0df140eb792b48bb7e3":
        raise AssertionError("R1S01 normalized dependency identity digest")
    dep_order = []
    for dep in deps:
        if list(dep) != ["specifier", "from", "resolved", "realpath", "package", "version", "sha256"]:
            raise AssertionError("R1S01 dependency record fields")
        if any(not isinstance(dep[key], str) or not dep[key] for key in ("specifier", "package")):
            raise AssertionError("R1S01 dependency name")
        if any(not Path(dep[key]).is_absolute() for key in ("from", "resolved", "realpath")):
            raise AssertionError("R1S01 dependency paths")
        if dep["version"] is not None and (not isinstance(dep["version"], str) or not dep["version"]):
            raise AssertionError("R1S01 dependency version")
        if not re.fullmatch(r"[0-9a-f]{64}", dep["sha256"]):
            raise AssertionError("R1S01 dependency entry digest")
        dep_order.append((dep["from"], dep["specifier"]))
    if dep_order != sorted(dep_order) or len(set(dep_order)) != len(dep_order):
        raise AssertionError("R1S01 dependency ordering/deduplication")
    if identity.get("verified") is not True or not isinstance(identity.get("verified"), bool):
        raise AssertionError("R1S01 identity not verified")
    profile = identity.get("build_profile", {})
    if list(profile) != ["cli_name", "version", "channel", "artifact", "conditions", "preload", "define", "bun_config", "tsconfig", "node_modules"]:
        raise AssertionError("R1S01 build profile fields")
    if profile["cli_name"] != "opencode" or profile["version"] != "local" or profile["channel"] != "local" or profile["artifact"] != "cli" or profile["conditions"] != "bun-default" or profile["preload"] != ["@opentui/solid/preload"] or profile["define"] is not False:
        raise AssertionError("R1S01 build profile values")
    for key, filename in (("bun_config", "bunfig.toml"), ("tsconfig", "tsconfig.json")):
        config = profile[key]
        if list(config) != ["source", "effective", "sha256"] or config["source"] != f"{identity['baseline_root']}/packages/cli/{filename}" or config["effective"] != f"/sandbox/cwd/{filename}" or not re.fullmatch(r"[0-9a-f]{64}", config["sha256"]):
            raise AssertionError(f"R1S01 {key} profile")
    modules = profile["node_modules"]
    if list(modules) != ["source", "effective", "readonly"] or modules != {"source": f"{identity['baseline_root']}/packages/cli/node_modules", "effective": "/sandbox/cwd/node_modules", "readonly": True}:
        raise AssertionError("R1S01 node_modules profile")


def _validate_isolation(isolation, mode="run", identity=None):
    if not isinstance(isolation, dict):
        raise AssertionError("R1S02 missing isolation")
    if list(isolation) != ["backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved"]:
        raise AssertionError("R1S02 isolation field order")
    if isolation["backend"] != "unshare+bwrap" or isolation["home_preserved"] is not True or isolation["uid_preserved"] is not True:
        raise AssertionError("R1S02 isolation profile")
    if not isinstance(isolation["tools"], list) or [item.get("name") for item in isolation["tools"]] != ["unshare", "bwrap"]:
        raise AssertionError("R1S02 tool inventory/order")
    for tool, version in zip(isolation["tools"], ("2.41.5", "0.12.0")):
        if list(tool) != ["name", "path", "sha256", "version"] or not Path(tool["path"]).is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", tool["sha256"]) or tool["version"] != version:
            raise AssertionError("R1S02 tool identity")
    controls = isolation.get("controls")
    names = ["uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input",
             "ipv4_denied", "ipv6_denied", "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"]
    if not isinstance(controls, list) or [x.get("name") for x in controls] != names:
        raise AssertionError("R1S02 control inventory/order")
    if any(x.get("status") != "pass" for x in controls):
        raise AssertionError("R1S02 control not passed")
    if any(not isinstance(x.get("evidence"), list) or not x["evidence"] or any(not isinstance(value, str) for value in x["evidence"]) for x in controls):
        raise AssertionError("R1S02 control evidence missing")
    if isolation.get("environment_names") != DEFAULT_ENV_NAMES:
        raise AssertionError("R1S02 environment names")
    if not isinstance(isolation.get("mounts"), dict) or list(isolation["mounts"]) != ["readonly", "writable"]:
        raise AssertionError("R1S02 mount evidence")
    for group in ("readonly", "writable"):
        paths = isolation["mounts"][group]
        if paths != sorted(paths) or any(not isinstance(path, str) or not Path(path).is_absolute() for path in paths):
            raise AssertionError(f"R1S02 {group} mounts")
        if len(paths) != len(set(paths)):
            raise AssertionError(f"R1S02 duplicate {group} mounts")
    baseline_root = identity.get("baseline_root") if identity else None
    if mode == "run" and not baseline_root:
        raise AssertionError("R1S02 run source root unavailable")
    readonly = isolation["mounts"]["readonly"]
    writable = isolation["mounts"]["writable"]
    if baseline_root:
        if baseline_root not in readonly or baseline_root in writable:
            raise AssertionError("R1S02 verified source projection mount")
        if any(path in ("/", "/home", "/root") or baseline_root.startswith(path.rstrip("/") + "/") for path in readonly if path != baseline_root):
            raise AssertionError("R1S02 broad source/host mount")
    if mode == "preflight":
        if any(path in readonly for path in ("/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules")):
            raise AssertionError("R1S02 application mounts present during preflight")
        protected_readonly = [baseline_root] if baseline_root else []
    else:
        required = {"/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules", f"{baseline_root}/packages/cli/node_modules"}
        if not required.issubset(set(readonly)):
            raise AssertionError("R1S02 official config/dependency mounts")
        if required.intersection(set(writable)):
            raise AssertionError("R1S02 read-only application mounts writable")
        protected_readonly = [baseline_root, *required]
    host_home = os.environ.get("HOME")
    if any(path in ("/", "/home") or (path == "/root" and path != host_home) for path in writable):
        raise AssertionError("R1S02 broad writable mount")
    if host_home and host_home in readonly:
        raise AssertionError("R1S02 host HOME exposed read-only")
    allowed_writable = {"/run", "/sandbox", "/tmp"}
    if host_home:
        allowed_writable.add(host_home)
    if any(path not in allowed_writable and not path.startswith(("/run/", "/sandbox/", "/tmp/")) for path in writable):
        raise AssertionError("R1S02 unsupported writable destination")
    if identity is not None and mode == "run":
        for dependency in identity["resolved_dependencies"]:
            realpath = dependency["realpath"]
            covering = [path for path in readonly if _path_is_at_or_below(realpath, path)]
            if not covering:
                raise AssertionError("R1S02 resolved dependency read-only mount")
            protected_readonly.append(max(covering, key=lambda path: len(Path(path).parts)))
    for protected in protected_readonly:
        if any(_path_is_at_or_below(path, protected) for path in writable):
            raise AssertionError("R1S02 writable overlay inside protected read-only input")
    limits = isolation.get("limits", {})
    if limits != {"process_timeout_ms": 15000, "stdout_bytes": 1048576, "stderr_bytes": 1048576}:
        raise AssertionError("R1S02 capture bounds")


def _path_is_at_or_below(path, parent):
    path_parts = Path(path).parts
    parent_parts = Path(parent).parts
    return path_parts[:len(parent_parts)] == parent_parts


def _validate_cleanup(cleanup, status, started, failure_code, identity=None):
    if not isinstance(cleanup, dict) or list(cleanup) != ["processes", "owned_paths", "complete"]:
        raise AssertionError("R1S02 cleanup shape")
    if not isinstance(cleanup["processes"], list) or not isinstance(cleanup["owned_paths"], list):
        raise AssertionError("R1S02 cleanup arrays")
    pids = []
    for process in cleanup["processes"]:
        if list(process) != ["pid", "start_identity", "stopped"] or not isinstance(process["pid"], int) or isinstance(process["pid"], bool) or process["pid"] <= 0 or not isinstance(process["start_identity"], str) or not process["start_identity"]:
            raise AssertionError("R1S02 process cleanup identity")
        if not isinstance(process["stopped"], bool):
            raise AssertionError("R1S02 process cleanup status")
        pids.append(process["pid"])
        if process.get("stopped") is not True and not (status == "incomplete" and failure_code == "cleanup_failed" and cleanup.get("complete") is False):
            raise AssertionError("R1S02 surviving child process")
    if pids != sorted(pids) or len(pids) != len(set(pids)):
        raise AssertionError("R1S02 process cleanup order")
    if cleanup["owned_paths"] != sorted(cleanup["owned_paths"], key=lambda item: item.get("path", "")):
        raise AssertionError("R1S02 cleanup path order")
    if len({item.get("path") for item in cleanup["owned_paths"]}) != len(cleanup["owned_paths"]):
        raise AssertionError("R1S02 duplicate cleanup path")
    for path in cleanup["owned_paths"]:
        if list(path) != ["path", "removed"] or not Path(path.get("path", "")).is_absolute() or not isinstance(path["removed"], bool):
            raise AssertionError("R1S02 unremoved owned path")
        if path.get("removed") is not True and not (status == "incomplete" and failure_code == "cleanup_failed" and cleanup.get("complete") is False):
            raise AssertionError("R1S02 unremoved owned path")
    if status == "complete" and cleanup["complete"] is not True:
        raise AssertionError("R1S02 incomplete cleanup")
    if not isinstance(cleanup["complete"], bool):
        raise AssertionError("R1S02 cleanup completion type")
    if cleanup["complete"] is False and (status != "incomplete" or failure_code != "cleanup_failed"):
        raise AssertionError("R1S02 cleanup failure consistency")
    if status == "incomplete" and failure_code == "cleanup_failed" and cleanup["complete"] is not False:
        raise AssertionError("R1S02 cleanup failure must remain incomplete")
    if (status == "complete" or started) and not cleanup["owned_paths"]:
        raise AssertionError("R1S02 empty cleanup after resource acquisition")
    if identity and identity.get("verified") is True and not cleanup["owned_paths"]:
        raise AssertionError("R1S02 verified projection missing from cleanup evidence")
    if identity is not None:
        protected = {identity.get("bun", {}).get("path", "")}
        external_dependencies = [item.get("realpath", "") for item in identity.get("resolved_dependencies", []) if "/node_modules/" in item.get("realpath", "") or not item.get("realpath", "").startswith(identity.get("baseline_root", "").rstrip("/") + "/")]
        if any(item["path"] == protected_path for item in cleanup["owned_paths"] for protected_path in protected):
            raise AssertionError("R1S02 external read-only input listed for cleanup")
        protected.update(external_dependencies)
        if any(external == item["path"] or external.startswith(item["path"].rstrip("/") + "/") for item in cleanup["owned_paths"] for external in protected):
            raise AssertionError("R1S02 external dependency ancestor listed for cleanup")


def expected_inventory():
    """Fixed public 78-scenario/117-child matrix, not capture-derived."""
    out = {}
    env = DEFAULT_ENV_NAMES
    def add(cid, fixture, n, delta=None, names=None):
        out[cid] = (fixture, delta or {}, n, names or env)
    add("S01", "absent", 1); add("S02", "absent", 5); add("S03", "absent", 3)
    add("S04", "full", 8); add("S05", "corrupt", 3); add("S06", "invalid-port", 3); add("S07", "empty-password", 3)
    for i in range(1, 13): add(f"M{i:02}", "full", 2)
    for i, fixture in enumerate(["full"] * 5 + ["single-env", "full", "absent"], 1): add(f"U{i:02}", fixture, 2)
    for cid, n in [("E01-get",1),("E01-set",1),("E01-unset",1)]: add(cid,"full",n)
    for family, keys in [("E02",["hostname","port","password","cors"]),("E03",["hostname","port","password","cors"]),("E04",["hostname","port","password","cors"])]:
        for key in keys: add(f"{family}-{key}","full",1)
    add("E05","full",1); add("E06","full",1)
    for n in ["zero","high","fraction","text","infinity"]: add(f"E07-{n}","full",1)
    for n in ["scheme","slash","path","credentials","comma","relative"]: add(f"E08-{n}","full",1)
    for i in range(1, 24):
        delta = {}
        if i == 12: delta = {"OPENCODE_CONFIG_DIR": None}
        if i == 13: delta = {"OPENCODE_CONFIG_DIR": "/sandbox/override-config", "XDG_CONFIG_HOME": "/sandbox/other-config"}
        if i == 14: delta = {"OPENCODE_TEST_HOME": None}
        if i == 15: delta = {"OPENCODE_DB": "nested/custom.db"}
        if i == 16: delta = {"OPENCODE_DB": "/sandbox/db/custom.db"}
        if i == 17: delta = {"OPENCODE_DB": ":memory:"}
        if i in (18,19,20,21): delta = {"OPENCODE_DISABLE_CHANNEL_DB": {18:"1",19:"true",20:"0",21:"false"}[i]}
        if i == 22: delta = {"OPENCODE_DB":"nested/custom.db", "OPENCODE_DISABLE_CHANNEL_DB":"1"}
        if i == 23: delta = {"OPENCODE_DB":""}
        names = sorted((set(env) - {k for k,v in delta.items() if v is None}) | {k for k,v in delta.items() if v is not None})
        add(f"P{i:02}","absent",1,delta,names)
    return out


def _fixture_bytes(name):
    path = Path(__file__).parent / "fixtures/service-full.json"
    if name == "absent": return None
    if name == "full": return path.read_bytes()
    if name == "empty-object": return b"{}\n"
    if name == "corrupt": return b"not-json\n"
    if name == "invalid-port": return (Path(__file__).parent / "fixtures/service-invalid-port.json").read_bytes()
    value = json.loads(path.read_text(encoding="utf-8"))
    if name == "empty-password": value["password"] = ""
    if name == "single-env": value["env"] = {"A": "alpha"}
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def _synthetic_stdout(cid, index):
    if cid.startswith("P"): return _expected_path_stdout(cid)
    if cid.startswith("E"): return b""
    if cid == "S01": return b"{}\n"
    if cid == "S02": return [b"\n", b"\n", b"[]\n", b"{}\n", b"\n"][index - 1]
    if cid == "S03": return b"A" * 43 + b"\n" if index < 3 else b"{}\n"
    if cid == "S07":
        if index < 3: return b"A" * 43 + b"\n"
        public = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8")); public.pop("password")
        return (json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode()
    if cid == "S04":
        seed = json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8")); public = dict(seed); public.pop("password")
        return [(json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode(), b"127.0.0.2\n", b"4098\n", b"m0r1-fixture-password\n", (json.dumps(seed["cors"], ensure_ascii=False, indent=2) + "\n").encode(), (json.dumps(seed["env"], ensure_ascii=False, indent=2) + "\n").encode(), b"alpha\n", b"\n"][index-1]
    if cid in ("S05", "S06"): return [b"{}\n", b"\n", b"{}\n"][index-1]
    if cid.startswith(("M", "U")): return b"" if index == 1 else _expected_mutation_get(cid)
    return b""


def _synthetic_stderr(cid):
    if not cid.startswith("E"): return b""
    key = cid.split("-", 1)[1] if cid.startswith(("E02-", "E03-", "E04-")) else None
    family = cid.split("-", 1)[0]
    messages = {
        "E01": "Unknown service config key: m0r1-unknown",
        "E02": f"Usage: opencode service get {key}", "E03": f"Usage: opencode service set {key} <value>",
        "E04": f"Usage: opencode service unset {key}", "E05": "Usage: opencode service set env <key> <value>",
        "E06": "Usage: opencode service unset env <key>", "E07": "Port must be between 1 and 65535",
        "E08": "CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes",
    }
    return (messages[family] + "\n").encode()


def synthetic_case(cid):
    fixture, delta, step_count, names = expected_inventory()[cid]
    current = _fixture_bytes(fixture)
    steps = []
    for index in range(1, step_count + 1):
        stdout = _synthetic_stdout(cid, index)
        stderr = _synthetic_stderr(cid)
        if cid in ("S03", "S07") and index == 1:
            config = {} if cid == "S03" else json.loads((Path(__file__).parent / "fixtures/service-full.json").read_text(encoding="utf-8"))
            config["password"] = "A" * 43
            current = (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()
        elif cid.startswith("M") and index == 1:
            current = _mutated_config(cid)
        elif cid.startswith("U") and index == 1:
            current = _mutated_config(cid)
        config_path = "/sandbox/config/service-local.json"
        if cid == "P12": config_path = "/sandbox/xdg/config/opencode/service-local.json"
        if cid == "P13": config_path = "/sandbox/override-config/service-local.json"
        def snapshot():
            return {
                "config": {"path": config_path, "exists": current is not None, "mode": 0o600 if current is not None else None, "bytes_base64": base64.b64encode(current).decode() if current is not None else None},
                "temporary": {"path": config_path + ".tmp", "exists": False, "mode": None, "bytes_base64": None},
                "registrations": [{"path": path, "exists": False} for path in REGISTRATION_PATHS],
                "database_file_exists": False,
            }
        before = snapshot()
        # Current state is already advanced for write steps, so restore the
        # public pre-child state represented by the seed/previous observation.
        if cid in ("S03", "S07") and index == 1:
            previous = None if cid == "S03" else _fixture_bytes("empty-password")
        elif cid.startswith(("M", "U")) and index == 1:
            previous = _fixture_bytes(fixture)
        else:
            previous = current
        before["config"] = {"path": config_path, "exists": previous is not None, "mode": 0o600 if previous is not None else None, "bytes_base64": base64.b64encode(previous).decode() if previous is not None else None}
        after = snapshot()
        argv = _expected_argv(cid, index)
        steps.append({
            "id": f"{cid}:{index}", "argv": argv, "environment_names": names, "qualification": "unproven",
            "before": before, "stdout_base64": base64.b64encode(stdout).decode(), "stderr_base64": base64.b64encode(stderr).decode(),
            "exit_code": 1 if cid.startswith("E") else 0, "signal": None, "timed_out": False, "output_limited": False,
            "elapsed_ms": 1, "after": after,
        })
    return {"id": cid, "fixture": fixture, "environment_delta": delta, "steps": steps}


def validate_case_evidence(case):
    cid = case["id"]
    expected = expected_inventory()[cid]
    if list(case) != ["id", "fixture", "environment_delta", "steps"] or case["fixture"] != expected[0] or case["environment_delta"] != expected[1] or len(case["steps"]) != expected[2]:
        raise AssertionError(f"{cid}: scenario public contract")
    for index, step in enumerate(case["steps"], 1):
        _ordered(step, STEP_KEYS, f"{cid}:{index}")
        if step["id"] != f"{cid}:{index}" or step["qualification"] != "unproven" or step["environment_names"] != expected[3] or step["argv"] != _expected_argv(cid, index):
            raise AssertionError(f"{cid}:{index}: public step contract")
        _validate_step_result(case, index, step)
        _validate_snapshot(step["before"], cid, index)
        _validate_snapshot(step["after"], cid, index)
    _validate_case_state(case)


def validate_selector_anchor(cid, argv, stdout):
    row = next((item for item in SELECTOR_ANCHORS if item[0] == cid), None)
    if row is None or argv != row[1] or stdout != row[2]:
        raise AssertionError(f"{cid}: literal selector ID/argv/stdout association")
    if _expected_argv(cid, 1) != argv:
        raise AssertionError(f"{cid}: selector argv oracle")
    step = {"stdout_base64":base64.b64encode(stdout.encode()).decode(), "stderr_base64":"", "exit_code":0}
    _validate_step_result({"id":cid}, 1, step)


def validate_p01_literal(argv, stdout):
    if argv != ["debug", "paths"]:
        raise AssertionError("P01 literal argv")
    step = {"stdout_base64":base64.b64encode(stdout.encode()).decode(), "stderr_base64":"", "exit_code":0}
    _validate_step_result({"id":"P01"}, 1, step)


class PublicContractTests(unittest.TestCase):
    def test_inventory_is_fixed_public_contract(self):
        inventory = expected_inventory()
        self.assertEqual(len(inventory), 78)
        self.assertEqual(sum(item[2] for item in inventory.values()), 117)
        self.assertEqual(list(inventory)[0], "S01")
        self.assertEqual(list(inventory)[-1], "P23")

    def test_mutations_are_rejected_by_public_adjudicator(self):
        # Small contract mutations exercise clause-specific rejection without
        # manufacturing a passing capture report from application observations.
        with self.assertRaisesRegex(AssertionError, "limitations"):
            validate_report({"schema_version":1,"task":TASK,"mode":"preflight","status":"blocked","failure_code":"isolation_failed","identity":None,"isolation":None,"cases":[],"cleanup":{"processes":[],"owned_paths":[],"complete":True},"limitations":[]}, "preflight")

    def test_synthetic_public_matrix_has_realistic_positive_cases(self):
        inventory = expected_inventory()
        self.assertEqual(len(inventory), 78)
        for cid in inventory:
            with self.subTest(case=cid):
                validate_case_evidence(synthetic_case(cid))

    def test_behavior_family_mutations_are_rejected(self):
        mutations = [
            ("S03", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b"short\n").decode())),
            ("S03", lambda c: c["steps"][0]["after"]["config"].update(bytes_base64=base64.b64encode((Path(__file__).parent / "fixtures/service-full.json").read_bytes()).decode())),
            ("S06", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b'{"hostname":"127.0.0.2","env":{"A":"alpha","B":"beta"}}\n').decode())),
            ("S07", lambda c: c["steps"][1].update(stdout_base64=base64.b64encode(b"B" * 43 + b"\n").decode())),
            ("S04", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b'{"password":"secret"}\n').decode())),
            ("M05", lambda c: c["steps"][1].update(stdout_base64=base64.b64encode(b'{"hostname":"127.0.0.2","port":1001}\n').decode())),
            ("M10", lambda c: c["steps"][1].update(stdout_base64=base64.b64encode(b'{"cors":["https://one.example.test"]}\n').decode())),
            ("E07-zero", lambda c: c["steps"][0].update(stderr_base64=base64.b64encode(b"Wrong port\n").decode())),
            ("E08-path", lambda c: c["steps"][0].update(stderr_base64=base64.b64encode(b"Wrong CORS\n").decode())),
            ("E07-zero", lambda c: c["steps"][0]["after"]["config"].update(bytes_base64=base64.b64encode(b"changed\n").decode())),
            ("U06", lambda c: c["steps"][0]["after"]["config"].update(bytes_base64=base64.b64encode(b'{"env":{"A":"alpha"}}\n').decode())),
            ("P01", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b"db         /wrong\n").decode())),
            ("P12", lambda c: c["steps"][0]["before"]["config"].update(path="/sandbox/config/service-local.json")),
            ("P12", lambda c: c["steps"][0].update(environment_names=DEFAULT_ENV_NAMES)),
            ("P13", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b"/sandbox/config\n").decode())),
            ("P17", lambda c: c["steps"][0].update(stdout_base64=base64.b64encode(b"/sandbox/db/memory\n").decode())),
            ("P23", lambda c: c["steps"][0]["after"].update(database_file_exists=True)),
            ("S04", lambda c: c["steps"][0]["after"]["registrations"][0].update(exists=True)),
        ]
        for cid, mutate in mutations:
            with self.subTest(case=cid):
                candidate = copy.deepcopy(synthetic_case(cid))
                mutate(candidate)
                with self.assertRaises(AssertionError):
                    validate_case_evidence(candidate)

    def test_private_home_destination_is_allowed_with_controls_and_cleanup(self):
        isolation = synthetic_private_home_isolation()
        source = os.environ["HOME"] + "/verified-source"
        isolation["mounts"]["readonly"].append(source)
        isolation["mounts"]["readonly"].sort()
        _validate_isolation(isolation, "preflight", {"baseline_root":source})
        cleanup = {"processes":[], "owned_paths":[{"path":"/tmp/private-home-backing", "removed":True}], "complete":True}
        _validate_cleanup(cleanup, "complete", 0, None)
        home = os.environ["HOME"]
        readonly_home = copy.deepcopy(isolation)
        readonly_home["mounts"]["readonly"].append(home)
        readonly_home["mounts"]["readonly"].sort()
        with self.assertRaisesRegex(AssertionError, "host HOME exposed read-only"):
            _validate_isolation(readonly_home, "preflight")
        unsupported = copy.deepcopy(isolation)
        unsupported["mounts"]["writable"].append("/etc")
        unsupported["mounts"]["writable"].sort()
        with self.assertRaisesRegex(AssertionError, "unsupported writable destination"):
            _validate_isolation(unsupported, "preflight")

    def test_private_writable_parents_preserve_more_specific_readonly_inputs(self):
        isolation = synthetic_private_home_isolation()
        source = "/private/verified-source"
        dependency_root = source + "/packages/cli/node_modules"
        readonly_inputs = [source, dependency_root, "/sandbox/cwd/bunfig.toml", "/sandbox/cwd/tsconfig.json", "/sandbox/cwd/node_modules"]
        isolation["mounts"]["readonly"].extend(readonly_inputs)
        isolation["mounts"]["readonly"].sort()
        identity = {"baseline_root":source, "resolved_dependencies":[{"realpath":dependency_root + "/pkg/index.js"}]}
        _validate_isolation(isolation, "run", identity)
        component_sibling = copy.deepcopy(isolation)
        component_sibling["mounts"]["writable"].append("/sandbox/cwd/node_modules-extra")
        component_sibling["mounts"]["writable"].sort()
        _validate_isolation(component_sibling, "run", identity)
        for overlay in (dependency_root, dependency_root + "/pkg/cache", "/sandbox/cwd/node_modules/pkg/cache"):
            with self.subTest(overlay=overlay):
                candidate = copy.deepcopy(isolation)
                candidate["mounts"]["writable"].append(overlay)
                candidate["mounts"]["writable"].sort()
                with self.assertRaises(AssertionError):
                    _validate_isolation(candidate, "run", identity)

    def test_literal_selector_rows_are_independently_anchored(self):
        for index, row in enumerate(SELECTOR_ANCHORS):
            cid, argv, stdout = row
            with self.subTest(case=cid):
                validate_selector_anchor(cid, argv, stdout)
                other = SELECTOR_ANCHORS[(index + 1) % len(SELECTOR_ANCHORS)]
                with self.assertRaises(AssertionError):
                    validate_selector_anchor(cid, argv, other[2])
                with self.assertRaises(AssertionError):
                    validate_selector_anchor(other[0], argv, stdout)

    def test_p01_literal_order_and_literal_wrong_order_negatives(self):
        validate_p01_literal(["debug", "paths"], P01_LITERAL_STDOUT)
        for wrong_order in (P01_PREVIOUS_WRONG_ORDER, P01_CACHE_CONFIG_SWAPPED):
            with self.subTest(order=wrong_order.splitlines()[2]):
                with self.assertRaises(AssertionError):
                    validate_p01_literal(["debug", "paths"], wrong_order)


if __name__ == "__main__":
    unittest.main()
