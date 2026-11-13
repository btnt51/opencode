"""Public artifact checks for the M0.29.b option-readonly evidence bundle.

This module deliberately reads only the allowlisted public JSON artifacts and
the indexed public archive. It never follows opaque source references.
"""

from __future__ import annotations

import copy
import base64
import hashlib
import io
import json
import math
import re
import tarfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from readonly_semantics import check_public_semantics


OPERATION = Path("/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/public-bundle-operation-v3.json")
OWNER_KEYS = ("MO", "RE", "SL", "AU", "ST")
PUBLIC_ARCHIVE = "/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-readonly/public-bundle-v1.tar.gz"
FIXTURE_ROOT = "/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/"
BRIEF_PATH = "/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-tester-brief.md"
TESTER_AMENDMENT_PATH = "/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-tester-amendment-v108.md"
SUPPLEMENT_AMENDMENT_PATH = FIXTURE_ROOT + "public-supplement-amendment-v1.json"
PREDECESSOR_OPERATION_PATH = FIXTURE_ROOT + "public-bundle-operation-v2.json"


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


def _load_json_ref(ref: dict, documents: dict, document_bytes: dict) -> dict:
    data = _read_ref(ref)
    documents[ref["path"]] = json.loads(data)
    document_bytes[ref["path"]] = data
    return documents[ref["path"]]


def _pointer(value, pointer: str):
    current = value
    for token in pointer.lstrip("/").split("/") if pointer else ():
        token = token.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def _ref_identity(ref: dict) -> tuple[str, int, str]:
    return (ref["path"], ref["bytes"], ref["sha256"])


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


def _option_values(argv: list[str], option: str, alias: str | None = None) -> list[str | None]:
    found = []
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == option or (alias is not None and token == alias):
            value = None
            if index + 1 < len(argv) and (not argv[index + 1].startswith("-") or re.fullmatch(r"-\d+(?:\.\d+)?", argv[index + 1])):
                value = argv[index + 1]
                index += 1
            found.append(value)
        elif token.startswith(option + "="):
            found.append(token.split("=", 1)[1])
        index += 1
    return found


def _query_multimap(receipt_path: str) -> dict[str, list[str]]:
    result = {}
    for key, value in parse_qsl(urlsplit(receipt_path).query, keep_blank_values=True):
        result.setdefault(key, []).append(value)
    return result


def _year_start_ms(year: int) -> int:
    return int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)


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
        bundle["_document_bytes"][path] = payloads[path]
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
                else:
                    files[item.name] = (item, None)
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as archive:
            for name, (info, data) in files.items():
                if data is None:
                    archive.addfile(info)
                else:
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
        archive_data = output.getvalue()
        archive_ref = archive_index["archive"]
        archive_ref["bytes"] = len(archive_data)
        archive_ref["sha256"] = _sha(archive_data)
        bundle["public_archive_data"] = archive_data

    archive_index_path = bundle["report"]["archive_index"]["path"]
    archive_index_bytes = _canonical_bytes(archive_index)
    bundle["_document_bytes"][archive_index_path] = archive_index_bytes
    _replace_refs(bundle, {archive_index_path: {"path": archive_index_path, "bytes": len(archive_index_bytes), "sha256": _sha(archive_index_bytes)}})
    _replace_refs(operation, {archive_index_path: {"path": archive_index_path, "bytes": len(archive_index_bytes), "sha256": _sha(archive_index_bytes)}})

    _refresh_summary(bundle)
    audit_bytes = _canonical_bytes(bundle["audit"])
    bundle["_document_bytes"][audit_path] = audit_bytes
    _replace_refs(bundle, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})
    _replace_refs(operation, {audit_path: {"path": audit_path, "bytes": len(audit_bytes), "sha256": _sha(audit_bytes)}})

    report_bytes = _canonical_bytes(bundle["report"])
    _replace_refs(bundle, {report_path: {"path": report_path, "bytes": len(report_bytes), "sha256": _sha(report_bytes)}})
    _replace_refs(operation, {report_path: {"path": report_path, "bytes": len(report_bytes), "sha256": _sha(report_bytes)}})
    binding_bytes = _canonical_bytes(bundle["bindings"])
    _replace_refs(operation, {bindings_path: {"path": bindings_path, "bytes": len(binding_bytes), "sha256": _sha(binding_bytes)}})

    for path in (bundle["_supplement_path"], operation["supplement_amendment"]["path"], report_path, bindings_path):
        payload = _canonical_bytes(documents[path])
        bundle["_document_bytes"][path] = payload
        replacement = {"path": path, "bytes": len(payload), "sha256": _sha(payload)}
        _replace_refs(bundle, {path: replacement})
        _replace_refs(operation, {path: replacement})


def _bundle() -> dict:
    operation = json.loads(OPERATION.read_text())
    allowed = set(operation["allowed_public_files"])
    aggregate_ref = operation["unchanged_entry"]
    binding_ref = operation["unchanged_bindings"]
    supplement_ref = operation["supplement"]
    supplement_amendment_ref = operation["supplement_amendment"]
    nonfixture_paths = {str(OPERATION), BRIEF_PATH, TESTER_AMENDMENT_PATH, PREDECESSOR_OPERATION_PATH}
    if (
        operation["schema_version"] != 1
        or operation["task"] != "M0.29.b"
        or operation["contract_version"] != "1.0.8"
        or operation["opaque_never_open"] is not True
        or operation["allowed_public_archive"] != PUBLIC_ARCHIVE
        or aggregate_ref["path"] not in allowed
        or binding_ref["path"] not in allowed
        or supplement_ref["path"] not in allowed
        or supplement_amendment_ref["path"] not in allowed
        or any(not path.startswith(FIXTURE_ROOT) and path not in nonfixture_paths for path in allowed)
    ):
        raise ValueError("INPUT:ALLOWLIST")
    documents = {}
    document_bytes = {}
    aggregate = _load_json_ref(aggregate_ref, documents, document_bytes)
    bindings = _load_json_ref(binding_ref, documents, document_bytes)
    for ref in bindings["public_artifacts"]:
        if ref["path"] not in allowed:
            raise ValueError("INPUT:ALLOWLIST")
        _load_json_ref(ref, documents, document_bytes)

    supplement = _load_json_ref(supplement_ref, documents, document_bytes)
    supplement_amendment = _load_json_ref(supplement_amendment_ref, documents, document_bytes)

    def get_ref(ref):
        if ref["path"] not in allowed:
            raise ValueError("INPUT:ALLOWLIST")
        bound = next((item for item in bindings["public_artifacts"] if item["path"] == ref["path"]), None)
        if bound is not None and (bound["bytes"] != ref["bytes"] or bound["sha256"] != ref["sha256"]):
            raise ValueError("INPUT:REF_BINDING")
        if ref["path"] not in documents:
            _load_json_ref(ref, documents, document_bytes)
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
        "supplement": supplement,
        "supplement_amendment": supplement_amendment,
        "public_archive": public_archive,
        "public_archive_data": archive_data,
        "_documents": documents,
        "_document_bytes": document_bytes,
        "_allowed": allowed,
        "_operation": operation,
        "_report_path": aggregate_ref["path"],
        "_bindings_path": binding_ref["path"],
        "_supplement_path": supplement_ref["path"],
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
    supplement = bundle["supplement"]
    amendment = bundle["supplement_amendment"]
    operation = bundle["_operation"]
    supplement_ref = operation["supplement"]
    amendment_ref = operation["supplement_amendment"]
    require(supplement["schema_version"] == 1 and supplement["task"] == "M0.29.b" and supplement["contract_version"] == "1.0.7", "SUPPLEMENT", "OPTB01.INPUT_REF")
    require(amendment["schema_version"] == 1 and amendment["task"] == "M0.29.b" and amendment["contract_version"] == "1.0.8", "AMENDMENT", "OPTB01.INPUT_REF")
    require(amendment["base_supplement"] == supplement_ref, "AMENDMENT", "OPTB01.INPUT_REF")
    require(supplement["unchanged_inputs"] == [ref for ref in supplement["unchanged_inputs"] if ref["path"] in bundle["_document_bytes"]], "SUPPLEMENT", "OPTB01.INPUT_REF")
    for ref in supplement["unchanged_inputs"]:
        data = bundle["_document_bytes"][ref["path"]]
        require(len(data) == ref["bytes"] and _sha(data) == ref["sha256"], "SUPPLEMENT", "OPTB01.INPUT_REF")
    require(bundle["_document_bytes"][supplement_ref["path"]] and len(bundle["_document_bytes"][supplement_ref["path"]]) == supplement_ref["bytes"] and _sha(bundle["_document_bytes"][supplement_ref["path"]]) == supplement_ref["sha256"], "SUPPLEMENT", "OPTB01.INPUT_REF")
    require(bundle["_document_bytes"][amendment_ref["path"]] and len(bundle["_document_bytes"][amendment_ref["path"]]) == amendment_ref["bytes"] and _sha(bundle["_document_bytes"][amendment_ref["path"]]) == amendment_ref["sha256"], "AMENDMENT", "OPTB01.INPUT_REF")
    tester_amendment = amendment["public_tester_amendment"]
    require(tester_amendment["path"] in bundle["_allowed"], "AMENDMENT", "OPTB01.INPUT_REF")
    tester_amendment_bytes = _read_ref(tester_amendment)
    require(tester_amendment["path"] == TESTER_AMENDMENT_PATH and tester_amendment_bytes, "AMENDMENT", "OPTB01.INPUT_REF")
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
        all_members = archive.getmembers()
        require(all(item.isfile() for item in all_members), "ARCHIVE", "OPTB05.PRIVACY")
        members = {item.name: item for item in all_members}
        indexed = {item["name"]: item for item in bundle["archive_index"]["members"]}
        require(len(members) == len(all_members) and set(members) == set(indexed), "ARCHIVE", "OPTB05.ARCHIVE")
        for name, item in indexed.items():
            require(name.startswith("public/"), "ARCHIVE", "OPTB05.PRIVACY")
            artifact_path = item["artifact"]["path"]
            require(artifact_path in bundle["_allowed"] and artifact_path in bundle["_document_bytes"], "ARCHIVE", "OPTB05.PRIVACY")
            require(name == "public/" + Path(artifact_path).name and ".." not in Path(name).parts, "ARCHIVE", "OPTB05.PRIVACY")
            stream = archive.extractfile(members[name])
            require(stream is not None, "ARCHIVE", "OPTB05.ARCHIVE")
            data = stream.read()
            leaf = bundle["_document_bytes"][artifact_path]
            require(len(data) == item["artifact"]["bytes"] and _sha(data) == item["artifact"]["sha256"] and data == leaf, "ARCHIVE", "OPTB05.ARCHIVE")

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
    _validate_public_supplement(bundle, require, rows_by_id, literal_by_id, oracles)
    semantic_errors = check_public_semantics(bundle)
    if semantic_errors:
        raise ValueError(semantic_errors[0])


def _validate_public_supplement(bundle, require, rows_by_id, literal_by_id, oracles) -> None:
    supplement = bundle["supplement"]
    amendment = bundle["supplement_amendment"]
    owners = bundle["owners"]
    documents = bundle["_documents"]
    operation = bundle["_operation"]
    owner_label = {"MO": "models", "RE": "reload", "SL": "session/list", "AU": "auth/list", "ST": "stats"}
    literal_slice_by_owner = {item["owner"]: item["source_slice"] for item in bundle["literal_slices"]["slices"]}
    capture_by_id = {
        capture["id"]: (key, capture)
        for key, owner in owners.items()
        for capture in owner["captures"]
    }

    require(len(supplement["unchanged_inputs"]) == 6, "SUPPLEMENT", "OPTB01.INPUT_REF")
    for ref in supplement["unchanged_inputs"]:
        data = bundle["_document_bytes"].get(ref["path"])
        require(data is not None and len(data) == ref["bytes"] and _sha(data) == ref["sha256"], "SUPPLEMENT", "OPTB01.INPUT_REF")
    require(supplement["fixed_baselines"] and len(supplement["fixed_baselines"]) == 6, "SUPPLEMENT", "OPTB04.PRESERVATION")
    require(len(supplement["canonical_baselines"]) == 14, "SUPPLEMENT", "OPTB04.PRESERVATION")
    require(len(supplement["supporting_operations"]) == 1581, "SUPPLEMENT", "OPTB05.LIFECYCLE")
    require(len(supplement["process_correlations"]) == 315, "SUPPLEMENT", "OPTB05.AUDIT")
    require(len(supplement["derivations"]) == 320, "SUPPLEMENT", "OPTB05.AUDIT")
    require(len(supplement["request_contracts"]) == 147, "SUPPLEMENT", "OPTB02.SELECTION")
    require(len(supplement["predicate_contracts"]) == 150, "SUPPLEMENT", "OPTB06.ACCEPTANCE")
    require(supplement["missing_facts"] == [], "SUPPLEMENT", "OPTB01.INPUT_REF")
    require(amendment["base_supplement"] == operation["supplement"], "AMENDMENT", "OPTB01.INPUT_REF")
    require(amendment["public_tester_amendment"] == operation["public_tester_amendment"], "AMENDMENT", "OPTB01.INPUT_REF")

    baselines_by_capture = {}
    for baseline in supplement["fixed_baselines"]:
        require(baseline["frozen_before_attempt"] is True, baseline["id"], "OPTB04.PRESERVATION")
        source = baseline["source"]
        require(source.get("opaque") is True and isinstance(source.get("path"), str) and isinstance(source.get("bytes"), int) and isinstance(source.get("sha256"), str), baseline["id"], "OPTB05.PRIVACY")
        expected_files = []
        for file in baseline["files"]:
            require(file["present"] is True and file["type"] == "file", baseline["id"], "OPTB04.PRESERVATION")
            public_base64 = file.get("public_base64")
            require("public_base64" in file and (public_base64 is None or isinstance(public_base64, str)), baseline["id"], "OPTB04.PRESERVATION")
            if public_base64 is not None:
                content = base64.b64decode(public_base64, validate=True)
                require(len(content) == file["bytes"] and _sha(content) == file["sha256"], baseline["id"], "OPTB04.PRESERVATION")
            expected_files.append({key: file[key] for key in ("path", "bytes", "sha256", "mode")})
        expected_files.sort(key=lambda item: item["path"])
        for capture_id in baseline["applies_to_capture_ids"]:
            require(capture_id in capture_by_id and capture_by_id[capture_id][0] == baseline["owner"], baseline["id"], "OPTB04.PRESERVATION")
            baselines_by_capture.setdefault(capture_id, []).append(expected_files)
            capture = capture_by_id[capture_id][1]
            for phase in ("before_snapshot", "after_snapshot"):
                observed = sorted(capture[phase]["fixed_files"], key=lambda item: item["path"])
                require(observed == expected_files, capture_id, "OPTB04.PRESERVATION")
    require(set(baselines_by_capture) == set(capture_by_id) and all(len(items) == 1 for items in baselines_by_capture.values()), "BASELINES", "OPTB04.PRESERVATION")

    canonical_by_id = {item["id"]: item for item in supplement["canonical_baselines"]}
    require(len(canonical_by_id) == 14, "CANONICAL", "OPTB04.PRESERVATION")
    for baseline in supplement["canonical_baselines"]:
        require(baseline["source"].get("opaque") is True, baseline["id"], "OPTB05.PRIVACY")
        require(set(baseline["established_before_capture_ids"]).issubset(capture_by_id), baseline["id"], "OPTB04.PRESERVATION")
        require(set(baseline["preservation_capture_ids"]).issubset(capture_by_id), baseline["id"], "OPTB04.PRESERVATION")
        if baseline["id"].endswith("#registration") or "#registration-" in baseline["id"]:
            for capture_id in baseline["preservation_capture_ids"]:
                capture = capture_by_id[capture_id][1]
                require(capture["before_snapshot"]["registration"] == baseline["data"], capture_id, "OPTB04.PRESERVATION")
                require(capture["after_snapshot"]["registration"] == baseline["data"], capture_id, "OPTB04.PRESERVATION")

    fixed_models = canonical_by_id["MO#catalog"]["data"]["models"]
    reload_models = canonical_by_id["RE#catalog"]["data"]["models"]
    require(fixed_models == bundle["literal_fixtures"]["MO"]["models"], "MO", "OPTB04.PRESERVATION")
    require(reload_models == bundle["literal_fixtures"]["RE"]["models"], "RE", "OPTB04.PRESERVATION")
    for key, models in (("MO", fixed_models), ("RE", reload_models)):
        support = owners[key]["supporting_operations"]
        require(support["canonical_models_before"] == models and support["canonical_models_after"] == models, key, "OPTB04.PRESERVATION")

    session_exports = canonical_by_id["SL#exports"]["data"]
    require(session_exports == {key: value["exports"] for key, value in owners["SL"]["session_canonical"]["after"].items()}, "SL", "OPTB04.PRESERVATION")
    auth_baseline = canonical_by_id["AU#accounts"]["data"]
    require({key: value["projection"] for key, value in auth_baseline.items()} == owners["AU"]["auth_canonical"]["expected_list_projection"], "AU", "OPTB04.PRESERVATION")
    for server, value in auth_baseline.items():
        require(owners["AU"]["auth_canonical"]["provider_digests"][server]["before"] == value["full_provider_descriptor"]["sha256"], "AU", "OPTB04.PRESERVATION")
        require(owners["AU"]["auth_canonical"]["provider_digests"][server]["after"] == value["full_provider_descriptor"]["sha256"], "AU", "OPTB04.PRESERVATION")

    stats_owner = owners["ST"]["stats_canonical"]
    require(canonical_by_id["ST#exports-base"]["data"] == {key: value["exports"] for key, value in stats_owner["before"].items()}, "ST", "OPTB04.PRESERVATION")
    require(canonical_by_id["ST#exports-probe"]["data"] == {key: value["exports"] for key, value in stats_owner["after"].items()}, "ST", "OPTB04.PRESERVATION")
    usage_base = canonical_by_id["ST#usage-inputs-base"]["data"]
    usage_probe = canonical_by_id["ST#usage-inputs-probe"]["data"]
    require(usage_base["calendar"] == stats_owner["calendar"] and usage_base["records"] == stats_owner["base_records"], "ST", "OPTB04.STATS_ARITHMETIC")
    require(usage_probe["calendar"] == stats_owner["calendar"] and usage_probe["records"] == stats_owner["base_records"] + stats_owner["probe_records"], "ST", "OPTB04.STATS_ARITHMETIC")
    require(supplement["phase_contract"]["base_readback"] == stats_owner["probe_setup"]["base_readback"], "ST", "OPTB04.PHASE_ORDER")
    require(supplement["phase_contract"]["added"] == stats_owner["probe_setup"]["added"], "ST", "OPTB04.PHASE_ORDER")
    require(supplement["phase_contract"]["initial_import_refresh"]["path"] == "info.time.updated" and supplement["phase_contract"]["initial_import_refresh"]["allowed"] == "before canonical freeze only", "ST", "OPTB04.PRESERVATION")
    require(supplement["phase_contract"]["after_freeze_allowed_changes"] == [], "ST", "OPTB04.PRESERVATION")

    # Join every retained support operation to the separately bound failed
    # readiness amendment. The retained failed attempt cannot establish the
    # readiness required by later successful captures.
    operations = supplement["supporting_operations"]
    operation_by_id = {item["id"]: item for item in operations}
    overrides = amendment["outcome_policy_overrides"]
    contract = amendment["failed_attempt_contract"]
    override_by_id = {item["operation_id"]: item for item in overrides}
    failed_http = [
        item for item in operations
        if item["owner"] == contract["owner"]
        and item["attempt_id"] == contract["attempt_id"]
        and item["kind"] == "support_http"
        and item["request"]["method"] == contract["request_method"]
        and item["request"]["path"] == contract["request_path"]
    ]
    require(contract["status"] == "failed" and contract["target_executions"] == 0, "MO#models-r1", "OPTB05.LIFECYCLE")
    require(contract["cleanup_required"] is True and contract["ownership_required"] is True, "MO#models-r1", "OPTB05.LIFECYCLE")
    require(contract["successful_readiness_credit"] is False and contract["parameter_credit"] is False, "MO#models-r1", "OPTB05.LIFECYCLE")
    failed_http_ids = {item["id"] for item in failed_http}
    for override in overrides:
        target = _pointer(supplement, override["operation_pointer"])
        require(target["id"] == override["operation_id"], target["id"], "OPTB05.LIFECYCLE")
        require(target["id"] in failed_http_ids and target["attempt_id"] == contract["attempt_id"], target["id"], "OPTB05.AUDIT")
        require((target["response"]["status"] is None and target["response"]["error"] == "transport") or (target["response"]["status"] == 404 and target["response"]["error"] is None), target["id"], "OPTB05.LIFECYCLE")
    require(len(failed_http) == contract["operation_count"] == len(overrides) == 115, "MO#models-r1", "OPTB05.LIFECYCLE")
    require(set(override_by_id) == {item["id"] for item in failed_http}, "MO#models-r1", "OPTB05.LIFECYCLE")
    require(sum(item["response"]["status"] is None and item["response"]["error"] == "transport" for item in failed_http) == contract["status_null_transport_count"] == 28, "MO#models-r1", "OPTB05.LIFECYCLE")
    require(sum(item["response"]["status"] == 404 and item["response"]["error"] is None for item in failed_http) == contract["status404_error_null_count"] == 87, "MO#models-r1", "OPTB05.LIFECYCLE")
    for item in failed_http:
        override = override_by_id[item["id"]]
        require(override["operation_ref"] == operation["supplement"] and override["operation_pointer"] == f"/supporting_operations/{operations.index(item)}", item["id"], "OPTB05.LIFECYCLE")
        require(override["outcome_policy"]["kind"] == "retained_failed_readiness", item["id"], "OPTB05.LIFECYCLE")
        require(override["outcome_policy"]["attempt_ref"] == contract["attempt_ref"] and override["outcome_policy"]["attempt_pointer"] == contract["attempt_pointer"], item["id"], "OPTB05.LIFECYCLE")
        require(override["outcome_policy"]["target_executions"] == 0 and override["outcome_policy"]["readiness_credit"] is False and override["outcome_policy"]["parameter_credit"] is False, item["id"], "OPTB05.LIFECYCLE")

    correlations = supplement["process_correlations"]
    correlation_ids = [item["capture_id"] for item in correlations if item["role"] == "capture"]
    require(len(correlation_ids) == 96 and set(correlation_ids) == set(capture_by_id), "PROCESS", "OPTB05.AUDIT")
    require(all(item["observed_nonrunning"] is True for item in correlations if item["role"] in ("capture", "private_child", "support_server")), "PROCESS", "OPTB05.AUDIT")
    process_by_capture = {item["capture_id"]: item for item in correlations if item["role"] == "capture"}
    for correlation in correlations:
        require(correlation["derivation_id"] in {item["id"] for item in supplement["derivations"]}, correlation["owner"], "OPTB05.AUDIT")
        if correlation["role"] == "capture":
            require(correlation["capture_id"] in capture_by_id and correlation["host"]["pid"] > 0 and correlation["host"]["start_identity"], correlation["capture_id"], "OPTB05.AUDIT")
            require(correlation["namespace"]["start_identity"] == correlation["host"]["start_identity"], correlation["capture_id"], "OPTB05.AUDIT")
            capture = capture_by_id[correlation["capture_id"]][1]
            identity = capture["process_identity"]
            require(identity["host_pid"] == correlation["host"]["pid"] and identity["namespace_pid"] == correlation["namespace"]["pid"] and identity["start_identity"] == correlation["host"]["start_identity"], correlation["capture_id"], "OPTB05.AUDIT")
            require(correlation["first_observed"]["clock"] == correlation["last_observed"]["clock"] == "host_monotonic_seconds" and correlation["first_observed"]["origin"] == correlation["last_observed"]["origin"], correlation["capture_id"], "OPTB05.AUDIT")
            require(correlation["first_observed"]["value"] <= correlation["last_observed"]["value"], correlation["capture_id"], "OPTB05.AUDIT")
        if correlation["role"] == "private_child":
            require(correlation["capture_id"] in process_by_capture and correlation["parent_host"]["pid"] == process_by_capture[correlation["capture_id"]]["host"]["pid"], correlation["capture_id"], "OPTB05.AUDIT")
        if correlation["role"] == "support_server":
            launch = operation_by_id.get(correlation["support_operation_id"])
            require(launch is not None and launch["kind"] == "server_launch" and launch["owner"] == correlation["owner"] and launch["attempt_id"] == correlation["attempt_id"], correlation["owner"], "OPTB05.LIFECYCLE")
            require(launch["namespace_pid"] == correlation["namespace"]["pid"] and (isinstance(launch["server_name"], str) or launch["server_name"] is None), correlation["owner"], "OPTB05.LIFECYCLE")
            require(correlation["host"]["pid"] > 0 and correlation["host"]["start_identity"] and correlation["namespace"]["start_identity"] == correlation["host"]["start_identity"], correlation["owner"], "OPTB05.AUDIT")
            require(launch["started"]["clock"] == correlation["first_observed"]["clock"] == correlation["last_observed"]["clock"] == "host_monotonic_seconds" and launch["started"]["origin"] == correlation["first_observed"]["origin"] == correlation["last_observed"]["origin"], correlation["owner"], "OPTB05.AUDIT")
            require(launch["started"]["value"] <= correlation["first_observed"]["value"] <= correlation["last_observed"]["value"], correlation["owner"], "OPTB04.PHASE_ORDER")
            finishes = [item for item in operations if item["kind"] == "server_finish" and item["owner"] == correlation["owner"] and item["attempt_id"] == correlation["attempt_id"] and item["namespace_pid"] == launch["namespace_pid"]]
            require(len(finishes) == 1 and operations.index(launch) < operations.index(finishes[0]), correlation["owner"], "OPTB04.PHASE_ORDER")
            require(all(item["result"]["exit"] in item["outcome_policy"]["allowed_exit"] and item["result"]["signal"] in item["outcome_policy"]["allowed_signal"] and item["result"]["timed_out"] is False for item in finishes), correlation["owner"], "OPTB05.LIFECYCLE")

    standalone = {
        item["server_name"]: item
        for item in operations
        if item["kind"] == "server_launch" and item["owner"] == "SL" and item["attempt_id"] == "sessions-r1" and item["server_name"] in ("StandaloneSeed", "StandaloneReadback")
    }
    require(set(standalone) == {"StandaloneSeed", "StandaloneReadback"}, "SL#sessions-r1", "OPTB05.LIFECYCLE")
    seed_finish = [item for item in operations if item["kind"] == "server_finish" and item["owner"] == "SL" and item["attempt_id"] == "sessions-r1" and item["namespace_pid"] == standalone["StandaloneSeed"]["namespace_pid"]]
    readback_finish = [item for item in operations if item["kind"] == "server_finish" and item["owner"] == "SL" and item["attempt_id"] == "sessions-r1" and item["namespace_pid"] == standalone["StandaloneReadback"]["namespace_pid"]]
    require(len(seed_finish) == 1 and len(readback_finish) == 1, "SL#sessions-r1", "OPTB05.LIFECYCLE")
    require(operations.index(standalone["StandaloneSeed"]) < operations.index(seed_finish[0]) < operations.index(standalone["StandaloneReadback"]) < operations.index(readback_finish[0]), "SL#sessions-r1", "OPTB04.PHASE_ORDER")

    predicate_contracts = supplement["predicate_contracts"]
    expected_predicate_ids = {
        atom["id"]
        for record in bundle["coverage"]["records"]
        for variant in record["variants"]
        for atom in variant["atoms"]
    } | {item["id"] for item in bundle["coverage"]["cross_constraints"]}
    require({item["id"] for item in predicate_contracts} == expected_predicate_ids, "PREDICATES", "OPTB06.ACCEPTANCE")
    planned_by_id = {row["id"]: row for row in bundle["plan"]["cases"]}
    mask_by_id = {row["id"]: row for row in bundle["mask"]["entries"]}
    reused_by_binding_id = {
        item["actual_reused_observation"]["binding_id"]: (item["id"], item["actual_reused_observation"])
        for item in bundle["mask"]["entries"]
        if item["disposition"] == "accepted_reuse"
    }
    binding_by_id = {item["id"]: item for group in (bundle["reuse_bindings"] + bundle["additional_accepted_uses"]) for item in (group["bindings"] if isinstance(group, dict) and "bindings" in group else [group])}
    binding_locations = {}
    for collection_name in ("reuse_bindings", "additional_accepted_uses"):
        for ref in bundle["report"]["inputs"][collection_name]:
            document = documents[ref["path"]]
            values = document["bindings"] if isinstance(document.get("bindings"), list) else [document]
            for index, item in enumerate(values):
                binding_locations.setdefault(item["id"], []).append((ref, f"/bindings/{index}" if values is not document else ""))
    for predicate in predicate_contracts:
        require(predicate["owner"] in owners and predicate["expected"] is not None and predicate["purpose"], predicate["id"], predicate["guard_id"])
        require(predicate["required_observations"], predicate["id"], predicate["guard_id"])
        for observation in predicate["required_observations"]:
            case_id = observation["planned_case_id"]
            binding_id = observation["accepted_binding_id"]
            require(observation["observation_ref"]["path"] in bundle["_allowed"], predicate["id"], "OPTB05.PRIVACY")
            evidence = _pointer(documents[observation["observation_ref"]["path"]], observation["observation_pointer"])
            require(isinstance(evidence, dict), predicate["id"], predicate["guard_id"])
            if case_id is not None:
                require(case_id in planned_by_id and planned_by_id[case_id]["owner"] == predicate["owner"] and case_id in rows_by_id, predicate["id"], predicate["guard_id"])
                row = rows_by_id[case_id]
                if row["disposition"] == "execute":
                    require(binding_id is None, predicate["id"], predicate["guard_id"])
                    require(observation["observation_ref"] == row["observation"]["artifact"] and observation["observation_pointer"] == row["observation"]["pointer"] and evidence.get("id") == case_id, predicate["id"], predicate["guard_id"])
                    actual_assertions = {item["id"] for item in oracles["cases"][case_id]["assertions"]}
                    require(bool(observation["required_assertion_ids"]) and set(observation["required_assertion_ids"]).issubset(actual_assertions), predicate["id"], predicate["guard_id"])
                else:
                    require(row["disposition"] == "accepted_reuse" and binding_id is not None, predicate["id"], predicate["guard_id"])
                    reused = mask_by_id[case_id]["actual_reused_observation"]
                    require(binding_id == reused["binding_id"] and observation["observation_ref"] == reused["binding"] and observation["observation_pointer"] == reused["pointer"], predicate["id"], "OPTB01.REUSE_SCOPE")
                    binding = binding_by_id[binding_id]
                    require(binding.get("accepted") is True and binding.get("scope") == reused["scope"] and (binding.get("owner") is None or binding["owner"] == owner_label[predicate["owner"]]), predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(case_id in binding.get("eligible_planned_case_ids", [case_id]), predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(evidence == binding and observation["required_assertion_ids"] == [binding_id + "#accepted-purpose"], predicate["id"], "OPTB06.ACCEPTANCE")
                    require((observation["observation_ref"], observation["observation_pointer"]) in binding_locations.get(binding_id, []), predicate["id"], "OPTB01.REUSE_SCOPE")
            else:
                require(binding_id is not None and binding_id in binding_by_id, predicate["id"], "OPTB01.REUSE_SCOPE")
                binding = binding_by_id[binding_id]
                require(binding.get("accepted") is True and observation["required_assertion_ids"] == [binding_id + "#accepted-purpose"], predicate["id"], "OPTB06.ACCEPTANCE")
                require(evidence == binding and (observation["observation_ref"], observation["observation_pointer"]) in binding_locations.get(binding_id, []), predicate["id"], "OPTB01.REUSE_SCOPE")
                if binding_id in reused_by_binding_id:
                    reused_case_id, reused = reused_by_binding_id[binding_id]
                    require(rows_by_id[reused_case_id]["owner"] == predicate["owner"] and observation["observation_ref"] == reused["binding"] and observation["observation_pointer"] == reused["pointer"] and binding.get("scope") == reused["scope"] and (binding.get("owner") is None or binding["owner"] == owner_label[predicate["owner"]]), predicate["id"], "OPTB01.REUSE_SCOPE")
                elif observation["observation_ref"]["path"] == FIXTURE_ROOT + "accepted-refusals.json":
                    refusal_owner = {"MO": ("models", "models"), "RE": ("reload", "reload"), "SL": ("session-list", "session/list"), "ST": ("stats", "stats")}.get(predicate["owner"])
                    require(refusal_owner is not None, predicate["id"], "OPTB01.REUSE_SCOPE")
                    accepted_use = oracles["accepted_use_assertions"][binding_id]
                    accepted_assertion = accepted_use["assertions"][0]
                    expected = accepted_assertion["expected"]
                    required_leaf_fields = {"id", "owner", "scope", "source", "pointer", "result_pointer", "argv", "cwd", "environment", "result", "stream_schema", "accepted"}
                    require(set(binding) >= required_leaf_fields, predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(binding["id"] == binding_id and binding["owner"] == refusal_owner[0] and owner_label[predicate["owner"]] == refusal_owner[1], predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(binding["accepted"] is True and binding["scope"] == expected["original_scope"] and binding["result_pointer"] == binding["pointer"] + "/result", predicate["id"], "OPTB01.REUSE_SCOPE")
                    source = binding["source"]
                    require(set(source) == {"archive", "manifest", "qualification", "qualification_opaque", "baseline_commit", "member", "member_sha256", "member_bytes", "member_policy", "qualification_case_pointer", "qualified_case"}, predicate["id"], "OPTB05.PRIVACY")
                    require(source["qualification_opaque"] is True and source["member_policy"] == "Only this public observation JSON member, never code/private archive members" and isinstance(source["qualification_case_pointer"], str), predicate["id"], "OPTB05.PRIVACY")
                    require(all(isinstance(source[key], dict) and isinstance(source[key].get("path"), str) and isinstance(source[key].get("bytes"), int) and source[key]["bytes"] >= 0 and isinstance(source[key].get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", source[key]["sha256"]) for key in ("archive", "manifest", "qualification")), predicate["id"], "OPTB05.PRIVACY")
                    require(isinstance(source["member"], str) and isinstance(source["member_bytes"], int) and source["member_bytes"] >= 0 and isinstance(source["member_sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", source["member_sha256"]) and isinstance(source["qualified_case"], dict), predicate["id"], "OPTB05.PRIVACY")
                    require(binding["stream_schema"] == accepted_use["stream_schema"] and binding["result"] == expected["original_streams"] and binding["argv"] == expected["original_streams"]["argv"] and binding["cwd"] == expected["original_streams"]["cwd"] and isinstance(binding["environment"], dict), predicate["id"], "OPTB01.REUSE_SCOPE")
                    original = expected["original_streams"]
                    qualified = source["qualified_case"]
                    if binding["stream_schema"] == "literal_utf8_strings":
                        stdout = original["stdout"].encode("utf-8")
                        stderr = original["stderr"].encode("utf-8")
                        stdout_bytes, stdout_sha256 = len(stdout), _sha(stdout)
                        stderr_bytes, stderr_sha256 = len(stderr), _sha(stderr)
                    else:
                        stdout_bytes, stdout_sha256 = original["stdout"]["private_bytes"], original["stdout"]["private_sha256"]
                        stderr_bytes, stderr_sha256 = original["stderr"]["private_bytes"], original["stderr"]["private_sha256"]
                    require(qualified["exit"] == original["exit"] == 1 and qualified["stdout_bytes"] == stdout_bytes and qualified["stdout_sha256"] == stdout_sha256 and qualified["stderr_bytes"] == stderr_bytes and qualified["stderr_sha256"] == stderr_sha256, predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(expected["owner"] == refusal_owner[0] and expected["semantic"] == {"exit": 1, "connection": "owned_bound_nonlistener"} and expected["new_u_execution_claimed"] is False and predicate["purpose"] == "owner-specific refused endpoint" and predicate["expected"]["exit"] == 1 and predicate["expected"]["reason"] == "owned bound nonlistener" and predicate["expected"]["inference"] == "same owner/purpose only", predicate["id"], "OPTB01.REUSE_SCOPE")
                    require(accepted_assertion["id"] == binding_id + "#accepted-purpose" and accepted_assertion["kind"] == "accepted_scope" and accepted_assertion["expected_source"] == observation["observation_ref"] and observation["required_assertion_ids"] == [accepted_assertion["id"]], predicate["id"], "OPTB06.ACCEPTANCE")
                    require(accepted_use["observation"] == {"artifact": observation["observation_ref"], "pointer": observation["observation_pointer"]} and binding_id not in reused_by_binding_id, predicate["id"], "OPTB01.REUSE_SCOPE")
                else:
                    require(binding.get("disposition") == "additional_accepted_use" and binding.get("planned_case_id") is None and binding.get("owner") == owner_label[predicate["owner"]] and binding.get("new_u_execution_claimed") is False, predicate["id"], "OPTB01.REUSE_SCOPE")

    request_contracts = supplement["request_contracts"]
    require(len(request_contracts) == 147 and len({item["id"] for item in request_contracts}) == 147, "REQUESTS", "OPTB02.SELECTION")
    request_pointer_by_case = {}
    case_by_source_pointer = {}
    for request in request_contracts:
        require(request["owner"] in owners and set(request["capture_ids"]).issubset(capture_by_id), request["id"], "OPTB02.SELECTION")
        require(request["selection"] in ("U", "V", "private", "none"), request["id"], "OPTB02.SELECTION")
        case_id = request["id"].rsplit("#request#", 1)[0]
        source_cli_ref = request["source_cli_ref"]
        slice_ref = literal_slice_by_owner[request["owner"]]
        frozen_slice = owners[request["owner"]]["frozen_slice"]
        source_identity = _ref_identity(source_cli_ref)
        require(source_cli_ref.get("opaque") is True and slice_ref.get("opaque") is True and slice_ref.get("root_verified") is True and frozen_slice.get("opaque") is True, request["id"], "OPTB05.PRIVACY")
        require(source_identity == _ref_identity(slice_ref) == _ref_identity(frozen_slice), request["id"], "OPTB01.INPUT_REF")
        require(re.fullmatch(r"/targets/\d+", request["source_cli_pointer"]) is not None and request["capture_ids"] == [case_id] and case_id in literal_by_id and literal_by_id[case_id]["expected_selection"] == request["selection"], request["id"], "OPTB01.VARIANT_MAP")
        require(request_pointer_by_case.setdefault(case_id, request["source_cli_pointer"]) == request["source_cli_pointer"], request["id"], "OPTB01.VARIANT_MAP")
        pointer_key = (request["owner"], source_identity, request["source_cli_pointer"])
        require(case_by_source_pointer.setdefault(pointer_key, case_id) == case_id, request["id"], "OPTB01.VARIANT_MAP")
        environment_ref = request["authentication"]["source_environment_ref"]
        require(environment_ref.get("opaque") is True and _ref_identity(environment_ref) == source_identity, request["id"], "OPTB05.PRIVACY")
        frozen_derivations = [
            item
            for item in supplement["derivations"]
            if item["kind"] == "frozen_input_projection"
            and any(_ref_identity(source["ref"]) == source_identity and source["pointer"] == "/files" for source in item["sources"])
        ]
        require(len(frozen_derivations) == 1, request["id"], "OPTB01.INPUT_REF")
        projected_baselines = [_pointer(supplement, pointer) for pointer in frozen_derivations[0]["output_pointers"]]
        require(bool(projected_baselines) and all(item["owner"] == request["owner"] and item["source"].get("opaque") is True and _ref_identity(item["source"]) == source_identity for item in projected_baselines), request["id"], "OPTB01.INPUT_REF")
        for capture_id in request["capture_ids"]:
            owner, capture = capture_by_id[capture_id]
            require(owner == request["owner"], request["id"], "OPTB02.SELECTION")
            evidence = capture["selection_evidence"]
            receipts = evidence["proxy_receipts"]
            if request["selection"] == "U" and request["evidence_mode"] == "wire_receipts":
                matched = []
                for receipt in receipts:
                    if receipt["method"] != request["method"]:
                        continue
                    parsed = urlsplit(receipt["path"])
                    if parsed.path != request["path"]:
                        continue
                    actual_query = _query_multimap(receipt["path"])
                    expected = request["query_expectation"]
                    if any(actual_query.get(key) != value for key, value in expected["exact"].items()):
                        continue
                    if any(key in actual_query for key in expected.get("absent", [])):
                        continue
                    numeric_ok = all(
                        len(actual_query.get(key, [])) == 1
                        and actual_query[key][0].isdigit()
                        and bounds["min"] <= int(actual_query[key][0]) <= bounds["max"]
                        for key, bounds in expected.get("bounded_numeric", {}).items()
                    )
                    if numeric_ok:
                        matched.append(receipt)
                require(len(matched) == 1, request["id"], "OPTB02.SELECTION")
                receipt = matched[0]
                authentication = request["authentication"]
                require(receipt["status"] == request["expected_status"], request["id"], "OPTB02.SELECTION")
                require(receipt["authorization"]["private_bytes"] == authentication["authorization_bytes"] and receipt["authorization"]["private_sha256"] == authentication["authorization_sha256"], request["id"], "OPTB02.SELECTION")
            elif request["selection"] == "none":
                require(request["path"] == "" and request["method"] == "NONE" and not receipts and not evidence["connections"], request["id"], "OPTB02.SELECTION")
            elif request["selection"] in ("V", "private"):
                require(request["evidence_mode"] != "wire_receipts", request["id"], "OPTB02.SELECTION")
                if request["selection"] == "V":
                    identity = supplement["target_identities"][request["target_identity_ref"]]
                    require(identity["owner"] == owner and identity["selection"] == "V" and any(item["port"] == identity["service_port"] for item in evidence["connections"]), request["id"], "OPTB02.SELECTION")
                if request["selection"] == "private":
                    require(any(item["private_child_stdio"] is True for item in evidence["exec_events"]), request["id"], "OPTB02.SELECTION")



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

    def test_negative_archive_nonfile_member_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        output = io.BytesIO()
        with tarfile.open(fileobj=io.BytesIO(changed["public_archive_data"]), mode="r:gz") as source:
            members = [(member, source.extractfile(member).read()) for member in source.getmembers()]
        with tarfile.open(fileobj=output, mode="w:gz") as target:
            for member, data in members:
                target.addfile(member, io.BytesIO(data))
            directory = tarfile.TarInfo("public/unindexed/")
            directory.type = tarfile.DIRTYPE
            target.addfile(directory)
        changed["public_archive_data"] = output.getvalue()
        changed["archive_index"]["archive"]["bytes"] = len(changed["public_archive_data"])
        changed["archive_index"]["archive"]["sha256"] = _sha(changed["public_archive_data"])
        with self.assertRaisesRegex(ValueError, r"^ARCHIVE:OPTB05\.PRIVACY$"):
            validate_model(changed)

    def test_negative_failed_attempt_readiness_credit_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["supplement_amendment"]["outcome_policy_overrides"][0]["outcome_policy"]["readiness_credit"] = True
        _repair_bundle(changed, {changed["_operation"]["supplement_amendment"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#models-r1#0#op-1:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_failed_attempt_target_credit_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["supplement_amendment"]["outcome_policy_overrides"][0]["outcome_policy"]["target_executions"] = 1
        _repair_bundle(changed, {changed["_operation"]["supplement_amendment"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#models-r1#0#op-1:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_failed_attempt_parameter_credit_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        changed["supplement_amendment"]["outcome_policy_overrides"][0]["outcome_policy"]["parameter_credit"] = True
        _repair_bundle(changed, {changed["_operation"]["supplement_amendment"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#models-r1#0#op-1:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_failed_health_success_relabel_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        first = changed["supplement_amendment"]["outcome_policy_overrides"][0]
        operation = _pointer(changed["supplement"], first["operation_pointer"])
        operation["response"]["status"] = 200
        operation["response"]["error"] = None
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#models-r1#0#op-1:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_failed_policy_transfer_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        operations = changed["supplement"]["supporting_operations"]
        target = next(item for item in operations if item["id"] == "MO#models-r2#0#op-1")
        override = changed["supplement_amendment"]["outcome_policy_overrides"][0]
        override["operation_id"] = target["id"]
        override["operation_pointer"] = f"/supporting_operations/{operations.index(target)}"
        _repair_bundle(changed, {changed["_operation"]["supplement_amendment"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#models-r2#0#op-1:OPTB05\.AUDIT$"):
            validate_model(changed)

    def test_negative_support_server_unrelated_operation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        correlations = changed["supplement"]["process_correlations"]
        correlation = next(item for item in correlations if item["role"] == "support_server" and item["support_operation_id"] == "SL#sessions-r1#0#op-65")
        correlation["support_operation_id"] = "SL#sessions-r1#0#op-325"
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^SL:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_support_server_wrong_generation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        correlation = next(item for item in changed["supplement"]["process_correlations"] if item["role"] == "support_server" and item["support_operation_id"] == "SL#sessions-r1#0#op-65")
        correlation["namespace"]["start_identity"] = "unrelated-generation"
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^SL:OPTB05\.AUDIT$"):
            validate_model(changed)

    def test_negative_standalone_support_server_phase_order_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        operations = changed["supplement"]["supporting_operations"]
        seed_finish = next(item for item in operations if item["id"] == "SL#sessions-r1#0#op-322")
        readback_launch = next(item for item in operations if item["id"] == "SL#sessions-r1#0#op-325")
        seed_index = operations.index(seed_finish)
        readback_index = operations.index(readback_launch)
        operations[seed_index], operations[readback_index] = operations[readback_index], operations[seed_index]
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^SL#sessions-r1:OPTB04\.PHASE_ORDER$"):
            validate_model(changed)

    def test_negative_predicate_observation_retarget_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if item["id"] == "MO#actualproxy401")
        predicate["required_observations"][0]["observation_pointer"] = "/captures/0"
        with self.assertRaisesRegex(ValueError, r"^MO#actualproxy401:OPTB06\.ACCEPTANCE$"):
            validate_model(changed)

    def test_negative_predicate_reuse_binding_mismatch_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if item["id"] == "remaining:cli:auth/list:param:format#variant-1#atom-0")
        predicate["required_observations"][0]["accepted_binding_id"] = "auth-list-conflict"
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-1#atom-0:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_refused_reuse_scope_mutation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "CON-AU-REFUSED")
        reused = next(item for item in changed["mask"]["entries"] if item["id"] == row["id"])["actual_reused_observation"]
        binding = _pointer(changed["_documents"][reused["binding"]["path"]], reused["pointer"])
        binding["scope"] = "all refused authentication behavior"
        _repair_bundle(changed, {reused["binding"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^CON-AU-REFUSED:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_legacy_owner_refusal_scope_mutation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if item["id"] == "MO#refused")
        observation = predicate["required_observations"][0]
        binding = _pointer(changed["_documents"][observation["observation_ref"]["path"]], observation["observation_pointer"])
        binding["scope"] = "models refusal across all endpoints"
        _repair_bundle(changed, {observation["observation_ref"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#refused:OPTB01\.REUSE_SCOPE$"):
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
