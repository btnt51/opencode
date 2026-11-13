"""Public contract checks for the recovered M0.29.a option dispatch evidence."""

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
from datetime import datetime
from pathlib import Path


ENV_PATHS = {
    "report": "ROOT_OPTION_RULES_REPORT_PATH",
    "bindings": "ROOT_OPTION_RULES_BINDINGS_PATH",
    "fixture": "ROOT_OPTION_RULES_FIXTURE_PATH",
    "oracles": "ROOT_OPTION_RULES_ORACLES_PATH",
    "ledger": "ROOT_OPTION_RULES_LEDGER_PATH",
}


def load_inputs():
    paths = {}
    missing = [name for name, key in ENV_PATHS.items() if not os.environ.get(key)]
    if missing:
        raise AssertionError("case=inputs predicate=required_paths")
    for name, key in ENV_PATHS.items():
        paths[name] = Path(os.environ[key])
    paths["public"] = paths["report"].parent
    paths["audit"] = paths["public"] / "cleanup-audit.json"
    paths["accepted"] = paths["public"] / "accepted-bindings.json"
    paths["matrix"] = paths["public"] / "matrix-source.json"
    paths["archive_index"] = paths["public"] / "archive-index.json"
    paths["archive"] = paths["public"] / "public-observations.tar.gz"
    paths["traces"] = {case_id: paths["public"] / f"trace-{case_id}.json" for case_id in ("A01", "A02", "A03", "A04")}
    data = {name: json.loads(paths[name].read_text()) for name in ENV_PATHS}
    paths["correction"] = Path(data["bindings"]["matrix_projection_correction"]["path"])
    for name in ("audit", "accepted", "matrix", "archive_index"):
        data[name] = json.loads(paths[name].read_text())
    data["correction"] = json.loads(paths["correction"].read_text())
    data["manifest"] = data["fixture"]
    data["traces"] = {case_id: json.loads(path.read_text()) for case_id, path in paths["traces"].items()}
    data["paths"] = paths
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ref_matches(ref, path):
    raw = path.read_bytes()
    return ref == {"bytes": len(raw), "path": str(path), "sha256": sha(raw)}


def json_bytes(value):
    return json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False).encode() + b"\n"


def valid_ref(ref):
    return (isinstance(ref, dict) and isinstance(ref.get("path"), str) and Path(ref["path"]).is_absolute()
            and isinstance(ref.get("bytes"), int) and ref["bytes"] >= 0
            and isinstance(ref.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]) is not None)


def pointer_value(document, pointer):
    value = document
    for component in pointer.strip("/").split("/"):
        value = value[int(component)] if isinstance(value, list) else value[component]
    return value


def stream_bytes(stream):
    raw = base64.b64decode(stream["public_base64"], validate=True)
    if len(raw) != stream["bytes"] or sha(raw) != stream["sha256"]:
        raise AssertionError("case=stream predicate=hash_or_length")
    return raw


def reject(case, predicate):
    raise AssertionError(f"case={case} predicate={predicate}")


def validate_model(report, bindings, fixture, oracles, ledger, audit):
    """Validate only the supplied public artifacts and their documented relationships."""
    if report.get("task") != "M0.29.a" or report.get("contract_version") != "1.0.2":
        reject("report", "contract")
    if report.get("artifact_binding_revision") != "1.0.4" or bindings.get("artifact_binding_revision") != "1.0.4":
        reject("report", "binding_revision")
    if report.get("status") != "recovered_complete" or report.get("parent_status") != "partial":
        reject("report", "scope")
    if report.get("baseline_commit") != fixture.get("baseline_commit") or report.get("native_parity") is not False or report.get("whole_commands_qualified") is not False:
        reject("report", "claim")
    report_ref = bindings.get("report", {})
    report_path = Path(report_ref.get("path", ""))
    if not report_path.is_file() or not ref_matches(report_ref, report_path) or json.loads(report_path.read_text()) != report:
        reject("report", "report_ref")
    if bindings.get("task") != report.get("task") or bindings.get("schema_version") != 1:
        reject("bindings", "identity")
    if (report.get("fixture") != bindings.get("fixture") or report.get("oracles") != bindings.get("oracles")
            or report.get("ledger") != bindings.get("ledger") or report.get("accepted_bindings") != bindings.get("accepted_bindings")):
        reject("report", "artifact_refs")
    if report.get("cleanup_audit") != bindings.get("cleanup_audit") or report.get("cleanup_audit") != report.get("recovery", {}).get("independent_cleanup_audit"):
        reject("audit", "reference")
    for key, value in (("fixture", fixture), ("oracles", oracles), ("ledger", ledger), ("cleanup_audit", audit)):
        ref = bindings.get(key) if key != "cleanup_audit" else bindings.get("cleanup_audit")
        path = Path(ref.get("path", ""))
        if not path.is_file() or not ref_matches(ref, path) or json.loads(path.read_text()) != value:
            reject(key, "public_ref")
    accepted_ref = bindings.get("accepted_bindings", {})
    accepted_path = Path(accepted_ref.get("path", ""))
    if not accepted_path.is_file() or not ref_matches(accepted_ref, accepted_path):
        reject("accepted", "public_ref")
    accepted = json.loads(accepted_path.read_text())
    correction_ref = bindings.get("matrix_projection_correction", {})
    correction_path = Path(correction_ref.get("path", ""))
    if not correction_path.is_file() or not ref_matches(correction_ref, correction_path):
        reject("bindings", "matrix_correction_ref")
    correction = json.loads(correction_path.read_text())
    recovery = report.get("recovery", {})
    if (recovery.get("original_attempt_status") != "failed" or recovery.get("reason") != "postcleanup_finalizer_error"
            or recovery.get("error") != "KeyError: artifact_manifest" or recovery.get("supervisor_cleanup_status") != "unknown"
            or not recovery.get("field_provenance") or not recovery.get("sources") or not recovery.get("producer_failure_record")):
        reject("recovery", "provenance")
    try:
        recovered_at = datetime.fromisoformat(recovery.get("recovered_at", ""))
    except ValueError:
        reject("recovery", "timestamp")
    if recovered_at.tzinfo is None or not all(valid_ref(ref) for ref in recovery["sources"]):
        reject("recovery", "opaque_ref_shape")
    if not valid_ref(recovery["producer_failure_record"]) or recovery.get("independent_cleanup_audit") != bindings.get("cleanup_audit"):
        reject("recovery", "provenance")

    rows = ledger.get("source_rows", [])
    accepted_rows = ledger.get("accepted_rows", [])
    residual = ledger.get("residual_rows", [])
    if len(rows) != 126 or len(accepted_rows) != 2 or len(residual) != 124:
        reject("ledger", "cardinality")
    residual_ids = {row.get("id") for row in residual}
    closable = fixture.get("only_closable_matrix_ids")
    if closable != ["remaining:cli:mcp:handler", "remaining:cli:session:handler"]:
        reject("ledger", "closable_ids")
    if {row.get("id") for row in residual if row.get("status") != "pending"}:
        reject("ledger", "premature_acceptance")
    if any(row.get("id") not in closable and row.get("coverage_kind") == "handler_residual" for row in residual):
        reject("ledger", "handler_scope")
    if len([row for row in residual if row.get("coverage_kind") == "handler_residual"]) != 2:
        reject("ledger", "handler_count")
    if len([row for row in residual if row.get("coverage_kind") == "parameter_residual"]) != 120:
        reject("ledger", "parameter_count")
    if len([row for row in residual if row.get("coverage_kind") == "cross_cutting_profile"]) != 2:
        reject("ledger", "profile_count")
    if residual_ids != {row.get("id") for row in rows if row.get("status") != "accepted"}:
        reject("ledger", "row_projection")
    source_by_id = {row["id"]: row for row in rows}
    for row in residual:
        source_row = source_by_id.get(row["id"], {})
        if row.get("original_operation") != source_row.get("operation") or row.get("original_input_variants") != source_row.get("operation", {}).get("input_variants", []):
            reject("ledger", "original_operation_variants")
    matrix_ref = ledger.get("matrix", {})
    matrix_path = Path(matrix_ref.get("path", ""))
    original_matrix_ref = ledger.get("original_matrix_ref_opaque", {})
    if not matrix_path.is_file() or not ref_matches(matrix_ref, matrix_path):
        reject("ledger", "matrix_snapshot_ref")
    if not valid_ref(original_matrix_ref) or original_matrix_ref["bytes"] != matrix_ref.get("bytes") or original_matrix_ref["sha256"] != matrix_ref.get("sha256"):
        reject("ledger", "original_matrix_ref_shape")
    matrix = json.loads(matrix_path.read_text())
    if matrix.get("baseline_commit") != fixture.get("baseline_commit") or matrix.get("status") == "reference_inventory_only" and not matrix.get("reference_inventory_only"):
        reject("ledger", "matrix_snapshot_identity")
    matrix_cases = [item for item in matrix.get("cases", []) if item.get("owner_task") == "M0.29"]
    if len(matrix_cases) != 126 or rows != matrix_cases:
        reject("ledger", "matrix_source_rows")
    declarations = {item["id"]: item for item in matrix.get("parameters", [])}
    for row in residual:
        if row.get("coverage_kind") != "parameter_residual":
            continue
        actual = row.get("declaration")
        expected = declarations.get(row["id"].removeprefix("remaining:"))
        if actual is None or expected is None or "cardinality" not in actual or "cardinality" not in expected:
            reject("ledger", "declaration_missing")
        if any(actual.get(key) != expected.get(key) for key in ("id", "owner", "name", "kind", "type", "aliases", "hidden", "default", "choices", "cardinality")):
            reject("ledger", "declaration_projection")
    batches = {batch: sum(row.get("batch") == batch for row in residual) for batch in "abcdef"}
    if batches != {"a": 2, "b": 23, "c": 21, "d": 24, "e": 35, "f": 17}:
        reject("ledger", "batch_counts")
    if sum(len(row.get("original_input_variants", [])) for row in residual) != 391:
        reject("ledger", "variant_count")

    corpus = fixture.get("corpus", [])
    captures = report.get("captures", [])
    if [case.get("id") for case in corpus] != ["A01", "A02", "A03", "A04"] or [case.get("id") for case in captures] != ["A01", "A02", "A03", "A04"]:
        reject("captures", "capture_count")
    for capture_index, (case, capture) in enumerate(zip(corpus, captures)):
        case_id = case["id"]
        argv = fixture["runtime"]["command_prefix"] + case["argv"]
        if capture.get("argv") != argv:
            reject(case_id, "argv")
        if capture.get("instrumented_launch_argv") != fixture["trace_prefix"] + [f"/sandbox/trace-{case_id}"] + argv:
            reject(case_id, "instrumented_argv")
        if capture.get("cwd") != fixture["profiles"][0]["cwd"] or capture.get("environment") != fixture.get("environment"):
            reject(case_id, "cwd_environment")
        if capture.get("started_monotonic", 0) > capture.get("completed_monotonic", -1):
            reject(case_id, "chronology")
        result = capture.get("result", {})
        expected = oracles.get("expected", {}).get(case_id, {})
        if not result.get("process_started") or not result.get("reaped") or result.get("timed_out") or result.get("signal") is not None or result.get("output_limited") or result.get("fallback_actions"):
            reject(case_id, "cleanup")
        if result.get("exit") != expected.get("exit") or result.get("elapsed_seconds", 31) > fixture.get("limits", {}).get("cli_seconds", 30):
            reject(case_id, "outcome")
        for stream_name in ("stdout", "stderr"):
            try:
                actual = stream_bytes(result[stream_name])
                wanted = base64.b64decode(expected[stream_name]["public_base64"], validate=True)
            except (KeyError, ValueError, TypeError):
                reject(case_id, "stream_hash_length")
            if actual != wanted:
                reject(case_id, "stream_bytes")
        trace_ref = capture.get("trace", {})
        trace_path = Path(trace_ref.get("path", ""))
        if not trace_path.is_file() or not ref_matches(trace_ref, trace_path):
            reject(case_id, "trace_ref")
        trace = json.loads(trace_path.read_text())
        if bindings.get("traces", {}).get(case_id) != trace_ref:
            reject(case_id, "trace_binding")
        if not trace.get("complete") or trace.get("projection_error") is not None:
            reject(case_id, "trace_complete")
        if trace.get("endpoint_events") or trace.get("application_exec_count") != 1 or trace.get("nonthread_process_creation_count") != 0:
            reject(case_id, "activity")
        events = trace.get("events", [])
        forbidden = {"connect", "connectto", "send", "sendto", "sendmsg", "sendmmsg", "listen", "accept", "accept4"}
        creation = {"clone", "clone3", "fork", "vfork"}
        if any(event.get("syscall", "").lower() in forbidden for event in events):
            reject(case_id, "activity_event")
        if not events or events[0].get("syscall") != "execve" or events[0].get("argv") != argv or events[-1].get("syscall") != "exit_group" or events[-1].get("exit") != result.get("exit"):
            reject(case_id, "trace_process")
        execs = [event for event in events if event.get("syscall") in ("execve", "execveat")]
        if len(execs) != 1 or execs[0] != events[0] or execs[0].get("namespace_pid") != capture.get("process", {}).get("pid"):
            reject(case_id, "trace_main_exec")
        if any(event.get("syscall") in creation and event.get("thread_clone") is not True for event in events):
            reject(case_id, "trace_child_process")
        provenance = capture.get("field_provenance", {}).get("capture", {})
        source_ref = report.get("recovery", {}).get("sources", [{}])[0]
        if provenance.get("pointer") != f"/cases/0/steps/{capture_index}" or provenance.get("ref") != source_ref:
            reject(case_id, "field_provenance_pointer")
        trace_source = trace.get("source", {})
        if trace_source.get("pointer") != f"/cases/0/steps/{capture_index}/after/files" or trace_source.get("ref") != source_ref:
            reject(case_id, "trace_source_provenance")
        for ref in (trace.get("raw"), trace_source.get("ref"), provenance.get("ref")):
            if not valid_ref(ref):
                reject(case_id, "private_ref_shape")
        if trace.get("raw") != json.loads((Path(os.environ["ROOT_OPTION_RULES_FIXTURE_PATH"]).parent / f"trace-{case_id}.json").read_text()).get("raw"):
            reject(case_id, "trace_private_ref")
        if events[-1].get("namespace_pid") != capture.get("process", {}).get("pid"):
            reject(case_id, "trace_main_exit")
        if result.get("elapsed_seconds", -1) < 0:
            reject(case_id, "negative_timing")
        for snapshot_name in ("before", "after"):
            snapshot = capture.get(snapshot_name, {})
            if snapshot.get("registration") is not None:
                reject(case_id, "registration")
            files = {item["path"]: item for item in snapshot.get("files", [])}
            for original in fixture.get("initial_runtime_files", []):
                actual = files.get(original["path"])
                if actual is None or any(actual.get(key) != expected for key, expected in (
                    ("bytes", len(base64.b64decode(original["bytes_base64"]))),
                    ("mode", original["mode"]), ("sha256", original["sha256"]))):
                    reject(case_id, "snapshot_file")
            for file_path in files:
                if file_path in {item["path"] for item in fixture.get("initial_runtime_files", [])}:
                    continue
                if file_path in {f"/sandbox/trace-A0{number}" for number in range(1, 5)} or file_path == "/sandbox/xdg/data/opencode/log/opencode-local.log":
                    continue
                if re.fullmatch(r"/sandbox/xdg/cache/bun/@t@/[0-9a-f]+\.pile", file_path):
                    continue
                reject(case_id, "created_path")

    if not oracles.get("frozen_before_assertion_go"):
        reject("oracles", "freeze")
    operations = report.get("operations", [])
    if [operation.get("id") for operation in operations] != ["D-preflight", "D-version"]:
        reject("operations", "order")
    expected_operation_argv = [fixture["runtime"]["source_preflight_argv"], fixture["runtime"]["command_prefix"] + ["--version"]]
    expected_operation_stdout = [b"stopped\n", b"opencode vlocal\n"]
    if any(operation.get("argv") != argv or operation.get("cwd") != fixture["profiles"][0]["cwd"] or operation.get("timed_out") or operation.get("signal") is not None or operation.get("exit") != 0 for operation, argv in zip(operations, expected_operation_argv)):
        reject("operations", "outcome")
    if any(operation.get("started_monotonic", -1) < 0 or operation.get("completed_monotonic", -1) < operation.get("started_monotonic", 0) or operation.get("elapsed_seconds", -1) < 0 for operation in operations):
        reject("operations", "negative_timing")
    if operations[0]["completed_monotonic"] > operations[1]["started_monotonic"]:
        reject("operations", "preflight_order")
    if operations[0]["completed_monotonic"] > operations[1]["started_monotonic"]:
        reject("operations", "preflight_order")
    for operation, stdout in zip(operations, expected_operation_stdout):
        if stream_bytes(operation["stdout"]) != stdout or stream_bytes(operation["stderr"]) != b"":
            reject("operations", "stream_bytes")
    if operations[-1]["completed_monotonic"] > captures[0]["started_monotonic"]:
        reject("operations", "preflight_order")
    if any(capture.get("started_monotonic", -1) < 0 or capture.get("completed_monotonic", -1) < capture.get("started_monotonic", 0) for capture in captures):
        reject("captures", "negative_timing")
    if any(left["completed_monotonic"] > right["started_monotonic"] for left, right in zip(captures, captures[1:])):
        reject("captures", "overlap")
    profile = report.get("profiles", [])
    if len(profile) != 1 or profile[0].get("id") != "D":
        reject("profiles", "count")
    initial = {file["path"]: file for file in profile[0]["initial"].get("files", [])}
    final = {file["path"]: file for file in profile[0]["final"].get("files", [])}
    for expected_file in fixture.get("initial_runtime_files", []):
        for snapshot in (initial, final):
            actual = snapshot.get(expected_file["path"])
            wanted_bytes = base64.b64decode(expected_file["bytes_base64"])
            if actual is None or actual.get("bytes") != len(wanted_bytes) or actual.get("mode") != expected_file["mode"] or actual.get("sha256") != expected_file["sha256"]:
                reject("profiles", "runtime_file")
    if profile[0]["initial"].get("registration") is not None or profile[0]["final"].get("registration") is not None:
        reject("profiles", "registration")
    profiles = {item["id"]: item for item in matrix.get("profiles", [])}
    obligations = {item["id"]: item for item in ledger.get("profile_obligations", [])}
    for profile_id in ("profile:option-rules", "profile:connections"):
        residual_profile = next((row for row in residual if row.get("id") == profile_id), None)
        matrix_profile = profiles.get(profile_id)
        source_profile = source_by_id.get(profile_id)
        obligation = obligations.get(profile_id)
        if residual_profile is None or matrix_profile is None or source_profile is None or obligation is None:
            reject("profiles", "applicability")
        ids = obligation.get("inventory_ids", [])
        if (ids != matrix_profile.get("applies_to") or ids != source_profile.get("inventory_ids")
                or len(ids) != len(set(ids)) or obligation.get("operation") != residual_profile.get("original_operation")
                or obligation.get("status") != "pending" or residual_profile.get("status") != "pending"):
            reject("profiles", "applicability")

    expected_accepted_ids = ["help-mcp", "help-session", "mcp-list", "session-list"]
    accepted_bindings = accepted.get("bindings", [])
    if [item.get("id") for item in accepted_bindings] != expected_accepted_ids:
        reject("accepted", "binding_ids")
    accepted_rows = {item["id"]: item for item in ledger.get("accepted_rows", [])}
    for item, command, suffix in zip(accepted_bindings, ("mcp", "session", "mcp", "session"), (None, None, "list", "list")):
        if item.get("accepted") is not True or item.get("exit") != 0 or not item.get("qualification_opaque") or not valid_ref(item.get("qualification")):
            reject("accepted", "qualification_binding")
        if suffix is None:
            row = item.get("matrix_row", {})
            if row != accepted_rows.get(f"accepted:cli:help-{command}") or item.get("argv") != [command, "--help"]:
                reject("accepted", "help_binding")
            references = row.get("references", [])
            if (not references or item.get("pointer") != references[0].get("pointer")
                    or Path(item["qualification"]["path"]).name != Path(references[0].get("artifact", "")).name):
                reject("accepted", "help_observation")
        else:
            expected_argv = fixture["runtime"]["command_prefix"] + [command, suffix]
            if item.get("argv") != expected_argv or item.get("baseline_commit") != fixture["baseline_commit"]:
                reject("accepted", "valid_child_binding")
            expected_qualification = "rust-m0r1-mcp-list-qualification.json" if command == "mcp" else "rust-m0r1-session-list-qualification.json"
            if Path(item["qualification"]["path"]).name != expected_qualification:
                reject("accepted", "qualification_source")
            if item.get("scope") != "Exact accepted empty local valid-child routing only; other parameter variants unproven.":
                reject("accepted", "valid_child_scope")
            if item.get("pointer") != "/cases/0":
                reject("accepted", "valid_child_observation")
        for stream_name in ("stdout", "stderr"):
            if item.get("id") == "session-list":
                output = item["accepted_observation"]["observation"]["result"][stream_name].encode("utf-8")
                if item[stream_name] != {"bytes": len(output), "sha256": sha(output)}:
                    reject("accepted", "session_stream")
            else:
                stream_bytes(item[stream_name])
    session_observation = accepted_bindings[3].get("accepted_observation", {})
    session_archive = session_observation.get("archive", {})
    if (not session_observation.get("archive_opaque_except_declared_member") or not valid_ref(session_archive)
            or not Path(session_archive["path"]).is_file() or not ref_matches(session_archive, Path(session_archive["path"]))):
        reject("accepted", "session_archive_ref")
    with tarfile.open(session_archive["path"], "r:gz") as source_archive:
        member = source_archive.getmember(session_observation["member"])
        if not member.isfile():
            reject("accepted", "session_member")
        observation_raw = source_archive.extractfile(member).read()
    if sha(observation_raw) != session_observation.get("member_sha256"):
        reject("accepted", "session_member_hash")
    if pointer_value(json.loads(observation_raw), session_observation.get("pointer", "")) != session_observation.get("observation"):
        reject("accepted", "session_observation")

    archive_index_ref = bindings.get("public_archive", {})
    archive_index_path = Path(archive_index_ref.get("path", ""))
    if not archive_index_path.is_file() or not ref_matches(archive_index_ref, archive_index_path):
        reject("archive", "index_ref")
    archive_index = json.loads(archive_index_path.read_text())
    archive_ref = archive_index.get("archive", {})
    if not valid_ref(archive_ref) or not Path(archive_ref["path"]).is_file() or not ref_matches(archive_ref, Path(archive_ref["path"])):
        reject("archive", "archive_ref")
    archive_leaves = {
        "accepted-bindings.json": accepted_ref,
        "cleanup-audit.json": bindings["cleanup_audit"],
        "ledger.json": bindings["ledger"],
        "manifest.json": bindings["fixture"],
        "matrix-source.json": ledger["matrix"],
        "oracles.json": bindings["oracles"],
        "report.json": report_ref,
        **{f"trace-{case_id}.json": bindings["traces"][case_id] for case_id in ("A01", "A02", "A03", "A04")},
    }
    if len(archive_index.get("entries", [])) != 11 or {entry.get("name") for entry in archive_index["entries"]} != set(archive_leaves):
        reject("archive", "member_names")
    with tarfile.open(archive_ref["path"], "r:gz") as public_archive:
        members = public_archive.getmembers()
        if len(members) != 11 or any(not member.isfile() or member.name not in archive_leaves for member in members):
            reject("archive", "member_types")
        for entry in archive_index["entries"]:
            ref = archive_leaves[entry["name"]]
            path = Path(ref["path"])
            archived = public_archive.extractfile(entry["name"]).read()
            if not valid_ref(ref) or not path.is_file() or not ref_matches(ref, path):
                reject("archive", "leaf_ref")
            if archived != path.read_bytes() or len(archived) != entry.get("bytes") or sha(archived) != entry.get("sha256"):
                reject("archive", "leaf_bytes")
    if (correction.get("task") != report.get("task") or correction.get("brief_version") != "1.0.4"
            or correction.get("captures_unchanged") is not True or correction.get("canonical_capture_payload_unchanged") is not True
            or correction.get("runtime_reexecutions") != 0 or correction.get("new_matrix") != ledger["matrix"]
            or correction.get("new_ledger") != bindings["ledger"] or correction.get("new_report") != report_ref
            or correction.get("new_index") != archive_index_ref or correction.get("new_archive") != archive_ref):
        reject("archive", "matrix_correction_binding")
    if (correction.get("task") != report.get("task") or correction.get("brief_version") != "1.0.4"
            or correction.get("captures_unchanged") is not True or correction.get("canonical_capture_payload_unchanged") is not True
            or correction.get("runtime_reexecutions") != 0 or correction.get("new_matrix") != ledger["matrix"]
            or correction.get("new_ledger") != bindings["ledger"] or correction.get("new_report") != report_ref
            or correction.get("new_index") != archive_index_ref or correction.get("new_archive") != archive_ref):
        reject("archive", "matrix_correction_binding")

    if audit.get("status") != "verified_independently" or audit.get("supervisor_cleanup_status") != "unknown" or audit.get("exhaustive") is not False:
        reject("audit", "independent_cleanup")
    if len(audit.get("processes", [])) != 22 or len(audit.get("mandatory", [])) != 11 or len(audit.get("mappings", [])) != 11:
        reject("audit", "generation_counts")
    if len(audit.get("paths", [])) != 2 or len(audit.get("namespace_resources", [])) != 2 or any(not process.get("nonrunning") for process in audit.get("processes", [])):
        reject("audit", "absence_cleanup")
    controller = profile[0]["controller_host"]
    namespace = profile[0]["namespace_id"].split(":", 1)[-1]
    if not any(process.get("host") == controller and process.get("sampled_argv") is None for process in audit["processes"]):
        reject("audit", "controller_generation")
    if any(resource.get("holders") for resource in audit["namespace_resources"]):
        reject("audit", "namespace_holders")
    if any(path.get("present") for path in audit["paths"]):
        reject("audit", "owned_paths")
    mapping_roles = [mapping.get("role") for mapping in audit["mappings"]]
    if mapping_roles.count("control") != 1 or mapping_roles.count("preflight") != 2 or mapping_roles.count("cli") != 4 or mapping_roles.count("tracer") != 4:
        reject("audit", "mapping_roles")
    mandatory_ids = {(item.get("pid"), item.get("start_identity")) for item in audit["mandatory"]}
    if mandatory_ids != {(mapping["host"].get("pid"), mapping["host"].get("start_identity")) for mapping in audit["mappings"]}:
        reject("audit", "mandatory_mappings")
    processes_by_generation = {(item["host"].get("pid"), item["host"].get("start_identity")): item for item in audit["processes"]}
    for mapping in audit["mappings"]:
        identity = (mapping["host"].get("pid"), mapping["host"].get("start_identity"))
        process = processes_by_generation.get(identity)
        if process is None or process["namespace"] != mapping["namespace"] or process.get("parent_host_pid") != mapping["parent_host"].get("pid"):
            reject("audit", "generation_parent_mapping")
        if mapping.get("role") != "control" and mapping.get("parent_host") != controller:
            reject("audit", "parent_host_generation")
        if mapping.get("role") != "control" and mapping.get("parent_host") != controller:
            reject("audit", "parent_host_generation")
        if process.get("pid_namespace") != namespace:
            reject("audit", "namespace_mapping")
    control = next(mapping for mapping in audit["mappings"] if mapping["role"] == "control")
    if control["host"] != controller:
        reject("audit", "controller_generation")
    for operation in operations:
        mapped = [mapping for mapping in audit["mappings"] if mapping.get("role") == "preflight" and mapping.get("operation_id") == operation["id"]]
        if len(mapped) != 1 or processes_by_generation[(mapped[0]["host"]["pid"], mapped[0]["host"]["start_identity"])].get("sampled_argv") != operation["argv"]:
            reject("audit", "preflight_mapping")
    for capture in captures:
        app = [mapping for mapping in audit["mappings"] if mapping.get("role") == "cli" and mapping.get("capture_id") == capture["id"]]
        tracer = [mapping for mapping in audit["mappings"] if mapping.get("role") == "tracer" and mapping.get("capture_id") == capture["id"]]
        if len(app) != 1 or len(tracer) != 1:
            reject("audit", "capture_mapping")
        app_process = processes_by_generation[(app[0]["host"]["pid"], app[0]["host"]["start_identity"])]
        tracer_process = processes_by_generation[(tracer[0]["host"]["pid"], tracer[0]["host"]["start_identity"])]
        if app_process.get("sampled_argv") != capture["argv"] or tracer_process.get("sampled_argv") != capture["instrumented_launch_argv"]:
            reject("audit", "capture_argv_mapping")
        if (app[0]["namespace"].get("pid") != capture["process"].get("pid")
                or app[0]["host"].get("start_identity") != capture["process"].get("start_identity")
                or app_process["namespace"].get("pid") != capture["process"].get("pid")):
            reject("audit", "capture_generation_mapping")
    canonical = {"baseline_commit": report["baseline_commit"], "operations": operations, "captures": captures, "profiles": profile}
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
    if audit.get("canonical_payload_sha256") != sha(encoded):
        reject("audit", "canonical_hash")
    return None


class DispatchContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_inputs()

    def validator(self, report=None, bindings=None, audit=None, ledger=None):
        d = self.data
        return validate_model(
            d["report"] if report is None else report,
            d["bindings"] if bindings is None else bindings,
            d["manifest"],
            d["oracles"],
            d["ledger"] if ledger is None else ledger,
            d["audit"] if audit is None else audit,
        )

    def rejected(self, report, predicate, audit=None, ledger=None, traces=None, missing_trace=None, fixture=None, oracles=None, accepted=None):
        self.assertIsNone(self.validator())
        data = self.data
        fixture = copy.deepcopy(data["manifest"]) if fixture is None else fixture
        oracles = copy.deepcopy(data["oracles"]) if oracles is None else oracles
        ledger = copy.deepcopy(data["ledger"]) if ledger is None else ledger
        audit = copy.deepcopy(data["audit"]) if audit is None else audit
        accepted = copy.deepcopy(data["accepted"]) if accepted is None else accepted
        traces = copy.deepcopy(data["traces"]) if traces is None else traces
        temp = tempfile.TemporaryDirectory(prefix="option-rules-case-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)

        def write_leaf(name, value):
            path = root / name
            raw = json_bytes(value)
            path.write_bytes(raw)
            return {"bytes": len(raw), "path": str(path), "sha256": sha(raw)}

        matrix_raw = data["paths"]["matrix"].read_bytes()
        matrix_path = root / "matrix-source.json"
        matrix_path.write_bytes(matrix_raw)
        matrix_ref = {"bytes": len(matrix_raw), "path": str(matrix_path), "sha256": sha(matrix_raw)}
        ledger["matrix"] = matrix_ref
        fixture_ref = write_leaf("manifest.json", fixture)
        oracle_ref = write_leaf("oracles.json", oracles)
        ledger_ref = write_leaf("ledger.json", ledger)
        accepted_ref = write_leaf("accepted-bindings.json", accepted)
        trace_refs = {case_id: write_leaf(f"trace-{case_id}.json", traces[case_id]) for case_id in ("A01", "A02", "A03", "A04")}
        for capture in report["captures"]:
            capture["trace"] = trace_refs[capture["id"]]
        payload = {"baseline_commit": report["baseline_commit"], "operations": report["operations"], "captures": report["captures"], "profiles": report["profiles"]}
        audit["canonical_payload_sha256"] = sha(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n")
        audit_ref = write_leaf("cleanup-audit.json", audit)
        report.update({"fixture": fixture_ref, "oracles": oracle_ref, "ledger": ledger_ref, "accepted_bindings": accepted_ref, "cleanup_audit": audit_ref})
        report["recovery"]["independent_cleanup_audit"] = audit_ref
        report_ref = write_leaf("report.json", report)
        bindings = copy.deepcopy(data["bindings"])
        if missing_trace is not None:
            bindings_trace_refs = {key: value for key, value in trace_refs.items() if key != missing_trace}
        else:
            bindings_trace_refs = trace_refs
        bindings.update({"report": report_ref, "fixture": fixture_ref, "oracles": oracle_ref, "ledger": ledger_ref,
                         "accepted_bindings": accepted_ref, "cleanup_audit": audit_ref, "traces": bindings_trace_refs})

        leaf_refs = {
            "accepted-bindings.json": accepted_ref,
            "cleanup-audit.json": audit_ref,
            "ledger.json": ledger_ref,
            "manifest.json": fixture_ref,
            "matrix-source.json": matrix_ref,
            "oracles.json": oracle_ref,
            "report.json": report_ref,
            **{f"trace-{case_id}.json": trace_refs[case_id] for case_id in ("A01", "A02", "A03", "A04")},
        }
        archive_path = root / "public-observations.tar.gz"
        with tarfile.open(archive_path, "w:gz") as archive:
            for name, ref in leaf_refs.items():
                raw = Path(ref["path"]).read_bytes()
                info = tarfile.TarInfo(name)
                info.size = len(raw)
                archive.addfile(info, io.BytesIO(raw))
        archive_raw = archive_path.read_bytes()
        index = {"schema_version": 1, "task": "M0.29.a", "archive": {"bytes": len(archive_raw), "path": str(archive_path), "sha256": sha(archive_raw)},
                 "entries": [{"name": name, "bytes": ref["bytes"], "sha256": ref["sha256"]} for name, ref in sorted(leaf_refs.items())]}
        index_ref = write_leaf("archive-index.json", index)
        bindings["public_archive"] = index_ref
        correction = copy.deepcopy(data["correction"])
        correction.update({"new_archive": index["archive"], "new_index": index_ref, "new_ledger": ledger_ref,
                           "new_matrix": matrix_ref, "new_report": report_ref})
        bindings["matrix_projection_correction"] = write_leaf("matrix-projection-correction.json", correction)

        with self.assertRaises(AssertionError) as caught:
            self.validator(report=report, bindings=bindings, audit=audit, ledger=ledger)
        message = str(caught.exception).lower()
        self.assertIn(f"case={str(predicate[0]).lower()}", message)
        self.assertIn(f"predicate={str(predicate[1]).lower()}", message)

    def test_00_baseline_public_model_is_valid(self):
        self.assertIsNone(self.validator())

    def test_01_refs_oracles_and_canonical_audit_are_bound(self):
        d = self.data
        p = d["paths"]
        self.assertTrue(ref_matches(d["bindings"]["report"], p["report"]))
        self.assertTrue(ref_matches(d["bindings"]["fixture"], p["fixture"]))
        self.assertTrue(ref_matches(d["bindings"]["oracles"], p["oracles"]))
        self.assertTrue(ref_matches(d["bindings"]["ledger"], p["ledger"]))
        self.assertTrue(ref_matches(d["bindings"]["cleanup_audit"], p["audit"]))
        self.assertTrue(d["oracles"]["frozen_before_assertion_go"])
        payload = {
            "baseline_commit": d["report"]["baseline_commit"],
            "operations": d["report"]["operations"],
            "captures": d["report"]["captures"],
            "profiles": d["report"]["profiles"],
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n"
        self.assertEqual(d["audit"]["canonical_payload_sha256"], sha(canonical))

    def test_02_matrix_projection_and_closure_scope(self):
        d = self.data
        ledger = d["ledger"]
        matrix = d["matrix"]
        self.assertEqual(len(ledger["source_rows"]), 126)
        self.assertEqual(len(ledger["accepted_rows"]), 2)
        self.assertEqual(len(ledger["residual_rows"]), 124)
        self.assertEqual(
            [row["id"] for row in ledger["residual_rows"] if row["coverage_kind"] == "handler_residual"],
            ["remaining:cli:mcp:handler", "remaining:cli:session:handler"],
        )
        self.assertEqual(
            [row["id"] for row in ledger["residual_rows"] if row["coverage_kind"] == "cross_cutting_profile"],
            ["profile:option-rules", "profile:connections"],
        )
        self.assertEqual(ledger["batch_order"], ["a", "b", "c", "d", "e", "f"])
        self.assertEqual(
            {batch: sum(row["batch"] == batch for row in ledger["residual_rows"]) for batch in "abcdef"},
            {"a": 2, "b": 23, "c": 21, "d": 24, "e": 35, "f": 17},
        )
        self.assertEqual(d["report"]["parent_status"], "partial")
        self.assertFalse(d["report"]["native_parity"])
        self.assertFalse(d["report"]["whole_commands_qualified"])
        matrix_profiles = {item["id"]: item for item in matrix["profiles"]}
        self.assertEqual(len(matrix_profiles["profile:option-rules"]["applies_to"]), 45)
        self.assertEqual(len(matrix_profiles["profile:connections"]["applies_to"]), 15)
        obligations = {item["id"]: item for item in ledger["profile_obligations"]}
        source_rows = {item["id"]: item for item in ledger["source_rows"]}
        for profile_id, matrix_profile in matrix_profiles.items():
            if profile_id not in ("profile:option-rules", "profile:connections"):
                continue
            self.assertEqual(obligations[profile_id]["inventory_ids"], matrix_profile["applies_to"])
            self.assertEqual(source_rows[profile_id]["inventory_ids"], matrix_profile["applies_to"])

    def test_03_four_ordered_captures_match_frozen_observations(self):
        d = self.data
        report, fixture, oracles = d["report"], d["manifest"], d["oracles"]
        self.assertEqual([capture["id"] for capture in report["captures"]], ["A01", "A02", "A03", "A04"])
        for capture, case in zip(report["captures"], fixture["corpus"]):
            with self.subTest(case=case["id"]):
                expected_argv = fixture["runtime"]["command_prefix"] + case["argv"]
                self.assertEqual(capture["argv"], expected_argv)
                self.assertEqual(capture["instrumented_launch_argv"], fixture["trace_prefix"] + [f"/sandbox/trace-{case['id']}"] + expected_argv)
                self.assertEqual(capture["cwd"], fixture["profiles"][0]["cwd"])
                self.assertEqual(capture["result"]["exit"], oracles["expected"][case["id"]]["exit"])
                self.assertTrue(capture["result"]["process_started"])
                self.assertTrue(capture["result"]["reaped"])
                self.assertFalse(capture["result"]["timed_out"])
                self.assertFalse(capture["result"]["output_limited"])
                self.assertIsNone(capture["result"]["signal"])
                self.assertEqual(capture["result"]["fallback_actions"], [])
                self.assertLessEqual(capture["result"]["elapsed_seconds"], fixture["limits"]["cli_seconds"])
                for name in ("stdout", "stderr"):
                    got = stream_bytes(capture["result"][name])
                    want = base64.b64decode(oracles["expected"][case["id"]][name]["public_base64"], validate=True)
                    self.assertEqual(got, want)
                self.assertEqual(capture["process"]["pid"], d["traces"][case["id"]]["events"][0]["namespace_pid"])

    def test_04_operations_and_profiles_preserve_source_runtime(self):
        d = self.data
        report, fixture = d["report"], d["manifest"]
        self.assertEqual([op["id"] for op in report["operations"]], ["D-preflight", "D-version"])
        for operation in report["operations"]:
            self.assertFalse(operation["timed_out"])
            self.assertIsNone(operation["signal"])
            self.assertTrue(operation["elapsed_seconds"] <= fixture["limits"]["cli_seconds"])
            for key in ("stdout", "stderr"):
                stream_bytes(operation[key])
        profile = report["profiles"][0]
        self.assertEqual(profile["id"], "D")
        for snapshot in (profile["initial"], profile["final"]):
            files = {item["path"]: item for item in snapshot["files"]}
            for initial in fixture["initial_runtime_files"]:
                self.assertEqual(files[initial["path"]]["bytes"], len(base64.b64decode(initial["bytes_base64"])))
                self.assertEqual(files[initial["path"]]["mode"], initial["mode"])
                self.assertEqual(files[initial["path"]]["sha256"], initial["sha256"])
        self.assertEqual(profile["initial"]["registration"], None)
        self.assertEqual(profile["final"]["registration"], None)

    def test_05_traces_are_complete_and_show_no_endpoint_or_child_process_activity(self):
        d = self.data
        for capture in d["report"]["captures"]:
            trace = d["traces"][capture["id"]]
            self.assertTrue(trace["complete"])
            self.assertIsNone(trace["projection_error"])
            self.assertEqual(trace["endpoint_events"], [])
            self.assertEqual(trace["application_exec_count"], 1)
            self.assertEqual(trace["nonthread_process_creation_count"], 0)
            self.assertEqual(trace["events"][0]["syscall"], "execve")
            self.assertEqual(trace["events"][0]["argv"], capture["argv"])
            self.assertEqual(trace["events"][-1]["syscall"], "exit_group")
            self.assertEqual(trace["events"][-1]["exit"], capture["result"]["exit"])
            self.assertTrue(all(event["thread_clone"] for event in trace["events"] if event["syscall"].startswith("clone")))
            self.assertTrue(all(len(event["line_sha256"]) == 64 for event in trace["events"]))

    def test_06_cleanup_audit_correlates_independent_process_generations(self):
        audit = self.data["audit"]
        self.assertEqual(audit["status"], "verified_independently")
        self.assertEqual(audit["supervisor_cleanup_status"], "unknown")
        self.assertFalse(audit["exhaustive"])
        self.assertEqual(len(audit["processes"]), 22)
        self.assertEqual(len(audit["mandatory"]), 11)
        self.assertEqual(len(audit["mappings"]), 11)
        self.assertEqual(len(audit["paths"]), 2)
        self.assertEqual(len(audit["namespace_resources"]), 2)
        self.assertTrue(all(proc["nonrunning"] for proc in audit["processes"]))

    def test_07_public_archive_contains_only_indexed_json_leaves(self):
        d, paths = self.data, self.data["paths"]
        index = d["archive_index"]
        self.assertTrue(ref_matches(d["bindings"]["public_archive"], paths["archive_index"]))
        archive_ref = index["archive"]
        self.assertTrue(ref_matches(archive_ref, paths["archive"]))
        with tarfile.open(paths["archive"], "r:gz") as archive:
            members = archive.getmembers()
            self.assertTrue(all(member.isfile() for member in members))
            self.assertEqual(sorted(member.name for member in members), sorted(entry["name"] for entry in index["entries"]))
            for entry in index["entries"]:
                raw = archive.extractfile(entry["name"]).read()
                self.assertEqual(len(raw), entry["bytes"])
                self.assertEqual(sha(raw), entry["sha256"])

    def test_08_accepted_usage_bindings_are_separate_and_scoped(self):
        accepted = self.data["accepted"]["bindings"]
        self.assertEqual([item["id"] for item in accepted], ["help-mcp", "help-session", "mcp-list", "session-list"])
        self.assertEqual([item["kind"] for item in accepted], ["help", "help", "valid-child", "valid-child"])
        self.assertEqual(accepted[0]["argv"], ["mcp", "--help"])
        self.assertEqual(accepted[1]["argv"], ["session", "--help"])
        self.assertEqual(accepted[2]["argv"][-2:], ["mcp", "list"])
        self.assertEqual(accepted[3]["argv"][-2:], ["session", "list"])
        self.assertEqual(accepted[2]["scope"], accepted[3]["scope"])
        observation = accepted[3]["accepted_observation"]
        archive_path = Path(observation["archive"]["path"])
        self.assertTrue(ref_matches(observation["archive"], archive_path))
        with tarfile.open(archive_path, "r:gz") as archive:
            raw = archive.extractfile(observation["member"]).read()
        self.assertEqual(sha(raw), observation["member_sha256"])
        projected = json.loads(raw)
        value = projected
        for component in observation["pointer"].strip("/").split("/"):
            value = value[int(component)] if isinstance(value, list) else value[component]
        self.assertEqual(value, observation["observation"])

    def test_08_semantic_mutations_are_rejected_by_the_single_validator(self):
        original = self.data["report"]
        cases = []

        report = copy.deepcopy(original)
        report["captures"].pop()
        cases.append((("captures", "capture_count"), report, None))

        report = copy.deepcopy(original)
        report["captures"][0]["argv"][-1] = "session"
        cases.append((("A01", "argv"), report, None))

        report = copy.deepcopy(original)
        report["captures"][0]["result"]["exit"] = 1
        cases.append((("A01", "outcome"), report, None))

        report = copy.deepcopy(original)
        traces = copy.deepcopy(self.data["traces"])
        hidden = {"namespace_pid": report["captures"][0]["process"]["pid"], "syscall": "connect", "line_sha256": "0" * 64, "result": "0", "thread_clone": False}
        traces["A01"]["events"].insert(-1, hidden)
        cases.append((("A01", "activity_event"), copy.deepcopy(original), None, None, traces))

        report = copy.deepcopy(original)
        report["recovery"]["supervisor_cleanup_status"] = "success"
        cases.append((("recovery", "provenance"), report, None))

        report = copy.deepcopy(original)
        traces = copy.deepcopy(self.data["traces"])
        traces["A01"]["complete"] = False
        cases.append((("A01", "trace_complete"), copy.deepcopy(original), None, None, traces))

        cases.append((("A01", "trace_binding"), copy.deepcopy(original), None, None, None, "A01"))

        report = copy.deepcopy(original)
        report["recovery"]["field_provenance"] = {}
        cases.append((("recovery", "provenance"), report, None))

        report = copy.deepcopy(original)
        report["captures"][0]["result"]["reaped"] = False
        cases.append((("A01", "cleanup"), report, None))

        audit = copy.deepcopy(self.data["audit"])
        audit["processes"][0]["nonrunning"] = False
        cases.append((("audit", "absence_cleanup"), copy.deepcopy(original), audit))

        for case in cases:
            predicate, mutated, audit = case[:3]
            ledger = case[3] if len(case) > 3 else None
            traces = case[4] if len(case) > 4 else None
            missing_trace = case[5] if len(case) > 5 else None
            with self.subTest(predicate=predicate):
                self.rejected(mutated, predicate, audit, ledger, traces, missing_trace)

    def test_09_matrix_drift_and_premature_acceptance_are_rejected(self):
        for predicate, mutate in (
            (("ledger", "cardinality"), lambda value: value["source_rows"].pop()),
            (("ledger", "original_operation_variants"), lambda value: value["residual_rows"][2]["original_input_variants"].pop()),
            (("ledger", "premature_acceptance"), lambda value: value["residual_rows"][0].update(status="accepted")),
            (("ledger", "declaration_projection"), lambda value: value["residual_rows"][2]["declaration"].update(cardinality={"min": 0, "max": 1})),
            (("ledger", "declaration_missing"), lambda value: value["residual_rows"][2]["declaration"].pop("cardinality")),
            (("profiles", "applicability"), lambda value: value["profile_obligations"][0]["inventory_ids"].pop()),
        ):
            ledger = copy.deepcopy(self.data["ledger"])
            mutate(ledger)
            with self.subTest(predicate=predicate):
                self.rejected(copy.deepcopy(self.data["report"]), predicate, ledger=ledger)

    def test_10_capture_snapshot_timing_and_mapping_negatives(self):
        report = copy.deepcopy(self.data["report"])
        report["captures"][0]["after"]["files"][0]["sha256"] = "0" * 64
        self.rejected(report, ("A01", "snapshot_file"))

        report = copy.deepcopy(self.data["report"])
        report["captures"][0]["before"]["registration"] = {"unexpected": True}
        self.rejected(report, ("A01", "registration"))

        report = copy.deepcopy(self.data["report"])
        report["captures"][1]["started_monotonic"] = report["captures"][0]["started_monotonic"]
        self.rejected(report, ("captures", "overlap"))

        report = copy.deepcopy(self.data["report"])
        report["operations"][0]["started_monotonic"] = -1
        self.rejected(report, ("operations", "negative_timing"))

        audit = copy.deepcopy(self.data["audit"])
        mapping = next(item for item in audit["mappings"] if item.get("role") == "cli")
        mapping["namespace"]["pid"] += 1
        self.rejected(copy.deepcopy(self.data["report"]), ("audit", "generation_parent_mapping"), audit=audit)

    def test_11_coherent_archive_and_accepted_binding_negatives(self):
        traces = copy.deepcopy(self.data["traces"])
        traces["A01"]["raw"]["sha256"] = "0" * 64
        self.rejected(copy.deepcopy(self.data["report"]), ("A01", "trace_private_ref"), traces=traces)

        accepted = copy.deepcopy(self.data["accepted"])
        accepted["bindings"][2]["scope"] = "broader than the retained accepted case"
        self.rejected(copy.deepcopy(self.data["report"]), ("accepted", "valid_child_scope"), accepted=accepted)

        accepted = copy.deepcopy(self.data["accepted"])
        accepted["bindings"][2]["baseline_commit"] = "0" * 40
        self.rejected(copy.deepcopy(self.data["report"]), ("accepted", "valid_child_binding"), accepted=accepted)

    def test_12_recovery_provenance_negatives(self):
        report = copy.deepcopy(self.data["report"])
        report["recovery"]["recovered_at"] = "not-an-iso-timestamp"
        self.rejected(report, ("recovery", "timestamp"))

        report = copy.deepcopy(self.data["report"])
        report["recovery"]["sources"][0]["sha256"] = "0" * 64
        self.rejected(report, ("A01", "field_provenance_pointer"))


if __name__ == "__main__":
    unittest.main()
