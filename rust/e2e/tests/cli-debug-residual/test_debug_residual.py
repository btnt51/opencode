"""Public-artifact validation for the M0.27 debug-residual qualification."""

import base64
import copy
import hashlib
import io
import json
import os
import re
import tarfile
import unittest
from pathlib import Path
from urllib.parse import urlencode


ORDER = ["D01", "D02", "F01", "F02", "T01", "T02"]
PROFILE_ORDER = ["D01", "D02", "F", "T01", "T02"]
BASELINE = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
RETAINED = "m0r1-debug-residual-v101-r2"
RETRIED = "m0r1-debug-residual-v102-r1"
OWN_URL = "http://127.0.0.1:49375"
ARGS = {
    "D01": ["debug", "m0r1-unknown-child"],
    "D02": ["debug", "paths", "__invalid__"],
    "F01": ["debug", "config"],
    "F02": ["debug", "agents"],
    "T01": ["--server", OWN_URL],
    "T02": ["--server", OWN_URL],
}
EXPECTED_SCOPES = {
    "state": "P01-P23 finite path/env profiles",
    "debug-reference": "15 settled groups /21 assertions",
    "debug-startup": "S01-S20 startup/settled profiles",
    "root-tui-a": "A clean start only",
    "root-tui-b": "B clean start only",
    "root-tui-h": "H02 global configuration consumer only; H01 failed and excluded",
}
DOC_ENV = {
    "report": "ROOT_DEBUG_RESIDUAL_REPORT_PATH",
    "bindings": "ROOT_DEBUG_RESIDUAL_BINDINGS_PATH",
    "fixture": "ROOT_DEBUG_RESIDUAL_FIXTURE_PATH",
    "oracles": "ROOT_DEBUG_RESIDUAL_ORACLES_PATH",
}


class ContractFailure(Exception):
    def __init__(self, case, predicate):
        super().__init__(f"{case}:{predicate}")
        self.case = case
        self.predicate = predicate


def require(ok, case, predicate):
    if not ok:
        raise ContractFailure(case, predicate)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read_json(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), raw


def load_bundle():
    paths = {}
    docs = {}
    raws = {}
    for name, variable in DOC_ENV.items():
        value = os.environ.get(variable)
        if not value:
            raise ContractFailure("inputs", "missing-path")
        docs[name], raws[name] = read_json(value)
        paths[name] = str(Path(value).resolve())

    bindings = docs["bindings"]
    for name, ref in (
        ("manifest", bindings["fixture"]),
        ("oracles", bindings["oracles"]),
        ("independent", bindings["independent_expected_objects"]),
        ("accepted", bindings["accepted_bindings"]),
        ("cleanup", bindings["cleanup_audit"]),
    ):
        docs[name], raws[name] = read_json(ref["path"])
        paths[name] = ref["path"]
    docs["request_derivation"], raws["request_derivation"] = read_json(bindings["request_derivation"]["path"])
    paths["request_derivation"] = bindings["request_derivation"]["path"]
    docs["archive_index"], raws["archive_index"] = read_json(bindings["public_archive"]["path"])
    paths["archive_index"] = bindings["public_archive"]["path"]
    archive_ref = docs["archive_index"]["archive"]
    raws["archive"] = Path(archive_ref["path"]).read_bytes()
    paths["archive"] = archive_ref["path"]
    with tarfile.open(fileobj=io.BytesIO(raws["archive"]), mode="r:gz") as archive:
        archive_members = {}
        archive_entries = []
        for member in archive.getmembers():
            archive_entries.append((member.name, member.isfile()))
            if member.isfile():
                stream = archive.extractfile(member)
                archive_members[member.name] = stream.read() if stream else b""
            else:
                archive_members[member.name] = None
    bundle_archive_members = archive_members
    return {"docs": docs, "raws": raws, "paths": paths, "archive_members": bundle_archive_members, "archive_entries": archive_entries}


def ref_matches(ref, raw, case):
    require(isinstance(ref, dict), case, "ref-object")
    require(isinstance(ref.get("path"), str) and Path(ref["path"]).is_absolute(), case, "ref-path")
    require(re.fullmatch(r"[0-9a-f]{64}", str(ref.get("sha256", ""))) is not None, case, "ref-hash-shape")
    require(isinstance(ref.get("bytes"), int) and ref["bytes"] >= 0, case, "ref-length-shape")
    require(len(raw) == ref["bytes"] and digest(raw) == ref["sha256"], case, "ref-content")


def ref_shape(ref, case):
    require(isinstance(ref, dict), case, "ref-object")
    require(isinstance(ref.get("path"), str) and Path(ref["path"]).is_absolute(), case, "ref-path")
    require(re.fullmatch(r"[0-9a-f]{64}", str(ref.get("sha256", ""))) is not None, case, "ref-hash-shape")
    require(isinstance(ref.get("bytes"), int) and ref["bytes"] >= 0, case, "ref-length-shape")


def validate(bundle):
    d, raws, paths = bundle["docs"], bundle["raws"], bundle["paths"]
    report, links, manifest = d["report"], d["bindings"], d["manifest"]
    oracle, independent, accepted, audit = d["oracles"], d["independent"], d["accepted"], d["cleanup"]

    require(report.get("schema_version") == 1 and report.get("task") == "M0.27", "report", "identity")
    require(report.get("contract_version") == "1.0.2" and report.get("status") == "complete", "report", "version-status")
    require(report.get("baseline_commit") == BASELINE and report.get("native_parity") is False and report.get("full_command") is False, "report", "scope")
    require(links.get("schema_version") == 1 and links.get("task") == "M0.27" and links.get("contract_version") == "1.0.2", "bindings", "identity")
    require(manifest.get("schema_version") == 1 and manifest.get("task") == "M0.27" and manifest.get("contract_version") == "1.0.2" and manifest.get("baseline_commit") == BASELINE, "fixture", "identity")
    require(oracle.get("schema_version") == 1 and oracle.get("task") == "M0.27" and oracle.get("contract_version") == "1.0.2", "oracles", "identity")

    for name, target in (("fixture", "manifest"), ("oracles", "oracles"), ("accepted_bindings", "accepted"), ("cleanup_audit", "cleanup")):
        ref_matches(report.get(name), raws[target], "report")
        ref_matches(links.get(name), raws[target], "bindings")
        require(report[name] == links[name], "bindings", "report-link")
    ref_matches(links.get("report"), raws["report"], "bindings")
    require(links["report"]["path"] == paths["report"], "bindings", "report-path")
    ref_matches(links.get("independent_expected_objects"), raws["independent"], "bindings")
    require(links["independent_expected_objects"]["path"] == paths["independent"], "bindings", "independent-path")
    ref_matches(report.get("public_archive"), raws["archive_index"], "report")
    ref_matches(links.get("public_archive"), raws["archive_index"], "bindings")
    ref_matches(audit.get("public_archive"), raws["archive_index"], "cleanup")
    require(report["public_archive"] == links["public_archive"] == audit["public_archive"], "archive", "index-links")
    require(report["public_archive"]["path"] == paths["archive_index"], "archive", "index-path")
    ref_matches(links.get("request_derivation"), raws["request_derivation"], "bindings")
    ref_matches(audit.get("request_derivation"), raws["request_derivation"], "cleanup")
    require(links["request_derivation"] == audit["request_derivation"], "request", "derivation-links")
    require(links["request_derivation"]["path"] == paths["request_derivation"], "request", "derivation-path")
    for key, doc in (("fixture", "manifest"), ("oracles", "oracles"), ("accepted_bindings", "accepted"), ("cleanup_audit", "cleanup")):
        require(report[key]["path"] == paths[doc], "report", "reference-path")

    payload = {key: report[key] for key in ("baseline_commit", "operations", "captures", "profiles")}
    canonical = (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    require(audit.get("payload_sha256") == digest(canonical), "cleanup", "audit-payload-hash")
    require(audit.get("task") == "M0.27" and audit.get("schema_version") == 1 and audit.get("status") == "pass", "cleanup", "audit-status")
    require(audit.get("source_preserved") is True and audit.get("completion_requests") == 0, "cleanup", "preservation-completions")
    require(audit.get("sampling") == {"interval_seconds": 0.01, "exhaustive": False}, "cleanup", "sampling")

    require([x.get("id") for x in accepted.get("bindings", [])] == list(EXPECTED_SCOPES), "accepted", "binding-order")
    for item in accepted["bindings"]:
        key = item["id"]
        require(item.get("scope") == EXPECTED_SCOPES.get(key), key, "accepted-scope")
        q = item.get("qualification", {})
        try:
            raw = Path(q["path"]).read_bytes()
        except (OSError, KeyError, TypeError):
            raise ContractFailure(key, "qualification-unavailable")
        ref_matches(q, raw, key)
        qualification = json.loads(raw)
        require(BASELINE in json.dumps(qualification, ensure_ascii=False), key, "qualification-baseline")
    require("H01 failed and excluded" in accepted["bindings"][-1]["scope"], "accepted", "failed-h01-exclusion")

    require([p.get("id") for p in manifest.get("profiles", [])] == PROFILE_ORDER, "fixture", "profile-order")
    require([p.get("id") for p in report.get("profiles", [])] == PROFILE_ORDER, "profiles", "profile-order")
    require([c.get("id") for c in manifest.get("captures", [])] == ORDER, "fixture", "capture-order")
    require([c.get("id") for c in report.get("captures", [])] == ORDER, "captures", "capture-order")
    require(list(oracle.get("cases", {})) == ORDER, "oracles", "case-order")
    retry = manifest.get("retry_scope", {})
    require(retry.get("retained_capture_ids") == ORDER[:4] and retry.get("retry_capture_ids") == ORDER[4:], "retry", "selected-ids")
    require(retry.get("retained_capture_attempt") == RETAINED and retry.get("excluded_capture_attempts") == [RETAINED + ":T01", RETAINED + ":T02"], "retry", "excluded-attempts")

    profile_recipe = {p["id"]: p for p in manifest["profiles"]}
    profile_report = {p["id"]: p for p in report["profiles"]}
    require(profile_report["D01"]["namespace_id"] != profile_report["D02"]["namespace_id"], "D", "fresh-namespace")
    require(profile_report["T01"]["namespace_id"] != profile_report["T02"]["namespace_id"], "T", "separate-namespaces")
    for profile_id in PROFILE_ORDER:
        recipe, observed = profile_recipe[profile_id], profile_report[profile_id]
        require(observed.get("cwd") == recipe["cwd"] and observed.get("environment_overlay") == recipe["environment_overlay"] and observed.get("environment_absent") == recipe["environment_absent"], profile_id, "environment")
        require(observed.get("attempt") == (RETAINED if profile_id in ("D01", "D02", "F") else RETRIED), profile_id, "attempt")
        expected_client = recipe.get("client_environment", {})
        require(observed.get("client_environment", expected_client) == expected_client, profile_id, "client-environment")
        for kind in ("initial_files", "final_files"):
            entries = observed.get(kind)
            require(isinstance(entries, list) and len(entries) == len(recipe["files"]), profile_id, "file-count")
            for expected_file, actual_file in zip(recipe["files"], entries):
                require({k: actual_file.get(k) for k in ("path", "present", "type", "mode", "bytes_base64", "sha256")} == {"path": expected_file["path"], "present": True, "type": "file", "mode": expected_file["mode"], "bytes_base64": expected_file["bytes_base64"], "sha256": expected_file["sha256"]}, profile_id, "fixture-file")
                file_bytes = base64.b64decode(expected_file["bytes_base64"], validate=True)
                require(len(file_bytes) >= 0 and digest(file_bytes) == expected_file["sha256"], profile_id, "fixture-file-hash")

    recipe_by_id = {c["id"]: c for c in manifest["captures"]}
    captures = {c["id"]: c for c in report["captures"]}
    require(set(oracle.get("cases", {})) == set(ORDER), "oracles", "case-set")
    require(independent.get("derivation", {}).get("not_from_http") is True, "independent", "not-from-http")
    for capture_id in ORDER:
        c, r = captures[capture_id], recipe_by_id[capture_id]
        profile = profile_report[r["profile"]]
        require(c.get("profile") == r["profile"] and c.get("argv") == ARGS[capture_id] == r.get("argv"), capture_id, "argv-profile")
        require(c.get("cwd") == profile["cwd"] and c.get("namespace_id") == profile["namespace_id"], capture_id, "namespace-cwd")
        require(c.get("attempt") == profile["attempt"], capture_id, "attempt-binding")
        require(c.get("process_identity", {}).get("pid", 0) > 0 and c.get("process_identity", {}).get("start_identity"), capture_id, "process-identity")
        require(c.get("completed_monotonic", 0) >= c.get("started_monotonic", 1), capture_id, "monotonic-order")
        for state in ("before", "after"):
            require(c.get(state) == profile.get("initial_files" if state == "before" else "final_files"), capture_id, "capture-files")
        result, expected = c["result"], oracle["cases"][capture_id]
        require(result.get("exit_code") == expected.get("exit_code") and result.get("signal") is None and result.get("timed_out") is False, capture_id, "exit-lifecycle")
        if capture_id in ("D01", "D02", "F01", "F02"):
            require(result.get("output_limited") is False and result.get("elapsed_ms", 30001) <= 30000, capture_id, "output-time")
        for stream in ("stdout", "stderr"):
            descriptor = result.get(stream, {})
            ref = c.get("raw_stream_binding", {}).get(stream, {})
            require(descriptor == expected.get(stream, descriptor), capture_id, stream + "-oracle")
            require({k: ref.get(k) for k in ("bytes", "sha256")} == {k: descriptor.get(k) for k in ("bytes", "sha256")}, capture_id, stream + "-binding")
        if capture_id in ("D01", "D02"):
            continue
        if capture_id in ("F01", "F02"):
            full = independent["config" if capture_id == "F01" else "agents"]
            require(result.get("stdout_json") == full == expected.get("stdout_json"), capture_id, "independent-object")
            text = result.get("stdout_text")
            require(isinstance(text, str) and text == expected.get("stdout_text"), capture_id, "frozen-format-text")
            parsed = json.loads(text)
            require(parsed == full, capture_id, "parsed-independent-object")
            encoded = (json.dumps(parsed, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            require(encoded == text.encode("utf-8"), capture_id, "json-format")
            require(result["stdout"] == {"bytes": len(encoded), "sha256": digest(encoded)}, capture_id, "format-stream")
            if capture_id == "F02":
                ids = [agent.get("id") for agent in full]
                require(ids == sorted(ids) and len(ids) == len(set(ids)) and "m027-xdg-agent" in ids, capture_id, "agent-order-marker")
            else:
                require(full[0]["info"]["username"] == "m027-xdg" and full[0]["info"]["agents"]["m027-xdg-agent"]["description"] == "M027_XDG_AGENT", capture_id, "config-marker")
            continue
        validate_tui(c, expected, capture_id, manifest["runtime"]["command_prefix"])

    validate_http(report, profile_report, independent, d["request_derivation"], links["request_derivation"])
    validate_operations(report, manifest)
    validate_cleanup(audit, captures, profile_report)
    validate_request_derivation(d["request_derivation"], report, profile_report)
    validate_launch_instances(audit, profile_report)
    validate_public_archive(bundle)


def validate_tui(capture, oracle, case, command_prefix):
    result = capture["result"]
    require(result.get("exit_code") == 0 and result.get("signal") is None and result.get("reaped") is True and result.get("failure") is None, case, "natural-exit")
    require(result.get("echo_disabled") is True and result.get("fallback_termination") is False and result.get("timed_out") is False, case, "terminal-lifecycle")
    require(result.get("terminal") == {"columns": 160, "rows": 30, "term": "xterm-256color"}, case, "terminal-size")
    require(result.get("argv") == command_prefix + capture.get("argv", []) and result.get("cwd") == capture.get("cwd"), case, "tui-command-context")
    require(result.get("namespace_pid") == capture.get("process_identity", {}).get("pid"), case, "tui-process-context")
    require(result.get("shutdown_elapsed_seconds", 11) <= 10, case, "quit-time")
    actions = result.get("actions", [])
    names = [x.get("name") for x in actions]
    required = ["agents_text", "agents_enter", "menu_escape", "quit_prefix", "quit_key"]
    cursor = 0
    for name in names:
        if cursor < len(required) and name == required[cursor]:
            cursor += 1
        elif name not in ("query_dsr", "query_da"):
            require(False, case, "action-order")
    require(cursor == len(required), case, "action-sequence")
    by_name = {x["name"]: x for x in actions}
    require(base64.b64decode(by_name["agents_text"]["bytes_base64"]) == b"/agents", case, "agents-input")
    require(base64.b64decode(by_name["agents_enter"]["bytes_base64"]) == b"\r", case, "agents-enter")
    require(base64.b64decode(by_name["menu_escape"]["bytes_base64"]) == b"\x1b", case, "menu-escape")
    require(base64.b64decode(by_name["quit_prefix"]["bytes_base64"]) == b"\x18" and base64.b64decode(by_name["quit_key"]["bytes_base64"]) == b"q", case, "quit-keys")
    times = [x.get("elapsed_seconds", -1) for x in actions]
    require(times == sorted(times) and times[0] >= 0, case, "action-times")
    frames = result.get("frames", [])
    home = next((f for f in frames if f.get("kind") == "home"), None)
    menu = next((f for f in frames if f.get("kind") == "agent_menu"), None)
    require(home is not None and menu is not None and home["elapsed_seconds"] < menu["elapsed_seconds"] <= 90, case, "rendered-frame-order")
    require(all(marker in menu.get("text", "") for marker in oracle.get("menu_markers", [])), case, "rendered-menu-markers")
    first_quit = next((x for x in actions if x.get("name") == "quit_prefix"), None)
    require(first_quit is not None and menu["elapsed_seconds"] < first_quit["elapsed_seconds"], case, "menu-before-quit")
    timing = capture.get("terminal_timing", {})
    completion = result.get("elapsed_seconds")
    quit_time = first_quit.get("elapsed_seconds")
    require(timing.get("timing_clock") == "terminal_relative_monotonic" and timing.get("origin") == 0 and timing.get("absolute_origin") is None, case, "terminal-clock")
    require(timing.get("menu_observed_elapsed_seconds") == menu["elapsed_seconds"] and timing.get("first_quit_elapsed_seconds") == quit_time and timing.get("completion_observed_elapsed_seconds") == completion, case, "terminal-clock-bindings")
    require(timing.get("completion_semantics") == "observed upper bound after wait/reap/drain, not exact kernel exit timestamp", case, "completion-semantics")
    require(menu["elapsed_seconds"] < quit_time <= completion and completion - quit_time <= 10, case, "completion-window")
    require(abs(result.get("shutdown_elapsed_seconds", -100) - (completion - quit_time)) <= 0.01, case, "shutdown-duration")
    require(result.get("stderr_fatal_diagnostic") is False, case, "stderr-verdict")


def validate_http(report, profiles, independent, request_derivation, request_derivation_ref):
    ops = [o for o in report["operations"] if o.get("kind") == "http"]
    derivation_attempts = {a["attempt"]: a for a in request_derivation.get("attempts", [])}
    for profile_id, profile in profiles.items():
        for transcript in profile.get("endpoint_requests", []):
            require(isinstance(transcript.get("method"), str) and isinstance(transcript.get("path"), str), profile_id, "endpoint-transcript-shape")
            path = transcript["path"].lower()
            require(transcript["method"] == "GET", profile_id, "endpoint-transcript-method")
            require(not any(token in path for token in ("completion", "chat", "responses")), profile_id, "endpoint-transcript-model-route")
    for profile_id in ("F", "T01", "T02"):
        profile = profiles[profile_id]
        expected_cwd = profile["cwd"]
        expected_query = urlencode({"location[directory]": expected_cwd})
        selected = [o for o in ops if o.get("id", "").startswith(profile_id + "-http-")]
        require(len(selected) == 12, profile_id, "http-count")
        snapshots = [json.loads(base64.b64decode(o["result"]["body_base64"])) for o in selected]
        by_path = {}
        for o, body in zip(selected, snapshots):
            require(o.get("method") == "GET" and o.get("location", {}).get("directory") == expected_cwd, profile_id, "http-request")
            metadata = o.get("request_metadata", {})
            require(metadata.get("provenance") == "derived_from_executed_operator" and metadata.get("method") == "GET" and metadata.get("path") == o.get("path"), profile_id, "request-provenance")
            require(metadata.get("location") == {"directory": expected_cwd} and metadata.get("encoded_query") == expected_query, profile_id, "request-query")
            require(metadata.get("authentication") == {"scheme": "Basic", "username": "opencode", "credential_ref": "fixture.synthetic_password"}, profile_id, "request-auth")
            request_attempt = profile.get("attempt")
            derivation = metadata.get("derivation", {})
            require(derivation.get("root_verified") is True and derivation.get("attestation") == request_derivation_ref, profile_id, "request-attestation")
            require(derivation.get("operator_sha256") == derivation_attempts.get(request_attempt, {}).get("operator", {}).get("sha256"), profile_id, "request-operator")
            phase = o.get("observation_phase")
            require(phase in ("before", "after"), profile_id, "request-phase")
            require(o.get("result", {}).get("status") == 200 and o["result"].get("complete") is True and o["result"].get("error") is None, profile_id, "http-result")
            require(o.get("path") in ("/api/integration", "/api/plugin", "/api/info", "/api/config", "/api/agent", "/api/session"), profile_id, "http-path")
            require(all("authorization" not in str(h[0]).lower() and "authorization" not in str(h[1]).lower() for h in o["result"].get("headers", [])), profile_id, "auth-header")
            by_path.setdefault(o["path"], []).append(body)
        require(set(by_path) == {"/api/integration", "/api/plugin", "/api/info", "/api/config", "/api/agent", "/api/session"}, profile_id, "http-endpoints")
        for path, bodies in by_path.items():
            require(len(bodies) == 2, profile_id, "http-before-after")
            if path == "/api/info":
                for body in bodies:
                    require(body.get("version") == "local" and isinstance(body.get("pid"), int) and body["pid"] > 0 and OWN_URL in body.get("urls", []) and isinstance(body.get("paths", {}).get("tmp"), str), profile_id, "health")
            elif path == "/api/session":
                for body in bodies:
                    require(body.get("data") == [] and isinstance(body.get("cursor"), dict), profile_id, "empty-sessions")
            elif path == "/api/config":
                require(all(isinstance(body, list) for body in bodies), profile_id, "flat-config")
                require(bodies[0] == bodies[1], profile_id, "stable-config")
                require(profile["before_http"]["config"] == bodies[0] and profile["after_http"]["config"] == bodies[1], profile_id, "config-snapshot")
                if profile_id == "F":
                    require(bodies[0] == independent["config"], profile_id, "http-config-oracle")
            else:
                for body in bodies:
                    require(body.get("location", {}).get("directory") == expected_cwd and "data" in body, profile_id, "envelope")
                    require(bodies[0] == bodies[1], profile_id, "stable-http-snapshot")
            if path == "/api/integration":
                require(all(isinstance(body.get("data"), list) for body in bodies), profile_id, "integration-array")
            if path == "/api/plugin":
                for body in bodies:
                    plugins = body["data"]
                    require(all(p.get("state", {}).get("status") != "failed" for p in plugins), profile_id, "plugin-failure")
                    require(any(p.get("id") == "opencode.plan" and p.get("state", {}).get("status") == "active" for p in plugins), profile_id, "plan-plugin")
            if path == "/api/agent":
                require(sorted(bodies[0]["data"], key=lambda x: x.get("id", "")) == sorted(bodies[1]["data"], key=lambda x: x.get("id", "")), profile_id, "stable-agents")
                if profile_id == "F":
                    require(sorted(bodies[0]["data"], key=lambda x: x.get("id", "")) == sorted(independent["agents"], key=lambda x: x.get("id", "")), profile_id, "http-agent-oracle")
        for path in by_path:
            phases = [o.get("observation_phase") for o in selected if o.get("path") == path]
            require(phases == ["before", "after"], profile_id, "request-phase-coverage")
        selected_captures = [c for c in report["captures"] if c.get("profile") == profile_id]
        first_start = min(c["started_monotonic"] for c in selected_captures)
        last_complete = max(c["completed_monotonic"] for c in selected_captures)
        for operation in selected:
            if operation["observation_phase"] == "before":
                require(operation.get("completed_monotonic", float("inf")) <= first_start, profile_id, "request-chronology")
            else:
                require(operation.get("started_monotonic", float("-inf")) >= last_complete, profile_id, "request-chronology")


def validate_operations(report, manifest):
    operations = report.get("operations", [])
    ids = [o.get("id") for o in operations]
    require(len(ids) == len(set(ids)), "operations", "unique-ids")
    runtime = manifest["runtime"]
    for profile in PROFILE_ORDER:
        pre = [o for o in operations if o.get("kind") == "preflight" and o.get("id", "").startswith(profile + "-")]
        require(len(pre) == 2 and {o.get("id", "").split("-")[-1] for o in pre} == {"preflight", "version"}, profile, "preflight-pair")
        for op in pre:
            result = op.get("result", {})
            require(result.get("exit_code") == 0 and result.get("signal") is None and result.get("timed_out") is False and result.get("output_limited") is False, profile, "preflight-result")
            expected_argv = runtime["source_preflight_argv"] if op["id"].endswith("-preflight") else runtime["command_prefix"] + ["--version"]
            require(op.get("argv") == expected_argv and op.get("cwd") == next(p["cwd"] for p in report["profiles"] if p["id"] == profile), profile, "preflight-command")
            expected_stdout = b"stopped\n" if op["id"].endswith("-preflight") else b"opencode vlocal\n"
            expected_stream = {"bytes": len(expected_stdout), "sha256": digest(expected_stdout)}
            require(result.get("stdout") == expected_stream and result.get("stderr") == {"bytes": 0, "sha256": digest(b"")}, profile, "preflight-streams")
            require(result.get("fallback_termination", False) is False, profile, "preflight-fallback")
    launches = [o for o in operations if o.get("kind") == "server_launch"]
    require(len(launches) == 3, "server", "launch-count")
    for op in launches:
        case_id = op.get("case_id")
        require(op.get("profile_id") == "s" and case_id in ("F", "T01", "T02"), case_id or "server", "source-profile-case")
        require(op.get("argv") == ["serve", "--service"] and op.get("phase") == "run", case_id, "server-command")
    for op in operations:
        if op.get("kind") == "http":
            require(op.get("method") == "GET", op.get("id", "http"), "get-only")
            path = op.get("path", "").lower()
            require(not any(token in path for token in ("completion", "chat", "responses")), op.get("id", "http"), "no-model-route")
        if op.get("kind") == "server_launch":
            require(op.get("signal") is None and op.get("timed_out") is False and op.get("output_limited") is False, op.get("id", "server"), "server-lifecycle")


def validate_cleanup(audit, captures, profiles):
    processes = audit.get("processes", [])
    process_hosts = {json.dumps(p.get("host"), sort_keys=True) for p in processes if p.get("nonrunning") is True}
    require(bool(process_hosts), "cleanup", "processes")
    require(bool(audit.get("paths")) and all(p.get("absent") is True for p in audit["paths"]), "cleanup", "paths")
    require(bool(audit.get("namespaces")) and all(n.get("absent") is True for n in audit["namespaces"]), "cleanup", "namespaces")
    roles = {"D01": {"control", "preflight", "cli"}, "D02": {"control", "preflight", "cli"}, "F": {"control", "preflight", "server", "cli"}, "T01": {"control", "preflight", "server", "endpoint", "tui"}, "T02": {"control", "preflight", "server", "endpoint", "tui"}}
    generations = audit.get("mandatory_generations", [])
    for profile_id, needed in roles.items():
        entries = [g for g in generations if g.get("profile") == profile_id]
        require(needed <= {g.get("role") for g in entries}, profile_id, "mandatory-host-mapping")
        for g in entries:
            require(g.get("independently_matched") is True, profile_id, "independent-match")
            host = json.dumps(g.get("host"), sort_keys=True)
            require(host in process_hosts, profile_id, "host-process-cleanup")
            if g.get("role") in ("cli", "tui"):
                c = captures[g["capture_id"]]
                require(g.get("namespace") == c.get("process_identity") and g.get("argv_matched") is True and g.get("attempt") == c.get("attempt"), profile_id, "capture-mapping")
            if g.get("role") not in ("cli", "tui"):
                require(g.get("argv_matched") in (True, None), profile_id, "argv-mapping")


def validate_request_derivation(derivation, report, profiles):
    require(derivation.get("schema_version") == 1 and derivation.get("task") == "M0.27" and derivation.get("status") == "pass", "request", "derivation-identity")
    require(derivation.get("kind") == "audited_deterministic_request_derivation" and derivation.get("wire_capture") is False, "request", "derivation-kind")
    attempts = {a.get("attempt"): a for a in derivation.get("attempts", [])}
    require(set(attempts) == {RETAINED, RETRIED}, "request", "attempt-set")
    for attempt, record in attempts.items():
        require(record.get("query_expression_verified") is True and record.get("synthetic_basic_recipe_verified") is True and record.get("url_path_expression_verified") is True and record.get("agent_default_method") == "GET", attempt, "operator-recipe")
        ref_shape(record.get("operator"), attempt)
        require(re.fullmatch(r"[0-9a-f]{64}", str(record["operator"].get("sha256", ""))) is not None, attempt, "operator-hash")
        controllers = record.get("controllers", [])
        require(bool(controllers), attempt, "controllers")
        for controller in controllers:
            require(controller.get("request_application_verified") is True and re.fullmatch(r"[0-9a-f]{64}", str(controller.get("agent_sha256", ""))) is not None, attempt, "controller-verification")
            require(controller.get("host", {}).get("pid", 0) > 0 and controller.get("host", {}).get("start_identity"), attempt, "controller-host")
    for profile in profiles.values():
        if profile["id"] in ("D01", "D02"):
            continue
        require(profile.get("attempt") in attempts, profile["id"], "profile-attempt")


def validate_launch_instances(audit, profiles):
    instances = audit.get("launch_instances", [])
    require(audit.get("launched_instance_count") == 7 and len(instances) == 7, "launches", "instance-count")
    expected = {
        (RETAINED, "D01", True), (RETAINED, "D02", True), (RETAINED, "F", True),
        (RETAINED, "T01", False), (RETAINED, "T02", False),
        (RETRIED, "T01", True), (RETRIED, "T02", True),
    }
    actual = {(x.get("attempt"), x.get("profile"), x.get("selected")) for x in instances}
    require(actual == expected, "launches", "selected-attempts")
    host_processes = {json.dumps(p.get("host"), sort_keys=True) for p in audit.get("processes", []) if p.get("nonrunning") is True}
    observed_hosts = set()
    for instance in instances:
        host = instance.get("controller_host", {})
        host_key = json.dumps(host, sort_keys=True)
        require(host.get("pid", 0) > 0 and host.get("start_identity") and host_key not in observed_hosts, "launches", "unique-host-generation")
        observed_hosts.add(host_key)
        generation = f"host-generation:{host['pid']}:{host['start_identity']}"
        require(host_key in host_processes, instance.get("profile", "launch"), "host-not-running")
        require(generation in instance.get("independent_observation_refs", []) and generation in instance.get("cleanup_evidence_refs", []), instance.get("profile", "launch"), "instance-corroboration")
        require(instance.get("independent_ownership_verified") is True and instance.get("absent") is True, instance.get("profile", "launch"), "instance-cleanup")
        require(instance.get("parent_host", {}).get("pid", 0) > 0 and instance.get("parent_host", {}).get("start_identity"), instance.get("profile", "launch"), "parent-host")
        require(instance.get("pid_namespace") and instance.get("network_namespace"), instance.get("profile", "launch"), "namespace-identity")
        if instance.get("selected"):
            suffix = profiles[instance["profile"]]["namespace_id"].split(":", 1)[-1]
            require(instance.get("pid_namespace") == suffix, instance["profile"], "selected-pid-namespace")
    network_ids = {x["network_namespace"] for x in instances}
    absent_ids = {x.get("network_namespace") for x in audit.get("namespaces", []) if x.get("absent") is True}
    require(audit.get("distinct_namespace_id_count") == 3 and len(network_ids) == 3 and network_ids == absent_ids, "launches", "network-namespace-cleanup")


def validate_public_archive(bundle):
    d, raws = bundle["docs"], bundle["raws"]
    index = d["archive_index"]
    require(index.get("schema_version") == 1 and index.get("task") == "M0.27" and index.get("classification") == "sanitized_public_projection" and index.get("private_originals_published") is False, "archive", "index-classification")
    ref_shape(index.get("private_originals"), "archive")
    ref_matches(index.get("archive"), raws["archive"], "archive")
    require(index["archive"]["path"] == bundle["paths"]["archive"], "archive", "archive-path")
    expected = {
        "manifest.json": (raws["manifest"], "sanitized_json"),
        "oracles.json": (raws["oracles"], "sanitized_json"),
        "accepted-bindings.json": (raws["accepted"], "sanitized_json"),
        "independent-full-objects.json": (raws["independent"], "sanitized_json"),
    }
    for case in ("T01", "T02"):
        capture = next(x for x in d["report"]["captures"] if x["id"] == case)
        menu = next(x for x in capture["result"]["frames"] if x["kind"] == "agent_menu")
        expected[case + "-agent-menu.txt"] = ((menu["text"] + "\n").encode("utf-8"), "rendered_frame")
    members = index.get("members", [])
    names = [x.get("name") for x in members]
    require(set(names) == set(expected) and len(names) == len(expected), "archive", "member-whitelist")
    require(set(bundle.get("archive_members", {})) == set(expected), "archive", "archive-member-set")
    require(len(bundle.get("archive_entries", [])) == len(expected) and set(name for name, _ in bundle["archive_entries"]) == set(expected) and all(is_file for _, is_file in bundle["archive_entries"]), "archive", "regular-file-only")
    for member in members:
        name = member["name"]
        content, kind = expected[name]
        actual = bundle["archive_members"].get(name)
        require(isinstance(actual, bytes), "archive", "regular-file-only")
        require(member.get("kind") == kind and member.get("bytes") == len(content) and member.get("sha256") == digest(content), "archive", "member-metadata")
        require(actual == content, "archive", "member-content")


def bind_synthetic(bundle):
    """Repair JSON refs for a semantic clone without touching any artifact file."""
    docs = bundle["docs"]
    raws = bundle["raws"]
    audit = docs["cleanup"]
    report = docs["report"]
    links = docs["bindings"]
    index = docs["archive_index"]

    for name, ref_name in (("manifest", "fixture"), ("oracles", "oracles"), ("independent", "independent_expected_objects"), ("accepted", "accepted_bindings")):
        raws[name] = json_bytes(docs[name])
        links[ref_name].update(bytes=len(raws[name]), sha256=digest(raws[name]))
        if name in ("manifest", "oracles", "accepted"):
            report[{"manifest": "fixture", "oracles": "oracles", "accepted": "accepted_bindings"}[name]].update(bytes=len(raws[name]), sha256=digest(raws[name]))
    for leaf, key in (("manifest.json", "manifest"), ("oracles.json", "oracles"), ("accepted-bindings.json", "accepted"), ("independent-full-objects.json", "independent")):
        bundle["archive_members"][leaf] = raws[key]

    request_ref = links["request_derivation"]
    request_ref.update(bytes=len(raws["request_derivation"]), sha256=digest(raws["request_derivation"]))
    audit["request_derivation"] = copy.deepcopy(request_ref)
    for operation in report["operations"]:
        metadata = operation.get("request_metadata")
        if metadata:
            metadata.setdefault("derivation", {})["attestation"] = copy.deepcopy(request_ref)

    members = []
    kinds = {"manifest.json": "sanitized_json", "oracles.json": "sanitized_json", "accepted-bindings.json": "sanitized_json", "independent-full-objects.json": "sanitized_json", "T01-agent-menu.txt": "rendered_frame", "T02-agent-menu.txt": "rendered_frame"}
    for name, content in sorted(bundle["archive_members"].items()):
        if isinstance(content, bytes):
            members.append({"name": name, "sha256": digest(content), "bytes": len(content), "kind": kinds.get(name, "private")})
    index["members"] = members
    archive_buffer = io.BytesIO()
    with tarfile.open(fileobj=archive_buffer, mode="w:gz") as archive:
        for name, content in sorted(bundle["archive_members"].items()):
            if not isinstance(content, bytes):
                continue
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    raws["archive"] = archive_buffer.getvalue()
    bundle["archive_entries"] = [(name, True) for name, content in sorted(bundle["archive_members"].items()) if isinstance(content, bytes)]
    index["archive"].update(bytes=len(raws["archive"]), sha256=digest(raws["archive"]))
    raws["archive_index"] = json_bytes(index)
    archive_index_ref = {"path": bundle["paths"]["archive_index"], "bytes": len(raws["archive_index"]), "sha256": digest(raws["archive_index"])}
    report["public_archive"] = copy.deepcopy(archive_index_ref)
    links["public_archive"] = copy.deepcopy(archive_index_ref)
    audit["public_archive"] = copy.deepcopy(archive_index_ref)

    payload = {key: report[key] for key in ("baseline_commit", "operations", "captures", "profiles")}
    audit["payload_sha256"] = digest((json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8"))
    raws["cleanup"] = json_bytes(audit)
    for owner in (report, links):
        owner["cleanup_audit"].update(bytes=len(raws["cleanup"]), sha256=digest(raws["cleanup"]))
    raws["report"] = json_bytes(report)
    links["report"].update(bytes=len(raws["report"]), sha256=digest(raws["report"]))
    raws["bindings"] = json_bytes(links)
    return bundle


class DebugResidualPublicTests(unittest.TestCase):
    def test_public_report_and_semantic_negative_mutations(self):
        bundle = load_bundle()
        try:
            validate(bundle)
        except ContractFailure as error:
            self.fail(f"public-report:{error.case}:{error.predicate}")

        mutants = []

        def mutation(name, edit, expected):
            clone = copy.deepcopy(bundle)
            edit(clone["docs"])
            bind_synthetic(clone)
            mutants.append((name, clone, expected))

        def bundle_mutation(name, edit, expected):
            clone = copy.deepcopy(bundle)
            edit(clone)
            bind_synthetic(clone)
            mutants.append((name, clone, expected))

        mutation("missing-capture", lambda d: d["report"]["captures"].pop(), "capture-order")
        mutation("reordered-capture", lambda d: d["report"]["captures"].reverse(), "capture-order")
        mutation("wrong-selector", lambda d: d["report"]["captures"][1]["argv"].__setitem__(2, "m0r1-invalid"), "argv-profile")

        def mutate_full_object(d):
            c = next(x for x in d["report"]["captures"] if x["id"] == "F01")
            c["result"]["stdout_json"][0]["info"]["username"] = "tampered"
        mutation("full-object", mutate_full_object, "independent-object")

        def mutate_stream(d):
            c = next(x for x in d["report"]["captures"] if x["id"] == "F01")
            c["result"]["stdout"] = {"bytes": 1, "sha256": "0" * 64}
            c["raw_stream_binding"]["stdout"].update(bytes=1, sha256="0" * 64)
        mutation("full-stream", mutate_stream, "stdout-oracle")

        def mutate_menu(d):
            d["oracles"]["cases"]["T01"]["menu_markers"][1] = "wrong-agent"
        mutation("menu-marker", mutate_menu, "rendered-menu-markers")

        for name, field, value, predicate in (
            ("echo", "echo_disabled", False, "terminal-lifecycle"),
            ("fallback", "fallback_termination", True, "terminal-lifecycle"),
        ):
            mutation(name, lambda d, f=field, v=value: next(x for x in d["report"]["captures"] if x["id"] == "T01")["result"].__setitem__(f, v), predicate)
        mutation("late-quit", lambda d: next(x for x in d["report"]["captures"] if x["id"] == "T01")["result"].__setitem__("shutdown_elapsed_seconds", 11), "quit-time")
        mutation("model-post", lambda d: next(x for x in d["report"]["operations"] if x["kind"] == "http").__setitem__("method", "POST"), "http-request")
        mutation("fixture-mode", lambda d: next(x for x in d["report"]["profiles"] if x["id"] == "F")["initial_files"][0].__setitem__("mode", 420), "fixture-file")
        mutation("missing-host", lambda d: d["cleanup"]["mandatory_generations"].__setitem__(slice(None), [x for x in d["cleanup"]["mandatory_generations"] if not (x.get("profile") == "T01" and x.get("role") == "endpoint")]), "mandatory-host-mapping")
        mutation("bad-cleanup", lambda d: d["cleanup"].__setitem__("source_preserved", False), "preservation-completions")
        mutation("wrong-binding", lambda d: d["accepted"]["bindings"][0].__setitem__("scope", "wrong"), "accepted-scope")
        mutation("wrong-attempt", lambda d: next(x for x in d["report"]["captures"] if x["id"] == "T01").__setitem__("attempt", RETAINED), "attempt-binding")

        mutation("provider-post", lambda d: next(x for x in d["report"]["profiles"] if x["id"] == "T01")["endpoint_requests"].append({"method": "POST", "path": "/v1/chat/completions"}), "endpoint-transcript-method")
        mutation("tui-argv", lambda d: next(x for x in d["report"]["captures"] if x["id"] == "T01")["result"]["argv"].__setitem__(-1, "http://127.0.0.1:49376"), "tui-command-context")
        mutation("tui-cwd", lambda d: next(x for x in d["report"]["captures"] if x["id"] == "T01")["result"].__setitem__("cwd", "/sandbox/wrong"), "tui-command-context")
        mutation("tui-pid", lambda d: next(x for x in d["report"]["captures"] if x["id"] == "T01")["result"].__setitem__("namespace_pid", -1), "tui-process-context")

        def menu_after_quit(d):
            c = next(x for x in d["report"]["captures"] if x["id"] == "T01")
            quit_time = next(x["elapsed_seconds"] for x in c["result"]["actions"] if x["name"] == "quit_prefix")
            next(x for x in c["result"]["frames"] if x["kind"] == "agent_menu")["elapsed_seconds"] = quit_time + 0.2
        mutation("menu-after-quit", menu_after_quit, "menu-before-quit")

        def completion_after_ten(d):
            c = next(x for x in d["report"]["captures"] if x["id"] == "T01")
            quit_time = next(x["elapsed_seconds"] for x in c["result"]["actions"] if x["name"] == "quit_prefix")
            c["result"]["elapsed_seconds"] = quit_time + 10.2
            c["terminal_timing"]["completion_observed_elapsed_seconds"] = quit_time + 10.2
        mutation("completion-over-ten", completion_after_ten, "completion-window")
        mutation("wrong-query", lambda d: next(x for x in d["report"]["operations"] if x.get("kind") == "http")["request_metadata"].__setitem__("encoded_query", "location%5Bdirectory%5D=%2Fwrong"), "request-query")
        mutation("wrong-auth", lambda d: next(x for x in d["report"]["operations"] if x.get("kind") == "http")["request_metadata"]["authentication"].__setitem__("credential_ref", "other"), "request-auth")

        def wrong_chronology(d):
            op = next(x for x in d["report"]["operations"] if x.get("kind") == "http" and x.get("observation_phase") == "before")
            op["completed_monotonic"] = max(c["started_monotonic"] for c in d["report"]["captures"] if c.get("profile") == "F") + 1
        mutation("http-chronology", wrong_chronology, "request-chronology")
        mutation("missing-launch", lambda d: d["cleanup"]["launch_instances"].pop(), "instance-count")
        mutation("unconfirmed-launch-cleanup", lambda d: d["cleanup"]["launch_instances"][0].__setitem__("absent", False), "instance-cleanup")
        bundle_mutation("private-archive-member", lambda b: b["archive_members"].__setitem__("private/operator.py", b"synthetic forbidden member\n"), "member-whitelist")

        for name, clone, expected in mutants:
            with self.subTest(case=name):
                with self.assertRaises(ContractFailure) as caught:
                    validate(clone)
                self.assertEqual(caught.exception.predicate, expected, f"{name}:predicate")


if __name__ == "__main__":
    unittest.main()
