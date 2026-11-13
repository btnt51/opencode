"""Public artifact checks for the M0.29.b option-readonly evidence bundle.

This module deliberately reads only the allowlisted public JSON artifacts and
the indexed public archive. It never follows opaque source references.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import tarfile
import unittest
from pathlib import Path


OPERATION = Path("/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/public-bundle-operation-v1.json")
OWNER_KEYS = ("MO", "RE", "SL", "AU", "ST")
PUBLIC_ARCHIVE = "/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-readonly/public-bundle-v1.tar.gz"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_sha(value: dict) -> str:
    encoded = _canonical_bytes(value)
    return _sha(encoded)


def _canonical_bytes(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"


def _read_ref(ref: dict) -> bytes:
    path = Path(ref["path"])
    data = path.read_bytes()
    if len(data) != ref["bytes"] or _sha(data) != ref["sha256"]:
        raise ValueError("INPUT:REF_HASH")
    return data


def _json_ref(ref: dict) -> dict:
    return json.loads(_read_ref(ref))


def _pointer(value, pointer: str):
    current = value
    for token in pointer.lstrip("/").split("/") if pointer else ():
        token = token.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def _without_permitted_updated(value, path=()):
    if isinstance(value, dict):
        return {
            key: _without_permitted_updated(child, path + (key,))
            for key, child in value.items()
            if not (key == "updated" and path[-2:] == ("info", "time"))
        }
    if isinstance(value, list):
        return [_without_permitted_updated(child, path + (str(index),)) for index, child in enumerate(value)]
    return value


def _refresh_summary(bundle: dict) -> None:
    summary = bundle["audit"]["canonical_summary"]
    summary["rows"] = copy.deepcopy(bundle["report"]["rows"])
    summary["coverage"] = copy.deepcopy(bundle["report"]["inputs"]["coverage"])
    summary["owners"] = copy.deepcopy(bundle["report"]["owners"])
    bundle["audit"]["canonical_summary_sha256"] = _canonical_sha(summary)


def _mark_semantic_failure(bundle: dict) -> None:
    bundle["audit"]["checks"]["independent_semantic_audits_pass"] = False


def _replace_refs(value, replacements: dict[str, dict]) -> None:
    if isinstance(value, dict):
        path = value.get("path")
        if path in replacements and "bytes" in value and "sha256" in value:
            value.update(replacements[path])
        for child in value.values():
            _replace_refs(child, replacements)
    elif isinstance(value, list):
        for child in value:
            _replace_refs(child, replacements)


def _repair_bundle(bundle: dict, changed_paths: set[str]) -> None:
    """Rebind an in-memory negative across public refs, mirrors, and archive."""
    operation = bundle["_operation"]
    documents = bundle["_documents"]
    report_path = bundle["_report_path"]
    bindings_path = bundle["_bindings_path"]
    payloads = {}
    replacements = {}
    for path in changed_paths:
        document = bundle["report"] if path == report_path else bundle["bindings"] if path == bindings_path else documents[path]
        payloads[path] = _canonical_bytes(document)
        replacements[path] = {"path": path, "bytes": len(payloads[path]), "sha256": _sha(payloads[path])}
    for path, replacement in replacements.items():
        _replace_refs(bundle, {path: replacement})
        _replace_refs(operation, {path: replacement})

    for row in bundle["report"]["rows"]:
        if row["disposition"] != "execute" or row["observation"]["artifact"]["path"] not in changed_paths:
            continue
        capture = _pointer(bundle["owners"][row["owner"]], row["observation"]["pointer"])
        attestation = bundle["audit"]["stream_attestations"][row["id"]]
        attestation["stdout_bytes"] = capture["result"]["stdout"]["bytes"]
        attestation["stdout_sha256"] = capture["result"]["stdout"]["sha256"]
        attestation["stderr_bytes"] = capture["result"]["stderr"]["private_bytes"]
        attestation["stderr_sha256"] = capture["result"]["stderr"]["private_sha256"]

    _refresh_summary(bundle)
    audit_path = bundle["report"]["independent_audit"]["path"]
    audit_bytes = _canonical_bytes(bundle["audit"])
    _replace_refs(bundle, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})
    _replace_refs(operation, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})

    archive_data = bundle["public_archive_data"]
    archive_index = bundle["archive_index"]
    if archive_index["archive"]["path"] == operation["allowed_public_archive"]:
        member_updates = {}
        with tarfile.open(fileobj=io.BytesIO(archive_data), mode="r:gz") as archive:
            for entry in archive_index["members"]:
                path = entry["artifact"]["path"]
                if path not in changed_paths:
                    continue
                member_updates[entry["name"]] = payloads[path]
            files = {}
            for item in archive.getmembers():
                if item.isfile():
                    stream = archive.extractfile(item)
                    if stream is not None:
                        files[item.name] = (item, member_updates.get(item.name, stream.read()))
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as archive:
            for name, (info, data) in files.items():
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        archive_data = output.getvalue()
        archive_ref = archive_index["archive"]
        archive_ref["bytes"] = len(archive_data)
        archive_ref["sha256"] = _sha(archive_data)
        bundle["public_archive_data"] = archive_data

    archive_index_path = bundle["report"]["archive_index"]["path"]
    archive_index_bytes = _canonical_bytes(archive_index)
    _replace_refs(bundle, {archive_index_path: {"path": archive_index_path, "bytes": len(archive_index_bytes), "sha256": _sha(archive_index_bytes)}})
    _replace_refs(operation, {archive_index_path: {"path": archive_index_path, "bytes": len(archive_index_bytes), "sha256": _sha(archive_index_bytes)}})

    _refresh_summary(bundle)
    audit_bytes = _canonical_bytes(bundle["audit"])
    _replace_refs(bundle, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})
    _replace_refs(operation, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})

    report_bytes = _canonical_bytes(bundle["report"])
    _replace_refs(bundle, {report_path: {"path": report_path, "bytes": len(report_bytes), "sha256": _sha(report_bytes)}})
    _replace_refs(operation, {report_path: {"path": report_path, "bytes": len(report_bytes), "sha256": _sha(report_bytes)}})
    binding_bytes = _canonical_bytes(bundle["bindings"])
    _replace_refs(operation, {bindings_path: {"path": bindings_path, "bytes": len(binding_bytes), "sha256": _sha(binding_bytes)}})


def _bundle() -> dict:
    operation = json.loads(OPERATION.read_text())
    allowed = set(operation["allowed_public_files"])
    aggregate_ref = operation["entry"]
    binding_ref = operation["bindings"]
    if (
        operation["schema_version"] != 1
        or operation["task"] != "M0.29.b"
        or operation["opaque_never_open"] is not True
        or operation["allowed_public_archive"] != PUBLIC_ARCHIVE
        or aggregate_ref["path"] not in allowed
        or binding_ref["path"] not in allowed
        or any(not path.startswith("/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/") for path in allowed)
    ):
        raise ValueError("INPUT:ALLOWLIST")
    aggregate = _json_ref(aggregate_ref)
    bindings = _json_ref(binding_ref)
    documents = {}
    for ref in bindings["public_artifacts"]:
        if ref["path"] not in allowed:
            raise ValueError("INPUT:ALLOWLIST")
        documents[ref["path"]] = _json_ref(ref)

    def get_ref(ref):
        if ref["path"] not in allowed:
            raise ValueError("INPUT:ALLOWLIST")
        bound = next((item for item in bindings["public_artifacts"] if item["path"] == ref["path"]), None)
        if bound is not None and (bound["bytes"] != ref["bytes"] or bound["sha256"] != ref["sha256"]):
            raise ValueError("INPUT:REF_BINDING")
        if ref["path"] not in documents:
            documents[ref["path"]] = _json_ref(ref)
        return documents[ref["path"]]

    inputs = aggregate["inputs"]
    archive_index = get_ref(aggregate["archive_index"])
    public_archive = archive_index["archive"]
    if public_archive["path"] != operation["allowed_public_archive"] or public_archive["path"] != PUBLIC_ARCHIVE:
        raise ValueError("INPUT:ARCHIVE_REF")
    archive_data = _read_ref(public_archive)
    refs = {key: value for key, value in inputs.items() if isinstance(value, dict)}
    bundle = {
        "report": aggregate,
        "plan": get_ref(refs["plan"]),
        "mask": get_ref(refs["execution_mask"]),
        "obligations": get_ref(refs["obligations"]),
        "literal_slices": get_ref(refs["literal_slices"]),
        "literal_fixtures": get_ref(next(x for x in bindings["public_artifacts"] if x["path"].endswith("/literal-fixtures-v1.json"))),
        "oracles": get_ref(refs["oracles"]),
        "coverage": get_ref(refs["coverage"]),
        "owners": {key: get_ref(ref) for key, ref in aggregate["owners"].items()},
        "reuse_bindings": [get_ref(ref) for ref in inputs["reuse_bindings"]],
        "additional_accepted_uses": [get_ref(ref) for ref in inputs["additional_accepted_uses"]],
        "audit": get_ref(aggregate["independent_audit"]),
        "archive_index": archive_index,
        "bindings": bindings,
        "public_archive": public_archive,
        "public_archive_data": archive_data,
        "_documents": documents,
        "_allowed": allowed,
        "_operation": operation,
        "_report_path": aggregate_ref["path"],
        "_bindings_path": binding_ref["path"],
    }
    return bundle


def validate_model(bundle: dict) -> None:
    """Validate public evidence relationships; errors expose IDs and guard only."""

    def require(ok: bool, case: str, guard: str) -> None:
        if not ok:
            raise ValueError(f"{case}:{guard}")

    require(bundle["archive_index"]["archive"]["path"] == bundle["_operation"]["allowed_public_archive"] == PUBLIC_ARCHIVE, "ARCHIVE", "OPTB05.PRIVACY")
    require(bundle["public_archive"]["path"] == bundle["archive_index"]["archive"]["path"], "ARCHIVE", "OPTB05.PRIVACY")

    report = bundle["report"]
    require(report["schema_version"] == 1 and report["task"] == "M0.29.b", "INPUT", "OPTB01.INPUT_REF")
    require(report["contract_version"] == "1.0.5", "INPUT", "OPTB01.INPUT_REF")
    require(all(item["opaque"] is True and item["root_verified"] is True for item in report["private_sources"]), "INPUT", "OPTB05.PRIVACY")
    require(len(report["rows"]) == 105 and len({row["id"] for row in report["rows"]}) == 105, "ROWS", "OPTB01.PLAN_MASK")
    require(len(bundle["owners"]) == 5 and set(bundle["owners"]) == set(OWNER_KEYS), "OWNERS", "OPTB02.ARGV_ENV")
    require({key: len(owner["captures"]) for key, owner in bundle["owners"].items()} == {"MO": 9, "RE": 9, "SL": 17, "AU": 10, "ST": 51}, "OWNERS", "OPTB05.AUDIT")
    for owner_key, owner in bundle["owners"].items():
        require(all(attempt["target_executions"] == 0 for attempt in owner["attempts"] if attempt["status"] == "failed"), owner_key, "OPTB05.LIFECYCLE")

    plan = bundle["plan"]
    mask = bundle["mask"]
    coverage = bundle["coverage"]
    obligations = bundle["obligations"]
    oracles = bundle["oracles"]
    require(len(plan["cases"]) == 105, "PLAN", "OPTB01.PLAN_MASK")
    require(mask["planned_rows"] == 105 and mask["accepted_reuse"] == 9 and mask["execute"] == 96, "MASK", "OPTB01.PLAN_MASK")
    require(len(obligations["rows"]) == 23 and len(coverage["records"]) == 23, "OBLIGATIONS", "OPTB01.DECLARATION")
    require(len(oracles["cases"]) == 96, "ORACLES", "OPTB05.STREAM")
    require(len(coverage["cross_constraints"]) == 23, "COVERAGE", "OPTB06.ACCEPTANCE")
    require(sum(len(variant["atoms"]) for record in coverage["records"] for variant in record["variants"]) == 127, "COVERAGE", "OPTB06.ACCEPTANCE")
    require(len(bundle["literal_slices"]["slices"]) == 5, "LITERALS", "OPTB02.ARGV_ENV")
    require(bundle["literal_slices"]["schema_version"] == 1 and bundle["literal_slices"]["task"] == "M0.29.b", "LITERALS", "OPTB02.ARGV_ENV")
    literal_case_ids = [case_id for item in bundle["literal_slices"]["slices"] for case_id in item["case_ids"]]
    require(len(literal_case_ids) == 96 and len(set(literal_case_ids)) == 96, "LITERALS", "OPTB02.ARGV_ENV")

    plan_by_id = {row["id"]: row for row in plan["cases"]}
    mask_by_id = {row["id"]: row for row in mask["entries"]}
    rows_by_id = {row["id"]: row for row in report["rows"]}
    literal_slice_by_owner = {item["owner"]: item["source_slice"] for item in bundle["literal_slices"]["slices"]}
    for row_id, row in rows_by_id.items():
        require(row_id in plan_by_id and row_id in mask_by_id, row_id, "OPTB01.PLAN_MASK")
        frozen = mask_by_id[row_id]
        require(row["owner"] == plan_by_id[row_id]["owner"] == frozen["owner"], row_id, "OPTB01.PLAN_MASK")
        require(row["disposition"] == frozen["disposition"], row_id, "OPTB01.REUSE_SCOPE")
        if row["disposition"] == "accepted_reuse":
            reused = frozen["actual_reused_observation"]
            require(row["new_u_execution_claimed"] is False and frozen["new_u_invocation_claimed"] is False, row_id, "OPTB01.REUSE_SCOPE")
            require(row["original_scope"] == reused["scope"], row_id, "OPTB01.REUSE_SCOPE")
            require(row["observation"]["artifact"] == reused["binding"] and row["observation"]["pointer"] == reused["pointer"], row_id, "OPTB01.REUSE_SCOPE")
        else:
            source_slice = literal_slice_by_owner[row["owner"]]
            require(source_slice["opaque"] is True and source_slice["root_verified"] is True, row_id, "OPTB01.INPUT_REF")
            require(row["original_scope"] == "New owned literal slice; " + source_slice["path"], row_id, "OPTB01.INPUT_REF")
            require(row["observation"]["artifact"] == report["owners"][row["owner"]], row_id, "OPTB01.INPUT_REF")
            capture = _pointer(bundle["owners"][row["owner"]], row["observation"]["pointer"])
            require(capture["plan_row_id"] == row_id, row_id, "OPTB01.INPUT_REF")
            selection = capture["selection_evidence"]
            u_communication = bool(selection["proxy_receipts"]) and any(item["port"] == 49378 for item in selection["connections"])
            require(row["new_u_execution_claimed"] == u_communication, row_id, "OPTB02.SELECTION")

    literal_by_id = {case["id"]: case for item in bundle["literal_slices"]["slices"] for case in item["cases"]}
    require(set(literal_by_id) == {entry["id"] for entry in mask["entries"] if entry["disposition"] == "execute"}, "LITERALS", "OPTB02.ARGV_ENV")
    for row_id, row in rows_by_id.items():
        require(row_id in plan_by_id and row_id in mask_by_id, row_id, "OPTB01.PLAN_MASK")
        require(row["owner"] == plan_by_id[row_id]["owner"] == mask_by_id[row_id]["owner"], row_id, "OPTB01.PLAN_MASK")
        require(row["disposition"] == mask_by_id[row_id]["disposition"], row_id, "OPTB01.REUSE_SCOPE")
        recipe = _pointer(mask, row["prospective_recipe_pointer"])
        require(recipe["id"] == row_id and recipe["owner"] == row["owner"] and recipe == plan_by_id[row_id], row_id, "OPTB01.PLAN_MASK")
        require(row["observation"]["artifact"]["path"] in bundle["_allowed"], row_id, "OPTB01.INPUT_REF")
        observed = _pointer(bundle["_documents"][row["observation"]["artifact"]["path"]], row["observation"]["pointer"])
        if row["disposition"] == "execute":
            require(row["observation"]["artifact"] == report["owners"][row["owner"]], row_id, "OPTB01.INPUT_REF")
            require(row_id in oracles["cases"], row_id, "OPTB05.STREAM")
            owner = bundle["owners"][row["owner"]]
            capture = _pointer(owner, row["observation"]["pointer"])
            require(capture == observed, row_id, "OPTB05.AUDIT")
            expected = oracles["cases"][row_id]
            require(capture["plan_row_id"] == row_id and capture["capture_complete"] is True, row_id, "OPTB05.LIFECYCLE")
            if row_id.startswith("ST-B-"):
                flag, mode = row_id[len("ST-B-") :].rsplit("-", 1)
                form = f"--{flag}=true" if mode == "T" else f"--{flag}=false" if mode == "F" else f"--no-{flag}"
                require(form in literal_by_id[row_id]["complete_argv"] and form in capture["complete_argv"], row_id, "OPTB03.VALUE")
            if row_id == "SL-A-n":
                require("-n" in capture["complete_argv"], row_id, "OPTB03.ALIAS")
            if row_id == "ST-C01":
                require(not any(flag in capture["complete_argv"] for flag in ("--all", "--models", "--tools", "--cost", "--full", "--limit")), row_id, "OPTB03.VALUE")
            if "-repeat" in row_id:
                argv = capture["complete_argv"]
                require(sum(argv.count(flag) for flag in ("--max-count", "--days", "--year", "--limit")) == 2, row_id, "OPTB03.CARDINALITY")
            require(capture["result"]["exit"] == expected["exit"], row_id, "OPTB03.VALUE")
            require(capture["result"]["process_started"] is True, row_id, "OPTB05.LIFECYCLE")
            require(capture["result"]["timed_out"] is False and capture["result"]["reaped"] is True, row_id, "OPTB05.LIFECYCLE")
            require(capture["result"]["elapsed_seconds"] <= (90 if literal_by_id[row_id]["expected_selection"] == "private" else 30), row_id, "OPTB05.CLOCK")
            require(capture["result"]["fallback_actions"] == [], row_id, "OPTB02.SELECTION")
            output_guard = {"ST": "OPTB04.STATS_ARITHMETIC", "SL": "OPTB04.SESSION_RESULT", "AU": "OPTB04.AUTH_RESULT"}.get(row["owner"], "OPTB05.STREAM")
            require(capture["result"]["stdout"]["text"] == expected["stdout"]["text"], row_id, output_guard)
            require(capture["result"]["stdout"]["bytes"] == expected["stdout"]["bytes"], row_id, output_guard)
            require(capture["result"]["stdout"]["sha256"] == expected["stdout"]["sha256"], row_id, output_guard)
            require(capture["result"]["stderr"]["private_bytes"] == expected["stderr"]["private_bytes"], row_id, "OPTB05.PRIVACY")
            require(capture["result"]["stderr"]["private_sha256"] == expected["stderr"]["private_sha256"], row_id, "OPTB05.PRIVACY")
            require(capture["result"]["stderr"]["public_diagnostic"] == expected["stderr"]["public_diagnostic"], row_id, "OPTB05.STREAM")
            argv_assertion = next(assertion for assertion in expected["assertions"] if assertion["kind"] == "argv_env")
            selection_assertion = next(assertion for assertion in expected["assertions"] if assertion["kind"] == "selection")
            selected = literal_by_id[row_id]["expected_selection"]
            require(selection_assertion["expected"]["selected"] == selected, row_id, "OPTB02.SELECTION")
            connection_assertion = next((assertion for assertion in expected["assertions"] if assertion["kind"] == "connection_status"), None)
            if connection_assertion is not None:
                statuses = [receipt["status"] for receipt in capture["selection_evidence"]["proxy_receipts"]]
                require(statuses == connection_assertion["expected"]["statuses"], row_id, "OPTB02.CONNECTION_STATUS")
                require(any(status == 401 for status in statuses) == connection_assertion["expected"]["wrong_primary"], row_id, "OPTB02.CONNECTION_STATUS")
            if "phase" in capture:
                require(capture["phase"] == literal_by_id[row_id]["phase"], row_id, "OPTB04.PHASE_ORDER")
            require(capture["complete_argv"] == argv_assertion["expected"]["complete_argv"], row_id, "OPTB02.ARGV_ENV")
            require(capture["cwd"] == argv_assertion["expected"]["cwd"], row_id, "OPTB02.ARGV_ENV")
            require(capture["environment_descriptor"] == argv_assertion["expected"]["environment_descriptor"], row_id, "OPTB02.ARGV_ENV")
            require(capture["complete_argv"] == literal_by_id[row_id]["complete_argv"], row_id, "OPTB02.ARGV_ENV")
            require(capture["cwd"] == literal_by_id[row_id]["cwd"], row_id, "OPTB02.ARGV_ENV")
            require(capture["environment_descriptor"] == literal_by_id[row_id]["environment_descriptor"], row_id, "OPTB02.ARGV_ENV")
            preservation = next(assertion for assertion in expected["assertions"] if assertion["kind"] == "preservation")
            if preservation["expected"].get("fixed_files_equal") is True:
                require(capture["before_snapshot"]["fixed_files"] == capture["after_snapshot"]["fixed_files"], row_id, "OPTB04.PRESERVATION")
            require(bool(capture["selection_evidence"]), row_id, "OPTB02.SELECTION")
            selection = capture["selection_evidence"]
            observed_ports = {item["port"] for item in selection["connections"]}
            if selected == "U":
                require(bool(selection["proxy_receipts"]) and 49378 in observed_ports, row_id, "OPTB02.SELECTION")
            elif selected == "V":
                require(49376 in observed_ports, row_id, "OPTB02.SELECTION")
            elif selected == "private":
                require(any(event["private_child_stdio"] is True for event in selection["exec_events"]), row_id, "OPTB02.SELECTION")
            else:
                require(selected == "none" and not selection["proxy_receipts"] and not ({49375, 49376, 49378} & observed_ports), row_id, "OPTB02.SELECTION")
            for assertion in expected["assertions"]:
                source = assertion["expected_source"]
                if isinstance(source, dict):
                    require(source["path"] in bundle["_allowed"], row_id, "OPTB01.INPUT_REF")
        else:
            require(row["new_u_execution_claimed"] is False, row_id, "OPTB01.REUSE_SCOPE")
            require(mask_by_id[row_id]["new_u_invocation_claimed"] is False, row_id, "OPTB01.REUSE_SCOPE")
            reuse = mask_by_id[row_id]["actual_reused_observation"]
            require(row["observation"]["artifact"] == reuse["binding"] and row["observation"]["pointer"] == reuse["pointer"], row_id, "OPTB01.REUSE_SCOPE")
            require(row["original_scope"] == reuse["scope"], row_id, "OPTB01.REUSE_SCOPE")
            source_binding = _pointer(bundle["_documents"][reuse["binding"]["path"]], reuse["pointer"])
            require(source_binding["id"] == reuse["binding_id"] and source_binding["accepted"] is True and source_binding["scope"] == reuse["scope"], row_id, "OPTB01.REUSE_SCOPE")
            require(observed is not None, row_id, "OPTB01.REUSE_SCOPE")

    require(sum(row["disposition"] == "execute" for row in report["rows"]) == 96, "ROWS", "OPTB01.PLAN_MASK")
    reuse_ids = {row["id"] for row in report["rows"] if row["disposition"] == "accepted_reuse"}
    require(reuse_ids == {"CON-AU-REFUSED", "AU-F-json", "AU-C07", "SL-N-maxCount-zero", "ST-N-limit-zero", "ST-N-days-negative", "SL-F-json", "SL-N-maxCount-one", "ST-N-days-zero"}, "ROWS", "OPTB01.REUSE_SCOPE")

    require(len(coverage["records"]) == len(obligations["rows"]), "COVERAGE", "OPTB01.DECLARATION")
    for record, source in zip(coverage["records"], obligations["rows"]):
        require(record["id"] == source["id"], record["id"], "OPTB01.DECLARATION")
        require(record["declaration"].get("cardinality") is None, record["id"], "OPTB03.CARDINALITY")
        if record["id"].endswith("param:maxCount"):
            require(record["declaration"].get("aliases") == source["declaration"].get("aliases"), "SL-alias", "OPTB03.ALIAS")
        if record["id"].endswith("param:format"):
            require(record["declaration"].get("choices") == source["declaration"].get("choices"), record["id"], "OPTB03.FORMAT")
        require(record["declaration"] == source["declaration"], record["id"], "OPTB01.DECLARATION")
        require(len(record["variants"]) == len(source["original_input_variants"]), record["id"], "OPTB01.VARIANT_MAP")
        for index, variant in enumerate(record["variants"]):
            require(variant["variant_index"] == index and variant["literal_variant"] == source["original_input_variants"][index], record["id"], "OPTB01.VARIANT_MAP")
            for atom in variant["atoms"]:
                require(atom["status"] in ("covered", "uncovered"), atom["id"], "OPTB06.ACCEPTANCE")
                require(atom["status"] == "covered", atom["id"], "OPTB06.ACCEPTANCE")
                require(bool(atom["evidence"]) if atom["status"] == "covered" else bool(atom["missing_reason"]), atom["id"], "OPTB06.ACCEPTANCE")
                for evidence in atom["evidence"]:
                    case_id = evidence["planned_case_id"]
                    require(evidence["disposition"] in ("execute", "accepted_reuse", "additional_accepted_use"), atom["id"], "OPTB01.REUSE_SCOPE")
                    if case_id is not None:
                        require(case_id in rows_by_id, atom["id"], "OPTB01.PLAN_MASK")
                        require(evidence["disposition"] == rows_by_id[case_id]["disposition"], atom["id"], "OPTB01.REUSE_SCOPE")
                    assertion_ids = {item["id"] for item in oracles["cases"].get(case_id, {}).get("assertions", [])} if case_id is not None else set()
                    assertion_ids.update(item["id"] for item in oracles["accepted_use_assertions"].values() for item in item["assertions"])
                    require(set(evidence["assertion_ids"]).issubset(assertion_ids), atom["id"], "OPTB06.ACCEPTANCE")
                    require(bool(evidence["assertion_ids"]), atom["id"], "OPTB06.ACCEPTANCE")

    verdicts = report["parameter_verdicts"]
    require(len(verdicts) == 23, "VERDICTS", "OPTB06.ACCEPTANCE")
    require(all(verdict["status"] == "partial" for verdict in verdicts), "VERDICTS", "OPTB06.ACCEPTANCE")
    require(report["parent_status"] == "partial", "PARENT", "OPTB06.ACCEPTANCE")
    require(_without_permitted_updated(bundle["owners"]["ST"]["stats_canonical"]) == _without_permitted_updated(bundle["literal_fixtures"]["ST"]["canonical"]), "ST", "OPTB04.PRESERVATION")
    declarations = {record["id"]: record["declaration"] for record in coverage["records"]}
    require(declarations["remaining:cli:auth/list:param:format"]["choices"] == ["default", "json"], "AU-F", "OPTB03.FORMAT")
    require(declarations["remaining:cli:session/list:param:format"]["choices"] == ["table", "json"], "SL-F", "OPTB03.FORMAT")
    require(declarations["remaining:cli:auth/list:param:format"]["default"]["value"] == "default", "AU-F", "OPTB03.FORMAT")
    require(declarations["remaining:cli:session/list:param:format"]["default"]["value"] == "table", "SL-F", "OPTB03.FORMAT")
    require(declarations["remaining:cli:stats:param:limit"]["default"]["value"] == 5, "ST-limit", "OPTB03.VALUE")
    require(declarations["remaining:cli:session/list:param:maxCount"]["aliases"] == ["n"], "SL-alias", "OPTB03.ALIAS")
    require("SL-A-n" in literal_by_id and "-n" in literal_by_id["SL-A-n"]["complete_argv"], "SL-A-n", "OPTB03.ALIAS")

    audit = bundle["audit"]
    require(audit["planned_rows"] == 105 and audit["selected_execution_count"] == 96 and audit["reuse_count"] == 9, "AUDIT", "OPTB05.AUDIT")
    require(audit["parameter_records"] == 23 and audit["variants"] == 76, "AUDIT", "OPTB06.ACCEPTANCE")
    require(audit["public_checker_status"] in ("pending", "pass"), "AUDIT", "OPTB06.ACCEPTANCE")
    require(audit["reviewer_status"] in ("pending", "pass"), "AUDIT", "OPTB06.ACCEPTANCE")
    for owner in OWNER_KEYS:
        require(bool(audit["host_generations"][owner]) and all(item["nonrunning"] is True for item in audit["host_generations"][owner]), owner, "OPTB05.AUDIT")
        require(bool(audit["private_children"][owner]) and all(item["nonrunning"] is True for item in audit["private_children"][owner]), owner, "OPTB05.AUDIT")
        require(bool(audit["physical_path_absence"][owner]) and all(item["removed"] is True for item in audit["physical_path_absence"][owner]), owner, "OPTB05.AUDIT")
    require(all(audit["checks"].values()), "AUDIT", "OPTB05.AUDIT")
    summary = audit["canonical_summary"]
    require(summary["rows"] == report["rows"], "AUDIT", "OPTB05.AUDIT")
    require(summary["coverage"] == report["inputs"]["coverage"], "AUDIT", "OPTB05.AUDIT")
    require(summary["owners"] == report["owners"], "AUDIT", "OPTB05.AUDIT")
    require(_canonical_sha(summary) == audit["canonical_summary_sha256"], "AUDIT", "OPTB05.AUDIT")
    require(bundle["archive_index"]["privacy"]["public_json_allowlist_only"] is True, "ARCHIVE", "OPTB05.PRIVACY")
    require(bundle["archive_index"]["privacy"]["private_runtime_and_helpers_excluded"] is True, "ARCHIVE", "OPTB05.PRIVACY")
    require(bundle["bindings"]["private_sources_opaque"] is True, "BINDINGS", "OPTB05.PRIVACY")
    archive_ref = bundle["archive_index"]["archive"]
    archive_data = bundle["public_archive_data"]
    require(len(archive_data) == archive_ref["bytes"] and _sha(archive_data) == archive_ref["sha256"], "ARCHIVE", "OPTB05.ARCHIVE")
    with tarfile.open(fileobj=io.BytesIO(archive_data), mode="r:gz") as archive:
        members = {item.name: item for item in archive.getmembers() if item.isfile()}
        indexed = {item["name"]: item for item in bundle["archive_index"]["members"]}
        require(set(members) == set(indexed), "ARCHIVE", "OPTB05.ARCHIVE")
        for name, item in indexed.items():
            require(name.startswith("public/"), "ARCHIVE", "OPTB05.PRIVACY")
            stream = archive.extractfile(members[name])
            require(stream is not None, "ARCHIVE", "OPTB05.ARCHIVE")
            data = stream.read()
            require(len(data) == item["artifact"]["bytes"] and _sha(data) == item["artifact"]["sha256"], "ARCHIVE", "OPTB05.ARCHIVE")

    cold = oracles["cases"]["MO-C02"]
    require(cold["characterization"]["private_selection"] is True, "MO-C02", "OPTB02.SELECTION")
    require(cold["functional_limitation"]["kind"] == "cold_model_snapshot", "MO-C02", "OPTB04.PRESERVATION")
    require(cold["functional_limitation"]["native_obligation"] == "M6.12 retained; this is not functional desired-success proof", "MO-C02", "OPTB04.PRESERVATION")
    probe = oracles["cases"]["ST-LIMIT-DEFAULT-PROBE"]
    probe_semantics = next(assertion["expected"]["semantic"] for assertion in probe["assertions"] if assertion["kind"] == "semantic")
    stats_fixture = bundle["literal_fixtures"]["ST"]["canonical"]
    require(len(stats_fixture["base_records"]) == 6 and len(stats_fixture["probe_records"]) == 3, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    records = [record for record in stats_fixture["base_records"] + stats_fixture["probe_records"] if record["at"] != "FUTURE"]
    total_k = sum(record["K"] for record in records)
    require(len(records) == 8 and total_k == 42 and {record["project"] for record in records} == {"A", "B"}, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    independent = probe_semantics["independent_totals"]
    require((independent["sessions"], independent["prompts"], independent["steps"], independent["cost"]) == (8, 8, 8, 42), "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    require(independent["tokens"] == {"input": 420, "output": 84, "reasoning": 42, "cache": {"read": 126, "write": 168}}, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    models = {}
    tools = {}
    for record in records:
        models[record["model"]] = models.get(record["model"], 0) + record["K"]
        for tool in record["tools"]:
            totals = tools.setdefault(tool["name"], {"calls": 0, "succeeded": 0, "failed": 0, "unfinished": 0})
            totals["calls"] += 1
            totals[{"completed": "succeeded", "error": "failed", "running": "unfinished"}[tool["status"]]] += 1
    model_order = sorted(models, key=lambda name: (-models[name], name))
    tool_order = sorted(tools, key=lambda name: (-tools[name]["calls"], name))
    require([item["model"]["id"] for item in independent["models"]] == model_order == ["z", "f", "e", "d", "c", "a", "b"], "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    for item in independent["models"]:
        model_name = item["model"]["id"]
        model_records = [record for record in records if record["model"] == model_name]
        model_k = sum(record["K"] for record in model_records)
        require(item["steps"] == len(model_records) and item["cost"] == model_k, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
        require(item["tokens"] == {"input": 10 * model_k, "output": 2 * model_k, "reasoning": model_k, "cache": {"read": 3 * model_k, "write": 4 * model_k}}, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    require([item["name"] for item in independent["tools"]["usage"]] == tool_order == ["zeta", "epsilon", "delta", "alpha", "beta", "gamma"], "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    for item in independent["tools"]["usage"]:
        require({key: item[key] for key in tools[item["name"]]} == tools[item["name"]], "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    require(independent["tools"]["totals"] == {"calls": 21, "succeeded": 19, "failed": 1, "unfinished": 1}, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.STATS_ARITHMETIC")
    require(probe_semantics["effective_limit"] == 5, "ST-LIMIT-DEFAULT-PROBE", "OPTB04.DEFAULT_LIMIT")
    require(probe_semantics["model_rows"] == ["z", "f", "e", "d", "c"], "ST-LIMIT-DEFAULT-PROBE", "OPTB04.DEFAULT_LIMIT")
    require(probe_semantics["tool_rows"] == ["zeta", "epsilon", "delta", "alpha", "beta"], "ST-LIMIT-DEFAULT-PROBE", "OPTB04.DEFAULT_LIMIT")
    base_stats = oracles["cases"]["ST-C01"]
    base_stats_forms = next(assertion["expected"]["forms"] for assertion in base_stats["assertions"] if assertion["kind"] == "semantic")
    require(base_stats_forms == {}, "ST-C01", "OPTB03.VALUE")


class ReadonlyOptionBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = _bundle()
        validate_model(cls.bundle)

    def test_positive_frozen_public_bundle(self):
        validate_model(self.bundle)

    def test_negative_wrong_row_resolution_uses_shared_validator(self):
        changed = copy.deepcopy(self.bundle)
        changed["report"]["rows"].pop()
        _repair_bundle(changed, {changed["_report_path"]})
        with self.assertRaisesRegex(ValueError, r"^ROWS:OPTB01\.PLAN_MASK$"):
            validate_model(changed)

    def test_negative_reuse_reclassification_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "AU-C07")
        row["disposition"] = "execute"
        _repair_bundle(changed, {changed["_report_path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_new_u_claim_on_reuse_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "AU-C07")
        row["new_u_execution_claimed"] = True
        _repair_bundle(changed, {changed["_report_path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_reuse_scope_expansion_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "accepted_reuse")
        row["original_scope"] = "all equivalent forms"
        _repair_bundle(changed, {changed["_report_path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_wrong_owner_selection_uses_shared_validator(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute")
        row["owner"] = "ST" if row["owner"] != "ST" else "MO"
        _repair_bundle(changed, {changed["_report_path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB01\.PLAN_MASK$"):
            validate_model(changed)

    def test_negative_wrong_numeric_capture_uses_shared_validator(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"].startswith("SL-N-") and item["disposition"] == "execute")
        owner = changed["owners"][row["owner"]]
        capture = _pointer(owner, row["observation"]["pointer"])
        capture["result"]["exit"] = 123
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB03\.VALUE$"):
            validate_model(changed)

    def test_negative_incomplete_private_selection_uses_shared_validator(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "SL-C02")
        owner = changed["owners"][row["owner"]]
        capture = _pointer(owner, row["observation"]["pointer"])
        for event in capture["selection_evidence"]["exec_events"]:
            event["private_child_stdio"] = False
        changed["audit"]["private_children"]["SL"] = []
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB02\.SELECTION$"):
            validate_model(changed)

    def test_negative_wrong_owner_endpoint_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute" and item["id"].startswith("MO-C03"))
        owner = changed["owners"][row["owner"]]
        capture = _pointer(owner, row["observation"]["pointer"])
        for connection in capture["selection_evidence"]["connections"]:
            connection["port"] = 12345
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB02\.SELECTION$"):
            validate_model(changed)

    def test_negative_declaration_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        record = changed["coverage"]["records"][0]
        record["declaration"]["hidden"] = True
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaises(ValueError) as raised:
            validate_model(changed)
        self.assertEqual(str(raised.exception), f"{record['id']}:OPTB01.DECLARATION")

    def test_negative_variant_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        record = changed["coverage"]["records"][0]
        record["variants"][0]["literal_variant"] = "altered"
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaises(ValueError) as raised:
            validate_model(changed)
        self.assertEqual(str(raised.exception), f"{record['id']}:OPTB01.VARIANT_MAP")

    def test_negative_private_stderr_descriptor_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        capture["result"]["stderr"]["private_sha256"] = "0" * 64
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB05\.PRIVACY$"):
            validate_model(changed)

    def test_negative_masked_stats_boolean_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "ST-B-models-F")
        capture = _pointer(changed["owners"]["ST"], row["observation"]["pointer"])
        capture["complete_argv"] = ["--models=true" if item == "--models=false" else item for item in capture["complete_argv"]]
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-B-models-F:OPTB03\.VALUE$"):
            validate_model(changed)

    def test_negative_scalar_repeat_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if "-repeat" in item["id"] and item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        argv = capture["complete_argv"]
        flag = next(flag for flag in ("--max-count", "--days", "--year", "--limit") if argv.count(flag) == 2)
        second = len(argv) - 1 - argv[::-1].index(flag)
        del argv[second : second + 2]
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB03\.CARDINALITY$"):
            validate_model(changed)

    def test_negative_alias_claim_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "SL-A-n")
        capture = _pointer(changed["owners"]["SL"], row["observation"]["pointer"])
        capture["complete_argv"] = ["--max-count" if item == "-n" else item for item in capture["complete_argv"]]
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^SL-A-n:OPTB03\.ALIAS$"):
            validate_model(changed)

    def test_negative_session_stats_and_auth_data_use_owner_guards(self):
        for case_id, expected_guard, owner in (
            ("SL-C01", "OPTB04.SESSION_RESULT", "SL"),
            ("ST-C01", "OPTB04.STATS_ARITHMETIC", "ST"),
            ("AU-C01", "OPTB04.AUTH_RESULT", "AU"),
        ):
            with self.subTest(case_id=case_id):
                changed = copy.deepcopy(self.bundle)
                row = next(item for item in changed["report"]["rows"] if item["id"] == case_id)
                capture = _pointer(changed["owners"][owner], row["observation"]["pointer"])
                capture["result"]["stdout"]["text"] += "!"
                data = capture["result"]["stdout"]["text"].encode("utf-8")
                capture["result"]["stdout"]["bytes"] = len(data)
                capture["result"]["stdout"]["sha256"] = _sha(data)
                _mark_semantic_failure(changed)
                _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
                with self.assertRaisesRegex(ValueError, rf"^{case_id}:{expected_guard}$"):
                    validate_model(changed)

    def test_negative_default_limit_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        probe = changed["oracles"]["cases"]["ST-LIMIT-DEFAULT-PROBE"]
        semantic = next(assertion["expected"]["semantic"] for assertion in probe["assertions"] if assertion["kind"] == "semantic")
        semantic["effective_limit"] = 3
        _repair_bundle(changed, {changed["report"]["inputs"]["oracles"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-LIMIT-DEFAULT-PROBE:OPTB04\.DEFAULT_LIMIT$"):
            validate_model(changed)

    def test_negative_stats_totals_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        probe = changed["oracles"]["cases"]["ST-LIMIT-DEFAULT-PROBE"]
        semantic = next(assertion["expected"]["semantic"] for assertion in probe["assertions"] if assertion["kind"] == "semantic")
        semantic["independent_totals"]["cost"] += 1
        _repair_bundle(changed, {changed["report"]["inputs"]["oracles"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-LIMIT-DEFAULT-PROBE:OPTB04\.STATS_ARITHMETIC$"):
            validate_model(changed)

    def test_negative_stats_phase_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "ST-LIMIT-DEFAULT-PROBE")
        capture = _pointer(changed["owners"]["ST"], row["observation"]["pointer"])
        capture["phase"] = "base"
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-LIMIT-DEFAULT-PROBE:OPTB04\.PHASE_ORDER$"):
            validate_model(changed)

    def test_negative_canonical_export_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["owners"]["ST"]["stats_canonical"]["after"]["U"]["exports"] = []
        owner_path = changed["report"]["owners"]["ST"]["path"]
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {owner_path})
        with self.assertRaisesRegex(ValueError, r"^ST:OPTB04\.PRESERVATION$"):
            validate_model(changed)

    def test_negative_snapshot_mutation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        capture["after_snapshot"]["fixed_files"] = []
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB04\.PRESERVATION$"):
            validate_model(changed)

    def test_negative_alias_declaration_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        declaration = next(record["declaration"] for record in changed["coverage"]["records"] if record["id"].endswith("param:maxCount"))
        declaration["aliases"] = ["x"]
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^SL-alias:OPTB03\.ALIAS$"):
            validate_model(changed)

    def test_negative_repeat_cardinality_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        record = changed["coverage"]["records"][0]
        record["declaration"]["cardinality"] = "many"
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaises(ValueError) as raised:
            validate_model(changed)
        self.assertEqual(str(raised.exception), f"{record['id']}:OPTB03.CARDINALITY")

    def test_negative_archive_member_substitution_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["archive_index"]["members"].pop()
        _repair_bundle(changed, {changed["report"]["archive_index"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ARCHIVE:OPTB05\.ARCHIVE$"):
            validate_model(changed)

    def test_negative_missing_audit_generation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["audit"]["host_generations"]["MO"] = []
        changed["audit"]["checks"]["all_observed_generations_nonrunning"] = False
        audit_path = changed["report"]["independent_audit"]["path"]
        _repair_bundle(changed, {audit_path})
        with self.assertRaisesRegex(ValueError, r"^MO:OPTB05\.AUDIT$"):
            validate_model(changed)

    def test_negative_private_child_disappearance_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["audit"]["private_children"]["SL"] = []
        changed["audit"]["checks"]["all_observed_generations_nonrunning"] = False
        audit_path = changed["report"]["independent_audit"]["path"]
        _repair_bundle(changed, {audit_path})
        with self.assertRaisesRegex(ValueError, r"^SL:OPTB05\.AUDIT$"):
            validate_model(changed)

    def test_negative_atom_status_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        atom = next(atom for record in changed["coverage"]["records"] for variant in record["variants"] for atom in variant["atoms"])
        atom["status"] = "accepted"
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaises(ValueError) as raised:
            validate_model(changed)
        self.assertEqual(str(raised.exception), f"{atom['id']}:OPTB06.ACCEPTANCE")

    def test_negative_archive_privacy_reclassification_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["archive_index"]["privacy"]["private_runtime_and_helpers_excluded"] = False
        _repair_bundle(changed, {changed["report"]["archive_index"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ARCHIVE:OPTB05\.PRIVACY$"):
            validate_model(changed)

    def test_negative_private_archive_ref_fails_before_io(self):
        changed = copy.deepcopy(self.bundle)
        private_path = changed["report"]["private_sources"][0]["path"]
        changed["archive_index"]["archive"]["path"] = private_path
        changed["public_archive"]["path"] = private_path
        _repair_bundle(changed, {changed["report"]["archive_index"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ARCHIVE:OPTB05\.PRIVACY$"):
            validate_model(changed)

    def test_negative_default_boolean_mask_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "ST-C01")
        capture = _pointer(changed["owners"]["ST"], row["observation"]["pointer"])
        capture["complete_argv"].append("--all")
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-C01:OPTB03\.VALUE$"):
            validate_model(changed)


if __name__ == "__main__":
    unittest.main()
