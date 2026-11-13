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


def _ref_shape(ref):
    return isinstance(ref, dict) and isinstance(ref.get("path"), str) and Path(ref["path"]).is_absolute() and isinstance(ref.get("bytes"), int) and ref.get("bytes") >= 0 and HEX64.fullmatch(str(ref.get("sha256", ""))) is not None


def _stream_matches(stream, expected):
    return all(stream.get(key) == expected.get(key) for key in ("bytes", "sha256")) and ("public_base64" not in expected or stream.get("public_base64") == expected.get("public_base64"))


def _set_public_stream(stream, data):
    stream.update(bytes=len(data), sha256=_sha(data), public_base64=base64.b64encode(data).decode("ascii"))
    if isinstance(stream.get("private_original"), dict):
        stream["private_original"].update(bytes=len(data), sha256=_sha(data))


def _write_public_ref(directory, filename, value):
    path = Path(directory) / filename
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    path.write_bytes(data)
    return {"path": str(path), "bytes": len(data), "sha256": _sha(data)}


def _rebind_model(model, directory, rebind_archive=True):
    report, bindings, fixture, _, audit = model
    if rebind_archive:
        fixture_ref = _write_public_ref(directory, "manifest.json", fixture)
        bindings["fixture"] = fixture_ref
        report["fixture"] = fixture_ref
        archive_replacements = {
            "manifest.json": _ref_bytes(fixture_ref),
            "oracles.json": _ref_bytes(bindings["oracles"]),
            "accepted-bindings.json": _ref_bytes(bindings["accepted_bindings"]),
        }
        capture_by_id = {row.get("id"): row for row in report.get("captures", [])}
        for case_id in ("C01", "C02", "C03", "C04"):
            archive_replacements[f"{case_id}-completion.txt"] = base64.b64decode(capture_by_id[case_id]["result"]["stdout"]["public_base64"], validate=True)
        for case_id in ("W01", "W02"):
            for frame in capture_by_id[case_id].get("terminal", {}).get("frames", []):
                archive_replacements[f"{case_id}-{frame['kind']}.txt"] = (frame["text"] + "\n").encode("utf-8")
        _replace_archive_members(model, directory, archive_replacements)
    payload = {"baseline_commit": report.get("baseline_commit"), "operations": report.get("operations"), "captures": report.get("captures"), "profiles": report.get("profiles")}
    canonical = (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    audit["payload_sha256"] = _sha(canonical)
    audit_ref = _write_public_ref(directory, "cleanup-audit.json", audit)
    bindings["cleanup_audit"] = audit_ref
    report["cleanup_audit"] = audit_ref
    report_ref = _write_public_ref(directory, "report.json", report)
    bindings["report"] = report_ref


def _replace_archive_members(model, directory, replacements, removed=(), added=None):
    report, bindings, _, _, audit = model
    index = _json(bindings["public_archive"]["path"])
    archive_bytes = _ref_bytes(index["archive"])
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:*") as source:
        members = {member.name: source.extractfile(member).read() for member in source.getmembers() if member.isfile()}
    for name in removed:
        members.pop(name)
    members.update(replacements)
    if added:
        members.update(added)
    tar_path = Path(directory) / "sanitized-profile.tar.gz"
    with tarfile.open(tar_path, mode="w:gz") as target:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            target.addfile(info, io.BytesIO(data))
    tar_bytes = tar_path.read_bytes()
    index["archive"] = {"path": str(tar_path), "bytes": len(tar_bytes), "sha256": _sha(tar_bytes)}
    index["members"] = [{"name": name, "bytes": len(data), "sha256": _sha(data)} for name, data in sorted(members.items())]
    index_path = Path(directory) / "archive-index.json"
    index_bytes = json.dumps(index, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    index_path.write_bytes(index_bytes)
    index_ref = {"path": str(index_path), "bytes": len(index_bytes), "sha256": _sha(index_bytes)}
    bindings["public_archive"] = index_ref
    report["public_archive"] = index_ref
    audit["public_archive"] = index_ref


def _add_cancel_request(report, bindings, fixture, oracles, audit):
    request = {"method": "GET", "path": "/api/model"}
    capture = next(row for row in report["captures"] if row["id"] == "W02")
    profile = next(row for row in report["profiles"] if row["id"] == "W02")
    capture["endpoint_requests"].append(request)
    profile["target_proxy_requests"].append(request)
    audit["proxy_target_requests"] += 1


def _sync_pe_requests(report):
    p01 = next(row for row in report["captures"] if row["id"] == "P01")
    p02 = next(row for row in report["captures"] if row["id"] == "P02")
    profile = next(row for row in report["profiles"] if row["id"] == "PE")
    prefix = copy.deepcopy(p01["endpoint_requests"])
    combined = prefix + copy.deepcopy(p02["endpoint_requests"])
    profile["target_proxy_requests"] = copy.deepcopy(combined)
    p01["after"]["controlled_proxy_requests"] = copy.deepcopy(prefix)
    p02["before"]["controlled_proxy_requests"] = copy.deepcopy(prefix)
    p02["after"]["controlled_proxy_requests"] = copy.deepcopy(combined)


def _create_invalid_shell_side_effect(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "C05")
    capture["after"]["registration"] = {"id": "unexpected", "version": "local", "url": "http://127.0.0.1:49375", "pid": 1, "password": "<owned synthetic credential>"}


def _change_p01_method(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "P01")
    capture["endpoint_requests"][0]["method"] = "POST"
    _sync_pe_requests(report)


def _change_p01_auth(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "P01")
    capture["endpoint_requests"][0]["authentication"]["username"] = "other"
    _sync_pe_requests(report)


def _change_p02_query(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "P02")
    capture["endpoint_requests"][1]["query"] = "location%5Bdirectory%5D=%2Fwrong"
    _sync_pe_requests(report)


def _change_p01_request_clock(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "P01")
    capture["endpoint_requests"][0].update(started_monotonic=1e9, completed_monotonic=0)
    _sync_pe_requests(report)


def _break_attestation_ref(report, bindings, fixture, oracles, audit):
    ref = dict(bindings["operation_clock_attestation"])
    ref["sha256"] = "0" * 64
    bindings["operation_clock_attestation"] = ref
    report["operation_clock_attestation"] = ref
    audit["operation_clock_attestation"] = ref
    for operation in report["operations"]:
        if operation.get("kind") == "preflight":
            operation["clock_attestation"] = ref


def _break_cleanup_ref(report, bindings, fixture, oracles, audit):
    ref = dict(bindings["cleanup_derivation"])
    ref["sha256"] = "0" * 64
    bindings["cleanup_derivation"] = ref
    audit["cleanup_derivation"] = ref
    for capture in report["captures"]:
        if capture.get("id") in ("P03", "P04"):
            capture["derived_cleanup_attestation"] = ref


def _add_wizard_request_before_confirmation(report, bindings, fixture, oracles, audit):
    capture = next(row for row in report["captures"] if row["id"] == "W01")
    action = next(row for row in capture["terminal"]["actions"] if row["name"] == "run_command")
    request = dict(capture["endpoint_requests"][0])
    request["started_monotonic"] = capture["terminal"]["absolute_origin"] + action["elapsed_seconds"] - 0.1
    request["completed_monotonic"] = request["started_monotonic"] + 0.001
    capture["endpoint_requests"][0] = request
    profile = next(row for row in report["profiles"] if row["id"] == "W01")
    profile["target_proxy_requests"][0] = request
    capture["after"]["controlled_proxy_requests"] = copy.deepcopy(capture["endpoint_requests"])


def _remove_generation(report, bindings, fixture, oracles, audit):
    bindings["process_mappings"].pop()
    audit["mandatory_generations"].pop()


def validate_model(report, bindings, fixture, oracles, audit):
    """Return public contract violations for one in-memory artifact model."""
    errors = []

    def need(condition, case, predicate):
        if not condition:
            errors.append(f"{case}:{predicate}")

    def load_public_json(ref, case, predicate):
        need(_ref_shape(ref), case, predicate + "-shape")
        try:
            data = _ref_bytes(ref)
            need(len(data) == ref.get("bytes") and _sha(data) == ref.get("sha256"), case, predicate + "-integrity")
            return json.loads(data)
        except (OSError, ValueError, KeyError, TypeError):
            need(False, case, predicate + "-readable")
            return {}

    need(report.get("schema_version") == 1 and report.get("task") == "M0.28", "report", "identity")
    need(report.get("contract_version") == "1.0.1" and report.get("status") == "complete", "report", "contract-status")
    need(report.get("baseline_commit") == fixture.get("baseline_commit"), "report", "baseline")
    need(report.get("native_parity") is False and report.get("whole_commands_qualified") is False, "report", "scope")
    need(bindings.get("schema_version") == 1 and bindings.get("task") == "M0.28" and bindings.get("contract_version") == "1.0.1", "bindings", "identity")
    need(fixture.get("schema_version") == 1 and fixture.get("task") == "M0.28" and fixture.get("contract_version") == "1.0.1", "fixture", "identity")
    need(oracles.get("schema_version") == 1 and oracles.get("task") == "M0.28" and oracles.get("contract_version") == "1.0.1", "oracles", "identity")

    corpus = fixture.get("corpus", [])
    runtime_prefix = fixture.get("runtime", {}).get("command_prefix", [])
    operations = report.get("operations", [])
    need([item.get("id") for item in corpus] == TARGET_IDS, "fixture", "ordered-targets")
    captures = report.get("captures", [])
    need([item.get("id") for item in captures] == TARGET_IDS, "report", "ordered-captures")
    capture_by_id = {item.get("id"): item for item in captures}
    profile_by_id = {item.get("id"): item for item in report.get("profiles", [])}
    recipe_by_id = {item.get("id"): item for item in corpus}
    fixture_profiles = {item.get("id"): item for item in fixture.get("profiles", [])}
    mappings = bindings.get("process_mappings", [])
    need([item.get("id") for item in report.get("profiles", [])] == ["V01", "V02", "C", "W01", "W02", "L", "PE", "P03", "P04"], "report", "profile-order")

    expected_ref_keys = ("fixture", "oracles", "accepted_bindings", "cleanup_audit", "public_archive")
    for key in expected_ref_keys:
        need(report.get(key) == bindings.get(key), "bindings", f"mirror-{key}")
    need(report.get("fixture") == bindings.get("fixture"), "report", "fixture-mirror")
    need(report.get("oracles") == bindings.get("oracles"), "report", "oracles-mirror")
    need(report.get("accepted_bindings") == bindings.get("accepted_bindings"), "report", "accepted-bindings-mirror")
    need(report.get("cleanup_audit") == bindings.get("cleanup_audit"), "report", "cleanup-audit-mirror")
    need(report.get("public_archive") == bindings.get("public_archive"), "report", "public-archive-mirror")
    need(report.get("operation_clock_attestation") == bindings.get("operation_clock_attestation") == audit.get("operation_clock_attestation"), "clock", "attestation-reference-mirrors")
    need(report.get("contract_version") == bindings.get("contract_version") == "1.0.1", "report", "immutable-observation-version")

    for key, model_value in (("report", report), ("fixture", fixture), ("oracles", oracles)):
        ref = bindings.get(key, {})
        try:
            data = _ref_bytes(ref)
            need(len(data) == ref.get("bytes") and _sha(data) == ref.get("sha256") and json.loads(data) == model_value, "bindings", f"{key}-input-integrity")
        except (OSError, ValueError, KeyError, TypeError):
            need(False, "bindings", f"{key}-input-readable")

    accepted = load_public_json(bindings.get("accepted_bindings", {}), "accepted", "accepted-bindings")
    accepted_scopes = [row.get("id") for row in accepted.get("bindings", [])]
    need(accepted.get("schema_version") == 1 and accepted.get("task") == "M0.28", "accepted", "identity")
    need(accepted_scopes == ["state", "service-channels", "auth-residual", "debug-residual"], "accepted", "scope-set")
    expected_scope_texts = [
        "Source/local build identity and finite path/environment profiles only",
        "Six genuine compiled build controls and channel service/config/registration filename profiles only",
        "Eight genuine artifact identities and finite auth/channel environment profiles only",
        "Source long-version preflight only; other M0.27 outcomes not replayed",
    ]
    need([row.get("scope") for row in accepted.get("bindings", [])] == expected_scope_texts, "accepted", "scope-text")
    need(all(row.get("accepted") is True and row.get("baseline_commit") == fixture.get("baseline_commit") and row.get("qualification_ref_opaque") is True for row in accepted.get("bindings", [])), "accepted", "scope-acceptance")
    need(all(isinstance(row.get("qualification"), dict) and HEX64.fullmatch(str(row.get("qualification", {}).get("sha256", ""))) is not None and isinstance(row.get("qualification", {}).get("bytes"), int) for row in accepted.get("bindings", [])), "accepted", "opaque-qualification-refs")
    artifacts_doc = load_public_json(accepted.get("artifacts", {}), "accepted", "artifacts-metadata")
    build_doc = load_public_json(accepted.get("compiled_build_manifest", {}), "accepted", "build-metadata")
    fixture_artifacts = fixture.get("all_compiled_artifacts", [])
    built_artifacts = artifacts_doc.get("artifacts", [])
    need(len(fixture_artifacts) == len(built_artifacts) == 8, "accepted", "eight-artifacts")
    artifact_keys = ("channel", "version", "path", "sha256", "size", "mode")
    need(all(all(actual.get(key) == expected.get(key) for key in artifact_keys) and ("profile" not in actual or actual.get("profile") == expected.get("profile")) for actual, expected in zip(built_artifacts, fixture_artifacts)), "accepted", "artifact-identities")
    need(artifacts_doc.get("baseline_commit") == fixture.get("baseline_commit") and artifacts_doc.get("official_empty_web_assets") is True, "accepted", "artifact-build-provenance")
    for metadata_ref in accepted.get("filename_profile_oracles", []):
        load_public_json(metadata_ref, "accepted", "filename-profile-oracle")

    for key in ("fixture", "oracles", "accepted_bindings", "cleanup_audit", "public_archive"):
        ref = bindings.get(key, {})
        need(_ref_shape(ref), "bindings", f"{key}-ref-shape")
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
    archive_contents = {}
    archive_index = {}
    try:
        index_bytes = _ref_bytes(index_ref)
        need(len(index_bytes) == index_ref.get("bytes") and _sha(index_bytes) == index_ref.get("sha256"), "archive", "index-reference-integrity")
        archive_index = json.loads(index_bytes)
        archive_ref = archive_index.get("archive", {})
        archive_bytes = _ref_bytes(archive_ref)
        need(len(archive_bytes) == archive_ref.get("bytes") and _sha(archive_bytes) == archive_ref.get("sha256"), "archive", "tar-reference-integrity")
        need(archive_index.get("classification") == "sanitized_public_projection" and archive_index.get("private_originals_published") is False, "archive", "classification")
        with tarfile.open(fileobj=__import__("io").BytesIO(archive_bytes), mode="r:*") as tar:
            members = [member for member in tar.getmembers() if member.isfile()]
            names = [member.name for member in members]
            listed = {member["name"]: member for member in archive_index.get("members", [])}
            need(len(members) == 17 and set(names) == set(listed), "archive", "member-set")
            need(all(member.isreg() and not member.name.startswith("/") and ".." not in Path(member.name).parts for member in tar.getmembers()), "archive", "safe-members")
            for member in members:
                expected = listed.get(member.name, {})
                data = tar.extractfile(member).read()
                archive_contents[member.name] = data
                need(len(data) == expected.get("bytes") and _sha(data) == expected.get("sha256"), "archive", f"member-{member.name}")
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError):
        need(False, "archive", "public-container-readable")

    expected_archive = {
        "manifest.json": _ref_bytes(bindings.get("fixture", {})),
        "oracles.json": _ref_bytes(bindings.get("oracles", {})),
        "accepted-bindings.json": _ref_bytes(bindings.get("accepted_bindings", {})),
        "compiled-version-controls.json": (PUBLIC_ROOT / "compiled-version-controls.json").read_bytes(),
    }
    for case_id in ("C01", "C02", "C03", "C04"):
        encoded = capture_by_id.get(case_id, {}).get("result", {}).get("stdout", {}).get("public_base64")
        try:
            expected_archive[f"{case_id}-completion.txt"] = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            need(False, case_id, "archive-script-source")
    for case_id in ("W01", "W02"):
        for frame in capture_by_id.get(case_id, {}).get("terminal", {}).get("frames", []):
            if isinstance(frame.get("kind"), str) and isinstance(frame.get("text"), str):
                expected_archive[f"{case_id}-{frame['kind']}.txt"] = (frame["text"] + "\n").encode("utf-8")
    need(set(archive_contents) == set(expected_archive) and len(expected_archive) == 17, "archive", "public-whitelist")
    for name, expected_bytes in expected_archive.items():
        need(archive_contents.get(name) == expected_bytes, "archive", f"public-content-{name}")

    compiled_controls = {}
    try:
        compiled_controls = json.loads(archive_contents.get("compiled-version-controls.json", b"{}"))
    except (ValueError, TypeError):
        need(False, "accepted", "compiled-controls-json")
    need(compiled_controls.get("accepted_build_manifest") == accepted.get("compiled_build_manifest"), "accepted", "compiled-controls-build-reference")
    need(len(compiled_controls.get("controls", [])) == 6, "accepted", "six-compiled-controls")
    latest_binding = accepted.get("compiled_latest_long_version", {})
    latest_control = latest_binding.get("accepted_control", {})
    latest_control_matches = [row for row in compiled_controls.get("controls", []) if row == latest_control]
    need(len(latest_control_matches) == 1, "accepted", "latest-long-control")
    need(latest_control.get("profile") == {"sha256": _sha(b"c1"), "utf8_bytes": 2} and latest_control.get("argv", [])[-1] == {"sha256": _sha(b"--version"), "utf8_bytes": 9}, "accepted", "latest-control-identity")
    build_version_control = next((row for row in build_doc.get("entries", []) if row.get("path") == "version-controls.json"), {})
    need(latest_binding.get("source_member") == build_version_control.get("public_projection") == "projections/version-controls.json" and latest_binding.get("member_sha256") == compiled_controls.get("member_sha256") == build_version_control.get("projection_sha256"), "accepted", "build-projection-hash")
    expected_long = latest_control.get("stdout", {})
    v02_stream = capture_by_id.get("V02", {}).get("result", {}).get("stdout", {})
    need(v02_stream.get("bytes") == expected_long.get("utf8_bytes") and v02_stream.get("sha256") == expected_long.get("sha256"), "V02", "accepted-long-version")
    latest_artifact = next((row for row in fixture_artifacts if row.get("profile") == fixture.get("compiled_latest", {}).get("profile")), {})
    need(all(latest_artifact.get(key) == fixture.get("compiled_latest", {}).get(key) for key in artifact_keys) and fixture.get("compiled_latest", {}).get("version") == "9.8.9" and fixture.get("compiled_latest", {}).get("channel") == "latest", "accepted", "latest-artifact-fixture-binding")
    source_observation = accepted.get("source_long_version", {}).get("observation", {})
    source_stream = source_observation.get("result", {}).get("stdout", {})
    v01_stream = capture_by_id.get("V01", {}).get("result", {}).get("stdout", {})
    need(v01_stream.get("bytes") == source_stream.get("bytes") and v01_stream.get("sha256") == source_stream.get("sha256"), "V01", "accepted-long-version")
    source_argv = source_observation.get("argv", [])
    need(len(source_argv) >= 3 and source_argv[0] == runtime_prefix[0] and source_argv[-2:] == [runtime_prefix[-1], "--version"], "accepted", "source-prefix-binding")
    version_ops = [row for row in operations if row.get("kind") == "preflight" and row.get("id") == "V01-version"]
    need(len(version_ops) == 1 and version_ops[0].get("result", {}).get("stdout", {}).get("sha256") == source_stream.get("sha256") and version_ops[0].get("result", {}).get("stdout", {}).get("bytes") == source_stream.get("bytes"), "V01", "accepted-version-preflight")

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
            private_ref = stream.get("private_original", {})
            need(_ref_shape(private_ref) and private_ref.get("bytes") == stream.get("bytes") and private_ref.get("sha256") == stream.get("sha256"), case_id, f"{stream_name}-private-ref-descriptor")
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
                need(all(r.get("started_monotonic", 0) <= r.get("completed_monotonic", -1) and cap.get("started_monotonic", 1e99) <= r.get("started_monotonic", -1) and r.get("completed_monotonic", 1e99) <= cap.get("completed_monotonic", -1) and r.get("request_body_base64") == "" for r in requests), case_id, "request-chronology")
                try:
                    info = json.loads(base64.b64decode(requests[0].get("response_body_base64", ""), validate=True))
                    models = json.loads(base64.b64decode(requests[1].get("response_body_base64", ""), validate=True))
                    registration = cap.get("after", {}).get("registration", {})
                    need(info.get("version") == "local" and info.get("pid") == registration.get("pid") and fixture.get("urls", {}).get("backend") in info.get("urls", []) and fixture.get("urls", {}).get("target") not in info.get("urls", []), case_id, "proxy-backend-info")
                    need(models.get("location") == {"directory": "/sandbox/cwd"} and models.get("data") == [], case_id, "proxy-empty-model-envelope")
                except (ValueError, TypeError):
                    need(False, case_id, "proxy-response-body")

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

    # All supporting process and HTTP observations remain bound to the recorded monotonic clock.
    operations = report.get("operations", [])
    preflights = [row for row in operations if row.get("kind") == "preflight"]
    server_launches = [row for row in operations if row.get("kind") == "server_launch"]
    support_http = [row for row in operations if row.get("kind") == "http"]
    need(len(preflights) == 16 and len(server_launches) == 2 and len(support_http) == 20 and len(operations) == 38, "operations", "fixed-counts")
    clock_ref = bindings.get("operation_clock_attestation", {})
    need(clock_ref == audit.get("operation_clock_attestation") == report.get("operation_clock_attestation"), "clock", "reference-mirrors")
    clock_attestation = load_public_json(clock_ref, "clock", "attestation-ref")
    need(clock_attestation.get("schema_version") == 1 and clock_attestation.get("task") == "M0.28" and clock_attestation.get("brief_version") == "1.0.2", "clock", "attestation-identity")
    need(clock_attestation.get("status") == "pass" and clock_attestation.get("provenance") == "recorded_namespace_executor_request" and clock_attestation.get("clock_formula_verified") is True and clock_attestation.get("time_namespace_unshared") is False and clock_attestation.get("precision_allowance_seconds") == 0.001, "clock", "attestation-proof")
    need(all(isinstance(clock_attestation.get(key), dict) and HEX64.fullmatch(str(clock_attestation.get(key, {}).get("sha256", ""))) is not None and isinstance(clock_attestation.get(key, {}).get("bytes"), int) for key in ("executor", "operator", "raw_source")), "clock", "opaque-provenance-ref-shapes")
    attested_operations = clock_attestation.get("operations", [])
    need(len(attested_operations) == len(preflights) and len({row.get("id") for row in attested_operations}) == len(preflights), "clock", "attested-preflight-set")
    preflight_profiles = ["V01", "C", "W01", "W02", "L", "PE", "P03", "P04"]
    expected_preflight_ids = [f"{profile}-{suffix}" for profile in preflight_profiles for suffix in ("preflight", "version")]
    need({row.get("id") for row in preflights} == set(expected_preflight_ids) and {row.get("id") for row in attested_operations} == set(expected_preflight_ids), "clock", "preflight-operation-set")
    attested_by_id = {row.get("id"): row for row in attested_operations}
    target_by_profile = {}
    for case_id in TARGET_IDS:
        target_by_profile.setdefault(recipe_by_id[case_id]["profile"], []).append(capture_by_id[case_id])
    mapping_by_profile_role = {}
    for row in mappings:
        mapping_by_profile_role.setdefault((row.get("profile"), row.get("role")), []).append(row)
    for operation in preflights:
        case_id = operation.get("id", "")
        profile_id = operation.get("profile")
        result = operation.get("result", {})
        clock_row = attested_by_id.get(case_id, {})
        need(operation.get("clock_attestation") == clock_ref and clock_row.get("profile") == profile_id and clock_row.get("root_verified") is True and isinstance(clock_row.get("request_pointer"), str) and clock_row.get("request_pointer", "").startswith("/cases/"), case_id, "recorded-clock-origin")
        need(operation.get("clock_provenance") == "recorded_namespace_executor_request" and operation.get("clock_precision_allowance_seconds") == 0.001 and operation.get("clock_origin_monotonic") == clock_row.get("clock_origin_monotonic"), case_id, "clock-attestation-binding")
        started = result.get("started_ms", -1)
        ended = result.get("ended_ms", -1)
        origin = operation.get("clock_origin_monotonic", 0)
        need(isinstance(started, (int, float)) and isinstance(ended, (int, float)) and 0 <= started <= ended and result.get("elapsed_ms") == ended - started, case_id, "preflight-request-times")
        need(abs(operation.get("absolute_started_monotonic", -1) - (origin + started / 1000)) <= 0.001 and abs(operation.get("absolute_ended_monotonic", -1) - (origin + ended / 1000)) <= 0.001, case_id, "preflight-clock-formula")
        need(result.get("exit_code") == 0 and result.get("signal") is None and result.get("timed_out") is False and result.get("output_limited") is False, case_id, "preflight-natural-result")
        expected_output = b"stopped\n" if case_id.endswith("-preflight") else b"opencode vlocal\n"
        expected_argv = fixture.get("runtime", {}).get("source_preflight_argv", []) if case_id.endswith("-preflight") else fixture.get("runtime", {}).get("command_prefix", []) + ["--version"]
        need(operation.get("argv") == expected_argv and result.get("stdout", {}).get("bytes") == len(expected_output) and result.get("stdout", {}).get("sha256") == _sha(expected_output) and result.get("stderr", {}).get("bytes") == 0, case_id, "preflight-output-and-argv")
        operation_mappings = [row for row in mapping_by_profile_role.get((profile_id, "preflight"), []) if row.get("namespace", {}).get("pid") == operation.get("process_identity", {}).get("pid")]
        need(len(operation_mappings) == 1 and operation_mappings[0].get("namespace") == operation.get("process_identity") and operation_mappings[0].get("parent_host") == profile_by_id.get(profile_id, {}).get("controller_host") and operation_mappings[0].get("host") in [row.get("host") for row in audit.get("processes", []) if row.get("nonrunning") is True], case_id, "preflight-process-mapping")
        targets = target_by_profile.get(profile_id, [])
        need(bool(targets) and operation.get("absolute_ended_monotonic", 1e99) <= min(row.get("started_monotonic", -1) for row in targets), case_id, "preflight-before-target")

    expected_server_profiles = {"W01", "PE"}
    need({row.get("profile") for row in server_launches} == expected_server_profiles, "server", "launch-profiles")
    for operation in server_launches:
        profile_id = operation.get("profile")
        profile = profile_by_id.get(profile_id, {})
        lifecycle = profile.get("server_lifecycle", {})
        mapping = mapping_by_profile_role.get((profile_id, "server"), [])
        stderr = operation.get("stderr", {})
        records = operation.get("stderr_records", [])
        need(operation.get("argv") == fixture.get("runtime", {}).get("command_prefix", []) + ["serve", "--service"] and operation.get("cwd") == profile.get("cwd"), profile_id, "server-argv-cwd")
        need(operation.get("environment_overlay") == fixture.get("server_environment_overlay") and operation.get("exit_code") == 130 and operation.get("signal") is None and operation.get("timed_out") is False and operation.get("output_limited") is False and operation.get("elapsed_ms", 0) > 0, profile_id, "server-environment-lifecycle")
        need(operation.get("process_identity") == lifecycle.get("process_identity") and operation.get("exit_code") == lifecycle.get("exit") and operation.get("elapsed_ms") == lifecycle.get("elapsed_ms"), profile_id, "server-lifecycle-mirror")
        need(len(mapping) == 1 and mapping[0].get("namespace") == operation.get("process_identity") and mapping[0].get("parent_host") == profile.get("controller_host") and mapping[0].get("host") in [row.get("host") for row in audit.get("processes", []) if row.get("nonrunning") is True], profile_id, "server-process-mapping")
        need(isinstance(stderr.get("bytes"), int) and HEX64.fullmatch(str(stderr.get("sha256", ""))) is not None and sum(row.get("bytes", 0) for row in records) == stderr.get("bytes"), profile_id, "server-final-stderr-records")
        need(operation.get("stream_observation_semantics") == "Final EOF-drained separate managed-server pipes; earlier snapshots are collected buffers, not all bytes already written." and any(row.get("source") == "managed_server_stderr" and row.get("role_annotation") == "cli" and row.get("message") == "cli starting" and row.get("argv") == ["serve", "--service"] for row in records), profile_id, "server-final-stream-attribution")
        need(all(row.get("source") == "managed_server_stderr" and row.get("producer_role") == "managed_server" and HEX64.fullmatch(str(row.get("run_id_sha256", ""))) is not None and HEX64.fullmatch(str(row.get("sha256", ""))) is not None and isinstance(row.get("timestamp"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", row.get("timestamp", "")) is not None for row in records), profile_id, "server-final-record-provenance")
        for snap_name in ("before", "after"):
            # Collected live pipe buffers can defer bytes until EOF; only the final launch records establish logging.
            for capture in captures:
                if capture.get("profile") != profile_id:
                    continue
                live = capture.get(snap_name, {}).get("server_streams", {})
                need(live.get("attribution") == "dedicated_managed_server_pipes" and live.get("observation_semantics", "").startswith("collected_reader_buffer_snapshot"), profile_id, f"{snap_name}-live-buffer-semantics")
                need(live.get("namespace_pid") == operation.get("process_identity", {}).get("pid"), profile_id, f"{snap_name}-live-buffer-identity")

    expected_support_paths = ["/api/integration", "/api/plugin", "/api/info", "/api/model", "/api/session"] * 2
    for profile_id in ("W01", "PE"):
        profile = profile_by_id.get(profile_id, {})
        rows = sorted((row for row in support_http if row.get("profile") == profile_id), key=lambda row: row.get("started_monotonic", 0))
        need([row.get("path") for row in rows] == expected_support_paths, profile_id, "support-http-route-order")
        targets = [capture_by_id[case_id] for case_id in TARGET_IDS if recipe_by_id[case_id].get("profile") == profile_id]
        before_rows, after_rows = rows[:5], rows[5:]
        need(bool(targets) and max(row.get("completed_monotonic", 1e99) for row in before_rows) <= min(row.get("started_monotonic", -1) for row in targets), profile_id, "support-before-target")
        need(bool(targets) and min(row.get("started_monotonic", -1) for row in after_rows) >= max(row.get("completed_monotonic", 0) for row in targets), profile_id, "support-after-target")
        for operation in rows:
            result = operation.get("result", {})
            expected_query = "location%5Bdirectory%5D=%2Fsandbox%2Fcwd"
            need(operation.get("method") == "GET" and operation.get("query") == expected_query and operation.get("location") == {"directory": "/sandbox/cwd"} and operation.get("authentication") == "owned_synthetic_basic", operation.get("id", profile_id), "support-request-shape")
            need(operation.get("started_monotonic", 1e99) <= operation.get("completed_monotonic", -1) and result.get("status") == 200 and result.get("complete") is True and result.get("error") is None and result.get("elapsed_ms", -1) >= 0, operation.get("id", profile_id), "support-http-result")
            try:
                body = base64.b64decode(result.get("body_base64", ""), validate=True)
                value = json.loads(body)
                need(str(len(body)) == next((header[1] for header in result.get("headers", []) if header[0].lower() == "content-length"), str(len(body))), operation.get("id", profile_id), "support-content-length")
                if operation.get("path") in ("/api/integration", "/api/plugin", "/api/model"):
                    need(value.get("location") == {"directory": "/sandbox/cwd"} and isinstance(value.get("data"), list), operation.get("id", profile_id), "support-envelope")
                if operation.get("path") == "/api/info":
                    server_pid = profile.get("before_http", {}).get("info", {}).get("pid")
                    need(value.get("version") == "local" and value.get("pid") == server_pid and fixture.get("urls", {}).get("backend") in value.get("urls", []) and fixture.get("urls", {}).get("target") not in value.get("urls", []) and isinstance(value.get("paths", {}).get("tmp"), str), operation.get("id", profile_id), "support-info-identity")
                if operation.get("path") == "/api/model":
                    need(value.get("data") == [], operation.get("id", profile_id), "empty-model-catalog")
                if operation.get("path") == "/api/session":
                    need(value.get("data") == [] and isinstance(value.get("cursor"), dict), operation.get("id", profile_id), "empty-session-inventory")
            except (ValueError, TypeError):
                need(False, operation.get("id", profile_id), "support-body-json")

    for profile_id in ("W01", "PE"):
        profile = profile_by_id.get(profile_id, {})
        server_op = next((row for row in server_launches if row.get("profile") == profile_id), {})
        for label in ("before_http", "after_http"):
            snapshot = profile.get(label, {})
            info = snapshot.get("info", {})
            need(info.get("version") == "local" and info.get("pid") == server_op.get("process_identity", {}).get("pid") and fixture.get("urls", {}).get("backend") in info.get("urls", []) and fixture.get("urls", {}).get("target") not in info.get("urls", []) and isinstance(info.get("paths", {}).get("tmp"), str), profile_id, f"{label}-managed-info")
            need(snapshot.get("models") == {"data": [], "location": {"directory": "/sandbox/cwd"}} and snapshot.get("sessions", {}).get("data") == [] and isinstance(snapshot.get("sessions", {}).get("cursor"), dict), profile_id, f"{label}-empty-catalogs")

    p01 = capture_by_id.get("P01", {})
    p02 = capture_by_id.get("P02", {})
    need(p01.get("environment") == p02.get("environment") and p01.get("after", {}).get("registration") == p02.get("before", {}).get("registration") == p02.get("after", {}).get("registration"), "P01/P02", "stable-managed-backend")
    need(p01.get("before", {}).get("controlled_proxy_requests", []) == [] and p01.get("after", {}).get("controlled_proxy_requests") == p02.get("before", {}).get("controlled_proxy_requests") and p02.get("after", {}).get("controlled_proxy_requests") == p01.get("after", {}).get("controlled_proxy_requests", []) + p02.get("endpoint_requests", []), "P01/P02", "cumulative-proxy-prefix")
    need(profile_by_id.get("PE", {}).get("server_logging_environment") == fixture.get("server_environment_overlay") and all(p01.get("before", {}).get("server_streams", {}).get(key) == p02.get("before", {}).get("server_streams", {}).get(key) for key in ("attribution", "namespace_pid", "observation_semantics")), "P01/P02", "shared-server-environment-and-pipe")
    for stream_name in ("stdout", "stderr"):
        before_after = p01.get("after", {}).get("server_streams", {}).get(stream_name, {})
        next_before = p02.get("before", {}).get("server_streams", {}).get(stream_name, {})
        need(all(before_after.get(key) == next_before.get(key) for key in ("bytes", "sha256", "public_base64")), "P01/P02", f"server-stream-prefix-{stream_name}")
    need(p01.get("after", {}).get("server_streams", {}).get("stderr_records") == p02.get("before", {}).get("server_streams", {}).get("stderr_records"), "P01/P02", "server-log-record-prefix")
    for case_id in ("P01", "P02"):
        capture = capture_by_id.get(case_id, {})
        for snap_name in ("before", "after"):
            server = capture.get(snap_name, {}).get("server_streams", {})
            need(server.get("attribution") == "dedicated_managed_server_pipes" and server.get("observation_semantics", "").startswith("collected_reader_buffer_snapshot"), case_id, f"{snap_name}-collected-buffer-only")

    # Correlate every published mapping with its target, operation, parent, and independently audited host identity.
    need(bindings.get("process_mappings") == audit.get("mandatory_generations"), "bindings", "audit-generation-mirror")
    mapping_counts = {role: sum(row.get("role") == role for row in mappings) for role in ("control", "preflight", "cli", "server", "proxy", "standalone_server")}
    need(mapping_counts == {"control": 9, "preflight": 16, "cli": 22, "server": 2, "proxy": 2, "standalone_server": 2}, "bindings", "generation-role-counts")
    launch_instances = audit.get("launch_instances", [])
    need(len(launch_instances) == 9 and {row.get("profile") for row in launch_instances} == set(profile_by_id) and len({row.get("network_namespace") for row in launch_instances}) == 2, "audit", "launch-namespace-correlations")
    audited_hosts = {(row.get("host", {}).get("pid"), row.get("host", {}).get("start_identity")) for row in audit.get("processes", []) if row.get("nonrunning") is True}
    def host_key(identity):
        if not isinstance(identity, dict):
            return None, None
        return identity.get("pid"), identity.get("start_identity")
    need(all(host_key(row.get("host", {})) in audited_hosts and host_key(row.get("parent_host", {})) in audited_hosts for row in mappings), "bindings", "mapping-host-cleanup-correlation")
    for profile_id, profile in profile_by_id.items():
        control = mapping_by_profile_role.get((profile_id, "control"), [])
        launch = next((row for row in audit.get("launch_instances", []) if row.get("profile") == profile_id), {})
        namespace_suffix = str(profile.get("namespace_id", "")).split(":", 1)[-1]
        need(len(control) == 1 and control[0].get("host") == profile.get("controller_host") == launch.get("controller_host") and launch.get("independently_sampled") is True and launch.get("absent") is True and namespace_suffix == launch.get("pid_namespace"), profile_id, "controller-launch-correlation")
        if profile_id in ("W01", "PE"):
            proxy = mapping_by_profile_role.get((profile_id, "proxy"), [])
            need(len(proxy) == 1 and proxy[0].get("parent_host") == profile.get("controller_host") and proxy[0].get("namespace", {}).get("pid") == profile.get("proxy_start", {}).get("namespace_pid"), profile_id, "proxy-launch-correlation")
    for case_id, capture in capture_by_id.items():
        profile_id = capture.get("profile")
        cli = [row for row in mappings if row.get("role") == "cli" and row.get("capture_id") == case_id]
        profile = profile_by_id.get(profile_id, {})
        need(len(cli) == 1 and cli[0].get("argv_matched") is True and cli[0].get("namespace") == capture.get("process") and cli[0].get("host") == capture.get("host_process") and cli[0].get("parent_host") == profile.get("controller_host"), case_id, "target-process-mapping")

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
    need(w2term.get("geometry") == {"columns": 80, "rows": 24} and w2term.get("echo_disabled") is True and w2term.get("term") == "xterm-256color", "W02", "terminal-setup")
    need([(a.get("name"), a.get("bytes_base64")) for a in w2term.get("actions", [])] == [("user_cancel", base64.b64encode(b"\x03").decode())], "W02", "single-cancel-action")
    need(w2term.get("completion_observed_elapsed_seconds", 1e9) - (w2term.get("actions") or [{}])[0].get("elapsed_seconds", 0) <= fixture.get("limits", {}).get("wizard_cancel_seconds", 10), "W02", "cancel-completion")
    need("Wizard cancelled." in "\n".join(frame.get("text", "") for frame in w2term.get("frames", [])), "W02", "cancel-presentation")
    need(w2.get("endpoint_requests") == [], "W02", "cancel-no-request")
    need(w2.get("after", {}).get("registration") is None, "W02", "cancel-no-service")
    for case_id, capture, terminal in (("W01", w1, term), ("W02", w2, w2term)):
        elapsed = capture.get("result", {}).get("elapsed_seconds", -1)
        actions = terminal.get("actions", [])
        frames = terminal.get("frames", [])
        origin = terminal.get("absolute_origin")
        need(isinstance(origin, (int, float)) and capture.get("started_monotonic", 1e99) <= origin <= capture.get("completed_monotonic", -1), case_id, "terminal-origin")
        need(all(isinstance(row.get("elapsed_seconds"), (int, float)) and 0 <= row["elapsed_seconds"] <= elapsed for row in actions + frames), case_id, "terminal-time-range")
        completion = terminal.get("completion_observed_elapsed_seconds", -1)
        need(isinstance(completion, (int, float)) and 0 <= completion <= elapsed, case_id, "completion-time-range")
        need([row.get("elapsed_seconds") for row in actions] == sorted(row.get("elapsed_seconds") for row in actions) and [row.get("elapsed_seconds") for row in frames] == sorted(row.get("elapsed_seconds") for row in frames), case_id, "terminal-event-order")
        need(completion >= (actions[-1].get("elapsed_seconds", 1e99) if actions else 0), case_id, "completion-after-actions")
        need(origin + terminal.get("completion_observed_elapsed_seconds", 1e99) <= capture.get("completed_monotonic", -1) + 0.001, case_id, "terminal-origin-binding")
    frame_by_kind = {frame.get("kind"): frame for frame in term.get("frames", [])}
    action_by_name = {action.get("name"): action for action in term.get("actions", [])}
    prompt_pairs = (("first_prompt", "standalone_false"), ("server_include_prompt", "server_include_true"), ("server_value_prompt", "server_value"), ("run_confirmation_prompt", "run_command"))
    need(all(frame_by_kind.get(frame, {}).get("elapsed_seconds", 1e99) <= action_by_name.get(action, {}).get("elapsed_seconds", -1) for frame, action in prompt_pairs), "W01", "prompt-before-answer")
    need(frame_by_kind.get("command_ready", {}).get("elapsed_seconds", 1e99) < frame_by_kind.get("run_confirmation_prompt", {}).get("elapsed_seconds", -1), "W01", "command-ready-before-confirmation")
    need(all(request.get("started_monotonic", -1) >= term.get("absolute_origin", 0) + action_by_name.get("run_command", {}).get("elapsed_seconds", 1e99) for request in w1.get("endpoint_requests", [])), "W01", "request-after-confirm")
    w2_frames = {frame.get("kind"): frame for frame in w2term.get("frames", [])}
    w2_action = (w2term.get("actions") or [{}])[0]
    need(w2_frames.get("first_prompt", {}).get("elapsed_seconds", 1e99) <= w2_action.get("elapsed_seconds", -1) and w2_frames.get("cancelled", {}).get("elapsed_seconds", -1) >= w2_action.get("elapsed_seconds", 1e99), "W02", "prompt-cancel-chronology")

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
            need(HEX64.fullmatch(str(record.get("run_id_sha256", ""))) is not None and isinstance(record.get("timestamp"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", record.get("timestamp", "")) is not None and isinstance(record.get("offset"), int) and record.get("offset", -1) >= 0 and isinstance(record.get("bytes"), int) and HEX64.fullmatch(str(record.get("sha256", ""))) is not None, case_id, "logger-dynamic-fields")
        need(any(r.get("source") == "client_stderr" and r.get("role_annotation") == "cli" and r.get("level") == "ERROR" and r.get("message") == "cli process failed" for r in records), case_id, "stderr-error-log")
        need(any(r.get("source") == "shared_file" and r.get("role_annotation") == "cli" and r.get("level") == "INFO" and r.get("message") == "cli starting" for r in delta_records), case_id, "file-info-log")
        need(any(r.get("source") == "shared_file" and r.get("role_annotation") == "cli" and r.get("level") == "ERROR" and r.get("message") == "cli process failed" for r in delta_records), case_id, "file-error-log")
        need(len(cap.get("file_log_deltas", [])) == 1 and cap.get("file_log_deltas", [{}])[0].get("append_only") is True, case_id, "append-only-log")
        if cap.get("file_log_deltas"):
            delta = cap["file_log_deltas"][0]
            need(delta.get("after", {}).get("bytes", 0) - delta.get("before", {}).get("bytes", 0) == delta.get("delta", {}).get("bytes") == sum(row.get("bytes", 0) for row in delta.get("records", [])), case_id, "log-byte-accounting")
            need(all(HEX64.fullmatch(str(delta.get(name, {}).get("sha256", ""))) is not None for name in ("before", "after", "delta")) and [row.get("offset") for row in delta_records] == sorted(row.get("offset") for row in delta_records), case_id, "log-append-order")
            need(all(_ref_shape(delta.get(name, {}).get("private_original", {})) and delta[name].get("private_original", {}).get("bytes") == delta[name].get("bytes") and delta[name].get("private_original", {}).get("sha256") == delta[name].get("sha256") for name in ("before", "after", "delta")), case_id, "opaque-log-ref-descriptors")
        need({row.get("run_id_sha256") for row in records} == {row.get("run_id_sha256") for row in delta_records} and len({row.get("run_id_sha256") for row in records + delta_records}) == 1, case_id, "stderr-file-run-correlation")
        need(cap.get("operational_diagnostic", {}).get("kind") == "connection_refused", case_id, "operational-diagnostic")
    need(log_semantics[4] == log_semantics[5], "L05/L06", "warn-warning-equivalence")
    need(all("OPENCODE_PRINT_LOGS" not in cap.get("environment", {}) and "OPENCODE_LOG_LEVEL" not in cap.get("environment", {}) for cap in captures), "logs", "no-inherited-log-flags")
    need(all("--log-level" in capture_by_id[f"L{i:02d}"].get("argv", []) for i in range(1, 10)), "logs", "all-level-targets")
    need(capture_by_id.get("P01", {}).get("result", {}).get("stderr", {}).get("bytes") == 0 and capture_by_id.get("P02", {}).get("result", {}).get("stderr", {}).get("bytes") == 0, "P01/P02", "explicit-server-stderr")
    need(capture_by_id.get("P03", {}).get("result", {}).get("stderr", {}).get("bytes") == 0, "P03", "standalone-default-stderr")
    need(capture_by_id.get("P04", {}).get("stderr_attribution") == "combined_parent_and_inherited_child_pipe", "P04", "combined-stream-attribution")
    p04_roles = {row.get("producer_role") for row in capture_by_id.get("P04", {}).get("stderr_log_records", [])}
    need({"target_cli", "standalone_server"}.issubset(p04_roles), "P04", "both-log-producers")
    p04 = capture_by_id.get("P04", {})
    p04_file_records = [record for delta in p04.get("file_log_deltas", []) for record in delta.get("records", [])]
    p04_stderr_records = p04.get("stderr_log_records", [])
    target_file_start = next((row for row in p04_file_records if row.get("message") == "cli starting" and row.get("role_annotation") == "cli" and row.get("argv") == p04.get("command_suffix")), {})
    child_argv = ["serve", "--stdio", "--port", "0"]
    child_file_start = next((row for row in p04_file_records if row.get("message") == "cli starting" and row.get("role_annotation") == "cli" and row.get("argv") == child_argv), {})
    target_pipe = next((row for row in p04_stderr_records if row.get("producer_role") == "target_cli" and row.get("run_id_sha256") == target_file_start.get("run_id_sha256")), {})
    child_pipe = next((row for row in p04_stderr_records if row.get("producer_role") == "standalone_server" and row.get("message") == "cli starting" and row.get("argv") == child_argv and row.get("run_id_sha256") == child_file_start.get("run_id_sha256")), {})
    need(target_file_start.get("source") == "shared_file" and target_file_start.get("argv") == p04.get("command_suffix") and HEX64.fullmatch(str(target_file_start.get("run_id_sha256", ""))) is not None and target_pipe.get("role_annotation") == "cli" and target_pipe.get("run_id_sha256") == target_file_start.get("run_id_sha256"), "P04", "target-runhash-argv-correlation")
    need(child_file_start.get("source") == "shared_file" and child_file_start.get("argv") == child_argv and HEX64.fullmatch(str(child_file_start.get("run_id_sha256", ""))) is not None and child_pipe.get("role_annotation") == "cli" and child_pipe.get("run_id_sha256") == child_file_start.get("run_id_sha256"), "P04", "child-runhash-argv-correlation")
    need(sum(row.get("bytes", 0) for row in p04_stderr_records) == p04.get("result", {}).get("stderr", {}).get("bytes"), "P04", "combined-stderr-record-accounting")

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
    for case_id in ("V01", "V02", "C01", "C02", "C03", "C04", "C05"):
        capture = capture_by_id.get(case_id, {})
        profile = profile_by_id.get(capture.get("profile"), {})
        need(capture.get("before", {}).get("registration") is None and capture.get("after", {}).get("registration") is None and profile.get("proxy_start") is None and profile.get("server_lifecycle") is None, case_id, "no-application-side-effect")
    w01_profile = profile_by_id.get("W01", {})
    w01_capture = capture_by_id.get("W01", {})
    need(w01_profile.get("proxy_start", {}).get("ready", {}).get("address") == ["127.0.0.1", 49378] and w01_profile.get("proxy_start", {}).get("ready", {}).get("ready") is True and w01_profile.get("proxy_stop", {}).get("reaped") is True, "W01", "proxy-listener-lifecycle")
    need(w01_capture.get("before", {}).get("controlled_proxy_requests", []) == [] and w01_capture.get("after", {}).get("controlled_proxy_requests") == w01_capture.get("endpoint_requests"), "W01", "proxy-snapshot-prefix")

    # Standalone children have independently proved parentage and bounded cleanup; status remains unknown.
    derivation_ref = bindings.get("cleanup_derivation", {})
    need(derivation_ref == audit.get("cleanup_derivation"), "cleanup", "derivation-ref-mirror")
    derivation = load_public_json(derivation_ref, "cleanup", "derivation-ref")
    if derivation is not None:
        need(derivation.get("schema_version") == 1 and derivation.get("task") == "M0.28" and derivation.get("status") == "pass" and derivation.get("provenance") == "derived_from_recorded_order_and_wait" and derivation.get("recorded_order_verified") is True and derivation.get("shared_monotonic_scalar_verified") is True and derivation.get("after_snapshot_precedes_wait") is True and derivation.get("empty_selector_timeout_lower_bound_seconds") == 10, "cleanup", "derivation-proof")
        need([case.get("id") for case in derivation.get("cases", [])] == ["P03", "P04"], "cleanup", "derived-cases")
    derivation_by_id = {row.get("id"): row for row in (derivation or {}).get("cases", [])}
    standalone_mappings = {(row.get("profile"), row.get("role")): row for row in mappings}
    for case_id in ("P03", "P04"):
        capture = capture_by_id.get(case_id, {})
        child = capture.get("standalone_child", {})
        proof = child.get("cleanup_proof", {})
        derivation_case = derivation_by_id.get(case_id, {})
        need(capture.get("derived_cleanup_attestation") == derivation_ref, case_id, "cleanup-attestation-ref")
        need(child.get("identity_provenance") == "independent_sampler" and child.get("after_snapshot_nonrunning") is True, case_id, "child-independent-observation")
        need(child.get("parent_identity") == capture.get("process") and child.get("parent_host_identity") == capture.get("host_process"), case_id, "child-parentage")
        need(child.get("argv", [])[-4:] == ["serve", "--stdio", "--port", "0"], case_id, "child-serve-argv")
        need(child.get("producer_selector_observation") == {"children": [], "sufficient": False, "argv_empty": True}, case_id, "preserved-selector-limitation")
        need(child.get("wait_status_observed") is False and child.get("exit") is None and child.get("signal") is None, case_id, "unknown-child-status")
        standalone_mapping = standalone_mappings.get((case_id, "standalone_server"), {})
        need(standalone_mapping.get("host") == child.get("host_identity") and standalone_mapping.get("namespace") == child.get("child_identity") and standalone_mapping.get("parent_host") == child.get("parent_host_identity"), case_id, "child-generation-mapping")
        need(derivation_case.get("host_identity") == child.get("host_identity") and derivation_case.get("parent_host") == child.get("parent_host_identity") and derivation_case.get("after_snapshot_nonrunning") is True and derivation_case.get("independent_parentage_verified") is True and derivation_case.get("empty_final_selector_verified") is True and derivation_case.get("clock_order_verified") is True, case_id, "derivation-child-correlation")
        parent_clock = proof.get("parent_clock", {})
        need(proof.get("provenance") == "derived_from_recorded_order_and_wait" and proof.get("wait_lower_bound_seconds") == 10 and proof.get("root_verified") is True and proof.get("precision_allowance_seconds") == 0.01, case_id, "derived-cleanup-proof")
        need(abs(parent_clock.get("observed_completion", -1) - (parent_clock.get("request_epoch", 0) + parent_clock.get("ended_ms", 0) / 1000)) <= 0.001, case_id, "parent-clock-equation")
        need(abs(proof.get("outer_capture_completed_monotonic", -1) - capture.get("completed_monotonic", 0)) <= 0.001 and abs(proof.get("outer_to_parent_observed_seconds", -1) - (capture.get("completed_monotonic", 0) - parent_clock.get("observed_completion", 0))) <= 0.001 and proof.get("outer_to_parent_observed_seconds", -1) >= 0, case_id, "outer-parent-clock-binding")
        expected_bound = proof.get("recorded_scalar_seconds", 0) - 10 + max(0, proof.get("outer_capture_completed_monotonic", 0) - parent_clock.get("observed_completion", 0)) + proof.get("precision_allowance_seconds", 0)
        need(proof.get("recorded_scalar_seconds", 0) >= 10 and abs(proof.get("observation_upper_bound_seconds", -1) - expected_bound) <= 0.001 and expected_bound <= 10 and abs(derivation_case.get("derived_upper_bound_seconds", -1) - expected_bound) <= 0.001, case_id, "cleanup-bound-formula")
        opaque_refs = [proof.get("executed_operator", {})] + proof.get("source_evidence_refs", [])
        need(all(isinstance(ref, dict) and isinstance(ref.get("bytes"), int) and HEX64.fullmatch(str(ref.get("sha256", ""))) is not None for ref in opaque_refs), case_id, "opaque-evidence-ref-shapes")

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

    def test_accepted_scope_identity_is_required(self):
        model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
        report, bindings, _, _, _ = model
        accepted = _json(bindings["accepted_bindings"]["path"])
        accepted["bindings"][0]["id"] = "wrong-scope"
        with tempfile.TemporaryDirectory(prefix="framework-globals-accepted-") as temporary:
            accepted_ref = _write_public_ref(temporary, "accepted-bindings.json", accepted)
            bindings["accepted_bindings"] = accepted_ref
            report["accepted_bindings"] = accepted_ref
            _rebind_model(model, temporary)
            errors = validate_model(*model)
            self.assertIn("accepted:scope-set", errors, "bad accepted scope did not hit its scope guard: " + ",".join(errors[:12]))

        model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
        report, bindings, _, _, _ = model
        accepted = _json(bindings["accepted_bindings"]["path"])
        accepted["bindings"][0]["scope"] = "wrong public scope text"
        with tempfile.TemporaryDirectory(prefix="framework-globals-scope-text-") as temporary:
            accepted_ref = _write_public_ref(temporary, "accepted-bindings.json", accepted)
            bindings["accepted_bindings"] = accepted_ref
            report["accepted_bindings"] = accepted_ref
            _rebind_model(model, temporary)
            errors = validate_model(*model)
            self.assertIn("accepted:scope-text", errors, "wrong accepted scope text did not hit its guard: " + ",".join(errors[:12]))

    def test_semantic_negative_replays(self):
        baseline = validate_model(self.report, self.bindings, self.fixture, self.oracles, self.audit)
        self.assertEqual(baseline, [], "semantic negatives require a valid positive model: " + ",".join(baseline[:12]))
        mutations = [
            ("V02", "V02:long-version-output", lambda r, b, f, o, a: _set_public_stream(r["captures"][1]["result"]["stdout"], b"opencode v9.8.8\n")),
            ("artifact identity", "accepted:latest-artifact-fixture-binding", lambda r, b, f, o, a: f["compiled_latest"].update(version="9.8.8")),
            ("C05", "C05:no-application-side-effect", _create_invalid_shell_side_effect),
            ("C04", "C04:oracle-stdout", lambda r, b, f, o, a: _set_public_stream(r["captures"][5]["result"]["stdout"], b"incoherent completion output\n")),
            ("corpus", "fixture:ordered-targets", lambda r, b, f, o, a: f["corpus"].reverse()),
            ("W01", "W01:physical-input", lambda r, b, f, o, a: r["captures"][7]["terminal"]["actions"][0].update(bytes_base64=base64.b64encode(b"y").decode())),
            ("W01 answer before prompt", "W01:prompt-before-answer", lambda r, b, f, o, a: r["captures"][7]["terminal"]["actions"][0].update(elapsed_seconds=1.0)),
            ("W01 request before confirmation", "W01:request-after-confirm", _add_wizard_request_before_confirmation),
            ("W01 negative duration", "W01:terminal-time-range", lambda r, b, f, o, a: r["captures"][7]["terminal"]["frames"][0].update(elapsed_seconds=-0.01)),
            ("W01 event order", "W01:terminal-event-order", lambda r, b, f, o, a: (r["captures"][7]["terminal"]["frames"][0].update(elapsed_seconds=5.2), r["captures"][7]["terminal"]["frames"][1].update(elapsed_seconds=4.9))),
            ("W01 negative completion", "W01:completion-time-range", lambda r, b, f, o, a: r["captures"][7]["terminal"].update(completion_observed_elapsed_seconds=-0.1)),
            ("W01 completion before action", "W01:completion-after-actions", lambda r, b, f, o, a: r["captures"][7]["terminal"].update(completion_observed_elapsed_seconds=r["captures"][7]["terminal"]["actions"][-1]["elapsed_seconds"] - 0.01)),
            ("W02 terminal setup", "W02:terminal-setup", lambda r, b, f, o, a: r["captures"][8]["terminal"]["geometry"].update(columns=79)),
            ("W02 request", "W02:cancel-no-request", _add_cancel_request),
            ("W02 fallback", "W02:natural-process-outcome", lambda r, b, f, o, a: r["captures"][8]["result"].update(fallback_actions=["timeout"])),
            ("L09 suppression", "L09:stderr-error-log", lambda r, b, f, o, a: r["captures"][17]["stderr_log_records"].clear()),
            ("L05/L06", "L06:oracle-stderr-log-semantics", lambda r, b, f, o, a: r["captures"][14]["stderr_log_records"][0].update(message="divergent level output")),
            ("L09 argv", "L09:argv", lambda r, b, f, o, a: r["captures"][17]["argv"].remove("--log-level")),
            ("P02 environment", "P02:initial-environment", lambda r, b, f, o, a: r["captures"][19]["environment"].update(OPENCODE_PRINT_LOGS="1")),
            ("P01 method", "P01:owned-request-order-and-route", _change_p01_method),
            ("P01 auth", "P01:owned-auth-response", _change_p01_auth),
            ("P02 query", "P02:owned-request-order-and-route", _change_p02_query),
            ("P01 chronology", "P01:request-chronology", _change_p01_request_clock),
            ("P04 attribution", "P04:combined-stream-attribution", lambda r, b, f, o, a: r["captures"][21].update(stderr_attribution="independent_child_pipe")),
            ("P04 child status", "P04:unknown-child-status", lambda r, b, f, o, a: r["captures"][21]["standalone_child"].update(exit=0, signal=None, wait_status_observed=True)),
            ("P03 parent", "P03:child-parentage", lambda r, b, f, o, a: r["captures"][20]["standalone_child"].update(parent_identity={"pid": 1, "start_identity": "mismatch"})),
            ("P03 cleanup", "P03:derived-cleanup-proof", lambda r, b, f, o, a: r["captures"][20]["standalone_child"]["cleanup_proof"].update(root_verified=False)),
            ("P03 parent clock", "P03:parent-clock-equation", lambda r, b, f, o, a: r["captures"][20]["standalone_child"]["cleanup_proof"]["parent_clock"].update(observed_completion=1.0)),
            ("cleanup attestation ref", "cleanup:derivation-ref-integrity", _break_cleanup_ref),
            ("clock attestation ref", "clock:attestation-ref-integrity", _break_attestation_ref),
            ("preflight clock", "W01-preflight:preflight-clock-formula", lambda r, b, f, o, a: next(row for row in r["operations"] if row.get("id") == "W01-preflight").update(absolute_started_monotonic=1e9)),
            ("support HTTP order", "W01:support-before-target", lambda r, b, f, o, a: next(row for row in r["operations"] if row.get("id") == "W01-http-7").update(completed_monotonic=1e9)),
            ("server mapping", "W01:server-process-mapping", lambda r, b, f, o, a: next(row for row in r["operations"] if row.get("id") == "W01-server-launch")["process_identity"].update(pid=1)),
            ("launch generation", "V01:controller-launch-correlation", lambda r, b, f, o, a: a["launch_instances"][0].update(pid_namespace="pid:[wrong]")),
            ("P04 target run hash", "P04:target-runhash-argv-correlation", lambda r, b, f, o, a: next(row for row in r["captures"][21]["stderr_log_records"] if row.get("producer_role") == "target_cli").update(run_id_sha256="0" * 64)),
            ("P02 snapshot prefix", "P01/P02:cumulative-proxy-prefix", lambda r, b, f, o, a: r["captures"][19]["before"]["controlled_proxy_requests"].pop()),
            ("audit path", "audit:path-cleanup", lambda r, b, f, o, a: a["paths"].pop()),
            ("audit generation", "audit:mandatory-generations", _remove_generation),
        ]
        for label, expected_error, mutate in mutations:
            with self.subTest(case=label):
                model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
                with tempfile.TemporaryDirectory(prefix="framework-globals-negative-") as temporary:
                    mutate(*model)
                    _rebind_model(model, temporary)
                    errors = validate_model(*model)
                    self.assertIn(expected_error, errors, f"semantic negative did not hit its expected guard for {label}: " + ",".join(errors[:12]))
                    if label == "W01 request before confirmation":
                        self.assertNotIn("W01:proxy-snapshot-prefix", errors, "request-order negative left an incoherent after-snapshot ledger")

    def test_private_archive_member_is_rejected(self):
        model = [copy.deepcopy(value) for value in (self.report, self.bindings, self.fixture, self.oracles, self.audit)]
        with tempfile.TemporaryDirectory(prefix="framework-globals-archive-") as temporary:
            payload = b"synthetic private-original marker"
            _replace_archive_members(model, temporary, {}, removed=("W02-final.txt",), added={"private/raw-observation.txt": payload})
            _rebind_model(model, temporary, rebind_archive=False)
            errors = validate_model(*model)
            self.assertIn("archive:public-whitelist", errors, "private replacement did not hit the exact archive whitelist: " + ",".join(errors[:12]))


if __name__ == "__main__":
    unittest.main()
