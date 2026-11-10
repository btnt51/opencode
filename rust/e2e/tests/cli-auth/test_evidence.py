"""Black-box adjudication of the frozen public M0-R1 auth evidence."""

import base64
import copy
import hashlib
import json
import os
import re
import stat
import unittest
from urllib.parse import parse_qsl, urlsplit
from pathlib import Path


CASE_IDS = ([f"A{i:02}" for i in range(1, 9)] + [f"S{i:02}" for i in range(1, 17)]
            + [f"N{i:02}" for i in range(1, 9)] + [f"K{i:02}" for i in range(1, 7)]
            + [f"F{i:02}" for i in range(1, 21)] + [f"O{i:02}" for i in range(1, 11)]
            + [f"C{i:02}" for i in range(1, 8)] + [f"I{i:02}" for i in range(1, 8)]
            + [f"E{i:02}" for i in range(1, 5)] + [f"D{i:02}" for i in range(1, 3)])
OBSERVATION_PATHS = ["/sandbox/config/.opencode/opencode.json", "/sandbox/config/.opencode/opencode.jsonc",
                     "/sandbox/config/cli.json", "/sandbox/config/opencode.json", "/sandbox/config/opencode.jsonc",
                     "/sandbox/markers/browser.log", "/sandbox/markers/form-answer.json"]
FROZEN_MANIFEST_SHA256 = "7df616bd56a77f8e58167b2ffc6e5abaefec67fc1fd0a59d130e600edffe3887"
FROZEN_MANIFEST_SHA256_BY_VERSION = {
    "1.3": FROZEN_MANIFEST_SHA256,
    "1.4": "8e5da41509ae32fbd98215b5479d9b2b1fe1718adcbf4d434155773aca26d1d6",
    "1.5": "234ecd3f7400f1aaddb73d782f9441fa753edd4221aadbf67d379fef2c7228f7",
}
FORM_EXPECTED = {
    "F01": '{"v":"a=b"}', "F02": '{"v":2.5}', "F03": '{"v":2}', "F04": '{"v":false}',
    "F05": '{"v":["a","b"]}', "F06": '{"v":"base"}', "F07": '{"v":"override"}',
    "F08": '{"v":"last"}', "F20": '{"gate":"on","v":"ok"}',
}
FORM_ANSWERS = {
    "F01": ["v=a=b"], "F02": ["v=2.5"], "F03": ["v=2"], "F04": ["v=false"], "F05": ['v=["a","b"]'],
    "F06": [], "F07": ["v=override"], "F08": ["v=first", "v=last"], "F09": ["broken"],
    "F10": ["other=x"], "F11": ["v=x"], "F12": ["v=oops"], "F13": ['v="2"'], "F14": ["v=1"],
    "F15": ["v=1.5"], "F16": ["v=x"], "F17": ["v=c"], "F18": ['v=["a","b"]'],
    "F19": ["v=true"], "F20": ["v=ok"],
}
E02_JSON = [{"id": "owned-auth", "name": "Owned Auth", "connections": [{"type": "credential", "id": "{{credential:A}}", "label": "Owned A", "method": "key"}]}]
PTY_INPUTS = {
    "K01": [[("Enter your Owned Auth API key", b"owned-key-a\r")]],
    "K02": [[("Enter your Owned Auth API key", b"owned-key-a\r")], [("Enter your Owned Auth API key", b"owned-key-b\r")]],
    "K03": [[("Owned key", b"owned-key-a\r")]],
    "K04": [[("Enter your Owned Auth API key", b"\x03")]],
    "K05": [[("Enter your Owned Auth API key", b"\r"), ("Required", b"owned-key-a\r")]],
    "O04": [[("Waiting for authorization", b"\x03")]],
    "O05": [[("Paste the authorization code", b"owned-code\r")]],
    "O07": [[("Paste the authorization code", b"owned-wrong-code\r")]],
    "C06": [[("Owned pending command progress", b"\x03")]],
    "I01": [[("Select integration", b"Owned Auth"), ("Owned Auth", b"\r"), ("Enter your Owned Auth API key", b"owned-key-a\r")]],
    "I02": [[("Select login method", b"\r")]],
    "I03": [[("Select integration", b"Owned Auth"), ("Owned Auth", b"\r"), ("Select Owned Auth account to log out", b"\r")]],
    "I04": [[("Select Owned Auth account to switch to", b"Owned A"), ("Owned A", b"\r")]],
    "I05": [[("Select integration", b"\x03")]],
    "I06": [[("Select Owned Auth account to switch to", b"\x03")]],
}
FORM_ERRORS = {
    "F09": "Expected --answer key=value", "F10": "Unknown form field: other",
    "F11": "Form field is not active: v", "F12": "Expected a JSON value for form field: v",
    "F13": "v: Expected a number", "F14": "v: Must be at least 2", "F15": "v: Expected an integer",
    "F16": "v: Must be at least 2 characters", "F17": "v: Select an available option",
    "F18": "v: Select at most 1", "F19": "External form field requires interactive confirmation: v",
}
FORM_FIELDS = {
    "N08": [{"key": "v", "type": "string"}],
    "F01": [{"key": "v", "type": "string", "required": True}],
    "F02": [{"key": "v", "type": "number", "required": True}],
    "F03": [{"key": "v", "type": "integer", "required": True}],
    "F04": [{"key": "v", "type": "boolean", "required": True}],
    "F05": [{"key": "v", "type": "multiselect", "required": True, "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}]}],
    "F06": [{"key": "v", "type": "string", "hidden": True, "default": "base"}],
    "F07": [{"key": "v", "type": "string", "hidden": True, "default": "base"}],
    "F08": [{"key": "v", "type": "string", "required": True}],
    "F09": [{"key": "v", "type": "string"}],
    "F10": [{"key": "v", "type": "string"}],
    "F11": [{"key": "gate", "type": "string", "hidden": True, "default": "off"}, {"key": "v", "type": "string", "required": True, "when": [{"key": "gate", "op": "eq", "value": "on"}]}],
    "F12": [{"key": "v", "type": "number"}],
    "F13": [{"key": "v", "type": "number"}],
    "F14": [{"key": "v", "type": "number", "minimum": 2}],
    "F15": [{"key": "v", "type": "integer"}],
    "F16": [{"key": "v", "type": "string", "minLength": 2}],
    "F17": [{"key": "v", "type": "string", "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}], "custom": False}],
    "F18": [{"key": "v", "type": "multiselect", "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}], "maxItems": 1}],
    "F19": [{"key": "v", "type": "external", "url": "http://127.0.0.1:49378/authorize"}],
    "F20": [{"key": "gate", "type": "string", "hidden": True, "default": "on"}, {"key": "v", "type": "string", "required": True, "when": [{"key": "gate", "op": "eq", "value": "on"}]}],
}
NEGATIVE_OUTPUT = {
    "S04": "Integration name", "S05": "Integration not found", "S08": "Credential not found",
    "S09": "Credential label", "S10": "Credential not found", "S13": "Credential not found",
    "S14": "Credential label", "S15": "unset the environment variable", "S16": "No stored credentials",
    "N01": "Pass an integration ID or name", "N02": "Pass an integration ID or name",
    "N03": "Pass an integration ID or name", "N04": "Pass a credential ID or label",
    "N05": "Pass a credential ID or label", "N06": "Pass --method", "N07": "interactive terminal",
    "N08": "interactive terminal", "K04": "Cancelled", "O02": "Owned callback rejected",
    "O03": "Authorization expired", "O06": "interactive terminal", "O07": "Authentication failed",
    "O08": "Authentication failed", "O09": "method not found",
    "O10": "ambiguous", "C03": "Owned command failed", "C04": "Authentication command returned no credential",
    "C05": "authentication", "C06": "Canceled", "C07": "Unknown form field: v",
    "I05": "Cancelled", "I06": "Cancelled", "E01": "requires a password", "E02": "rejected the password", "E03": "Could not reach server",
    "E04": "cannot be combined", "D02": "Discovery failed",
}


class EvidenceError(AssertionError):
    pass


_COLLECTED_FAILURES = None
_VALIDATION_CONTEXT = None


def require(value, message):
    if not value:
        if _COLLECTED_FAILURES is not None:
            _COLLECTED_FAILURES.append(f"{_VALIDATION_CONTEXT}: {message}" if _VALIDATION_CONTEXT else message)
            return False
        raise EvidenceError(message)


def assess_independently(label, check):
    global _VALIDATION_CONTEXT
    previous = _VALIDATION_CONTEXT
    _VALIDATION_CONTEXT = label
    try:
        check()
    except (EvidenceError, KeyError, IndexError, TypeError, ValueError, UnicodeError) as exc:
        if _COLLECTED_FAILURES is None:
            raise
        if isinstance(exc, EvidenceError):
            detail = str(exc)
        elif isinstance(exc, json.JSONDecodeError):
            detail = "malformed JSON"
        elif isinstance(exc, UnicodeError):
            detail = "invalid UTF-8"
        else:
            detail = f"prerequisite/dependent check unavailable ({type(exc).__name__})"
        _COLLECTED_FAILURES.append(f"{label}: {detail}")
    finally:
        _VALIDATION_CONTEXT = previous


def fields(value, names, where):
    require(isinstance(value, dict), f"{where} must be an object")
    missing = set(names) - value.keys()
    require(not missing, f"{where} missing {', '.join(sorted(missing))}")


def require_fields(value, names, where):
    if not isinstance(value, dict):
        require(False, f"{where} must be an object")
        return False
    missing = set(names) - value.keys()
    require(not missing, f"{where} missing {', '.join(sorted(missing))}")
    return not missing


def b64(value, where):
    require(isinstance(value, str), f"{where} must be base64 text")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, base64.binascii.Error):
        raise EvidenceError(f"{where} is invalid base64") from None


def observed_bytes(value, where):
    try:
        return True, b64(value, where)
    except EvidenceError as exc:
        require(False, str(exc))
        return False, b""


def observed_json(raw, where):
    try:
        return True, json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        require(False, f"{where} malformed JSON")
        return False, None


def validate_observed_file(file):
    if not require_fields(file, ("path", "mode", "bytes_base64", "sha256"), "file observation"):
        return
    if file["mode"] is None:
        require(file["bytes_base64"] is None and file["sha256"] is None, "absent file has content metadata")
        return
    require(isinstance(file["mode"], int) and 0 <= file["mode"] <= 0o777, "observed file mode invalid")
    data = b64(file["bytes_base64"], "observed file")
    require(hashlib.sha256(data).hexdigest() == file["sha256"], "observed file digest mismatch")


def validate_pty_evidence(value, plan, elapsed_ms, where):
    if not require_fields(value, ("rows", "columns", "stdin_is_tty", "stdout_is_tty", "stderr_is_tty", "echo", "term", "inputs", "all_inputs_sent"), f"{where} PTY evidence"):
        return
    if not isinstance(value["inputs"], list) or not isinstance(plan.get("inputs"), list):
        require(False, f"{where} PTY input evidence must be an array")
        return
    require((value["rows"], value["columns"], value["stdin_is_tty"], value["stdout_is_tty"], value["stderr_is_tty"], value["echo"], value["term"])
            == (24, 100, True, True, False, False, "xterm-256color"), f"{where} PTY terminal contract mismatch")
    require(value["all_inputs_sent"] is True and len(value["inputs"]) == len(plan["inputs"]), f"{where} PTY inputs incomplete")
    last = -1
    for actual, wanted in zip(value["inputs"], plan["inputs"]):
        if not require_fields(actual, ("wait", "bytes_base64", "at_ms"), f"{where} PTY input"):
            continue
        require(actual["wait"] == wanted["wait"] and actual["bytes_base64"] == wanted["bytes_base64"]
                and isinstance(actual["at_ms"], int) and actual["at_ms"] >= last >= -1, f"{where} PTY input order/timing mismatch")
        last = actual["at_ms"]
        valid_input, input_bytes = observed_bytes(actual["bytes_base64"], f"{where} captured PTY bytes")
        if valid_input:
            expected_bytes = b64(wanted["bytes_base64"], f"{where} planned PTY bytes")
            require(input_bytes == expected_bytes, f"{where} captured PTY input bytes differ")
    if isinstance(elapsed_ms, int):
        require(last <= elapsed_ms, f"{where} PTY input exceeds elapsed time")


def json_file(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"cannot read public JSON evidence ({exc.__class__.__name__})") from None


def raw_hash(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        raise EvidenceError("cannot read frozen manifest bytes") from None


def expected_digest(manifest, digest):
    require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None,
            "fixture manifest SHA must be lowercase SHA-256")
    contract_version = json_file(manifest).get("contract_version")
    require(contract_version in FROZEN_MANIFEST_SHA256_BY_VERSION, "unsupported fixture manifest contract version")
    pinned_digest = FROZEN_MANIFEST_SHA256_BY_VERSION[contract_version]
    require(pinned_digest is None or digest == pinned_digest, f"fixture manifest is not the frozen v{contract_version} input")
    verify_raw_digest(manifest, digest)


def verify_raw_digest(manifest, digest):
    require(raw_hash(manifest) == digest, "fixture manifest SHA-256 does not match exact file bytes")


def validate_expectation(exp, case_id):
    fields(exp, ("exit_code", "signal", "stdout", "stderr", "files", "state_checks"), f"{case_id} expectation")
    for stream in ("stdout", "stderr"):
        out = exp[stream]
        fields(out, ("mode", "contains", "exact_base64", "json", "rows"), f"{case_id}.{stream}")
        require(out["mode"] in ("logical", "exact", "json", "table"), f"{case_id}.{stream} mode invalid")
        require(isinstance(out["contains"], list) and all(isinstance(x, str) for x in out["contains"]), f"{case_id}.{stream} contains malformed")
        if out["mode"] == "logical":
            require(isinstance(out["contains"], list) and out["exact_base64"] is None and out["json"] is None and out["rows"] is None,
                    f"{case_id}.{stream} logical expectation malformed")
        elif out["mode"] == "exact":
            require(out["contains"] == [] and isinstance(out["exact_base64"], str) and out["json"] is None and out["rows"] is None,
                    f"{case_id}.{stream} exact expectation malformed")
        elif out["mode"] == "json":
            require(out["contains"] == [] and out["exact_base64"] is None and out["json"] is not None and out["rows"] is None,
                    f"{case_id}.{stream} JSON expectation malformed")
        else:
            require(out["contains"] == [] and out["exact_base64"] is None and out["json"] is None and isinstance(out["rows"], list),
                    f"{case_id}.{stream} table expectation malformed")
    require(isinstance(exp["files"], list) and isinstance(exp["state_checks"], list), f"{case_id} frozen files/state must be arrays")
    for item in exp["files"]:
        fields(item, ("path", "exists", "bytes_base64", "json"), f"{case_id} expected file")
        require(isinstance(item["exists"], bool), f"{case_id} expected file existence malformed")
        if not item["exists"]:
            require(item["bytes_base64"] is None and item["json"] is None, f"{case_id} absent expected file has contents")
    for check in exp["state_checks"]:
        fields(check, ("confirmation_id", "source", "accounts"), f"{case_id} state expectation")
        require(check["source"] in ("http_body", "cli_stdout") and isinstance(check["accounts"], list), f"{case_id} state expectation malformed")


def validate_http_expectation(expected, case_id):
    fields(expected, ("status", "body_mode", "json", "accounts"), f"{case_id} HTTP expectation")
    require(isinstance(expected["status"], int) and expected["body_mode"] in ("empty", "json", "readiness", "accounts"), f"{case_id} HTTP expectation malformed")
    if expected["body_mode"] == "empty":
        require(expected["json"] is None and expected["accounts"] is None, f"{case_id} empty HTTP expectation has content")
    if expected["body_mode"] == "json":
        require(expected["json"] is not None and expected["accounts"] is None, f"{case_id} JSON HTTP expectation malformed")
    if expected["body_mode"] == "readiness":
        require(expected["json"] is None and expected["accounts"] is None, f"{case_id} readiness HTTP expectation malformed")
    if expected["body_mode"] == "accounts":
        require(expected["json"] is None and isinstance(expected["accounts"], list), f"{case_id} accounts HTTP expectation malformed")


def validate_manifest(manifest):
    fields(manifest, ("schema_version", "task", "contract_version", "baseline_commit", "fixtures"), "manifest")
    require(manifest["schema_version"] == 1 and manifest["task"] == "M0-R1-CLI-AUTH"
            and manifest["contract_version"] in FROZEN_MANIFEST_SHA256_BY_VERSION
            and manifest["baseline_commit"] == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "manifest public identity mismatch")
    require(isinstance(manifest["fixtures"], list) and [f.get("case_id") for f in manifest["fixtures"]] == CASE_IDS,
            "manifest must contain all 88 catalog cases in order")
    for fixture in manifest["fixtures"]:
        cid = fixture["case_id"]
        fields(fixture, ("case_id", "provenance", "files", "environment_overlay", "observation_paths",
                         "initial_accounts", "aliases", "steps"), f"fixture {cid}")
        require(fixture["provenance"] == "owned_synthetic" and fixture["initial_accounts"] == [], f"{cid} fixture provenance/initial state invalid")
        require(fixture["observation_paths"] == OBSERVATION_PATHS, f"{cid} observation paths mismatch")
        require(isinstance(fixture["environment_overlay"], dict)
                and fixture["environment_overlay"].get("BROWSER") == "/sandbox/config/owned-browser"
                and fixture["environment_overlay"].get("XDG_CURRENT_DESKTOP") == "X-Generic", f"{cid} common owned environment overlay mismatch")
        require(all(isinstance(k, str) and (v is None or isinstance(v, str)) for k, v in fixture["environment_overlay"].items()), f"{cid} environment overlay values invalid")
        env_owner_cases = {"A06", "A07", "A08", "S15"}
        require(("OWNED_AUTH_TOKEN" in fixture["environment_overlay"]) == (cid in env_owner_cases), f"{cid} owned credential environment fixture mismatch")
        require(isinstance(fixture["files"], list) and isinstance(fixture["aliases"], list) and isinstance(fixture["steps"], list), f"{cid} fixture arrays invalid")
        ids = []
        source_paths = set()
        sandbox_paths = set()
        for f in fixture["files"]:
            fields(f, ("source_path", "sandbox_path", "mode", "sha256"), f"{cid} fixture file")
            require(Path(f["source_path"]).is_absolute() and f["sandbox_path"].startswith("/sandbox/"), f"{cid} file path outside owned input/sandbox")
            require(isinstance(f["mode"], int) and 0 <= f["mode"] <= 0o777 and re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), f"{cid} file metadata invalid")
            require(f["source_path"] not in source_paths and f["sandbox_path"] not in sandbox_paths, f"{cid} duplicate fixture file path")
            source_paths.add(f["source_path"])
            sandbox_paths.add(f["sandbox_path"])
        for i, action in enumerate(fixture["steps"]):
            fields(action, ("id", "kind", "expected"), f"{cid} action")
            require(isinstance(action["id"], str) and action["id"] not in ids, f"{cid} duplicate action id")
            ids.append(action["id"])
            if action["kind"] == "cli":
                fields(action, ("argv", "stream_mode", "environment_overlay", "pty", "expected"), f"{cid} CLI action")
                require(isinstance(action["argv"], list) and action["stream_mode"] in ("pipe", "pty"), f"{cid} CLI action malformed")
                require((action["stream_mode"] == "pty") == (action["pty"] is not None), f"{cid} PTY plan mismatch")
                if action["pty"] is not None:
                    p = action["pty"]
                    fields(p, ("rows", "columns", "term", "echo", "inputs"), f"{cid} PTY plan")
                    require((p["rows"], p["columns"], p["term"], p["echo"]) == (24, 100, "xterm-256color", False), f"{cid} PTY plan dimensions mismatch")
            elif action["kind"] == "http":
                fields(action, ("method", "path", "authentication", "body", "expected"), f"{cid} HTTP action")
                require(action["method"] in ("GET", "POST", "PATCH", "DELETE") and action["authentication"] == "owned_service", f"{cid} HTTP action invalid")
                validate_http_expectation(action["expected"], cid)
            elif action["kind"] == "server_launch":
                fields(action, ("argv", "expected"), f"{cid} server launch action")
                require(action["argv"] == ["serve", "--service"], f"{cid} server launch argv mismatch")
                fields(action["expected"], ("exit_codes", "signals"), f"{cid} server launch expectation")
                if manifest["contract_version"] in ("1.4", "1.5"):
                    require(action["expected"] == {"exit_codes": [130], "signals": [None]}, f"{cid} v1.4 controlled server shutdown expectation mismatch")
            else:
                raise EvidenceError(f"{cid} unknown action kind")
            if action["kind"] == "cli":
                validate_expectation(action["expected"], cid)
        require(ids, f"{cid} has no actions")
        if cid in ("A01", "I07"):
            require(not any(a["kind"] in ("http", "server_launch") for a in fixture["steps"]), f"{cid} must not use managed service actions")
        if any(a["kind"] == "server_launch" for a in fixture["steps"]):
            launch_index = next(i for i, a in enumerate(fixture["steps"]) if a["kind"] == "server_launch")
            require(all(i > launch_index for i, a in enumerate(fixture["steps"]) if a["kind"] == "http"), f"{cid} public HTTP action precedes server launch")
        # Every catalog scenario includes the public inventory observation except the two declared exceptions.
        if cid not in ("A01", "I07"):
            require(any(a["kind"] == "http" and a.get("path", "").startswith("/api/integration") for a in fixture["steps"]),
                    f"{cid} lacks inventory/state observation action")
        require_catalog_cli(fixture, manifest["contract_version"])
        validate_fixture_aliases(fixture)
        validate_catalog_states(fixture, manifest["contract_version"])
    totals = (sum(a["kind"] == "cli" for f in manifest["fixtures"] for a in f["steps"]),
              sum(a["kind"] == "server_launch" for f in manifest["fixtures"] for a in f["steps"]),
              sum(a["kind"] == "http" for f in manifest["fixtures"] for a in f["steps"]),
              sum(len(f["aliases"]) for f in manifest["fixtures"]),
              sum(len(f["files"]) for f in manifest["fixtures"]))
    expected_totals = (93, 86, 397, 77, 880) if manifest["contract_version"] == "1.5" else (92, 86, 394, 76, 880)
    require(totals == expected_totals, f"v{manifest['contract_version']} frozen corpus totals mismatch")


def validate_owned_fixture_files(manifest, manifest_path):
    root = Path(manifest_path).resolve().parent
    for fixture in manifest["fixtures"]:
        for item in fixture["files"]:
            path = Path(item["source_path"]).resolve()
            try:
                path.relative_to(root)
            except ValueError:
                raise EvidenceError("declared fixture path escapes frozen input root") from None
            try:
                data = path.read_bytes()
                mode = stat.S_IMODE(path.stat().st_mode)
            except OSError:
                raise EvidenceError("declared owned fixture input is unavailable") from None
            require(hashlib.sha256(data).hexdigest() == item["sha256"] and mode == item["mode"], "owned fixture input hash/mode mismatch")
        if fixture["case_id"] in FORM_FIELDS:
            input_file = next((x for x in fixture["files"] if x["sandbox_path"] == "/sandbox/config/auth-fixture/input.json"), None)
            require(input_file is not None, f"{fixture['case_id']} form fixture schema file missing")
            configured = json_file(input_file["source_path"])
            require(json_equal(configured.get("fields"), FORM_FIELDS[fixture["case_id"]]), f"{fixture['case_id']} owned form schema contradicts public catalog")


def require_catalog_cli(fixture, contract_version):
    cid = fixture["case_id"]
    actions = [a for a in fixture["steps"] if a["kind"] == "cli"]
    argv = [a["argv"] for a in actions]
    require(argv == catalog_cli_argv(cid, contract_version), f"{cid} CLI argv does not match the frozen public catalog")
    planned_pty = PTY_INPUTS.get(cid)
    if planned_pty is None:
        require(all(a["stream_mode"] == "pipe" and a["pty"] is None for a in actions), f"{cid} must use pipe mode")
    else:
        require(len(actions) == len(planned_pty), f"{cid} PTY action count mismatch")
        for action, expected_inputs in zip(actions, planned_pty):
            require(action["stream_mode"] == "pty" and action["pty"] is not None, f"{cid} requires a PTY")
            planned = [(item["wait"], b64(item["bytes_base64"], f"{cid} planned PTY input")) for item in action["pty"]["inputs"]]
            require(planned == expected_inputs, f"{cid} ordered binary PTY input plan differs from public table")
    # Case semantics are anchored to the catalog's command family, not merely its frozen expected result.
    if cid == "A01":
        require(len(argv) == 1 and argv[0] == ["auth"], "A01 command does not match bare-auth catalog")
        fragments = ["manage AI providers and credentials", "opencode auth <subcommand> [flags]", "SUBCOMMANDS",
                     "list providers and credentials", "log in to a provider", "log out of a saved account",
                     "switch the active account for an integration"]
        out = actions[0]["expected"]["stdout"]
        require(out["mode"] == "logical" and out["contains"] == fragments, "A01 help contract fragments/order mismatch")
    if cid in ("A02", "A04") or cid.startswith("S") or cid in ("K06",):
        require(any("list" in a for a in argv) or any("switch" in a or "logout" in a for a in argv), f"{cid} missing catalog CLI operation")
    if cid.startswith("F"):
        login = next((a for a in argv if "login" in a), None)
        require(login is not None, f"{cid} missing form login")
        require(any(x in login for x in ("owned-form", "form")), f"{cid} does not target owned form integration")
        require(("--answer" not in login) if cid == "F06" else ("--answer" in login), f"{cid} answer presence differs from catalog")
        answers = [login[i + 1] for i, value in enumerate(login[:-1]) if value == "--answer"]
        require(answers == FORM_ANSWERS[cid], f"{cid} ordered --answer arguments differ from public catalog")
        marker = next((file for action in actions for file in action["expected"]["files"]
                       if file["path"] == "/sandbox/markers/form-answer.json"), None)
        require(marker is not None, f"{cid} marker expectation missing")
        if cid in FORM_EXPECTED:
            require(marker["exists"] is True and json_equal(marker["json"], json.loads(FORM_EXPECTED[cid])), f"{cid} exact marker expectation mismatch")
        else:
            require(marker["exists"] is False and marker["bytes_base64"] is None and marker["json"] is None, f"{cid} failed form must leave marker absent")
    if cid.startswith("E"):
        require(any("--server" in a for a in argv), f"{cid} missing server connection flag")
    if contract_version == "1.5" and cid in ("E01", "E02"):
        require(len(actions) == (1 if cid == "E01" else 2), f"{cid} explicit-server CLI action count mismatch")
        seed_actions = [a for a in fixture["steps"] if a["kind"] == "http" and a["method"] == "POST" and "/connect/key" in a["path"]]
        if cid == "E01":
            require(seed_actions == [], "E01 must start with an empty account inventory")
        else:
            require(len(seed_actions) == 1 and urlsplit(seed_actions[0]["path"]).path == "/api/integration/owned-auth/connect/key"
                    and seed_actions[0]["body"] == {"key": "owned-key-a", "label": "Owned A"}, "E02 must seed exactly Owned A once")
            alias = next((x for x in fixture["aliases"] if x["name"] == "A"), None)
            require(alias is not None and alias["producer_id"] == seed_actions[0]["id"], "E02 alias A must originate at the seed POST")
            if alias is not None:
                producer_index = next(i for i, step in enumerate(fixture["steps"]) if step["id"] == alias["producer_id"])
                confirmation_index = next(i for i, step in enumerate(fixture["steps"]) if step["id"] == alias["confirmation"]["id"])
                confirmation = fixture["steps"][confirmation_index]
                require(confirmation_index == producer_index + 1 and confirmation["kind"] == "http" and confirmation["method"] == "GET"
                        and urlsplit(confirmation["path"]).path == "/api/integration/owned-auth", "E02 seed alias must be immediately confirmed by single-integration GET")
        for action in actions:
            require(action["environment_overlay"].get("OPENCODE_SERVER_PASSWORD") is None, f"{cid} must remove legacy server password")
            checks = action["expected"]["state_checks"]
            require(len(checks) == 1, f"{cid} must inventory state after each explicit list")
            confirmation = next((step for step in fixture["steps"] if step["id"] == checks[0]["confirmation_id"]), None)
            require(confirmation is not None and confirmation["kind"] == "http" and confirmation["method"] == "GET"
                    and urlsplit(confirmation["path"]).path == "/api/integration", f"{cid} must verify complete inventory after each list")
        if cid == "E01":
            action = actions[0]
            require(action["environment_overlay"].get("OPENCODE_PASSWORD") is None and action["expected"]["exit_code"] == 1
                    and action["expected"]["stdout"]["mode"] == "exact"
                    and b64(action["expected"]["stdout"]["exact_base64"], "E01 stdout") == b""
                    and "Server at {{server_url}} did not provide a compatible V2 health response" in action["expected"]["stderr"]["contains"], "E01 frozen failure does not match public contract")
        else:
            wrong = actions[0]["environment_overlay"].get("OPENCODE_PASSWORD")
            correct = actions[1]["environment_overlay"].get("OPENCODE_PASSWORD")
            require(isinstance(wrong, str) and wrong and wrong != "{{service_password}}" and correct == "{{service_password}}", "E02 must freeze wrong then correct owned-password overlays")
            require(actions[0]["expected"]["exit_code"] == 1 and actions[0]["expected"]["stdout"]["mode"] == "exact"
                    and b64(actions[0]["expected"]["stdout"]["exact_base64"], "E02 wrong-password stdout") == b""
                    and "Server at {{server_url}} did not provide a compatible V2 health response" in actions[0]["expected"]["stderr"]["contains"], "E02 wrong-password expectation mismatch")
            require(actions[1]["expected"]["exit_code"] == 0 and actions[1]["expected"]["stderr"]["mode"] == "exact"
                    and b64(actions[1]["expected"]["stderr"]["exact_base64"], "E02 correct-password stderr") == b""
                    and json_equal(actions[1]["expected"]["stdout"]["json"], E02_JSON), "E02 correct-password JSON expectation mismatch")
    if cid == "E04":
        require(any("--standalone" in a and "--server" in a for a in argv), "E04 must exercise conflicting flags")
    if cid == "I07":
        require(len(argv) == 2 and all("--standalone" in a for a in argv), "I07 must use both standalone commands")
    if cid == "O07":
        action = next(a for a in actions if a["kind"] == "cli")
        require(all("owned-wrong-code" not in a for a in argv), "O07 code must not appear in argv")
    if cid == "C07":
        require(any("v=x" in a for a in argv), "C07 invalid answer missing")
    if cid == "K05":
        require(len(PTY_INPUTS[cid][0]) == 2, "K05 requires empty then valid key input")
    if cid in ("A02", "A03"):
        out = actions[0]["expected"]["stdout"]
        require(out["mode"] == ("exact" if cid == "A02" else "json"), f"{cid} empty-list output mode mismatch")
        if cid == "A02":
            require(b64(out["exact_base64"], "A02 expected empty output") == b"No authenticated integrations\n", "A02 empty-list bytes mismatch")
        else:
            require(out["json"] == [], "A03 empty-list JSON expectation mismatch")
    for action in actions:
        success = success_message(cid, action["argv"])
        if success:
            require(require_order("\n".join(action["expected"]["stdout"]["contains"]), success), f"{cid} frozen success expectation omits required message")
        out = action["expected"]["stdout"]
        if out["mode"] == "table":
            states = action["expected"]["state_checks"]
            require(bool(states) and out["rows"] == expected_table_rows(states[-1]["accounts"]), f"{cid} table rows contradict frozen inventory")
        if out["mode"] == "json" and action["expected"]["state_checks"]:
            inventory = action["expected"]["state_checks"][-1]["accounts"]
            require(json_equal(projected_accounts(out["json"]), projected_accounts(inventory)), f"{cid} JSON output contradicts frozen inventory")


def expected_table_rows(accounts):
    rows = []
    for account in accounts:
        for connection in account["connections"]:
            if connection["type"] == "credential":
                rows.append({"integration": account["name"], "source": connection["label"], "type": "stored"})
            elif connection["type"] == "env":
                rows.append({"integration": account["name"], "source": connection["name"], "type": "environment"})
    return rows


def expected_catalog_states(fixture, contract_version):
    cid = fixture["case_id"]
    def cred(alias, label, method="key"):
        return {"type": "credential", "id": f"{{{{credential:{alias}}}}}", "label": label, "method": method}
    def integ(integration_id, name, connections):
        return {"id": integration_id, "name": name, "connections": connections}
    def g(*connections):
        return integ("owned-auth", "Owned Auth", list(connections))
    def u(name="Other Auth"):
        return integ("owned-other", name, [cred("U", "Other Account")])
    def ordered(*accounts):
        return list(accounts)
    empty = []
    if cid == "A01":
        states = [None]
    elif cid == "E02" and contract_version == "1.5":
        state = ordered(g(cred("A", "Owned A")))
        states = [state, state]
    elif cid in ("N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08", "F09", "F10", "F11", "F12", "F13", "F14", "F15", "F16", "F17", "F18", "F19", "K04", "O02", "O03", "O04", "O06", "O07", "O08", "O09", "O10", "C03", "C04", "C05", "C06", "C07", "I05", "E01", "E02", "E03", "E04", "D02"):
        states = [empty]
    elif cid in ("A02", "A03"):
        states = [empty]
    elif cid in ("A04", "A05"):
        states = [ordered(g(cred("B", "Owned B"), cred("A", "Owned A")))]
    elif cid in ("A06", "A07"):
        states = [ordered(g({"type": "env", "name": "OWNED_AUTH_TOKEN"}))]
    elif cid == "A08":
        states = [ordered(g(cred("A", "Owned A"), {"type": "env", "name": "OWNED_AUTH_TOKEN"}))]
    elif cid in ("S01", "S02", "S03", "S06", "S07"):
        states = [ordered(u(), g(cred("A", "Owned A"), cred("B", "Owned B")))]
    elif cid == "S04":
        states = [ordered(g(cred("A", "Owned A")), u("Owned Auth"))]
    elif cid in ("S05", "S13"):
        states = [ordered(u(), g(cred("A", "Owned A")))]
    elif cid in ("S08", "S10"):
        states = [ordered(u(), g(cred("B", "Owned B"), cred("A", "Owned A")))]
    elif cid in ("S09", "S14"):
        states = [ordered(u(), g(cred("B", "Duplicate"), cred("A", "Duplicate")))]
    elif cid == "S11":
        states = [ordered(u(), g(cred("B", "Owned B"))), ordered(u())]
    elif cid == "S12":
        states = [ordered(u(), g(cred("A", "Owned A"))), ordered(u())]
    elif cid == "S15":
        states = [ordered(u(), g({"type": "env", "name": "OWNED_AUTH_TOKEN"}))]
    elif cid == "S16":
        states = [ordered(u())]
    elif cid == "K01":
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "K02":
        states = [ordered(g(cred("A", "Owned Auth"))), ordered(g(cred("B", "Owned Auth 2"), cred("A", "Owned Auth")))]
    elif cid == "K03":
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "K05":
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "K06":
        states = [ordered(g(cred("B", "Owned B"), cred("A", "Owned A")))]
    elif cid in ("F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08", "F20"):
        states = [ordered(integ("owned-form", "Owned Form", [cred("A", "Owned Form", "oauth")]))]
    elif cid in ("O01", "O05"):
        states = [ordered(g(cred("A", "Owned Auth", "oauth")))]
    elif cid in ("C01", "C02"):
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "I01":
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "I02":
        states = [ordered(g(cred("A", "Owned Auth")))]
    elif cid == "I03":
        states = [ordered(g(cred("A", "Owned A")))]
    elif cid == "I04":
        states = [ordered(g(cred("A", "Owned A"), cred("B", "Owned B")))]
    elif cid == "I06":
        states = [ordered(g(cred("B", "Owned B"), cred("A", "Owned A")))]
    elif cid == "I07":
        states = [ordered(g(cred("A", "Owned Auth"))), None]
    elif cid == "D01":
        states = [ordered(integ("http://127.0.0.1:49378", "127.0.0.1", [cred("A", "127.0.0.1")]))]
    else:
        raise EvidenceError(f"no public account-state catalog for {cid}")
    return states


def validate_catalog_states(fixture, contract_version):
    cli = [a for a in fixture["steps"] if a["kind"] == "cli"]
    expected = expected_catalog_states(fixture, contract_version)
    require(len(cli) == len(expected), f"{fixture['case_id']} CLI state catalog length mismatch")
    for index, (action, state) in enumerate(zip(cli, expected)):
        checks = action["expected"]["state_checks"]
        if state is None:
            require(checks == [], f"{fixture['case_id']} unexpected state check")
            if fixture["case_id"] == "I07":
                out = action["expected"]["stdout"]
                require(index == 1 and out["mode"] == "json" and json_equal(projected_accounts(out["json"]), projected_accounts(expected[0])), "I07 standalone JSON does not confirm persisted account")
            continue
        require(len(checks) == 1 and json_equal(checks[0]["accounts"], state), f"{fixture['case_id']} frozen state contradicts public catalog")


def catalog_cli_argv(cid, contract_version):
    simple = {
        "A01": [["auth"]], "A02": [["auth", "list"]], "A03": [["auth", "list", "--format", "json"]],
        "A04": [["auth", "list"]], "A05": [["auth", "list", "--format", "json"]],
        "A06": [["auth", "list"]], "A07": [["auth", "list", "--format", "json"]],
        "A08": [["auth", "list", "--format", "json"]],
        "S01": [["auth", "switch", "owned-auth", "{{credential:A}}"]],
        "S02": [["auth", "switch", "oWnEd AuTh", "{{credential:A}}"]],
        "S03": [["auth", "switch", "owned-auth///", "{{credential:A}}"]],
        "S04": [["auth", "switch", "Owned Auth", "{{credential:A}}"]],
        "S05": [["auth", "switch", "missing-auth", "{{credential:A}}"]],
        "S06": [["auth", "switch", "owned-auth", "{{credential:A}}"]],
        "S07": [["auth", "switch", "owned-auth", "oWnEd A"]],
        "S08": [["auth", "switch", "owned-auth", "missing-account"]],
        "S09": [["auth", "switch", "owned-auth", "Duplicate"]],
        "S10": [["auth", "switch", "owned-auth", "{{credential:U}}"]],
        "S11": [["auth", "logout", "owned-auth", "{{credential:A}}"], ["auth", "logout", "owned-auth", "{{credential:B}}"]],
        "S12": [["auth", "logout", "owned-auth", "oWnEd B"], ["auth", "logout", "owned-auth", "Owned A"]],
        "S13": [["auth", "logout", "owned-auth", "missing-account"]],
        "S14": [["auth", "logout", "owned-auth", "Duplicate"]],
        "S15": [["auth", "logout", "owned-auth", "anything"]], "S16": [["auth", "logout", "owned-auth", "anything"]],
        "N01": [["auth", "login"]], "N02": [["auth", "logout"]], "N03": [["auth", "switch"]],
        "N04": [["auth", "logout", "owned-auth"]], "N05": [["auth", "switch", "owned-auth"]],
        "N06": [["auth", "login", "owned-auth"]], "N07": [["auth", "login", "owned-auth", "--method", "key"]],
        "N08": [["auth", "login", "owned-form", "--method", "form"]],
        "K01": [["auth", "login", "owned-auth", "--method", "key"]],
        "K02": [["auth", "login", "owned-auth", "--method", "key"], ["auth", "login", "owned-auth", "--method", "key"]],
        "K03": [["auth", "login", "owned-auth", "--method", "oWnEd KeY"]],
        "K04": [["auth", "login", "owned-auth", "--method", "key"]],
        "K05": [["auth", "login", "owned-auth", "--method", "key"]],
        "K06": [["auth", "switch", "owned-auth", "{{credential:B}}"]],
        "O01": [["auth", "login", "owned-auth", "--method", "auto"]],
        "O02": [["auth", "login", "owned-auth", "--method", "failed"]],
        "O03": [["auth", "login", "owned-auth", "--method", "expired"]],
        "O04": [["auth", "login", "owned-auth", "--method", "pending"]],
        "O05": [["auth", "login", "owned-auth", "--method", "code"]],
        "O06": [["auth", "login", "owned-auth", "--method", "code"]],
        "O07": [["auth", "login", "owned-auth", "--method", "code"]],
        "O08": [["auth", "login", "owned-auth", "--method", "start-fail"]],
        "O09": [["auth", "login", "owned-auth", "--method", "missing-method"]],
        "O10": [["auth", "login", "owned-auth", "--method", "Duplicate"]],
        "C01": [["auth", "login", "owned-auth", "--method", "command"]],
        "C02": [["auth", "login", "owned-auth", "--method", "progress"]],
        "C03": [["auth", "login", "owned-auth", "--method", "nonzero"]],
        "C04": [["auth", "login", "owned-auth", "--method", "empty"]],
        "C05": [["auth", "login", "owned-auth", "--method", "missing"]],
        "C06": [["auth", "login", "owned-auth", "--method", "pending-command"]],
        "C07": [["auth", "login", "owned-auth", "--method", "command", "--answer", "v=x"]],
        "I01": [["auth", "login", "--method", "key"]], "I02": [["auth", "login", "owned-auth"]],
        "I03": [["auth", "logout"]], "I04": [["auth", "switch", "owned-auth"]],
        "I05": [["auth", "login"]], "I06": [["auth", "switch", "owned-auth"]],
        "I07": [["auth", "login", "owned-auth", "--method", "command", "--standalone"], ["auth", "list", "--standalone", "--format", "json"]],
        "E01": [["auth", "list", "--server", "{{server_url}}", "--format", "json"]],
        "E02": [["auth", "list", "--server", "{{server_url}}", "--format", "json"]],
        "E03": [["auth", "list", "--server", "http://127.0.0.1:49379", "--format", "json"]],
        "E04": [["auth", "list", "--server", "{{server_url}}", "--standalone", "--format", "json"]],
        "D01": [["auth", "login", "http://127.0.0.1:49378", "--method", "login"]],
        "D02": [["auth", "login", "http://127.0.0.1:49378/no-auth", "--method", "login"]],
    }
    if cid == "E02" and contract_version == "1.5":
        command = ["auth", "list", "--server", "{{server_url}}", "--format", "json"]
        return [command, command]
    if cid in simple:
        return simple[cid]
    if cid.startswith("F"):
        args = ["auth", "login", "owned-form", "--method", "form"]
        for answer in FORM_ANSWERS[cid]:
            args.extend(("--answer", answer))
        return [args]
    raise EvidenceError(f"no public CLI catalog for {cid}")


def validate_fixture_aliases(fixture):
    ids = {a["id"] for a in fixture["steps"]}
    seen = set()
    for alias in fixture["aliases"]:
        fields(alias, ("name", "integration_id", "label", "method", "producer_id", "confirmation"), "fixture alias")
        require(alias["name"] not in seen and alias["producer_id"] in ids, "fixture alias duplicate or producer missing")
        seen.add(alias["name"])
        require(alias["method"] in ("key", "oauth"), "fixture alias method invalid")
        c = alias["confirmation"]
        fields(c, ("id", "source", "pointer"), "alias confirmation")
        require(c["id"] in ids and c["source"] in ("http_body", "cli_stdout") and c["pointer"].startswith("/"), "alias confirmation reference invalid")
        require(c["pointer"] == ("/data/connections/0/id" if c["source"] == "http_body" else "/0/connections/0/id"), "alias confirmation pointer differs from public endpoint contract")
    def inspect(value, path=()):
        if isinstance(value, dict):
            for key, child in value.items():
                inspect(child, path + (key,))
        elif isinstance(value, list):
            for child in value:
                inspect(child, path)
        elif isinstance(value, str):
            for token in re.findall(r"\{\{([^{}]+)}}", value):
                require(token in ("server_url", "service_password") or token.startswith("credential:") and token[11:] in seen,
                        "fixture uses an undeclared substitution")
                if token == "service_password":
                    require("environment_overlay" in path, "service password substitution is only valid in client environment")
    inspect(fixture)


def normalize_logical(data):
    text = data.decode("utf-8", errors="strict")
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    return text.replace("\r\n", "\n")


def resolve(value, aliases, server_url=None):
    if isinstance(value, str):
        value = value.replace("{{server_url}}", server_url or "{{server_url}}")
        def credential(match):
            name = match.group(1)
            require(name in aliases, "declared output/request references an undeclared case alias")
            return aliases[name]["value"]
        return re.sub(r"\{\{credential:([^}]+)}}", credential, value)
    if isinstance(value, list):
        return [resolve(v, aliases, server_url) for v in value]
    if isinstance(value, dict):
        return {k: resolve(v, aliases, server_url) for k, v in value.items()}
    return value


def query_pairs(path):
    return sorted(parse_qsl(urlsplit(path).query, keep_blank_values=True))


def projected_accounts(data):
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        if not require_fields(data, ("id", "name", "connections"), "account projection integration"):
            return []
        items = [data]
    else:
        require(False, "account projection must be an array or integration object")
        return []
    result = []
    for item in items:
        if not isinstance(item, dict):
            require(False, "account projection contains a non-object integration")
            return []
        if not require_fields(item, ("id", "name", "connections"), "account projection integration"):
            return []
        if not isinstance(item["connections"], list):
            require(False, "account projection connections must be an array")
            return []
        connections = []
        for connection in item["connections"]:
            if not isinstance(connection, dict):
                require(False, "account projection contains a non-object connection")
                return []
            kind = connection.get("type")
            if kind == "credential":
                if not require_fields(connection, ("id", "label", "method"), "credential projection"):
                    return []
                connections.append({key: connection[key] for key in ("type", "id", "label", "method") if key in connection})
            elif kind == "env":
                if not require_fields(connection, ("name",), "environment projection"):
                    return []
                connections.append({key: connection[key] for key in ("type", "name") if key in connection})
            else:
                require(False, "account projection has an unknown connection type")
                return []
        if connections:
            result.append({"id": item["id"], "name": item["name"], "connections": connections})
    return result


def data_envelope(body):
    location = body.get("location") if isinstance(body, dict) else None
    if not isinstance(body, dict) or "data" not in body or not isinstance(location, dict) or location.get("directory") != "/sandbox/cwd":
        require(False, "HTTP response missing public data/location envelope")
        return None
    return body["data"]


def json_pointer(document, pointer):
    if pointer == "":
        return document
    require(pointer.startswith("/"), "RFC6901 pointer must begin with slash")
    value = document
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def generation(value, where):
    fields(value, ("pid", "start_identity"), where)
    require(isinstance(value["pid"], int) and value["pid"] > 0 and isinstance(value["start_identity"], str) and value["start_identity"], f"{where} generation invalid")


def validate_capture_limits(timed_out, output_limited, where):
    require(timed_out is False and output_limited is False, f"{where} timed out or was truncated")


def validate_alias_value(extracted, expected):
    require(isinstance(expected, str) and expected.startswith("cred_") and extracted == expected, "credential alias does not match public confirmation")


def validate_auxiliary_ancestry(mapping, owner, mappings_by_host):
    host = mapping["host"]
    host_key = (host["pid"], host["start_identity"])
    target = (owner["host"]["pid"], owner["host"]["start_identity"])
    parent = mapping["parent_host"]
    cursor = (parent["pid"], parent["start_identity"])
    visited = {host_key}
    while cursor != target:
        if cursor not in mappings_by_host:
            require(False, "auxiliary owner ancestry has missing intermediate generation")
            return
        if cursor in visited:
            require(False, "auxiliary owner ancestry contains a cycle")
            return
        visited.add(cursor)
        parent_mapping = mappings_by_host[cursor]
        if parent_mapping["role"] not in ("control", "command", "browser", "descendant"):
            require(False, "auxiliary owner ancestry conflicts with actor mapping")
            return
        parent = parent_mapping["parent_host"]
        cursor = (parent["pid"], parent["start_identity"])
    require(host_key != target, "auxiliary process generation conflicts with owner actor")


def validate_cleanup_complete(value):
    require(value is True, "cleanup incomplete")


def json_equal(actual, expected):
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is bool and type(expected) is bool and actual is expected
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return actual == expected
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(json_equal(a, b) for a, b in zip(actual, expected))
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(json_equal(actual[k], expected[k]) for k in actual)
    return type(actual) is type(expected) and actual == expected


def validate_output(actual_b64, expected, aliases, where, server_url=None):
    raw = b64(actual_b64, where)
    mode = expected["mode"]
    if mode == "exact":
        require(raw == b64(expected["exact_base64"], f"{where} expected exact"), f"{where} exact bytes mismatch")
    elif mode == "logical":
        logical = normalize_logical(raw)
        require(require_order(logical, resolve(expected["contains"], aliases, server_url)), f"{where} logical fragments missing or out of order")
    elif mode == "json":
        decoded = json.loads(raw.decode("utf-8"))
        require(json_equal(decoded, resolve(expected["json"], aliases, server_url)), f"{where} JSON value mismatch")
        require(raw.endswith(b"\n") and json.dumps(decoded, ensure_ascii=False, indent=2).encode() + b"\n" == raw,
                f"{where} JSON formatting/final LF mismatch")
    elif mode == "table":
        require(raw.endswith(b"\n"), f"{where} table final LF missing")
        rows = expected["rows"]
        names = [r["integration"] for r in rows]
        width = max((len(n.encode("utf-16-le")) // 2 for n in names), default=0) + 2
        rendered = "".join(r["integration"] + " " * (width - len(r["integration"].encode("utf-16-le")) // 2)
                            + r["source"] + " " * (28 - len(r["source"])) + r["type"] + "\n" for r in rows)
        require(raw.decode("utf-8") == rendered, f"{where} exact table rows/padding mismatch")


def validate_cli_files(capture, expected_files, aliases, server_url=None):
    observed = {item["path"]: item for item in capture["after"]["files"] if isinstance(item, dict) and "path" in item}
    require(isinstance(expected_files, list), "expected CLI files must be an array")
    for expected in expected_files:
        if not require_fields(expected, ("path", "exists", "bytes_base64", "json"), "expected CLI file"):
            continue
        actual = observed.get(expected["path"])
        if not require_fields(actual, ("path", "mode", "bytes_base64", "sha256"), "observed CLI file"):
            require(False, "CLI file observation is missing or malformed")
            continue
        require((actual["mode"] is not None) == expected["exists"], "CLI file existence differs from frozen expectation")
        if not expected["exists"]:
            require(expected["bytes_base64"] is None and expected["json"] is None, "absent expected file has contents")
            continue
        require(expected["bytes_base64"] is None or expected["json"] is None, "expected file cannot specify both bytes and JSON")
        if expected["bytes_base64"] is not None:
            require(actual["bytes_base64"] == resolve(expected["bytes_base64"], aliases, server_url), "CLI file bytes differ")
        if expected["json"] is not None:
            valid_bytes, actual_bytes = observed_bytes(actual["bytes_base64"], "observed expected JSON file")
            if not valid_bytes:
                continue
            valid_json, actual_json = observed_json(actual_bytes, "observed expected JSON file")
            if valid_json:
                require(json_equal(actual_json, resolve(expected["json"], aliases, server_url)), "CLI file JSON differs")


def validate_cli_secrets(fixture, case, fixture_root):
    secrets = {b"owned-command-key", b"owned-key-a", b"owned-key-b", b"owned-other-key"}
    for item in fixture["files"]:
        path = Path(item["source_path"]).resolve()
        try:
            path.relative_to(fixture_root)
        except ValueError:
            raise EvidenceError("secret scan fixture path escapes owned input root") from None
        data = path.read_bytes()
        secrets.update(match.group(0) for match in re.finditer(rb"owned-[a-z0-9_-]*(?:key|access|refresh|grant|token)[a-z0-9_-]*", data, re.IGNORECASE))

    def collect(value, key=""):
        if isinstance(value, dict):
            for child_key, child in value.items():
                collect(child, str(child_key).lower())
        elif isinstance(value, list):
            for child in value:
                collect(child, key)
        elif isinstance(value, str) and key in {"key", "access", "refresh", "grant", "token", "owned_auth_token", "opencode_password", "opencode_server_password"} and value and not value.startswith("{{"):
            secrets.add(value.encode("utf-8"))

    for action in fixture["steps"]:
        collect(action.get("body"))
        collect(action.get("environment_overlay"))
    collect(fixture["environment_overlay"])
    for capture in case["steps"]:
        result = capture["result"]
        for stream in ("stdout_base64", "stderr_base64"):
            raw = b64(result[stream], "CLI secret scan")
            require(not any(secret in raw for secret in secrets), f"{fixture['case_id']} CLI stream leaked an owned key/grant value")


def validate_report(report, manifest, manifest_path, digest, validate_fixture_secrets=True):
    fields(report, ("schema_version", "task", "contract_version", "mode", "status", "failure_code", "identity",
                    "isolation", "fixture_manifest", "cases", "cleanup"), "report")
    require((report["schema_version"], report["task"], report["contract_version"], report["mode"], report["status"], report["failure_code"])
            == (1, "M0-R1-CLI-AUTH", manifest["contract_version"], "run", "captured", None), "report is not a successful full run or version-bound to its manifest")
    require(report["fixture_manifest"] == {"path": str(Path(manifest_path)), "sha256": digest}, "report does not bind exact supplied manifest")
    require(report["identity"] and report["isolation"], "identity/isolation evidence absent")
    cases = report["cases"]
    if not isinstance(cases, list):
        require(False, "report cases must be an array")
        cases = []
    observed_case_ids = [case.get("id") if isinstance(case, dict) else None for case in cases]
    require(observed_case_ids == CASE_IDS, "report must contain all 88 cases in order")
    require(len(manifest["fixtures"]) == len(cases), "manifest/report case count mismatch")
    server_failures = []
    for fixture, case in zip(manifest["fixtures"], cases):
        cid = fixture["case_id"]
        global _VALIDATION_CONTEXT
        _VALIDATION_CONTEXT = cid
        if not isinstance(case, dict):
            require(False, f"report case {cid} must be an object")
            continue
        for member in ("id", "fixture", "namespace_id", "server_url", "environment_overlay", "steps", "operations", "aliases", "process_mappings"):
            if member not in case:
                require(False, f"report case {cid} missing {member}")
        case = {**case}
        for member in ("steps", "operations", "aliases", "process_mappings"):
            if not isinstance(case.get(member), list):
                require(False, f"{cid} {member} must be an array")
                case[member] = []
        require(case.get("id") == case.get("fixture") == cid and case.get("namespace_id"), f"{cid} case identity mismatch")
        require(case.get("environment_overlay") == fixture["environment_overlay"], f"{cid} environment overlay differs")
        server_url = case.get("server_url")
        case["server_url"] = server_url
        require(server_url is None if cid in ("A01", "I07") else isinstance(server_url, str) and server_url.startswith("http://127.0.0.1:"), f"{cid} server URL placement mismatch")
        require(len(case["steps"]) == sum(a["kind"] == "cli" for a in fixture["steps"]), f"{cid} CLI capture count mismatch")
        require(sum(isinstance(a, dict) and a.get("purpose") == "catalog" for a in case["operations"]) == sum(a["kind"] != "cli" for a in fixture["steps"]), f"{cid} catalog HTTP/server capture count mismatch")
        require(sum(isinstance(a, dict) and a.get("purpose") == "infrastructure" for a in case["operations"]) <= 100, f"{cid} infrastructure request limit exceeded")
        captures = {}
        case_aliases = {}
        require(isinstance(case["aliases"], list), f"{cid} aliases must be an array")
        for alias in case["aliases"]:
            if not require_fields(alias, ("name", "integration_id", "label", "method", "producer_id", "confirmation", "value"), f"{cid} report alias"):
                continue
            require(alias["name"] not in case_aliases, f"{cid} repeated alias name")
            case_aliases[alias["name"]] = alias
        for capture in case["steps"]:
            if not require_fields(capture, ("id", "sequence_index", "argv", "stream_mode", "environment_overlay", "process_identity", "before", "result", "after"), f"{cid} CLI capture"):
                continue
            require(capture["id"] not in captures, f"{cid} duplicate CLI capture")
            captures[capture["id"]] = capture
            index = capture["sequence_index"]
            if not isinstance(index, int) or not 0 <= index < len(fixture["steps"]):
                require(False, f"{cid} bad CLI sequence_index")
                continue
            action = fixture["steps"][index]
            _VALIDATION_CONTEXT = f"{cid}/{action['id']}"
            require(action["kind"] == "cli" and capture["id"] == action["id"], f"{cid} CLI action join mismatch")
            require(capture["argv"] == resolve(action["argv"], case_aliases, case["server_url"]), f"{cid}:{action['id']} argv mismatch")
            require(capture["stream_mode"] == action["stream_mode"] and capture["environment_overlay"] == action["environment_overlay"], f"{cid}:{action['id']} launch mode mismatch")
            if not require_fields(capture["process_identity"], ("pid", "start_identity"), f"{cid} CLI process"):
                continue
            generation(capture["process_identity"], f"{cid} CLI process")
            for phase in ("before", "after"):
                obs = capture[phase]
                if not require_fields(obs, ("files",), f"{cid} {phase} observation"):
                    continue
                if not isinstance(obs["files"], list):
                    require(False, f"{cid} {phase} file observations must be an array")
                    continue
                require([f.get("path") for f in obs["files"]] == fixture["observation_paths"], f"{cid} observation paths/order mismatch")
                for f in obs["files"]:
                    file_path = f.get("path", "file") if isinstance(f, dict) else "file"
                    assess_independently(f"{cid}/{action['id']}/{phase}/{file_path}", lambda: validate_observed_file(f))
            result = capture["result"]
            if not require_fields(result, ("stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "pty"), f"{cid} CLI result"):
                continue
            validate_capture_limits(result["timed_out"], result["output_limited"], f"{cid} CLI")
            elapsed_ms = result.get("elapsed_ms")
            require(isinstance(elapsed_ms, int) and elapsed_ms >= 0, f"{cid}/{action['id']} elapsed time missing or invalid")
            require((result["exit_code"] is None) != (result["signal"] is None), f"{cid} exit/signal representation invalid")
            require((capture["stream_mode"] == "pty") == (result["pty"] is not None), f"{cid} PTY evidence presence mismatch")
            if result["pty"] is not None:
                assess_independently(f"{cid}/{action['id']}/pty", lambda: validate_pty_evidence(result["pty"], action["pty"], elapsed_ms, f"{cid}:{action['id']}"))
            exp = action["expected"]
            require((result["exit_code"], result["signal"]) == (exp["exit_code"], exp["signal"]), f"{cid}:{action['id']} exit mismatch")
            assess_independently(f"{cid}/{action['id']}/stdout", lambda: validate_output(result["stdout_base64"], exp["stdout"], case_aliases, f"{cid} stdout", case["server_url"]))
            assess_independently(f"{cid}/{action['id']}/stderr", lambda: validate_output(result["stderr_base64"], exp["stderr"], case_aliases, f"{cid} stderr", case["server_url"]))
            assess_independently(f"{cid}/{action['id']}/files", lambda: validate_cli_files(capture, exp["files"], case_aliases, case["server_url"]))
        assess_independently(f"{cid}/catalog-output", lambda: validate_catalog_observed_outputs(cid, captures, fixture, manifest["contract_version"], case["server_url"], case_aliases))
        _VALIDATION_CONTEXT = cid
        assess_independently(f"{cid}/operations", lambda: validate_operations(fixture, case, case_aliases, server_failures))
        assess_independently(f"{cid}/aliases", lambda: validate_report_aliases(fixture, case, captures))
        assess_independently(f"{cid}/state", lambda: validate_state_checks(fixture, captures, case))
        catalog_indices = [i for i, action in enumerate(fixture["steps"]) if action["kind"] != "cli"]
        cli_indices = [i for i, action in enumerate(fixture["steps"]) if action["kind"] == "cli"]
        observed_cli_indices = [c.get("sequence_index") if isinstance(c, dict) else None for c in case["steps"]]
        observed_catalog_indices = [o.get("sequence_index") for o in case["operations"] if isinstance(o, dict) and o.get("purpose") == "catalog"]
        require(observed_cli_indices == cli_indices and observed_catalog_indices == catalog_indices, f"{cid} capture arrays do not preserve catalog action order")
        all_indices = observed_cli_indices + observed_catalog_indices
        if all(isinstance(index, int) for index in all_indices):
            require(sorted(all_indices) == list(range(len(fixture["steps"]))), f"{cid} action sequence has a missing/duplicate capture")
        else:
            require(False, f"{cid} action sequence contains an unidentifiable capture index")
        if validate_fixture_secrets:
            assess_independently(f"{cid}/secret-scan", lambda: validate_cli_secrets(fixture, case, Path(manifest_path).resolve().parent))
        require(isinstance(case["process_mappings"], list), f"{cid} process_mappings must be array")
    assess_independently("identity/isolation", lambda: validate_identity_isolation(report["identity"], report["isolation"]))
    assess_independently("cleanup", lambda: validate_cleanup(report["cleanup"], cases, manifest["contract_version"]))
    for failure in server_failures:
        require(False, f"server launch outcome mismatch: {failure}")


def validate_catalog_observed_outputs(cid, captures, fixture, contract_version, server_url, aliases):
    stdout_all = "\n".join(normalize_logical(b64(c["result"]["stdout_base64"], "stdout")) for c in captures.values())
    stderr_all = "\n".join(normalize_logical(b64(c["result"]["stderr_base64"], "stderr")) for c in captures.values())
    joined = stdout_all + "\n" + stderr_all
    if contract_version == "1.5" and cid in ("E01", "E02"):
        diagnostic = f"Server at {server_url} did not provide a compatible V2 health response"
        actions = [a for a in fixture["steps"] if a["kind"] == "cli"]
        wrong = captures[actions[0]["id"]]["result"]
        require(b64(wrong["stdout_base64"], f"{cid} denial stdout") == b""
                and diagnostic in normalize_logical(b64(wrong["stderr_base64"], f"{cid} denial stderr")), f"{cid} denial diagnostic/channel mismatch")
        if cid == "E02":
            correct = captures[actions[1]["id"]]["result"]
            require(b64(correct["stderr_base64"], "E02 success stderr") == b""
                    and json_equal(json.loads(b64(correct["stdout_base64"], "E02 success stdout").decode()), resolve(E02_JSON, aliases, server_url)), "E02 correct owned password did not read existing account")
        return
    if contract_version == "1.5" and cid in ("E01", "E02"):
        diagnostic = f"Server at {server_url} did not provide a compatible V2 health response"
        actions = [a for a in fixture["steps"] if a["kind"] == "cli"]
        if cid == "E01":
            capture = captures[actions[0]["id"]]
            require(b64(capture["result"]["stdout_base64"], "E01 stdout") == b"" and diagnostic in normalize_logical(b64(capture["result"]["stderr_base64"], "E01 stderr")), "E01 compatible-health denial channel/message mismatch")
        else:
            wrong = captures[actions[0]["id"]]["result"]
            correct = captures[actions[1]["id"]]["result"]
            require(b64(wrong["stdout_base64"], "E02 wrong-password stdout") == b"" and diagnostic in normalize_logical(b64(wrong["stderr_base64"], "E02 wrong-password stderr")), "E02 wrong-password denial channel/message mismatch")
            require(b64(correct["stderr_base64"], "E02 correct-password stderr") == b"" and json_equal(json.loads(b64(correct["stdout_base64"], "E02 correct-password stdout").decode()), resolve(E02_JSON, aliases, server_url)), "E02 correct-password account-list success mismatch")
        return
    for key in (cid,):
        if key in FORM_EXPECTED:
            require(FORM_EXPECTED[key], "invalid internal form case map")
        if key in FORM_ERRORS:
            require(FORM_ERRORS[key] in stdout_all, f"{cid} lacks required stdout form diagnostic")
            require(not stderr_all, f"{cid} form diagnostic must leave stderr empty")
        expected = NEGATIVE_OUTPUT.get(key)
        if expected and key in ("E01", "E02", "E03", "E04"):
            require(expected.lower() in stderr_all.lower() and not stdout_all, f"{cid} connection diagnostic channel mismatch")
        elif expected:
            require(expected.lower() in stdout_all.lower(), f"{cid} lacks catalog stdout diagnostic")
    if cid in FORM_EXPECTED:
        require(not stderr_all, f"{cid} successful form must leave stderr empty")
    if cid in ("K04", "I05", "I06"):
        require(any(c["result"]["exit_code"] == 130 for c in captures.values()), f"{cid} prompt cancellation must exit 130")
    if cid in ("O04", "C06"):
        require(any(c["result"]["exit_code"] == 0 for c in captures.values()), f"{cid} polling cancellation must exit 0")
    if cid == "O07":
        require("UnexpectedStatus: 500" in stdout_all and not stderr_all, "O07 code rejection diagnostic/channel mismatch")
    if cid == "O03":
        require(all(c["result"]["elapsed_ms"] <= 40000 for c in captures.values()), "O03 expiry exceeded the public 40-second bound")
    if cid == "K05":
        require("Required" in stdout_all, "K05 missing required-field prompt after empty input")
    if cid == "O04":
        require("Waiting for authorization" in stdout_all, "O04 missing pending authorization prompt")
    if cid == "C02":
        require("Owned authentication progress" in stdout_all and not stderr_all, "C02 CLI progress/success channel mismatch")
    if cid == "C06":
        require("Owned pending command progress" in stdout_all and not stderr_all, "C06 CLI pending progress/cancellation channel mismatch")
    if cid == "A01":
        ordered = require_order(stdout_all, ["manage AI providers and credentials", "opencode auth <subcommand> [flags]",
                        "SUBCOMMANDS", "list providers and credentials", "log in to a provider",
                        "log out of a saved account", "switch the active account for an integration"])
        require(ordered and not stderr_all, "A01 help fragments/order or stderr mismatch")
    for action in fixture["steps"]:
        if action["kind"] != "cli":
            continue
        expected_success = success_message(cid, action["argv"])
        if expected_success:
            actual = captures[action["id"]]
            normalized = normalize_logical(b64(actual["result"]["stdout_base64"], "success stdout"))
            for text in expected_success:
                require(text in normalized, f"{cid} successful action lacks required public success message")


def require_order(text, fragments):
    cursor = 0
    for fragment in fragments:
        found = text.find(fragment, cursor)
        if found < 0:
            return False
        cursor = found + len(fragment)
    return True


def success_message(case_id, argv):
    command = "login" if "login" in argv else argv[1] if len(argv) > 1 else ""
    if command == "switch" and case_id in {"S01", "S02", "S03", "S06", "S07", "K06", "I04"}:
        return ["Switched account for Owned Auth", "Done"]
    if command == "logout" and case_id in {"S11", "S12", "I03"}:
        return ["Removed account from Owned Auth", "Done"]
    if command == "login" and case_id in {"K01", "K02", "K03", "K05", "O01", "O05", "C01", "C02", "I01", "I02", "I07", "D01"}:
        name = "Owned Form" if case_id.startswith("F") else "127.0.0.1" if case_id == "D01" else "Owned Auth"
        return [f"Connected to {name}", "Done"]
    if case_id.startswith("F") and case_id in {"F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08", "F20"}:
        return ["Connected to Owned Form", "Done"]
    return []


def validate_report_aliases(fixture, case, captures):
    require(isinstance(case["aliases"], list) and len(case["aliases"]) == len(fixture["aliases"]), f"{fixture['case_id']} alias count mismatch")
    case_values = set()
    for declared, observed in zip(fixture["aliases"], case["aliases"]):
        fields(observed, ("name", "integration_id", "label", "method", "producer_id", "confirmation", "value"), "report alias")
        for k in ("name", "integration_id", "label", "method", "producer_id", "confirmation"):
            require(observed[k] == declared[k], "report alias declaration differs from frozen manifest")
        producer_index = next(i for i, a in enumerate(fixture["steps"]) if a["id"] == declared["producer_id"])
        confirmation_index = next(i for i, a in enumerate(fixture["steps"]) if a["id"] == declared["confirmation"]["id"])
        require(producer_index < confirmation_index, "alias confirmation precedes producer")
        for intervening in fixture["steps"][producer_index + 1:confirmation_index]:
            if intervening["kind"] == "http" and "/connect/" in intervening["path"]:
                require(declared["integration_id"] not in intervening["path"], "alias confirmation follows another credential creation for its integration")
        value = observed["value"]
        require(isinstance(value, str) and value.startswith("cred_") and value not in case_values, "credential alias is invalid or reused within case")
        case_values.add(value)
        confirmation = declared["confirmation"]
        if confirmation["source"] == "http_body":
            matches = [o for o in case["operations"] if o.get("id") == confirmation["id"] and o.get("kind") == "http"]
            require(len(matches) == 1, "alias HTTP confirmation capture missing")
            require(matches[0]["result"]["status"] == 200, "alias HTTP confirmation failed")
            payload = json.loads(b64(matches[0]["result"]["body_base64"], "alias confirmation body").decode())
        else:
            matches = [c for c in captures.values() if c.get("id") == confirmation["id"]]
            require(len(matches) == 1, "alias CLI confirmation capture missing")
            payload = json.loads(b64(matches[0]["result"]["stdout_base64"], "alias confirmation stdout").decode())
        extracted = json_pointer(payload, confirmation["pointer"])
        validate_alias_value(extracted, value)
        producer = fixture["steps"][producer_index]
        if producer["kind"] == "cli":
            require(producer["expected"]["exit_code"] == 0, "alias producer CLI is not a successful frozen action")
        else:
            require(producer["kind"] == "http" and producer["expected"]["status"] == 204, "alias producer is not a successful credential creation")
        confirmation_action = fixture["steps"][confirmation_index]
        if confirmation["source"] == "http_body":
            expected_body = confirmation_action["expected"]
            require(expected_body["body_mode"] == "accounts", "alias confirmation is not a public accounts read")
            projected = projected_accounts(data_envelope(payload))
            declared_accounts = resolve(expected_body["accounts"], {record["name"]: record for record in case["aliases"]}, case.get("server_url"))
            require(json_equal(projected, projected_accounts(declared_accounts)), "alias confirmation account metadata does not match frozen declaration")
        else:
            expected_out = confirmation_action["expected"]["stdout"]
            require(expected_out["mode"] == "json", "CLI alias confirmation must be JSON list output")
            require(json_equal(projected_accounts(payload), projected_accounts(resolve(expected_out["json"], {record["name"]: record for record in case["aliases"]}, case.get("server_url")))), "alias CLI confirmation inventory mismatch")
        matching = [connection for item in projected_accounts(data_envelope(payload) if confirmation["source"] == "http_body" else payload)
                    if item["id"] == observed["integration_id"] for connection in item["connections"]
                    if connection["type"] == "credential" and connection["id"] == value]
        require(len(matching) == 1 and matching[0]["label"] == observed["label"] and matching[0]["method"] == observed["method"], "alias is not the unique declared integration/label/method credential")


def validate_operations(fixture, case, aliases, server_failures):
    catalog = [(i, a) for i, a in enumerate(fixture["steps"]) if a["kind"] != "cli"]
    ops = case["operations"]
    require(isinstance(ops, list), "operations must be array")
    require([o.get("sequence_index") for o in ops if isinstance(o, dict) and o.get("purpose") == "catalog"] == [i for i, _ in catalog], f"{fixture['case_id']} catalog operation indices/order mismatch")
    ids = set()
    for op in ops:
        label = f"{fixture['case_id']}/{op.get('id', 'operation')}" if isinstance(op, dict) else f"{fixture['case_id']}/operation"
        assess_independently(label, lambda: validate_operation_capture(fixture, case, aliases, op, ids, server_failures))
    for index, action in catalog:
        assess_independently(f"{fixture['case_id']}/{action['id']}/completeness", lambda: require(
            len([o for o in ops if isinstance(o, dict) and o.get("purpose") == "catalog" and o.get("sequence_index") == index]) == 1
            and next((o.get("id") for o in ops if isinstance(o, dict) and o.get("purpose") == "catalog" and o.get("sequence_index") == index), None) == action["id"],
            "catalog action missing or multiply captured"))


def validate_operation_capture(fixture, case, aliases, op, ids, server_failures):
    if not isinstance(op, dict):
        require_fields(op, ("id", "sequence_index", "purpose", "kind"), "operation capture")
        return
    require(op.get("id") not in ids, "duplicate operation capture id")
    ids.add(op.get("id"))
    if op.get("purpose") == "infrastructure":
        if not require_fields(op, ("id", "sequence_index", "purpose", "kind", "method", "path", "url", "authentication", "body_base64", "process_identity", "result"), "infrastructure operation"):
            return
        if not require_fields(op["result"], ("status", "body_base64", "error", "elapsed_ms"), "infrastructure HTTP result"):
            return
        require(op["sequence_index"] is None and op["kind"] == "http" and op["method"] == "GET"
                and urlsplit(op["path"]).path in ("/api/info", "/api/model/default", "/api/plugin", "/api/integration"), "invalid infrastructure request")
        require(op["authentication"] == "owned_service" and case["server_url"] is not None
                and urlsplit(op["url"]).hostname in ("127.0.0.1", "localhost", "::1")
                and urlsplit(op["url"]).netloc == urlsplit(case["server_url"]).netloc, "infrastructure request is not owned loopback")
        require(urlsplit(op["url"]).path == urlsplit(op["path"]).path and query_pairs(op["url"]) == query_pairs(op["path"]), "infrastructure URL pathname/query mismatch")
        require(op["result"]["error"] is None and op["result"]["status"] is not None, "infrastructure HTTP request failed")
        generation(op["process_identity"], "infrastructure HTTP process")
        return
    if not require_fields(op, ("id", "sequence_index", "purpose", "kind"), "catalog operation"):
        return
    index = op["sequence_index"]
    action = fixture["steps"][index] if isinstance(index, int) and 0 <= index < len(fixture["steps"]) else None
    require(action is not None and action["kind"] == op["kind"] and action["id"] == op["id"], "catalog operation does not join manifest action")
    if action is None:
        return
    if action["kind"] == "http":
        if not require_fields(op, ("id", "sequence_index", "purpose", "kind", "method", "path", "url", "authentication", "body_base64", "process_identity", "result"), "HTTP capture"):
            return
        if not require_fields(op["result"], ("status", "body_base64", "error", "elapsed_ms"), "HTTP result"):
            return
        expected_path = resolve(action["path"], aliases, case["server_url"])
        require(op["purpose"] == "catalog" and op["method"] == action["method"]
                and urlsplit(op["path"]).path == urlsplit(expected_path).path
                and query_pairs(op["path"]) == query_pairs(expected_path), "HTTP request path/query differs from manifest")
        require(op["authentication"] == "owned_service" and op["url"].startswith("http://127.0.0.1:")
                and case["server_url"] is not None and urlsplit(op["url"]).netloc == urlsplit(case["server_url"]).netloc, "HTTP not owned loopback authenticated")
        require(urlsplit(op["url"]).path == urlsplit(op["path"]).path and query_pairs(op["url"]) == query_pairs(op["path"]), "HTTP URL pathname/query mismatch")
        generation(op["process_identity"], "catalog HTTP process")
        valid_request, body = observed_bytes(op["body_base64"], "HTTP request body")
        if action["body"] is None:
            if valid_request:
                require(body == b"", "null HTTP body must be zero bytes")
        elif valid_request:
            valid_body, body_json = observed_json(body, "HTTP request body")
            if valid_body:
                require(json_equal(body_json, resolve(action["body"], aliases, case["server_url"])), "HTTP body differs from declared JSON")
        result = op["result"]
        expected = action["expected"]
        require(result["status"] == expected["status"] and result["elapsed_ms"] >= 0, "HTTP status/time differs from expectation")
        valid_response_bytes, response = observed_bytes(result["body_base64"], "HTTP response")
        if not valid_response_bytes:
            return
        if 200 <= expected["status"] < 300:
            require(result["error"] is None, "successful HTTP observation has transport error")
        if expected["body_mode"] == "empty":
            require(response == b"" and expected["json"] is None and expected["accounts"] is None, "HTTP empty response mismatch")
            return
        if expected["body_mode"] == "json":
            valid_response, payload = observed_json(response, "HTTP JSON response")
            if valid_response:
                require(expected["accounts"] is None and json_equal(payload, resolve(expected["json"], aliases, case["server_url"])), "HTTP JSON response mismatch")
                if isinstance(payload, dict) and "data" in payload:
                    data_envelope(payload)
                elif isinstance(resolve(expected["json"], aliases, case["server_url"]), dict) and "data" in resolve(expected["json"], aliases, case["server_url"]):
                    require(False, "HTTP JSON response missing public account-data envelope")
            return
        if expected["body_mode"] == "readiness":
            require(expected["json"] is None and expected["accounts"] is None, "readiness expectation has unrelated fields")
            valid_response, payload = observed_json(response, "HTTP readiness response")
            if valid_response:
                if not isinstance(payload, dict):
                    require(False, "HTTP readiness response must be a JSON object")
                    return
                location = payload.get("location")
                if not isinstance(location, dict) or location.get("directory") != "/sandbox/cwd":
                    require(False, "readiness response location mismatch")
                    return
                data = data_envelope(payload)
                require(data is None or isinstance(data, dict), "readiness data must be null or a model object")
            return
        if expected["body_mode"] == "accounts":
            require(expected["json"] is None and isinstance(expected["accounts"], list), "account response expectation malformed")
            valid_response, payload = observed_json(response, "HTTP account response")
            if valid_response:
                location = payload.get("location") if isinstance(payload, dict) else None
                if not isinstance(payload, dict) or "data" not in payload or not isinstance(location, dict) or location.get("directory") != "/sandbox/cwd":
                    require(False, "HTTP account response missing required data/location object envelope")
                    return
                actual = projected_accounts(data_envelope(payload))
                expected_accounts = projected_accounts(resolve(expected["accounts"], aliases, case["server_url"]))
                require(json_equal(actual, expected_accounts), "HTTP authenticated inventory differs from catalog")
            return
        require(False, "unknown HTTP expected body mode")
        return
    if not require_fields(op, ("id", "sequence_index", "purpose", "kind", "profile_id", "argv", "cwd", "process_identity", "result"), "server capture"):
        return
    if not require_fields(op["result"], ("stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms"), "server result"):
        return
    require(op["purpose"] == "catalog" and op["profile_id"] == "s" and op["argv"] == ["serve", "--service"] and op["cwd"] == "/sandbox/cwd", "server launch capture mismatch")
    generation(op["process_identity"], "server launch process")
    result = op["result"]
    validate_capture_limits(result["timed_out"], result["output_limited"], "server launch")
    require(result["elapsed_ms"] >= 0, "server elapsed time invalid")
    if result["exit_code"] not in action["expected"]["exit_codes"] or result["signal"] not in action["expected"]["signals"]:
        server_failures.append(f"{fixture['case_id']}/{action['id']}: actual exit_code={result['exit_code']!r}, signal={result['signal']!r}; expected exit_codes={action['expected']['exit_codes']!r}, signals={action['expected']['signals']!r}")


def validate_state_checks(fixture, captures, case):
    aliases = {a["name"]: a for a in case["aliases"]}
    http_by_id = {o.get("id"): o for o in case["operations"] if isinstance(o, dict) and o.get("kind") == "http"}
    for action in fixture["steps"]:
        if action["kind"] != "cli":
            continue
        for check in action["expected"]["state_checks"]:
            confirmation_id = check.get("confirmation_id", "state") if isinstance(check, dict) else "state"
            assess_independently(f"{fixture['case_id']}/{action['id']}/{confirmation_id}/state", lambda: validate_state_check(fixture, action, check, aliases, captures, case, http_by_id))


def validate_state_check(fixture, action, check, aliases, captures, case, http_by_id):
    if not require_fields(check, ("confirmation_id", "source", "accounts"), "state check"):
        return
    by_id = {item["id"]: (index, item) for index, item in enumerate(fixture["steps"])}
    if check["confirmation_id"] not in by_id:
        require(False, "state confirmation action missing")
        return
    require(by_id[check["confirmation_id"]][0] > by_id[action["id"]][0], "state confirmation must follow its CLI action")
    require(check["source"] in ("http_body", "cli_stdout"), "state source invalid")
    require((check["source"] == "http_body") == (by_id[check["confirmation_id"]][1]["kind"] == "http"), "state confirmation source/action mismatch")
    if not isinstance(check["accounts"], list):
        require(False, "state accounts must be complete array")
        return
    for integration in check["accounts"]:
        if not require_fields(integration, ("id", "name", "connections"), "expected integration"):
            continue
        require(isinstance(integration["connections"], list) and integration["connections"], "expected inventory contains an empty integration")
    names = [item.get("name") for item in check["accounts"] if isinstance(item, dict)]
    if "Owned Auth" in names and "Other Auth" in names:
        expected_ids = ["owned-auth", "owned-other"] if fixture["case_id"] == "S04" else ["owned-other", "owned-auth"]
        require([item.get("id") for item in check["accounts"] if isinstance(item, dict) and item.get("name") in ("Owned Auth", "Other Auth")] == expected_ids,
                f"{fixture['case_id']} authenticated integration display-name order mismatch")
    if check["source"] == "http_body":
        operation = http_by_id.get(check["confirmation_id"])
        if operation is None:
            require(False, "state confirmation HTTP read missing/failed")
            return
        if not require_fields(operation, ("result",), "state confirmation HTTP capture") or not require_fields(
                operation["result"], ("status", "body_base64", "error", "elapsed_ms"), "state confirmation HTTP result"):
            return
        require(operation["result"]["status"] == 200, "state confirmation HTTP read missing/failed")
        if operation["result"]["status"] != 200:
            return
        valid_bytes, body_bytes = observed_bytes(operation["result"]["body_base64"], "state response")
        if not valid_bytes:
            return
        valid_body, body = observed_json(body_bytes, "state HTTP confirmation")
        if not valid_body:
            return
        location = body.get("location") if isinstance(body, dict) else None
        if not isinstance(body, dict) or "data" not in body or not isinstance(location, dict) or location.get("directory") != "/sandbox/cwd":
            require(False, "state HTTP confirmation missing required data/location object envelope")
            return
        actual_accounts = projected_accounts(data_envelope(body))
        expected_accounts = projected_accounts(resolve(check["accounts"], aliases, case["server_url"]))
        require(json_equal(actual_accounts, expected_accounts), "complete HTTP account inventory differs from frozen state")
    else:
        capture = captures.get(check["confirmation_id"])
        if capture is None:
            require(False, "state confirmation CLI capture missing")
            return
        if not require_fields(capture, ("result",), "state confirmation CLI capture") or not require_fields(
                capture["result"], ("stdout_base64",), "state confirmation CLI result"):
            return
        valid_bytes, output_bytes = observed_bytes(capture["result"]["stdout_base64"], "state CLI output")
        if not valid_bytes:
            return
        valid_output, output = observed_json(output_bytes, "state CLI confirmation")
        if not valid_output:
            return
        actual_accounts = projected_accounts(output)
        expected_accounts = projected_accounts(resolve(check["accounts"], aliases, case["server_url"]))
        require(json_equal(actual_accounts, expected_accounts), "complete CLI account inventory differs from frozen state")
    for integration in check["accounts"]:
        for connection in integration["connections"]:
            if connection["type"] == "credential":
                if not require_fields(connection, ("type", "id", "label", "method"), "expected credential"):
                    continue
                require(connection["method"] in ("key", "oauth"), "expected credential method invalid")
                if connection["id"].startswith("{{credential:"):
                    name = connection["id"][13:-2]
                    require(name in aliases, "expected state refers to undeclared credential alias")
            else:
                if not require_fields(connection, ("type", "name"), "expected environment connection"):
                    continue
                require(connection["type"] == "env", "unknown expected connection type")


def validate_identity_isolation(identity, isolation):
    assess_independently("identity", lambda: validate_identity(identity))
    assess_independently("isolation", lambda: validate_isolation(isolation))


def validate_identity(identity):
    fields(identity, ("baseline_commit", "baseline_root", "tree", "source_manifest", "lockfile_sha256", "bun", "resolved_dependencies", "native_inputs", "identity_manifest", "build_configuration_sha256", "profiles", "verified"), "identity")
    require(identity["baseline_commit"] == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a" and identity["verified"] is True, "baseline identity not verified")
    require(Path(identity["baseline_root"]).is_absolute() and isinstance(identity["tree"], str), "identity root/tree invalid")
    fields(identity["source_manifest"], ("count", "sha256"), "source manifest identity")
    require(identity["source_manifest"]["count"] >= 0 and re.fullmatch(r"[0-9a-f]{64}", identity["source_manifest"]["sha256"]), "source manifest identity invalid")
    for digest in (identity["lockfile_sha256"], identity["build_configuration_sha256"], identity["identity_manifest"]["sha256"]):
        require(re.fullmatch(r"[0-9a-f]{64}", digest), "identity digest invalid")
    fields(identity["bun"], ("path", "sha256", "version"), "bun identity")
    require(Path(identity["bun"]["path"]).is_absolute() and re.fullmatch(r"[0-9a-f]{64}", identity["bun"]["sha256"]), "bun identity invalid")
    require(isinstance(identity["resolved_dependencies"], list) and isinstance(identity["native_inputs"], list) and isinstance(identity["profiles"], list) and identity["profiles"], "identity evidence arrays invalid")


def validate_isolation(isolation):
    fields(isolation, ("backend", "tools", "controls", "environment_names", "mounts", "limits", "home_preserved", "uid_preserved"), "isolation")
    require(isolation["backend"] == "unshare+bwrap" and isolation["home_preserved"] and isolation["uid_preserved"], "isolation backend/preservation mismatch")
    controls = isolation["controls"]
    required = {"uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden", "readonly_input",
                "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only", "pathname_unix_denied",
                "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup"}
    require(isinstance(controls, list) and {x.get("name") for x in controls} == required and len(controls) == len(required), "isolation controls missing/duplicated")
    for control in controls:
        fields(control, ("name", "status", "evidence"), "isolation control")
        require(control["status"] == "pass" and isinstance(control["evidence"], list), "isolation control failed or evidence malformed")
    require(isinstance(isolation["environment_names"], list) and all(isinstance(x, str) for x in isolation["environment_names"]), "isolation environment names invalid")
    fields(isolation["mounts"], ("readonly", "writable"), "isolation mounts")
    require(isinstance(isolation["mounts"]["readonly"], list) and isinstance(isolation["mounts"]["writable"], list), "isolation mount lists invalid")
    limit_names = ("process_timeout_ms", "http_timeout_ms", "scenario_timeout_ms", "scenario_teardown_ms", "build_timeout_ms",
                   "build_total_timeout_ms", "build_address_space_bytes", "run_timeout_ms", "stdout_bytes", "stderr_bytes")
    fields(isolation["limits"], limit_names, "isolation limits")
    require(all(isinstance(isolation["limits"][k], int) and isolation["limits"][k] > 0 for k in limit_names), "isolation limit invalid")


def validate_cleanup(cleanup, cases, contract_version):
    if not isinstance(cleanup, dict):
        require(False, "cleanup must be an object")
        return
    for member in ("processes", "owned_paths", "retained_artifacts", "complete"):
        if member not in cleanup:
            require(False, f"cleanup missing {member}")
    for member in ("processes", "owned_paths", "retained_artifacts"):
        if not isinstance(cleanup.get(member), list):
            require(False, f"cleanup {member} must be an array")
            cleanup[member] = []
    validate_cleanup_complete(cleanup.get("complete"))
    process_ids = set()
    for p in cleanup["processes"]:
        if not require_fields(p, ("pid", "start_identity", "stopped", "namespace_id"), "cleanup process"):
            continue
        key = (p["pid"], p["start_identity"])
        require(key not in process_ids and p["stopped"] is True, "owned process not uniquely stopped")
        process_ids.add(key)
    paths = set()
    for p in cleanup["owned_paths"]:
        if not require_fields(p, ("path", "removed", "namespace_id"), "cleanup path"):
            continue
        require(Path(p["path"]).is_absolute() and p["path"] not in paths and p["removed"] is True, "owned path remains or duplicates")
        paths.add(p["path"])
    for artifact in cleanup["retained_artifacts"]:
        if not require_fields(artifact, ("path", "sha256", "reason"), "retained artifact"):
            continue
        require(Path(artifact["path"]).is_absolute() and re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]) and artifact["reason"], "retained artifact metadata invalid")
        require(artifact["path"] not in paths, "retained artifact overlaps a path declared removed")
    mapped_cli = set()
    mapped_servers = set()
    for case_index, case in enumerate(cases):
        global _VALIDATION_CONTEXT
        cid = case.get("id", CASE_IDS[case_index]) if isinstance(case, dict) else CASE_IDS[case_index]
        _VALIDATION_CONTEXT = f"{cid}/cleanup"
        if not isinstance(case, dict):
            require(False, f"{cid} cleanup case must be an object")
            continue
        case_steps = case.get("steps", []) if isinstance(case.get("steps", []), list) else []
        case_operations = case.get("operations", []) if isinstance(case.get("operations", []), list) else []
        process_mappings = case.get("process_mappings", [])
        if not isinstance(process_mappings, list):
            require(False, f"{cid} cleanup process mappings must be an array")
            process_mappings = []
        cli_owners = {m["capture_id"]: m for m in process_mappings if isinstance(m, dict) and m.get("role") == "cli" and m.get("capture_id") is not None}
        server_owners = {m["operation_id"]: m for m in process_mappings if isinstance(m, dict) and m.get("role") == "server" and m.get("operation_id") is not None}
        mappings_by_host = {}
        for mapping in process_mappings:
            if not require_fields(mapping, ("namespace", "host", "parent_host", "role", "capture_id", "operation_id"), "process mapping"):
                continue
            if not require_fields(mapping["host"], ("pid", "start_identity"), "mapped host process"):
                continue
            host_key = (mapping["host"]["pid"], mapping["host"]["start_identity"])
            require(host_key not in mappings_by_host, "duplicate/conflicting process mapping generation")
            mappings_by_host[host_key] = mapping
        for mapping in process_mappings:
            if not require_fields(mapping, ("namespace", "host", "parent_host", "role", "capture_id", "operation_id"), "process mapping"):
                continue
            require(mapping["role"] in ("control", "server", "cli", "command", "browser", "descendant"), "unknown process role")
            if not require_fields(mapping["namespace"], ("pid", "start_identity"), "mapped namespace process") or not require_fields(mapping["host"], ("pid", "start_identity"), "mapped host process") or not require_fields(mapping["parent_host"], ("pid", "start_identity"), "mapped parent process"):
                continue
            generation(mapping["namespace"], "mapped namespace process")
            generation(mapping["host"], "mapped host process")
            generation(mapping["parent_host"], "mapped parent process")
            host = mapping["host"]
            host_key = (host["pid"], host["start_identity"])
            require((host.get("pid"), host.get("start_identity")) in process_ids, "mapped process lacks stopped cleanup record")
            if mapping["capture_id"] is not None:
                source = next((x for x in case_steps if isinstance(x, dict) and x.get("id") == mapping["capture_id"]), None)
                require(source is not None, "mapped CLI owner capture is absent")
                if mapping["role"] == "cli" and source is not None:
                    if require_fields(source, ("process_identity",), "mapped CLI owner capture"):
                        require(source["process_identity"] == mapping["namespace"], "CLI process mapping does not match captured generation")
                        if source["process_identity"] == mapping["namespace"]:
                            mapped_cli.add((cid, mapping["capture_id"]))
            if mapping["operation_id"] is not None:
                source = next((x for x in case_operations if isinstance(x, dict) and x.get("id") == mapping["operation_id"]), None)
                require(source is not None and source.get("kind") == "server_launch", "mapped server launch operation is absent")
                if mapping["role"] == "server" and source is not None:
                    if require_fields(source, ("process_identity",), "mapped server launch operation"):
                        require(source["process_identity"] == mapping["namespace"], "server process mapping does not match captured generation")
                        if source["process_identity"] == mapping["namespace"]:
                            mapped_servers.add((cid, mapping["operation_id"]))
            if mapping["role"] == "cli":
                require(mapping["capture_id"] is not None and mapping["operation_id"] is None, "CLI actor mapping must identify its capture")
            if mapping["role"] == "server":
                require(mapping["operation_id"] is not None and mapping["capture_id"] is None, "server actor mapping must identify its launch operation")
            if contract_version in ("1.4", "1.5") and mapping["role"] in ("command", "browser", "descendant"):
                require((mapping["capture_id"] is None) != (mapping["operation_id"] is None), "v1.4 auxiliary process requires exactly one CLI/server owner reference")
                owner = cli_owners.get(mapping["capture_id"]) if mapping["capture_id"] is not None else server_owners.get(mapping["operation_id"])
                require(owner is not None, "v1.4 auxiliary process owner actor mapping missing")
                if owner is not None:
                    validate_auxiliary_ancestry(mapping, owner, mappings_by_host)
    for case_index, case in enumerate(cases):
        cid = case.get("id", CASE_IDS[case_index]) if isinstance(case, dict) else CASE_IDS[case_index]
        if not isinstance(case, dict):
            continue
        case_steps = case.get("steps", []) if isinstance(case.get("steps", []), list) else []
        case_operations = case.get("operations", []) if isinstance(case.get("operations", []), list) else []
        case_mappings = case.get("process_mappings", []) if isinstance(case.get("process_mappings", []), list) else []
        expected_cli = {(cid, x["id"]) for x in case_steps if isinstance(x, dict) and "id" in x}
        expected_servers = {(cid, x["id"]) for x in case_operations if isinstance(x, dict) and x.get("kind") == "server_launch" and x.get("purpose") == "catalog" and "id" in x}
        require(expected_cli <= mapped_cli, f"{cid} captured CLI generation lacks host mapping/cleanup")
        require(expected_servers <= mapped_servers, f"{cid} captured server generation lacks host mapping/cleanup")
        for capture in case_steps:
            if isinstance(capture, dict) and "id" in capture:
                require(sum(m.get("role") == "cli" and m.get("capture_id") == capture["id"] for m in case_mappings) == 1,
                        f"{cid} CLI generation mapping missing or duplicated")
        for operation in case_operations:
            if isinstance(operation, dict) and operation.get("kind") == "server_launch" and operation.get("purpose") == "catalog":
                require(sum(isinstance(m, dict) and m.get("role") == "server" and m.get("operation_id") == operation["id"] for m in case_mappings) == 1,
                        f"{cid} server generation mapping missing or duplicated")
        if cid == "C06":
            require(any(isinstance(x, dict) and x.get("role") == "command" for x in case.get("process_mappings", [])), "C06 pending child lacks owned command mapping")


class SyntheticGuards(unittest.TestCase):
    def test_synthetic_raw_manifest_hash_binds_whitespace(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "manifest.json"
            p.write_bytes(b"{}\n")
            with self.assertRaisesRegex(EvidenceError, "exact file bytes"):
                verify_raw_digest(p, hashlib.sha256(b"{}").hexdigest())

    def test_synthetic_missing_cases_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "88 catalog"):
            validate_manifest({"schema_version": 1, "task": "M0-R1-CLI-AUTH", "contract_version": "1.3",
                               "baseline_commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "fixtures": []})

    def test_synthetic_truncated_capture_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "invalid base64"):
            b64("%", "synthetic stdout")

    def test_synthetic_timeout_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "timed out"):
            validate_capture_limits(True, False, "synthetic CLI")

    def test_synthetic_output_limit_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "truncated"):
            validate_capture_limits(False, True, "synthetic CLI")

    def test_synthetic_alias_mismatch_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "does not match"):
            validate_alias_value("cred_other", "cred_expected")

    def test_synthetic_e02_alias_substitution_accepts_generated_id(self):
        alias = {"name": "A", "value": "cred_example"}
        expected = resolve(E02_JSON, {"A": alias})
        self.assertEqual(expected[0]["connections"][0]["id"], "cred_example")
        self.assertTrue(json_equal(expected, [{"id": "owned-auth", "name": "Owned Auth", "connections": [
            {"type": "credential", "id": "cred_example", "label": "Owned A", "method": "key"}]}]))
        with self.assertRaisesRegex(EvidenceError, "does not match"):
            validate_alias_value("cred_other", alias["value"])
        with self.assertRaisesRegex(EvidenceError, "does not match"):
            validate_alias_value("{{credential:A}}", alias["value"])

    def test_synthetic_e02_catalog_adjudication_resolves_alias_and_rejects_bad_ids(self):
        manifest_path = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST")
        require(manifest_path, "frozen public manifest path is required")
        manifest = json_file(manifest_path)
        fixture = next(f for f in manifest["fixtures"] if f["case_id"] == "E02")
        server_url = "http://127.0.0.1:49378"
        alias = {**fixture["aliases"][0], "value": "cred_example"}
        aliases = {"A": alias}
        actions = [a for a in fixture["steps"] if a["kind"] == "cli"]
        denial = f"Server at {server_url} did not provide a compatible V2 health response.\n"
        expected_json = resolve(E02_JSON, aliases, server_url)

        def captures_with(success_json):
            return {
                actions[0]["id"]: {"result": {"stdout_base64": base64.b64encode(b"").decode(),
                                                  "stderr_base64": base64.b64encode(denial.encode()).decode()}},
                actions[1]["id"]: {"result": {"stdout_base64": base64.b64encode(json.dumps(success_json).encode()).decode(),
                                                  "stderr_base64": base64.b64encode(b"").decode()}},
            }

        validate_catalog_observed_outputs("E02", captures_with(expected_json), fixture, "1.5", server_url, aliases)
        mismatch = json.loads(json.dumps(expected_json))
        mismatch[0]["connections"][0]["id"] = "cred_other"
        with self.assertRaisesRegex(EvidenceError, "did not read existing account"):
            validate_catalog_observed_outputs("E02", captures_with(mismatch), fixture, "1.5", server_url, aliases)
        literal = json.loads(json.dumps(expected_json))
        literal[0]["connections"][0]["id"] = "{{credential:A}}"
        with self.assertRaisesRegex(EvidenceError, "did not read existing account"):
            validate_catalog_observed_outputs("E02", captures_with(literal), fixture, "1.5", server_url, aliases)

    def test_synthetic_auxiliary_ancestry_uses_full_generations(self):
        owner = {"host": {"pid": 10, "start_identity": "owner"}}
        mid = {"host": {"pid": 11, "start_identity": "mid"},
               "parent_host": {"pid": 10, "start_identity": "owner"}, "role": "descendant", "capture_id": "run"}
        child = {"host": {"pid": 12, "start_identity": "child"},
                 "parent_host": {"pid": 11, "start_identity": "mid"}}
        validate_auxiliary_ancestry(child, owner, {
            (11, "mid"): mid, (10, "owner"): {"role": "cli", "parent_host": {"pid": 1, "start_identity": "root"}}
        })

    def test_synthetic_auxiliary_ancestry_rejects_orphan_cycle_and_pid_only_match(self):
        owner = {"host": {"pid": 10, "start_identity": "owner"}}
        child = {"host": {"pid": 12, "start_identity": "child"},
                 "parent_host": {"pid": 10, "start_identity": "different-generation"},
                 "role": "command", "capture_id": "run", "operation_id": None}
        with self.assertRaisesRegex(EvidenceError, "missing intermediate"):
            validate_auxiliary_ancestry(child, owner, {})
        cycle = {"host": {"pid": 10, "start_identity": "different-generation"},
                 "parent_host": {"pid": 12, "start_identity": "child"}, "role": "descendant",
                 "capture_id": "run", "operation_id": None}
        with self.assertRaisesRegex(EvidenceError, "cycle"):
            validate_auxiliary_ancestry(child, owner, {
                (10, "different-generation"): cycle, (12, "child"): child
            })

    def test_synthetic_auxiliary_ancestry_rejects_conflicting_actor(self):
        owner = {"host": {"pid": 10, "start_identity": "owner"}}
        child = {"host": {"pid": 12, "start_identity": "child"},
                 "parent_host": {"pid": 11, "start_identity": "actor"}}
        actor = {"host": {"pid": 11, "start_identity": "actor"},
                 "parent_host": {"pid": 10, "start_identity": "owner"}, "role": "server"}
        with self.assertRaisesRegex(EvidenceError, "conflicts"):
            validate_auxiliary_ancestry(child, owner, {(11, "actor"): actor})

    def test_synthetic_v15_cleanup_adjudicates_each_auxiliary_mapping(self):
        cli_namespace = {"pid": 1, "start_identity": "cli-ns"}
        root_parent = {"pid": 2, "start_identity": "root"}
        child_namespace = {"pid": 3, "start_identity": "child-ns"}
        mid_namespace = {"pid": 4, "start_identity": "mid-ns"}
        cli_host = {"pid": 101, "start_identity": "cli-host"}
        child_host = {"pid": 102, "start_identity": "child-host"}
        mid_host = {"pid": 103, "start_identity": "mid-host"}

        def mapping(namespace, host, parent, role, capture_id=None):
            return {"namespace": namespace, "host": host, "parent_host": parent, "role": role,
                    "capture_id": capture_id, "operation_id": None}

        def records(mappings):
            generations = {tuple((m["host"]["pid"], m["host"]["start_identity"])) for m in mappings}
            return [{"pid": pid, "start_identity": start, "stopped": True, "namespace_id": "owned"}
                    for pid, start in generations]

        owner = mapping(cli_namespace, cli_host, root_parent, "cli", "run")
        middle = mapping(mid_namespace, mid_host, cli_host, "descendant", "run")
        child = mapping(child_namespace, child_host, mid_host, "command", "run")
        case = {"id": "C01", "steps": [{"id": "run", "process_identity": cli_namespace}],
                "operations": [], "process_mappings": [owner, middle, child]}
        cleanup = {"processes": records(case["process_mappings"]), "owned_paths": [],
                   "retained_artifacts": [], "complete": True}
        validate_cleanup(cleanup, [case], "1.5")

        bad_child = mapping({"pid": 5, "start_identity": "bad-ns"},
                            {"pid": 104, "start_identity": "bad-host"},
                            {"pid": 999, "start_identity": "orphan"}, "command", "missing-owner")
        bad_case = {**case, "process_mappings": [owner, bad_child, middle, child]}
        bad_cleanup = {**cleanup, "processes": records(bad_case["process_mappings"])}
        failures = []
        global _COLLECTED_FAILURES, _VALIDATION_CONTEXT
        _COLLECTED_FAILURES = failures
        try:
            validate_cleanup(bad_cleanup, [bad_case], "1.5")
        finally:
            _COLLECTED_FAILURES = None
            _VALIDATION_CONTEXT = None
        self.assertTrue(any("owner actor mapping missing" in failure for failure in failures))
        self.assertFalse(any("missing intermediate generation" in failure for failure in failures),
                         "the valid final auxiliary mapping must still be checked after the rejected mapping")

        cycle_child = mapping(child_namespace, child_host, mid_host, "command", "run")
        cycle_mid = mapping(mid_namespace, mid_host, child_host, "descendant", "run")
        cycle_case = {**case, "process_mappings": [owner, cycle_child, cycle_mid]}
        failures = []
        _COLLECTED_FAILURES = failures
        try:
            validate_cleanup({**cleanup, "processes": records(cycle_case["process_mappings"])}, [cycle_case], "1.5")
        finally:
            _COLLECTED_FAILURES = None
            _VALIDATION_CONTEXT = None
        self.assertTrue(any("cycle" in failure for failure in failures))

        missing_case = {**case, "process_mappings": [owner, mapping(child_namespace, child_host,
                                                                      {"pid": mid_host["pid"], "start_identity": "missing"},
                                                                      "command", "run")]}
        failures = []
        _COLLECTED_FAILURES = failures
        try:
            validate_cleanup({**cleanup, "processes": records(missing_case["process_mappings"])}, [missing_case], "1.5")
        finally:
            _COLLECTED_FAILURES = None
            _VALIDATION_CONTEXT = None
        self.assertTrue(any("missing intermediate generation" in failure for failure in failures))

    def test_synthetic_report_keeps_malformed_early_action_later_action_and_cleanup_failures(self):
        manifest_path = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST")
        require(manifest_path, "frozen public manifest path is required")
        digest = raw_hash(manifest_path)
        manifest = json_file(manifest_path)

        def capture(fixture, action, stdout=b"", stderr=b"", omit_elapsed=False, bad_file=False, exit_code=None):
            index = fixture["steps"].index(action)
            observed = [{"path": path, "mode": None, "bytes_base64": None, "sha256": None}
                        for path in fixture["observation_paths"]]
            if bad_file:
                observed[0] = {"path": observed[0]["path"], "mode": 0o600, "bytes_base64": "%", "sha256": "0" * 64}
            result = {"stdout_base64": base64.b64encode(stdout).decode(),
                      "stderr_base64": base64.b64encode(stderr).decode(),
                      "exit_code": action["expected"]["exit_code"] if exit_code is None else exit_code,
                      "signal": None, "timed_out": False, "output_limited": False, "elapsed_ms": 1, "pty": None}
            if action["stream_mode"] == "pty":
                result["pty"] = {"rows": 24, "columns": 100, "stdin_is_tty": True, "stdout_is_tty": True,
                                 "stderr_is_tty": False, "echo": False, "term": "xterm-256color",
                                 "inputs": [{"wait": item["wait"], "bytes_base64": item["bytes_base64"], "at_ms": i}
                                            for i, item in enumerate(action["pty"]["inputs"])],
                                 "all_inputs_sent": True}
            if omit_elapsed:
                result.pop("elapsed_ms")
            return {"id": action["id"], "sequence_index": index, "argv": resolve(action["argv"], {}, "http://127.0.0.1:49378"),
                    "stream_mode": action["stream_mode"], "environment_overlay": action["environment_overlay"],
                    "process_identity": {"pid": 20 + index, "start_identity": f"{fixture['case_id']}-{index}"},
                    "before": {"files": observed}, "after": {"files": observed},
                    "result": result}

        cases = []
        for fixture in manifest["fixtures"]:
            cid = fixture["case_id"]
            server_url = None if cid in ("A01", "I07") else "http://127.0.0.1:49378"
            steps = []
            aliases = []
            if cid in ("A02", "A03", "A04", "A05", "K01"):
                action = next(a for a in fixture["steps"] if a["kind"] == "cli")
                if cid == "A02":
                    steps.append(capture(fixture, action, omit_elapsed=True))
                elif cid == "A03":
                    steps.append(capture(fixture, action, bad_file=True))
                elif cid == "A04":
                    failed_exit = 0 if action["expected"]["exit_code"] != 0 else 1
                    steps.append(capture(fixture, action, exit_code=failed_exit))
                else:
                    steps.append(capture(fixture, action))
            if cid == "E02":
                actions = [a for a in fixture["steps"] if a["kind"] == "cli"]
                diag = f"Server at {server_url} did not provide a compatible V2 health response.\n".encode()
                steps = [capture(fixture, actions[0], b"", diag)]
                wrong_account = [{"id": "owned-auth", "name": "Owned Auth", "connections": [
                    {"type": "credential", "id": "cred_wrong", "label": "Owned A", "method": "key"}]}]
                steps.append(capture(fixture, actions[1], json.dumps(wrong_account).encode()))
                aliases = [{**entry, "value": "cred_example"} for entry in fixture["aliases"]]
                alias_map = {entry["name"]: entry for entry in aliases}
                state_ids = [check["confirmation_id"] for cli in fixture["steps"] if cli["kind"] == "cli"
                             for check in cli["expected"]["state_checks"] if check["source"] == "http_body"]
                body_action = next(a for a in fixture["steps"] if a["kind"] == "http" and a["body"] is not None)
                http_actions = [a for a in fixture["steps"] if a["kind"] == "http"]
                body_index = fixture["steps"].index(body_action)
                http_failure_id = next((a["id"] for a in http_actions
                                        if fixture["steps"].index(a) > body_index and a["id"] not in state_ids[:2]), None)
                operations = []
                for index, action in enumerate(fixture["steps"]):
                    if action["kind"] == "cli":
                        continue
                    if action["kind"] == "server_launch":
                        operations.append({"id": action["id"], "sequence_index": index, "purpose": "catalog",
                                           "kind": "server_launch", "profile_id": "s", "argv": ["serve", "--service"],
                                           "cwd": "/sandbox/cwd", "process_identity": {"pid": 80 + index, "start_identity": f"E02-server-{index}"},
                                           "result": {"stdout_base64": "", "stderr_base64": "", "exit_code": 0, "signal": None,
                                                      "timed_out": False, "output_limited": False, "elapsed_ms": 1}})
                        continue
                    expected = action["expected"]
                    path = resolve(action["path"], alias_map, server_url)
                    request_body = b"" if action["body"] is None else json.dumps(resolve(action["body"], alias_map, server_url)).encode()
                    if action["id"] == body_action["id"]:
                        request_body = b"{"
                    if expected["body_mode"] == "empty":
                        response_body = b""
                    elif expected["body_mode"] == "readiness":
                        response_body = b'{"location":{"directory":"/sandbox/cwd"},"data":null}'
                    elif expected["body_mode"] == "accounts":
                        response_body = json.dumps({"location": {"directory": "/sandbox/cwd"},
                                                    "data": resolve(expected["accounts"], alias_map, server_url)}).encode()
                    else:
                        response_body = json.dumps(resolve(expected["json"], alias_map, server_url)).encode()
                    if state_ids and action["id"] == state_ids[0]:
                        response_body = b"{"
                    elif len(state_ids) > 1 and action["id"] == state_ids[1]:
                        response_body = b'{"location":{"directory":"/sandbox/cwd"},"data":[]}'
                    status = expected["status"] + 1 if action["id"] == http_failure_id else expected["status"]
                    operations.append({"id": action["id"], "sequence_index": index, "purpose": "catalog", "kind": "http",
                                       "method": action["method"], "path": path, "url": server_url + path,
                                       "authentication": "owned_service", "body_base64": base64.b64encode(request_body).decode(),
                                       "process_identity": {"pid": 80 + index, "start_identity": f"E02-http-{index}"},
                                       "result": {"status": status, "body_base64": base64.b64encode(response_body).decode(),
                                                  "error": None, "elapsed_ms": 1}})
                cases.append({"id": cid, "fixture": cid, "namespace_id": f"ns-{cid}", "server_url": server_url,
                              "environment_overlay": fixture["environment_overlay"], "steps": steps, "operations": operations,
                              "aliases": aliases, "process_mappings": []})
                continue
            cases.append({"id": cid, "fixture": cid, "namespace_id": f"ns-{cid}", "server_url": server_url,
                          "environment_overlay": fixture["environment_overlay"], "steps": steps,
                          "operations": [], "aliases": aliases, "process_mappings": []})

        def catalog_operation(fixture, action, server_url):
            index = fixture["steps"].index(action)
            if action["kind"] == "server_launch":
                return {"id": action["id"], "sequence_index": index, "purpose": "catalog", "kind": "server_launch",
                        "profile_id": "s", "argv": ["serve", "--service"], "cwd": "/sandbox/cwd",
                        "process_identity": {"pid": 60 + index, "start_identity": f"A02-server-{index}"},
                        "result": {"stdout_base64": "", "stderr_base64": "", "exit_code": 130, "signal": None,
                                   "timed_out": False, "output_limited": False, "elapsed_ms": 1}}
            path = resolve(action["path"], {}, server_url)
            expected = action["expected"]
            if expected["body_mode"] == "empty":
                response = b""
            elif expected["body_mode"] == "readiness":
                response = b'{"location":{"directory":"/sandbox/cwd"},"data":null}'
            elif expected["body_mode"] == "accounts":
                response = json.dumps({"location": {"directory": "/sandbox/cwd"}, "data": resolve(expected["accounts"], {}, server_url)}).encode()
            else:
                response = json.dumps(resolve(expected["json"], {}, server_url)).encode()
            request = b"" if action["body"] is None else json.dumps(resolve(action["body"], {}, server_url)).encode()
            return {"id": action["id"], "sequence_index": index, "purpose": "catalog", "kind": "http",
                    "method": action["method"], "path": path, "url": server_url + path, "authentication": "owned_service",
                    "body_base64": base64.b64encode(request).decode(),
                    "process_identity": {"pid": 60 + index, "start_identity": f"A02-http-{index}"},
                    "result": {"status": expected["status"], "body_base64": base64.b64encode(response).decode(),
                               "error": None, "elapsed_ms": 1}}

        a02_fixture = next(f for f in manifest["fixtures"] if f["case_id"] == "A02")
        a02_case = next(c for c in cases if c["id"] == "A02")
        a02_case["operations"] = sorted((catalog_operation(a02_fixture, action, a02_case["server_url"])
                                          for action in a02_fixture["steps"] if action["kind"] in ("http", "server_launch")),
                                         key=lambda operation: operation["sequence_index"])

        digest64 = "a" * 64
        identity = {"baseline_commit": "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", "baseline_root": "/tmp/baseline",
                    "tree": "tree", "source_manifest": {"count": 0, "sha256": digest64},
                    "lockfile_sha256": digest64, "bun": {"path": "/usr/bin/bun", "sha256": digest64, "version": "1"},
                    "resolved_dependencies": [], "native_inputs": [], "identity_manifest": {"sha256": digest64},
                    "build_configuration_sha256": digest64, "profiles": ["synthetic"], "verified": False}
        control_names = ("uid_preserved", "home_preserved", "private_cwd", "private_write", "host_canary_hidden",
                         "readonly_input", "ipv4_external_denied", "ipv6_external_denied", "private_loopback_only",
                         "pathname_unix_denied", "abstract_unix_denied", "child_environment_allowlisted", "descendant_cleanup")
        isolation = {"backend": "unshare+bwrap", "tools": [],
                     "controls": [{"name": name, "status": "fail" if name == "private_cwd" else "pass", "evidence": []} for name in control_names],
                     "environment_names": [], "mounts": {"readonly": [], "writable": []},
                     "limits": {name: 1 for name in ("process_timeout_ms", "http_timeout_ms", "scenario_timeout_ms",
                                                          "scenario_teardown_ms", "build_timeout_ms", "build_total_timeout_ms",
                                                          "build_address_space_bytes", "run_timeout_ms", "stdout_bytes", "stderr_bytes")},
                     "home_preserved": True, "uid_preserved": True}
        report = {"schema_version": 1, "task": "M0-R1-CLI-AUTH", "contract_version": "1.5", "mode": "run",
                  "status": "captured", "failure_code": None, "identity": identity, "isolation": isolation,
                  "fixture_manifest": {"path": str(Path(manifest_path)), "sha256": digest}, "cases": cases,
                  "cleanup": {"processes": [], "owned_paths": [], "retained_artifacts": [], "complete": False}}

        def collected_failures(candidate):
            failures = []
            global _COLLECTED_FAILURES, _VALIDATION_CONTEXT
            _COLLECTED_FAILURES = failures
            try:
                validate_report(candidate, manifest, manifest_path, digest, validate_fixture_secrets=False)
            finally:
                _COLLECTED_FAILURES = None
                _VALIDATION_CONTEXT = None
            return failures

        failures = collected_failures(report)
        failures_for = lambda *markers: "; ".join(failure for failure in failures if any(marker in failure for marker in markers))
        self.assertTrue(any("A02" in failure and "missing elapsed_ms" in failure for failure in failures), failures_for("A02"))
        self.assertTrue(any("A03" in failure and "invalid base64" in failure.lower() for failure in failures), failures_for("A03"))
        self.assertTrue(any("A04" in failure and "exit mismatch" in failure for failure in failures), failures_for("A04"))
        self.assertTrue(any("E02" in failure and "request body malformed JSON" in failure for failure in failures), failures_for("request body malformed JSON"))
        self.assertTrue(any("E02" in failure and "response malformed JSON" in failure for failure in failures), failures_for("response malformed JSON"))
        self.assertTrue(any("E02" in failure and "state HTTP confirmation malformed JSON" in failure for failure in failures), failures_for("state HTTP confirmation malformed JSON"))
        self.assertTrue(any("E02" in failure and "complete HTTP account inventory" in failure for failure in failures), failures_for("complete HTTP account inventory"))
        self.assertTrue(any("E02" in failure and "HTTP authenticated inventory differs from catalog" in failure for failure in failures), failures_for("HTTP authenticated inventory differs"))
        self.assertTrue(any("E02" in failure and "HTTP status/time differs" in failure for failure in failures), failures_for("HTTP status/time differs"))
        self.assertTrue(any("E02" in failure and "server launch outcome mismatch" in failure for failure in failures), failures_for("server launch outcome mismatch"))
        self.assertFalse(any("E02 capture arrays do not preserve" in failure or "E02 action sequence has" in failure for failure in failures),
                         failures_for("E02"))
        self.assertTrue(any(failure.startswith("identity:") and "baseline identity not verified" in failure for failure in failures), failures_for("identity"))
        self.assertTrue(any(failure.startswith("isolation:") and "isolation control failed" in failure for failure in failures), failures_for("isolation"))
        self.assertTrue(any("cleanup incomplete" in failure for failure in failures), failures_for("cleanup"))

        def assert_omission(label, variant, member):
            local_failures = collected_failures(variant)
            case_id = label.split()[0]
            detail = "; ".join(failure for failure in local_failures if case_id in failure or "E02 request body malformed JSON" in failure
                                or "complete HTTP account inventory" in failure or failure.startswith(("identity:", "isolation:")) or "cleanup incomplete" in failure)
            self.assertTrue(any(case_id in failure and f"missing {member}" in failure for failure in local_failures), detail)
            self.assertTrue(any("E02" in failure and "request body malformed JSON" in failure for failure in local_failures), detail)
            self.assertTrue(any("E02" in failure and "complete HTTP account inventory" in failure for failure in local_failures), detail)
            self.assertTrue(any(failure.startswith("identity:") and "baseline identity not verified" in failure for failure in local_failures), detail)
            self.assertTrue(any(failure.startswith("isolation:") and "isolation control failed" in failure for failure in local_failures), detail)
            self.assertTrue(any("cleanup incomplete" in failure for failure in local_failures), detail)
            self.assertTrue(any("A03 catalog operation indices/order mismatch" in failure for failure in local_failures), detail)

        def missing_member_variant(path, member):
            variant = copy.deepcopy(report)
            obj = variant
            for part in path[:-1]:
                obj = obj[part]
            del obj[path[-1]]
            return variant

        cli_capture_members = ("id", "sequence_index", "argv", "stream_mode", "environment_overlay", "process_identity", "before", "result", "after")
        cli_result_members = ("stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "pty")
        http_capture_members = ("id", "sequence_index", "purpose", "kind", "method", "path", "url", "authentication", "body_base64", "process_identity", "result")
        http_result_members = ("status", "body_base64", "error", "elapsed_ms")
        server_capture_members = ("id", "sequence_index", "purpose", "kind", "profile_id", "argv", "cwd", "process_identity", "result")
        server_result_members = ("stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms")
        pty_members = ("rows", "columns", "stdin_is_tty", "stdout_is_tty", "stderr_is_tty", "echo", "term", "inputs", "all_inputs_sent")
        pty_input_members = ("wait", "bytes_base64", "at_ms")
        file_members = ("path", "mode", "bytes_base64", "sha256")
        for member in cli_capture_members:
            assert_omission(f"A05 CLI capture", missing_member_variant(["cases", next(i for i, c in enumerate(report["cases"]) if c["id"] == "A05"), "steps", 0, member], member), member)
        for member in cli_result_members:
            assert_omission("A05 CLI result", missing_member_variant(["cases", next(i for i, c in enumerate(report["cases"]) if c["id"] == "A05"), "steps", 0, "result", member], member), member)
        a02_index = next(i for i, c in enumerate(report["cases"]) if c["id"] == "A02")
        a02_http_index = next(i for i, op in enumerate(report["cases"][a02_index]["operations"]) if op["kind"] == "http")
        a02_server_index = next(i for i, op in enumerate(report["cases"][a02_index]["operations"]) if op["kind"] == "server_launch")
        for member in http_capture_members:
            assert_omission("A02 HTTP capture", missing_member_variant(["cases", a02_index, "operations", a02_http_index, member], member), member)
        for member in http_result_members:
            assert_omission("A02 HTTP result", missing_member_variant(["cases", a02_index, "operations", a02_http_index, "result", member], member), member)
        for member in server_capture_members:
            assert_omission("A02 server capture", missing_member_variant(["cases", a02_index, "operations", a02_server_index, member], member), member)
        for member in server_result_members:
            assert_omission("A02 server result", missing_member_variant(["cases", a02_index, "operations", a02_server_index, "result", member], member), member)
        k01_index = next(i for i, c in enumerate(report["cases"]) if c["id"] == "K01")
        for member in pty_members:
            assert_omission("K01 PTY evidence", missing_member_variant(["cases", k01_index, "steps", 0, "result", "pty", member], member), member)
        for member in pty_input_members:
            assert_omission("K01 PTY input", missing_member_variant(["cases", k01_index, "steps", 0, "result", "pty", "inputs", 0, member], member), member)
        a05_index = next(i for i, c in enumerate(report["cases"]) if c["id"] == "A05")
        assert_omission("A05 case", missing_member_variant(["cases", a05_index, "id"], "id"), "id")
        assert_omission("A05 case", missing_member_variant(["cases", a05_index, "steps"], "steps"), "steps")
        for phase in ("before", "after"):
            assert_omission(f"A05 {phase} observation", missing_member_variant(["cases", a05_index, "steps", 0, phase, "files"], "files"), "files")
            for member in file_members:
                assert_omission(f"A05 {phase} file", missing_member_variant(["cases", a05_index, "steps", 0, phase, "files", 0, member], member), member)

        e02_index = next(i for i, c in enumerate(report["cases"]) if c["id"] == "E02")
        e02_fixture = next(f for f in manifest["fixtures"] if f["case_id"] == "E02")
        e02_state_ids = [check["confirmation_id"] for cli in e02_fixture["steps"] if cli["kind"] == "cli"
                         for check in cli["expected"]["state_checks"] if check["source"] == "http_body"]
        e02_state_index = next(i for i, op in enumerate(report["cases"][e02_index]["operations"])
                               if op["id"] == e02_state_ids[0])
        e02_account_index = next(i for i, op in enumerate(report["cases"][e02_index]["operations"])
                                 if op["kind"] == "http" and next(a for a in e02_fixture["steps"] if a["id"] == op["id"])["expected"]["body_mode"] == "accounts")

        def changed_variant(path, change):
            variant = copy.deepcopy(report)
            obj = variant
            for part in path[:-1]:
                obj = obj[part]
            change(obj, path[-1])
            return variant

        def assert_later_evidence(variant, expected_detail):
            local_failures = collected_failures(variant)
            detail = "; ".join(failure for failure in local_failures if "E02" in failure or failure.startswith(("identity:", "isolation:"))
                                or "cleanup incomplete" in failure or "A03 catalog operation indices/order mismatch" in failure)
            self.assertTrue(any(expected_detail in failure for failure in local_failures), detail)
            self.assertTrue(any("E02" in failure and "complete HTTP account inventory" in failure for failure in local_failures), detail)
            self.assertTrue(any(failure.startswith("identity:") and "baseline identity not verified" in failure for failure in local_failures), detail)
            self.assertTrue(any(failure.startswith("isolation:") and "isolation control failed" in failure for failure in local_failures), detail)
            self.assertTrue(any("cleanup incomplete" in failure for failure in local_failures), detail)
            self.assertTrue(any("A03 catalog operation indices/order mismatch" in failure for failure in local_failures), detail)

        byte64 = lambda value: base64.b64encode(value).decode()
        assert_later_evidence(changed_variant(["cases", a02_index, "operations", a02_http_index, "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, "%")), "HTTP request body is invalid base64")
        assert_later_evidence(changed_variant(["cases", a02_index, "operations", a02_http_index, "result", "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, "%")), "HTTP response is invalid base64")
        for phase in ("before", "after"):
            def corrupt_file(obj, key):
                obj[key]["files"][0].update({"mode": 0o600, "bytes_base64": "%", "sha256": "0" * 64})
            assert_later_evidence(changed_variant(["cases", a05_index, "steps", 0, phase], corrupt_file), "observed file is invalid base64")
        assert_later_evidence(changed_variant(["cases", e02_index, "operations", e02_state_index, "result", "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, "%")), "HTTP response is invalid base64")
        assert_later_evidence(changed_variant(["cases", e02_index, "operations", e02_account_index, "result", "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, byte64(b"[]"))), "HTTP account response missing required data/location object envelope")
        assert_later_evidence(changed_variant(["cases", e02_index, "operations", e02_account_index, "result", "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, byte64(b'{"data":[]}'))), "HTTP account response missing required data/location object envelope")
        assert_later_evidence(changed_variant(["cases", e02_index, "operations", e02_state_index, "result", "body_base64"],
                                               lambda obj, key: obj.__setitem__(key, byte64(b"[]"))), "state HTTP confirmation missing required data/location object envelope")
        e02_correct_capture = next(i for i, capture in enumerate(report["cases"][e02_index]["steps"])
                                   if capture["id"] == next(a["id"] for a in e02_fixture["steps"]
                                                            if a["kind"] == "cli" and a["expected"]["stdout"]["mode"] == "json"))
        assert_later_evidence(changed_variant(["cases", e02_index, "steps", e02_correct_capture, "result", "stdout_base64"],
                                               lambda obj, key: obj.__setitem__(key, byte64(b"{"))), "malformed JSON")

        later_state_id = e02_state_ids[1]
        later_state_action = next(action for action in e02_fixture["steps"] if action["id"] == later_state_id)
        later_state_step_index = e02_fixture["steps"].index(later_state_action)
        shape_action = next(action for action in e02_fixture["steps"] if action["id"] == e02_state_ids[0])
        self.assertEqual(shape_action["expected"]["body_mode"], "accounts")
        shape_step_index = e02_fixture["steps"].index(shape_action)
        self.assertGreater(later_state_step_index, shape_step_index, "the synthetic later checks must follow the nested invalid inventory")
        later_state_capture_index = next(i for i, operation in enumerate(report["cases"][e02_index]["operations"])
                                         if operation["id"] == later_state_id)
        server_action = next(action for action in e02_fixture["steps"] if action["kind"] == "server_launch")
        server_id = server_action["id"]
        later_cli_id = next(action["id"] for action in e02_fixture["steps"] if action["kind"] == "cli"
                            and any(check["confirmation_id"] == later_state_id for check in action["expected"]["state_checks"]))

        def nested_inventory_report(connections):
            variant = copy.deepcopy(report)
            operations = variant["cases"][e02_index]["operations"]
            envelope = {"location": {"directory": "/sandbox/cwd"}, "data": connections}
            operations[e02_state_index]["result"]["body_base64"] = byte64(json.dumps(envelope).encode())
            later_operation = operations[later_state_capture_index]
            later_action = next(action for action in e02_fixture["steps"] if action["id"] == later_state_id)
            expected_status = later_action["expected"]["status"]
            later_operation["result"]["status"] = expected_status + 1
            retry = copy.deepcopy(later_operation)
            retry["result"]["status"] = expected_status
            operations.append(retry)
            return variant

        for nested_data, rejection in (([None], "account projection contains a non-object integration"),
                                       ([{"id": "owned-auth", "name": "Owned Auth", "connections": [None]}],
                                        "account projection contains a non-object connection")):
            local_failures = collected_failures(nested_inventory_report(nested_data))
            relevant = "; ".join(failure for failure in local_failures if "E02" in failure or "identity:" in failure
                                   or "isolation:" in failure or "cleanup incomplete" in failure)
            operation_rejection = next((i for i, failure in enumerate(local_failures)
                                        if failure.startswith(f"E02/{e02_state_ids[0]}:") and rejection in failure), None)
            state_rejection = next((i for i, failure in enumerate(local_failures)
                                    if failure.startswith(f"E02/{later_cli_id}/{e02_state_ids[1]}/state:")
                                    and "complete HTTP account inventory" in failure), None)
            http_outcome = next((i for i, failure in enumerate(local_failures)
                                 if failure.startswith(f"E02/{later_state_id}:") and "HTTP status/time differs" in failure), None)
            same_case_completeness = next((i for i, failure in enumerate(local_failures)
                                           if failure.startswith(f"E02/{later_state_id}/completeness:")
                                           and "catalog action missing or multiply captured" in failure), None)
            server_outcome = next((i for i, failure in enumerate(local_failures)
                                   if f"E02/{server_id}" in failure and "server launch outcome mismatch" in failure), None)
            self.assertIsNotNone(operation_rejection, relevant)
            self.assertIsNotNone(state_rejection, relevant)
            self.assertIsNotNone(http_outcome, relevant)
            self.assertIsNotNone(same_case_completeness, relevant)
            self.assertIsNotNone(server_outcome, relevant)
            self.assertGreater(http_outcome, operation_rejection, relevant)
            self.assertGreater(state_rejection, operation_rejection, relevant)
            self.assertGreater(same_case_completeness, operation_rejection, relevant)
            self.assertGreater(server_outcome, operation_rejection, relevant)
            self.assertTrue(any(failure.startswith("identity:") and "baseline identity not verified" in failure for failure in local_failures), relevant)
            self.assertTrue(any(failure.startswith("isolation:") and "isolation control failed" in failure for failure in local_failures), relevant)
            self.assertTrue(any("cleanup incomplete" in failure for failure in local_failures), relevant)

    def test_synthetic_incomplete_cleanup_rejected(self):
        with self.assertRaisesRegex(EvidenceError, "cleanup incomplete"):
            validate_cleanup_complete(False)

    def test_synthetic_json_boolean_not_number(self):
        self.assertFalse(json_equal(False, 0))
        self.assertFalse(json_equal(True, 1))


class ActualEvidence(unittest.TestCase):
    def test_all_public_cases_and_captures(self):
        report_path = os.environ.get("OPENCODE_M0R1_AUTH_REPORT")
        manifest_path = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST")
        digest = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256")
        require(report_path and manifest_path and digest, "actual manifest/report evidence is required; qualification cannot skip")
        expected_digest(manifest_path, digest)
        manifest = json_file(manifest_path)
        validate_manifest(manifest)
        validate_owned_fixture_files(manifest, manifest_path)
        global _COLLECTED_FAILURES, _VALIDATION_CONTEXT
        failures = []
        _COLLECTED_FAILURES = failures
        _VALIDATION_CONTEXT = "report"
        try:
            validate_report(json_file(report_path), manifest, manifest_path, digest)
        except (EvidenceError, KeyError, IndexError, TypeError, ValueError) as exc:
            failures.append(f"{_VALIDATION_CONTEXT}: prerequisite/dependent check unavailable ({type(exc).__name__})")
        finally:
            _COLLECTED_FAILURES = None
            _VALIDATION_CONTEXT = None
        if failures:
            raise EvidenceError("aggregate public case/action failures: " + "; ".join(failures))


class FrozenPublicInput(unittest.TestCase):
    def test_supplied_manifest_structure(self):
        manifest_path = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST")
        require(manifest_path, "frozen public manifest path is required")
        digest = os.environ.get("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256")
        require(digest, "frozen public manifest SHA is required")
        expected_digest(manifest_path, digest)
        manifest = json_file(manifest_path)
        validate_manifest(manifest)
        validate_owned_fixture_files(manifest, manifest_path)


if __name__ == "__main__":
    unittest.main()
