"""Public artifact replay checks for the M0.28 framework globals corpus."""

import base64
import copy
import hashlib
import io
import json
import os
import re
import tarfile
import tempfile
import unittest
from pathlib import Path


TARGET_IDS = [
    "V01", "V02", "C01", "C02", "C03", "C04", "C05", "W01", "W02",
    "L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09",
    "P01", "P02", "P03", "P04",
]
PUBLIC_ROOT = Path("/home/btnt51/ai/opencode/rust/target/qualification/m0r1-framework-globals-v101-r1/public")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _ref_bytes(ref):
    path = Path(ref["path"])
    data = path.read_bytes()
    return data


def _stream_matches(stream, expected):
    return all(stream.get(key) == expected.get(key) for key in ("bytes", "sha256")) and ("public_base64" not in expected or stream.get("public_base64") == expected.get("public_base64"))


def _set_public_stream(stream, data):
    stream.update(bytes=len(data), sha256=_sha(data), public_base64=base64.b64encode(data).decode("ascii"))


def _write_public_ref(directory, filename, value):
    path = Path(directory) / filename
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    path.write_bytes(data)
    return {"path": str(path), "bytes": len(data), "sha256": _sha(data)}


def _rebind_model(model, directory):
    report, bindings, fixture, _, audit = model
    fixture_ref = _write_public_ref(directory, "manifest.json", fixture)
    bindings["fixture"] = fixture_ref
    report["fixture"] = fixture_ref
    payload = {"baseline_commit": report.get("baseline_commit"), "operations": report.get("operations"), "captures": report.get("captures"), "profiles": report.get("profiles")}
    canonical = (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    audit["payload_sha256"] = _sha(canonical)
    audit_ref = _write_public_ref(directory, "cleanup-audit.json", audit)
    bindings["cleanup_audit"] = audit_ref
    report["cleanup_audit"] = audit_ref
    report_ref = _write_public_ref(directory, "report.json", report)
    bindings["report"] = report_ref


def _add_cancel_request(report, bindings, fixture, oracles, audit):
    request = {"method": "GET", "path": "/api/model"}
    capture = next(row for row in report["captures"] if row["id"] == "W02")
    profile = next(row for row in report["profiles"] if row["id"] == "W02")
    capture["endpoint_requests"].append(request)
    profile["target_proxy_requests"].append(request)
    audit["proxy_target_requests"] += 1


def validate_model(report, bindings, fixture, oracles, audit):
    """Return public contract violations for one in-memory artifact model."""
    errors = []

    def need(condition, case, predicate):
        if not condition:
            errors.append(f"{case}:{predicate}")

    need(report.get("schema_version") == 1 and report.get("task") == "M0.28", "report", "identity")
    need(report.get("contract_version") == "1.0.1" and report.get("status") == "complete", "report", "contract-status")
    need(report.get("baseline_commit") == fixture.get("baseline_commit"), "report", "baseline")
    need(report.get("native_parity") is False and report.get("whole_commands_qualified") is False, "report", "scope")
    need(bindings.get("schema_version") == 1 and bindings.get("task") == "M0.28" and bindings.get("contract_version") == "1.0.1", "bindings", "identity")
    need(fixture.get("schema_version") == 1 and fixture.get("task") == "M0.28" and fixture.get("contract_version") == "1.0.1", "fixture", "identity")
    need(oracles.get("schema_version") == 1 and oracles.get("task") == "M0.28" and oracles.get("contract_version") == "1.0.1", "oracles", "identity")

    corpus = fixture.get("corpus", [])
    need([item.get("id") for item in corpus] == TARGET_IDS, "fixture", "ordered-targets")
    captures = report.get("captures", [])
    need([item.get("id") for item in captures] == TARGET_IDS, "report", "ordered-captures")
    capture_by_id = {item.get("id"): item for item in captures}
    profile_by_id = {item.get("id"): item for item in report.get("profiles", [])}
    recipe_by_id = {item.get("id"): item for item in corpus}
    fixture_profiles = {item.get("id"): item for item in fixture.get("profiles", [])}
    need([item.get("id") for item in report.get("profiles", [])] == ["V01", "V02", "C", "W01", "W02", "L", "PE", "P03", "P04"], "report", "profile-order")

    expected_ref_keys = ("fixture", "oracles", "accepted_bindings", "cleanup_audit", "public_archive")
    for key in expected_ref_keys:
        need(report.get(key) == bindings.get(key), "bindings", f"mirror-{key}")
    need(report.get("fixture") == bindings.get("fixture"), "report", "fixture-mirror")
    need(report.get("oracles") == bindings.get("oracles"), "report", "oracles-mirror")
    need(report.get("accepted_bindings") == bindings.get("accepted_bindings"), "report", "accepted-bindings-mirror")
    need(report.get("cleanup_audit") == bindings.get("cleanup_audit"), "report", "cleanup-audit-mirror")
    need(report.get("public_archive") == bindings.get("public_archive"), "report", "public-archive-mirror")

    for key, model_value in (("report", report), ("fixture", fixture), ("oracles", oracles)):
        ref = bindings.get(key, {})
        try:
            data = _ref_bytes(ref)
            need(len(data) == ref.get("bytes") and _sha(data) == ref.get("sha256") and json.loads(data) == model_value, "bindings", f"{key}-input-integrity")
        except (OSError, ValueError, KeyError, TypeError):
            need(False, "bindings", f"{key}-input-readable")

    for key in ("fixture", "oracles", "accepted_bindings", "cleanup_audit", "public_archive"):
        ref = bindings.get(key, {})
        need(bool(ref.get("path")) and isinstance(ref.get("bytes"), int) and HEX64.fullmatch(str(ref.get("sha256", ""))) is not None, "bindings", f"{key}-ref-shape")
    audit_ref = bindings.get("cleanup_audit", {})
    try:
        audit_bytes = _ref_bytes(audit_ref)
        need(len(audit_bytes) == audit_ref.get("bytes") and _sha(audit_bytes) == audit_ref.get("sha256"), "audit", "reference-integrity")
        parsed_audit = json.loads(audit_bytes)
        need(parsed_audit == audit, "audit", "input-equality")
    except (OSError, ValueError, KeyError, TypeError):
        need(False, "audit", "reference-readable")

    # The audit hashes its canonical payload, excluding its own digest and proof references.
    payload = {"baseline_commit": report.get("baseline_commit"), "operations": report.get("operations"), "captures": report.get("captures"), "profiles": report.get("profiles")}
    canonical = (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    need(audit.get("schema_version") == 1 and audit.get("task") == "M0.28" and audit.get("status") == "pass", "audit", "identity-status")
    need(audit.get("payload_sha256") == _sha(canonical), "audit", "canonical-payload-hash")
    need(audit.get("source_preserved") is True and audit.get("compiled_artifacts_preserved") == 8, "audit", "preservation")
    need(audit.get("launched_instance_count") == 9 and len(audit.get("launch_instances", [])) == 9, "audit", "launch-count")
    need(audit.get("model_completion_requests") == 0 and audit.get("proxy_target_requests") == 6, "audit", "request-counts")
    need(audit.get("distinct_network_namespace_ids") == 2, "audit", "namespace-count")
    need(len(audit.get("mandatory_generations", [])) == 53, "audit", "mandatory-generations")
    need(len(audit.get("paths", [])) == 1404 and all(row.get("absent") is True for row in audit.get("paths", [])), "audit", "path-cleanup")
    need(all(row.get("absent") is True and row.get("independently_sampled") is True for row in audit.get("launch_instances", [])), "audit", "launch-cleanup")
    need(all(row.get("nonrunning") is True for row in audit.get("processes", [])), "audit", "process-cleanup")

    # A supplied archive is treated as a bounded public evidence container.
    index_ref = bindings.get("public_archive", {})
    try:
        index_bytes = _ref_bytes(index_ref)
        need(len(index_bytes) == index_ref.get("bytes") and _sha(index_bytes) == index_ref.get("sha256"), "archive", "index-reference-integrity")
        index = json.loads(index_bytes)
        archive_ref = index.get("archive", {})
        archive_bytes = _ref_bytes(archive_ref)
        need(len(archive_bytes) == archive_ref.get("bytes") and _sha(archive_bytes) == archive_ref.get("sha256"), "archive", "tar-reference-integrity")
        need(index.get("classification") == "sanitized_public_projection" and index.get("private_originals_published") is False, "archive", "classification")
        with tarfile.open(fileobj=__import__("io").BytesIO(archive_bytes), mode="r:*") as tar:
            members = [member for member in tar.getmembers() if member.isfile()]
            names = [member.name for member in members]
            listed = {member["name"]: member for member in index.get("members", [])}
            need(len(members) == 17 and set(names) == set(listed), "archive", "member-set")
            need(all(member.isreg() and not member.name.startswith("/") and ".." not in Path(member.name).parts for member in tar.getmembers()), "archive", "safe-members")
            for member in members:
                expected = listed.get(member.name, {})
                data = tar.extractfile(member).read()
                need(len(data) == expected.get("bytes") and _sha(data) == expected.get("sha256"), "archive", f"member-{member.name}")
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError):
        need(False, "archive", "public-container-readable")

    expected_argv = {item["id"]: item["argv"] for item in corpus}
    runtime_prefix = fixture.get("runtime", {}).get("command_prefix", [])
    compiled_path = fixture.get("compiled_latest", {}).get("path")
    for case_id in TARGET_IDS:
        cap = capture_by_id.get(case_id, {})
        recipe = recipe_by_id.get(case_id, {})
        need(cap.get("profile") == recipe.get("profile") and cap.get("execution_profile") == recipe.get("execution_profile"), case_id, "profile-binding")
        need(cap.get("command_suffix") == recipe.get("argv"), case_id, "command-suffix")
        source = case_id != "V02"
        expected_full = (runtime_prefix if source else [compiled_path]) + expected_argv.get(case_id, [])
        need(cap.get("argv") == expected_full, case_id, "argv")
        profile_recipe = fixture_profiles.get(recipe.get("profile"), {})
        expected_env = dict(fixture.get("base_environment", {}))
        expected_env.update(profile_recipe.get("environment_overlay", {}))
        for name in profile_recipe.get("environment_absent", []):
            expected_env.pop(name, None)
        if case_id in ("W01", "W02"):
            expected_env.update(fixture.get("terminal_environment_overlay", {}))
            for name in fixture.get("terminal_environment_absent", []):
                expected_env.pop(name, None)
        need(cap.get("environment") == expected_env, case_id, "initial-environment")
        need(cap.get("cwd") == profile_recipe.get("cwd"), case_id, "cwd")
        result = cap.get("result", {})
        need(result.get("process_started") is True and result.get("reaped") is True and result.get("timed_out") is False and result.get("fallback_actions") == [] and result.get("output_limited") is False, case_id, "natural-process-outcome")
        limit = fixture.get("limits", {}).get("wizard_seconds" if case_id in ("W01", "W02") else "cli_seconds")
        need(isinstance(result.get("elapsed_seconds"), (float, int)) and result.get("elapsed_seconds") <= limit, case_id, "runtime-limit")
        for stream_name in ("stdout", "stderr"):
            stream = result.get(stream_name, {})
            need(isinstance(stream.get("bytes"), int) and stream.get("bytes") >= 0 and HEX64.fullmatch(str(stream.get("sha256", ""))) is not None, case_id, f"{stream_name}-descriptor")
            if stream.get("public_base64") is not None:
                try:
                    decoded = base64.b64decode(stream["public_base64"], validate=True)
                    need(len(decoded) == stream.get("bytes") and _sha(decoded) == stream.get("sha256"), case_id, f"{stream_name}-published-bytes")
                except (ValueError, TypeError):
                    need(False, case_id, f"{stream_name}-published-base64")

        oracle = oracles.get("cases", {}).get(case_id, {})
        for stream_name in ("stdout", "stderr"):
            expected = oracle.get(stream_name, {})
            if expected:
                need(_stream_matches(result.get(stream_name, {}), expected), case_id, f"oracle-{stream_name}")
        need(result.get("exit") == oracle.get("exit"), case_id, "oracle-exit")
        need(result.get("signal") is None, case_id, "no-signal")

        need(cap.get("endpoint_requests", []) == recipe.get("expected_endpoint_requests", cap.get("endpoint_requests", [])) if "expected_endpoint_requests" in recipe else isinstance(cap.get("endpoint_requests"), list), case_id, "endpoint-record-shape")
        if case_id not in ("W01", "P01", "P02"):
            need(cap.get("endpoint_requests") == [], case_id, "no-unowned-endpoint-requests")
        if case_id in ("W01", "P01", "P02"):
            requests = cap.get("endpoint_requests", [])
            need(len(requests) == 2, case_id, "owned-request-count")
            if len(requests) == 2:
                need([(r.get("method"), r.get("path"), r.get("query")) for r in requests] == [("GET", "/api/info", ""), ("GET", "/api/model", "location%5Bdirectory%5D=%2Fsandbox%2Fcwd")], case_id, "owned-request-order-and-route")
                need(all(r.get("authentication") == {"scheme": "Basic", "username": "opencode", "matches_owned_credential": True} and r.get("response_status") == 200 and r.get("complete") is True and r.get("error") is None for r in requests), case_id, "owned-auth-response")
                need(all(r.get("started_monotonic", 0) <= r.get("completed_monotonic", -1) for r in requests), case_id, "request-chronology")

        if case_id in ("V01", "V02"):
            expected_text = "opencode vlocal\n" if case_id == "V01" else "opencode v9.8.9\n"
            need(result.get("stdout", {}).get("public_base64") == base64.b64encode(expected_text.encode()).decode(), case_id, "long-version-output")
            need(result.get("stderr", {}).get("bytes") == 0 and result.get("exit") == 0, case_id, "version-success")
        elif case_id in ("C01", "C02", "C03", "C04"):
            need(result.get("exit") == 0 and result.get("stderr", {}).get("bytes") == 0, case_id, "completion-success")
            need(result.get("stdout", {}).get("public_base64") is not None, case_id, "completion-public-bytes")
        elif case_id == "C05":
            diagnostic = cap.get("operational_diagnostic", {})
            need(result.get("exit") == 1 and result.get("stdout", {}).get("bytes") == 0, case_id, "invalid-shell-rejected")
            need(diagnostic == oracle.get("operational_diagnostic") and diagnostic.get("kind") == "invalid_completion_shell", case_id, "invalid-shell-diagnostic")
        elif case_id.startswith("L"):
            diagnostic = cap.get("operational_diagnostic", {})
            need(result.get("exit") == 1 and result.get("stdout", {}).get("bytes") == 0, case_id, "refused-command-outcome")
            need(diagnostic == oracle.get("operational_diagnostic") and diagnostic.get("kind") == "connection_refused", case_id, "refused-diagnostic")
            need(cap.get("endpoint_requests") == [], case_id, "refused-not-proxy")

    # Completion output equivalence is semantic and the exact byte oracle remains authoritative.
    c01 = capture_by_id.get("C01", {}).get("result", {}).get("stdout", {})
    c04 = capture_by_id.get("C04", {}).get("result", {}).get("stdout", {})
    need(all(c01.get(key) == c04.get(key) for key in ("bytes", "sha256", "public_base64")), "C01/C04", "bash-sh-byte-equality")

    # Wizard observations are checked against the semantic action contract and real endpoint use.
    w1 = capture_by_id.get("W01", {})
    term = w1.get("terminal") or {}
    need(term.get("geometry") == {"columns": 80, "rows": 24} and term.get("echo_disabled") is True and term.get("term") == "xterm-256color", "W01", "terminal-setup")
    actions = term.get("actions", [])
    need([(a.get("name"), a.get("semantic_answer")) for a in actions] == [("standalone_false", False), ("server_include_true", True), ("server_value", fixture.get("urls", {}).get("target")), ("run_command", True)], "W01", "prompt-actions")
    need([a.get("bytes_base64") for a in actions] == [base64.b64encode(b"n").decode(), base64.b64encode(b"y").decode(), base64.b64encode((fixture.get("urls", {}).get("target") + "\r").encode()).decode(), base64.b64encode(b"\r").decode()], "W01", "physical-input")
    frames = term.get("frames", [])
    frame_text = "\n".join(frame.get("text", "") for frame in frames)
    need("Command wizard" in frame_text and "Current command" in frame_text and "Run this command?" in frame_text and "opencode models" in frame_text, "W01", "public-presentation")
    need(term.get("completion_observed_elapsed_seconds", 1e9) - actions[-1].get("elapsed_seconds", 0) <= fixture.get("limits", {}).get("wizard_cancel_seconds", 10), "W01", "execution-completion")
    need(w1.get("endpoint_requests") and len(w1.get("endpoint_requests", [])) == 2, "W01", "executed-command")
    w2 = capture_by_id.get("W02", {})
    w2term = w2.get("terminal") or {}
    need([(a.get("name"), a.get("bytes_base64")) for a in w2term.get("actions", [])] == [("user_cancel", base64.b64encode(b"\x03").decode())], "W02", "single-cancel-action")
    need(w2term.get("completion_observed_elapsed_seconds", 1e9) - (w2term.get("actions") or [{}])[0].get("elapsed_seconds", 0) <= fixture.get("limits", {}).get("wizard_cancel_seconds", 10), "W02", "cancel-completion")
    need("Wizard cancelled." in "\n".join(frame.get("text", "") for frame in w2term.get("frames", [])), "W02", "cancel-presentation")
    need(w2.get("endpoint_requests") == [], "W02", "cancel-no-request")
    need(w2.get("after", {}).get("registration") is None, "W02", "cancel-no-service")

    # Logger expectations intentionally describe this refused-endpoint profile only.
    logs = [capture_by_id.get(f"L{i:02d}", {}) for i in range(1, 10)]
    log_semantics = []
    for case_id, cap in zip((f"L{i:02d}" for i in range(1, 10)), logs):
        records = cap.get("stderr_log_records", [])
        delta_records = [record for delta in cap.get("file_log_deltas", []) for record in delta.get("records", [])]
        log_semantics.append([(r.get("source"), r.get("level"), r.get("message"), r.get("role_annotation")) for r in records])
        oracle = oracles.get("cases", {}).get(case_id, {})
        need([(r.get("level"), r.get("message"), r.get("role_annotation")) for r in delta_records] == [(r.get("level"), r.get("message"), r.get("role_annotation")) for r in oracle.get("file_semantics", [])], case_id, "oracle-file-log-semantics")
        need([(r.get("level"), r.get("message"), r.get("role_annotation"), r.get("producer_role")) for r in records] == [(r.get("level"), r.get("message"), r.get("role_annotation"), r.get("producer_role")) for r in oracle.get("stderr_semantics", [])], case_id, "oracle-stderr-log-semantics")
        for record in records + delta_records:
            need(HEX64.fullmatch(str(record.get("run_id_sha256", ""))) is not None and isinstance(record.get("timestamp"), str) and record.get("timestamp", "").endswith("Z"), case_id, "logger-dynamic-fields")
        need(any(r.get("source") == "client_stderr" and r.get("role_annotation") == "cli" and r.get("level") == "ERROR" and r.get("message") == "cli process failed" for r in records), case_id, "stderr-error-log")
        need(any(r.get("source") == "shared_file" and r.get("role_annotation") == "cli" and r.get("level") == "INFO" and r.get("message") == "cli starting" for r in delta_records), case_id, "file-info-log")
        need(any(r.get("source") == "shared_file" and r.get("role_annotation") == "cli" and r.get("level") == "ERROR" and r.get("message") == "cli process failed" for r in delta_records), case_id, "file-error-log")
        need(len(cap.get("file_log_deltas", [])) == 1 and cap.get("file_log_deltas", [{}])[0].get("append_only") is True, case_id, "append-only-log")
        if cap.get("file_log_deltas"):
            delta = cap["file_log_deltas"][0]
            need(delta.get("after", {}).get("bytes", 0) - delta.get("before", {}).get("bytes", 0) == delta.get("delta", {}).get("bytes") == sum(row.get("bytes", 0) for row in delta.get("records", [])), case_id, "log-byte-accounting")
        need(cap.get("operational_diagnostic", {}).get("kind") == "connection_refused", case_id, "operational-diagnostic")
    need(log_semantics[4] == log_semantics[5], "L05/L06", "warn-warning-equivalence")
    need(all("OPENCODE_PRINT_LOGS" not in cap.get("environment", {}) and "OPENCODE_LOG_LEVEL" not in cap.get("environment", {}) for cap in captures), "logs", "no-inherited-log-flags")
    need(all("--log-level" in capture_by_id[f"L{i:02d}"].get("argv", []) for i in range(1, 10)), "logs", "all-level-targets")
    need(capture_by_id.get("P01", {}).get("result", {}).get("stderr", {}).get("bytes") == 0 and capture_by_id.get("P02", {}).get("result", {}).get("stderr", {}).get("bytes") == 0, "P01/P02", "explicit-server-stderr")
    need(capture_by_id.get("P03", {}).get("result", {}).get("stderr", {}).get("bytes") == 0, "P03", "standalone-default-stderr")
    need(capture_by_id.get("P04", {}).get("stderr_attribution") == "combined_parent_and_inherited_child_pipe", "P04", "combined-stream-attribution")
    p04_roles = {row.get("producer_role") for row in capture_by_id.get("P04", {}).get("stderr_log_records", [])}
    need({"target_cli", "standalone_server"}.issubset(p04_roles), "P04", "both-log-producers")

    # Profile/request chronology and service lifecycle are checked at the public projection boundary.
    for profile_id, profile in profile_by_id.items():
        recipe = fixture_profiles.get(profile_id, {})
        need(profile.get("cwd") == recipe.get("cwd"), profile_id, "profile-cwd")
        profile_environment = dict(fixture.get("base_environment", {}))
        profile_environment.update(recipe.get("environment_overlay", {}))
        for name in recipe.get("environment_absent", []):
            profile_environment.pop(name, None)
        need(profile.get("environment") == profile_environment, profile_id, "profile-environment")
        recipe_files = {item.get("path"): item for item in recipe.get("files", [])}
        initial_files = {item.get("path"): item for item in profile.get("initial_files", [])}
        final_files = {item.get("path"): item for item in profile.get("final_files", [])}
        need(initial_files == final_files and set(initial_files) == set(recipe_files), profile_id, "fixture-files-preserved")
        for file_path, expected_file in recipe_files.items():
            actual_file = initial_files.get(file_path, {})
            need(actual_file.get("present") is True and actual_file.get("type") == "file" and actual_file.get("mode") == expected_file.get("mode") and actual_file.get("bytes_base64") == expected_file.get("bytes_base64") and actual_file.get("sha256") == expected_file.get("sha256"), profile_id, "fixture-file-record")
        need(profile.get("target_proxy_requests") == sum((capture_by_id[case_id].get("endpoint_requests", []) for case_id in TARGET_IDS if recipe_by_id[case_id].get("profile") == profile_id), []), profile_id, "request-ledger")
    pe = profile_by_id.get("PE", {})
    need(pe.get("server_logging_environment", {}).get("OPENCODE_PRINT_LOGS") == "1", "PE", "server-logging-enabled")
    need(profile_by_id.get("W02", {}).get("proxy_start") is None, "W02", "no-proxy")
    need(profile_by_id.get("L", {}).get("refused_fixture", {}).get("listening") is False, "L", "held-refused-endpoint")

    # Standalone children have independently proved parentage and bounded cleanup; status remains unknown.
    derivation = None
    try:
        derivation = _json(bindings.get("cleanup_derivation", {}).get("path"))
    except (OSError, ValueError, TypeError):
        need(False, "cleanup", "derivation-readable")
    if derivation is not None:
        need(derivation.get("status") == "pass" and derivation.get("provenance") == "derived_from_recorded_order_and_wait" and derivation.get("recorded_order_verified") is True and derivation.get("shared_monotonic_scalar_verified") is True, "cleanup", "derivation-proof")
        need([case.get("id") for case in derivation.get("cases", [])] == ["P03", "P04"], "cleanup", "derived-cases")
    for case_id in ("P03", "P04"):
        child = capture_by_id.get(case_id, {}).get("standalone_child", {})
        proof = child.get("cleanup_proof", {})
        need(child.get("identity_provenance") == "independent_sampler" and child.get("after_snapshot_nonrunning") is True, case_id, "child-independent-observation")
        need(child.get("parent_identity") == capture_by_id.get(case_id, {}).get("process") and child.get("parent_host_identity") == capture_by_id.get(case_id, {}).get("host_process"), case_id, "child-parentage")
        need(child.get("argv", [])[-4:] == ["serve", "--stdio", "--port", "0"], case_id, "child-serve-argv")
        need(child.get("producer_selector_observation") == {"children": [], "sufficient": False, "argv_empty": True}, case_id, "preserved-selector-limitation")
        need(child.get("wait_status_observed") is False and child.get("exit") is None and child.get("signal") is None, case_id, "unknown-child-status")
        need(proof.get("provenance") == "derived_from_recorded_order_and_wait" and proof.get("wait_lower_bound_seconds") == 10 and proof.get("root_verified") is True, case_id, "derived-cleanup-proof")
        expected_bound = proof.get("recorded_scalar_seconds", 0) - 10 + max(0, proof.get("outer_capture_completed_monotonic", 0) - proof.get("parent_clock", {}).get("observed_completion", 0)) + proof.get("precision_allowance_seconds", 0)
        need(abs(proof.get("observation_upper_bound_seconds", -1) - expected_bound) < 1e-9 and expected_bound <= 10, case_id, "cleanup-bound-formula")

    mappings = bindings.get("process_mappings", [])
    need(len(mappings) == 53 and all(row.get("independently_matched") is True and row.get("argv_matched") in (True, None) and (row.get("role") != "cli" or row.get("argv_matched") is True) for row in mappings), "bindings", "process-mappings")
    return errors


class FrameworkGlobalsArtifactReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = {
            "report": "ROOT_FRAMEWORK_GLOBALS_REPORT_PATH",
            "bindings": "ROOT_FRAMEWORK_GLOBALS_BINDINGS_PATH",
            "fixture": "ROOT_FRAMEWORK_GLOBALS_FIXTURE_PATH",
            "oracles": "ROOT_FRAMEWORK_GLOBALS_ORACLES_PATH",
        }
        missing = [key for key, env in names.items() if not os.environ.get(env)]
        if missing:
            raise AssertionError("missing required public artifact inputs: " + ",".join(missing))
        cls.paths = {key: Path(os.environ[env]) for key, env in names.items()}
        cls.report = _json(cls.paths["report"])
        cls.bindings = _json(cls.paths["bindings"])
        cls.fixture = _json(cls.paths["fixture"])
        cls.oracles = _json(cls.paths["oracles"])
        cls.audit = _json(cls.bindings["cleanup_audit"]["path"])

    def test_public_observation_corpus(self):
        errors = validate_model(self.report, self.bindings, self.fixture, self.oracles, self.audit)
        self.assertEqual(errors, [], "public contract predicates failed: " + ",".join(errors[:12]))

    def test_semantic_negative_replays(self):
        baseline = validate_model(self.report, self.bindings, self.fixture, self.oracles, self.audit)
        self.assertEqual(baseline, [], "semantic negatives require a valid positive model: " + ",".join(baseline[:12]))
        mutations = [
            ("V02", "V02:long-version-output", lambda r, b, f, o, a: _set_public_stream(r["captures"][1]["result"]["stdout"], b"opencode v9.8.8\n")),
            ("C05", "C05:no-unowned-endpoint-requests", lambda r, b, f, o, a: r["captures"][6].update(endpoint_requests=[{"method": "POST", "path": "/api/command"}])),
            ("C04", "C04:oracle-stdout", lambda r, b, f, o, a: _set_public_stream(r["captures"][5]["result"]["stdout"], b"incoherent completion output\n")),
            ("corpus", "fixture:ordered-targets", lambda r, b, f, o, a: f["corpus"].reverse()),
            ("W01", "W01:physical-input", lambda r, b, f, o, a: r["captures"][7]["terminal"]["actions"][0].update(bytes_base64=base64.b64encode(b"y").decode())),
            ("W02 request", "W02:cancel-no-request", _add_cancel_request),
            ("W02 fallback", "W02:natural-process-outcome", lambda r, b, f, o, a: r["captures"][8]["result"].update(fallback_actions=["timeout"])),
            ("L09 suppression", "L09:stderr-error-log", lambda r, b, f, o, a: r["captures"][17]["stderr_log_records"].clear()),
            ("L05/L06", "L06:oracle-stderr-log-semantics", lambda r, b, f, o, a: r["captures"][14]["stderr_log_records"][0].update(message="divergent level output")),
            ("L09 argv", "L09:argv", lambda r, b, f, o, a: r["captures"][17]["argv"].remove("--log-level")),
            ("P02 environment", "P02:initial-environment", lambda r, b, f, o, a: r["captures"][19]["environment"].update(OPENCODE_PRINT_LOGS="1")),
            ("P01 method", "P01:owned-request-count", lambda r, b, f, o, a: r["captures"][18]["endpoint_requests"].append({"method": "POST", "path": "/api/command"})),
            ("P01 auth", "P01:owned-auth-response", lambda r, b, f, o, a: r["captures"][18]["endpoint_requests"][0]["authentication"].update(username="other")),
            ("P02 query", "P02:owned-request-order-and-route", lambda r, b, f, o, a: r["captures"][19]["endpoint_requests"][1].update(query="location%5Bdirectory%5D=%2Fwrong")),
            ("P01 chronology", "P01:request-chronology", lambda r, b, f, o, a: r["captures"][18]["endpoint_requests"][0].update(started_monotonic=1e9, completed_monotonic=0)),
            ("P04 attribution", "P04:combined-stream-attribution", lambda r, b, f, o, a: r["captures"][21].update(stderr_attribution="independent_child_pipe")),
            ("P04 child status", "P04:unknown-child-status", lambda r, b, f, o, a: r["captures"][21]["standalone_child"].update(exit=0, signal=None, wait_status_observed=True)),
            ("P03 parent", "P03:child-parentage", lambda r, b, f, o, a: r["captures"][20]["standalone_child"].update(parent_identity={"pid": 1, "start_identity": "mismatch"})),
            ("P03 cleanup", "P03:derived-cleanup-proof", lambda r, b, f, o, a: r["captures"][20]["standalone_child"]["cleanup_proof"].update(root_verified=False)),
            ("audit path", "audit:path-cleanup", lambda r, b, f, o, a: a["paths"].pop()),
            ("audit generation", "audit:mandatory-generations", lambda r, b, f, o, a: a["mandatory_generations"].pop()),
        ]
        for label, expected_error, mutate in mutations:
            with self.subTest(case=label):
                model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
                with tempfile.TemporaryDirectory(prefix="framework-globals-negative-") as temporary:
                    mutate(*model)
                    _rebind_model(model, temporary)
                    errors = validate_model(*model)
                    self.assertIn(expected_error, errors, f"semantic negative did not hit its expected guard for {label}: " + ",".join(errors[:12]))

    def test_private_archive_member_is_rejected(self):
        model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
        report, bindings, _, _, audit = model
        index_bytes = Path(bindings["public_archive"]["path"]).read_bytes()
        index = json.loads(index_bytes)
        original = Path(index["archive"]["path"]).read_bytes()
        with tempfile.TemporaryDirectory(prefix="framework-globals-archive-") as temporary:
            archive_path = Path(temporary) / "public.tar"
            index_copy = Path(temporary) / "archive-index.json"
            payload = b"synthetic private-original marker"
            with tarfile.open(fileobj=io.BytesIO(original), mode="r:*") as source, tarfile.open(archive_path, mode="w") as target:
                for member in source.getmembers():
                    content = source.extractfile(member).read()
                    info = tarfile.TarInfo(member.name)
                    info.size = len(content)
                    target.addfile(info, io.BytesIO(content))
                info = tarfile.TarInfo("private/raw-observation.txt")
                info.size = len(payload)
                target.addfile(info, io.BytesIO(payload))
            index["members"].append({"name": "private/raw-observation.txt", "bytes": len(payload), "sha256": _sha(payload)})
            malicious = archive_path.read_bytes()
            index["archive"] = {"path": str(archive_path), "bytes": len(malicious), "sha256": _sha(malicious)}
            index_bytes = json.dumps(index, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            index_copy.write_bytes(index_bytes)
            index_ref = {"path": str(index_copy), "bytes": len(index_bytes), "sha256": _sha(index_bytes)}
            bindings["public_archive"] = index_ref
            report["public_archive"] = index_ref
            audit["public_archive"] = index_ref
            _rebind_model(model, temporary)
            errors = validate_model(*model)
            self.assertIn("archive:member-set", errors, "private archive member did not hit the archive membership guard: " + ",".join(errors[:12]))


if __name__ == "__main__":
    unittest.main()
