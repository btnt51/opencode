"""Public artifact checks for the M0.29.b option-readonly evidence bundle.

This module deliberately reads only the allowlisted public JSON artifacts and
the indexed public archive. It never follows opaque source references.
"""

from __future__ import annotations

import copy
import base64
import binascii
from collections import defaultdict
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


OPERATION = Path("/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/public-bundle-operation-v4.json")
OPERATION_V3_PATH = "/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/public-bundle-operation-v3.json"
OWNER_KEYS = ("MO", "RE", "SL", "AU", "ST")
PUBLIC_ARCHIVE = "/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-readonly/public-bundle-v1.tar.gz"
FIXTURE_ROOT = "/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-option-readonly/"
BRIEF_PATH = "/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-tester-brief.md"
TESTER_AMENDMENT_PATH = "/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-tester-amendment-v108.md"
TESTER_AMENDMENT_V119_PATH = "/home/btnt51/ai/opencode/specs/rust-m0r1-option-readonly-tester-amendment-v119.md"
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

    for path in (bundle["_supplement_path"], operation["supplement_amendment"]["path"], bundle["_input_manifest_path"], report_path, bindings_path):
        payload = _canonical_bytes(documents[path])
        bundle["_document_bytes"][path] = payload
        replacement = {"path": path, "bytes": len(payload), "sha256": _sha(payload)}
        _replace_refs(bundle, {path: replacement})
        _replace_refs(operation, {path: replacement})


def _bundle() -> dict:
    operation_bytes = OPERATION.read_bytes()
    if len(operation_bytes) != 7207 or _sha(operation_bytes) != "e15aa9826ca1e79671e5d518ae7ca89031e6a46774486fef9087193058daf4a5":
        raise ValueError("INPUT:OPERATION")
    operation = json.loads(operation_bytes)
    allowed = set(operation["allowed_public_files"])
    predecessor_ref = operation["predecessor"]
    if predecessor_ref["path"] != OPERATION_V3_PATH or predecessor_ref["path"] not in allowed:
        raise ValueError("INPUT:PREDECESSOR")
    predecessor = _json_ref(predecessor_ref)
    changed_keys = {"contract_version", "predecessor", "allowed_public_files", "decoded_bundle_additions", "public_tester_amendment", "input_manifest_amendment", "qualified_session_default_proof"}
    if predecessor["contract_version"] != "1.0.8" or set(operation) - set(predecessor) != {"input_manifest_amendment", "qualified_session_default_proof"} or any(operation[key] != predecessor[key] for key in set(predecessor) - changed_keys):
        raise ValueError("INPUT:PREDECESSOR")
    if set(allowed) != set(predecessor["allowed_public_files"]) | {str(OPERATION), TESTER_AMENDMENT_V119_PATH, operation["input_manifest_amendment"]["path"], operation["qualified_session_default_proof"]["path"]}:
        raise ValueError("INPUT:PREDECESSOR")
    aggregate_ref = operation["unchanged_entry"]
    binding_ref = operation["unchanged_bindings"]
    supplement_ref = operation["supplement"]
    supplement_amendment_ref = operation["supplement_amendment"]
    input_manifest_ref = operation["input_manifest_amendment"]
    proof_ref = operation["qualified_session_default_proof"]
    nonfixture_paths = {str(OPERATION), BRIEF_PATH, TESTER_AMENDMENT_PATH, TESTER_AMENDMENT_V119_PATH, PREDECESSOR_OPERATION_PATH}
    if (
        operation["schema_version"] != 1
        or operation["task"] != "M0.29.b"
        or operation["contract_version"] != "1.0.19"
        or operation["opaque_never_open"] is not True
        or operation["allowed_public_archive"] != PUBLIC_ARCHIVE
        or aggregate_ref["path"] not in allowed
        or binding_ref["path"] not in allowed
        or supplement_ref["path"] not in allowed
        or supplement_amendment_ref["path"] not in allowed
        or input_manifest_ref["path"] not in allowed
        or proof_ref["path"] not in allowed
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
    input_manifest = get_ref(input_manifest_ref)
    qualified_session_default_proof = get_ref(proof_ref)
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
        "input_manifest_amendment": input_manifest,
        "qualified_session_default_proof": qualified_session_default_proof,
        "public_archive": public_archive,
        "public_archive_data": archive_data,
        "_documents": documents,
        "_document_bytes": document_bytes,
        "_allowed": allowed,
        "_operation": operation,
        "_predecessor_ref": predecessor_ref,
        "_predecessor_operation": predecessor,
        "_report_path": aggregate_ref["path"],
        "_bindings_path": binding_ref["path"],
        "_supplement_path": supplement_ref["path"],
        "_input_manifest_path": input_manifest_ref["path"],
        "_qualified_session_default_proof_path": proof_ref["path"],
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
    predecessor = bundle["_predecessor_operation"]
    predecessor_ref = operation.get("predecessor")
    v4_changed_keys = {"contract_version", "predecessor", "allowed_public_files", "decoded_bundle_additions", "public_tester_amendment", "input_manifest_amendment", "qualified_session_default_proof"}
    require(predecessor_ref == bundle["_predecessor_ref"] and predecessor_ref["path"] == OPERATION_V3_PATH and predecessor_ref["bytes"] == 6132 and predecessor_ref["sha256"] == "c06b9bcb36213addf55291a031ef09c0a4b5653367e6daddb665b16ed738d380" and predecessor["contract_version"] == "1.0.8", "OPERATION", "OPTB01.INPUT_REF")
    require(operation["contract_version"] == "1.0.19" and set(operation) - set(predecessor) == {"input_manifest_amendment", "qualified_session_default_proof"} and all(operation[key] == predecessor[key] for key in set(predecessor) - v4_changed_keys), "OPERATION", "OPTB01.INPUT_REF")
    require(set(operation["allowed_public_files"]) == set(predecessor["allowed_public_files"]) | {str(OPERATION), TESTER_AMENDMENT_V119_PATH, operation["input_manifest_amendment"]["path"], operation["qualified_session_default_proof"]["path"]}, "OPERATION", "OPTB01.INPUT_REF")
    require(operation["public_tester_amendment"] == {"path": TESTER_AMENDMENT_V119_PATH, "bytes": 2584, "sha256": "29cd04e439cbad7224a127736e93673264f0b1b422ce9df0f67c9f842277acd5"} and predecessor["public_tester_amendment"] == {"path": TESTER_AMENDMENT_PATH, "bytes": 1396, "sha256": "52fb9f7d6ba4254e1e00e3176867b48a2d1bf4e2edff8826f1ed894aa6097e81"}, "OPERATION", "OPTB01.INPUT_REF")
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
    manifest = bundle["input_manifest_amendment"]
    proof = bundle["qualified_session_default_proof"]
    require(operation["decoded_bundle_additions"] == {"supplement": "public-supplement-v1.json", "supplement_amendment": "public-supplement-amendment-v1.json", "qualified_session_default_proof": "qualified-session-default-proof-v1.json", "input_manifest_amendment": "public-input-amendment-v1.json"}, "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    require(manifest["schema_version"] == 1 and manifest["task"] == "M0.29.b" and manifest["contract_version"] == "1.0.19" and manifest["predecessor_operation"] == operation["predecessor"], "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    require(manifest["unchanged_bindings"] == operation["unchanged_bindings"] and manifest["unchanged_supplement"] == operation["supplement"], "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    require(manifest["artifacts"]["qualified_session_default_proof"] == operation["qualified_session_default_proof"], "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    require(manifest["new_application_executions"] == 0, "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    public_v119_brief = operation["public_tester_amendment"]
    require(public_v119_brief == {"path": TESTER_AMENDMENT_V119_PATH, "bytes": 2584, "sha256": "29cd04e439cbad7224a127736e93673264f0b1b422ce9df0f67c9f842277acd5"} and public_v119_brief["path"] in bundle["_allowed"] and len(_read_ref(public_v119_brief)) == public_v119_brief["bytes"], "INPUT_MANIFEST", "OPTB01.INPUT_REF")
    qualified_binding = manifest["qualified_binding"]
    additional_ref = next(ref for ref in report["inputs"]["additional_accepted_uses"] if ref["path"] == qualified_binding["artifact"]["path"])
    require(qualified_binding["artifact"] == additional_ref and qualified_binding["artifact"]["path"] == FIXTURE_ROOT + "additional-accepted-uses-v1.json" and qualified_binding["pointer"] == "/bindings/0" and qualified_binding["id"] == "additional-session-format-omitted" and proof["binding_id"] == qualified_binding["id"], "INPUT_MANIFEST", "OPTB01.VARIANT_MAP")
    require(proof["schema_version"] == 1 and proof["task"] == "M0.29.b" and proof["contract_version"] == "1.0.19", "SESSION_DEFAULT_PROOF", "OPTB01.INPUT_REF")

    def validate_historical_session_default():
        proof_source = proof["source"]
        normative_source = manifest["normative_source"]
        for key in ("archive", "qualification"):
            expected_source = normative_source[key]
            actual_source = proof_source[key]
            require(expected_source["opaque"] is True and {name: actual_source[name] for name in ("path", "bytes", "sha256")} == {name: expected_source[name] for name in ("path", "bytes", "sha256")}, "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        expected_member = normative_source["member"]
        actual_member = proof_source["member"]
        require(expected_member["opaque"] is True and {name: actual_member[name] for name in ("name", "bytes", "sha256")} == {name: expected_member[name] for name in ("name", "bytes", "sha256")}, "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        expected_pointers = {
            "inventory": "/session_list/http/110",
            "inventory_body": "/session_list/http/110/body_bytes_base64",
            "reference": "/session_list/sessions/reference",
            "explicit_101": "/session_list/steps/14/result",
            "explicit_stdout": "/session_list/steps/14/result/stdout",
            "omitted": "/session_list/steps/11/result",
            "omitted_stdout": "/session_list/steps/11/result/stdout",
        }
        require(proof_source["baseline_commit"] == normative_source["baseline_commit"] and proof_source["pointers"] == normative_source["pointers"] == expected_pointers, "SESSION_DEFAULT_PROOF", "OPTB01.VARIANT_MAP")

        inventory = proof.get("inventory")
        inventory_fields = {"method", "path", "query", "status", "body", "body_base64", "selected_project_id", "ordered_session_ids", "count"}
        require(isinstance(inventory, dict) and inventory_fields.issubset(inventory), "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        expected_observations = manifest["expected_observations"]
        selected_project_id = expected_observations["selected_project_id"]
        query = {"project": [selected_project_id], "parentID": ["null"], "order": ["desc"], "limit": ["101"]}
        query_observation = inventory.get("query")
        require(inventory.get("method") == "GET" and inventory.get("path") == "/api/session" and isinstance(query_observation, dict) and query_observation == query and all(isinstance(values, list) and len(values) == 1 for values in query_observation.values()) and inventory.get("status") == 200 and inventory.get("selected_project_id") == selected_project_id, "SESSION_DEFAULT_PROOF", "OPTB02.CONNECTION_STATUS")
        inventory_descriptor = inventory["body"]
        require(isinstance(inventory_descriptor, dict) and set(inventory_descriptor) == {"bytes", "sha256"} and isinstance(inventory_descriptor["bytes"], int) and isinstance(inventory_descriptor["sha256"], str) and isinstance(inventory["body_base64"], str), "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        try:
            inventory_bytes = base64.b64decode(inventory["body_base64"], validate=True)
        except (ValueError, binascii.Error):
            require(False, "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
            inventory_bytes = b""
        expected_inventory_descriptor = expected_observations["inventory_body"]
        require(len(inventory_bytes) == inventory_descriptor["bytes"] == expected_inventory_descriptor["bytes"] and _sha(inventory_bytes) == inventory_descriptor["sha256"] == expected_inventory_descriptor["sha256"], "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        try:
            inventory_document = json.loads(inventory_bytes)
        except (UnicodeDecodeError, json.JSONDecodeError):
            require(False, "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
            inventory_document = {}
        inventory_rows = inventory_document.get("data") if isinstance(inventory_document, dict) else None
        require(isinstance(inventory_rows, list) and len(inventory_rows) == 101 and all(isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("projectID"), str) for row in inventory_rows), "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        inventory_ids = [row["id"] for row in inventory_rows]
        require(len(inventory_ids) == len(set(inventory_ids)) == 101 and all(row["projectID"] == selected_project_id for row in inventory_rows), "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        require(inventory["count"] == len(inventory_ids) and inventory["ordered_session_ids"] == inventory_ids, "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")

        explicit = proof["explicit_101"]
        explicit_bytes = explicit["stdout_text"].encode("utf-8")
        explicit_descriptor = explicit["stdout"]
        expected_explicit_descriptor = expected_observations["explicit_stdout"]
        explicit_result = explicit["result"]
        require(len(explicit_bytes) == explicit_descriptor["bytes"] == expected_explicit_descriptor["bytes"] and _sha(explicit_bytes) == explicit_descriptor["sha256"] == expected_explicit_descriptor["sha256"], "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        explicit_ids = [line.split("\t", 1)[0] for line in explicit["stdout_text"].splitlines() if "\t" in line]
        require(explicit["argv_suffix"] == ["session", "list", "--max-count", "101"] and explicit["cwd"] == proof["omitted"]["cwd"], "SESSION_DEFAULT_PROOF", "OPTB02.ARGV_ENV")
        require(explicit_result["process_started"] is True and explicit_result["exit"] == 0 and explicit_result["signal"] is None and explicit_result["timed_out"] is False and explicit_result["reaped"] is True and isinstance(explicit_result["elapsed_seconds"], (int, float)) and not isinstance(explicit_result["elapsed_seconds"], bool) and math.isfinite(explicit_result["elapsed_seconds"]) and explicit_result["elapsed_seconds"] >= 0, "SESSION_DEFAULT_PROOF", "OPTB05.LIFECYCLE")
        require(len(explicit_ids) == len(explicit["stdout_text"].splitlines()) == 101 and len(set(explicit_ids)) == 101 and explicit_ids == inventory_ids == explicit["ordered_row_ids"], "SESSION_DEFAULT_PROOF", "OPTB04.SESSION_RESULT")

        omitted = proof["omitted"]
        binding_ref = qualified_binding
        require(omitted["binding"] == binding_ref, "SESSION_DEFAULT_PROOF", "OPTB01.VARIANT_MAP")
        binding_document = bundle["_documents"][binding_ref["artifact"]["path"]]
        binding = _pointer(binding_document, binding_ref["pointer"])
        omitted_result = omitted["result"]
        binding_result = binding["result"]
        original_argv = binding["original"]["argv"]
        require(binding["id"] == binding_ref["id"] == omitted["binding"]["id"] and original_argv[-2:] == omitted["argv_suffix"] == ["session", "list"] and not any(token == "--format" or token.startswith("--format=") or token == "--max-count" or token.startswith("--max-count=") for token in original_argv), "SESSION_DEFAULT_PROOF", "OPTB01.REUSE_SCOPE")
        require(binding["original"]["cwd"] == omitted["cwd"] == explicit["cwd"] and binding["independent_expected"]["format"] == "table" and binding["independent_expected"]["rows"] == 100 and binding["independent_expected"]["default_max_count"] == 100, "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        lifecycle_keys = ("process_started", "exit", "signal", "timed_out", "reaped", "elapsed_seconds", "completed_monotonic", "completed_at_utc")
        require(all(omitted_result[key] == binding_result[key] for key in lifecycle_keys) and omitted_result["process_started"] is True and omitted_result["exit"] == 0 and omitted_result["signal"] is None and omitted_result["timed_out"] is False and omitted_result["reaped"] is True and isinstance(omitted_result["elapsed_seconds"], (int, float)) and not isinstance(omitted_result["elapsed_seconds"], bool) and math.isfinite(omitted_result["elapsed_seconds"]) and omitted_result["elapsed_seconds"] >= 0, "SESSION_DEFAULT_PROOF", "OPTB05.LIFECYCLE")
        omitted_stdout = binding_result["stdout"]
        omitted_bytes = omitted_stdout.encode("utf-8")
        omitted_descriptor = omitted["stdout"]
        expected_omitted_descriptor = expected_observations["omitted_stdout"]
        require(len(omitted_bytes) == omitted_descriptor["bytes"] == expected_omitted_descriptor["bytes"] and _sha(omitted_bytes) == omitted_descriptor["sha256"] == expected_omitted_descriptor["sha256"], "SESSION_DEFAULT_PROOF", "OPTB05.PRIVACY")
        omitted_ids = [line.split("\t", 1)[0] for line in omitted_stdout.splitlines() if "\t" in line]
        require(len(omitted_ids) == len(omitted_stdout.splitlines()) == 100 and len(set(omitted_ids)) == 100 and omitted_ids == inventory_ids[:100] == omitted["ordered_row_ids"], "SESSION_DEFAULT_PROOF", "OPTB04.SESSION_RESULT")
        require(omitted_result["exit"] == 0 and omitted["argv_suffix"] == ["session", "list"] and proof["verification"]["observed_eligible_inventory_count"] == len(inventory_ids), "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        verification = proof["verification"]
        require(verification["source_bytes_verified"] is True and verification["inventory_equals_reference"] is True and verification["explicit_ids_equal_inventory"] is True and verification["omitted_ids_equal_first_100"] is True and verification["omitted_result_equals_existing_binding"] is True, "SESSION_DEFAULT_PROOF", "OPTB06.ACCEPTANCE")
        return len(inventory_ids)

    historical_session_eligible_count = validate_historical_session_default()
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
    predicate_by_id = {item["id"]: item for item in bundle["supplement"]["predicate_contracts"]}

    def validate_predicate_evidence(predicate_id, evidence):
        predicate = predicate_by_id.get(predicate_id)
        require(predicate is not None, predicate_id, "OPTB06.ACCEPTANCE")
        evidence_case_id = evidence["planned_case_id"]
        evidence_row = rows_by_id.get(evidence_case_id) if evidence_case_id is not None else None
        reused_binding_id = None
        if evidence_row is not None and evidence_row["disposition"] == "accepted_reuse":
            reused_binding_id = mask_by_id[evidence_case_id]["actual_reused_observation"]["binding_id"]
        matches = [
            observation
            for observation in predicate["required_observations"]
            if (
                observation["planned_case_id"] == evidence_case_id
                or (
                    reused_binding_id is not None
                    and observation["planned_case_id"] is None
                    and observation["accepted_binding_id"] == reused_binding_id
                )
            )
            and observation["observation_ref"] == evidence["observation"]["artifact"]
            and observation["observation_pointer"] == evidence["observation"]["pointer"]
        ]
        require(len(matches) == 1, predicate_id, "OPTB01.VARIANT_MAP")
        observation = matches[0]
        require(evidence["assertion_ids"] == observation["required_assertion_ids"], predicate_id, "OPTB06.ACCEPTANCE")
        if evidence_case_id is not None:
            require(evidence_case_id in plan_by_id and plan_by_id[evidence_case_id]["owner"] == predicate["owner"], predicate_id, "OPTB01.VARIANT_MAP")
            row = evidence_row
            require(row is not None and evidence["disposition"] == row["disposition"], predicate_id, "OPTB01.VARIANT_MAP")
            if row["disposition"] == "accepted_reuse":
                require(
                    (
                        observation["planned_case_id"] == evidence_case_id
                        and observation["accepted_binding_id"] == reused_binding_id
                    )
                    or (
                        observation["planned_case_id"] is None
                        and observation["accepted_binding_id"] == reused_binding_id
                    ),
                    predicate_id,
                    "OPTB01.REUSE_SCOPE",
                )
            else:
                require(observation["accepted_binding_id"] is None, predicate_id, "OPTB01.VARIANT_MAP")
        else:
            require(evidence["disposition"] == "additional_accepted_use" and observation["accepted_binding_id"] is not None, predicate_id, "OPTB01.REUSE_SCOPE")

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
                repeated_flags = [flag for flag in ("--max-count", "--days", "--year", "--limit") if literal_by_id[row_id]["complete_argv"].count(flag) == 2]
                require(len(repeated_flags) == 1, row_id, "OPTB03.CARDINALITY")
                repeated = repeated_flags[0]
                require(sum(argv.count(flag) for flag in ("--max-count", "--days", "--year", "--limit")) == 2 and argv.count(repeated) == 2 and _option_values(argv, repeated) == _option_values(literal_by_id[row_id]["complete_argv"], repeated), row_id, "OPTB03.CARDINALITY")
            require(capture["result"]["exit"] == expected["exit"], row_id, "OPTB03.VALUE")
            require(capture["result"]["process_started"] is True, row_id, "OPTB05.LIFECYCLE")
            require(capture["result"]["signal"] is None and capture["result"]["timed_out"] is False and capture["result"]["reaped"] is True, row_id, "OPTB05.LIFECYCLE")
            duration = capture["result"]["elapsed_seconds"]
            require(isinstance(duration, (int, float)) and not isinstance(duration, bool) and math.isfinite(duration) and duration >= 0, row_id, "OPTB05.CLOCK")
            require(duration <= (90 if literal_by_id[row_id]["expected_selection"] == "private" else 30), row_id, "OPTB05.CLOCK")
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
                    validate_predicate_evidence(atom["id"], evidence)
                    case_id = evidence["planned_case_id"]
                    require(evidence["disposition"] in ("execute", "accepted_reuse", "additional_accepted_use"), atom["id"], "OPTB01.REUSE_SCOPE")
                    if case_id is not None:
                        require(case_id in rows_by_id, atom["id"], "OPTB01.PLAN_MASK")
                        require(evidence["disposition"] == rows_by_id[case_id]["disposition"], atom["id"], "OPTB01.REUSE_SCOPE")
                    assertion_ids = {item["id"] for item in oracles["cases"].get(case_id, {}).get("assertions", [])} if case_id is not None else set()
                    assertion_ids.update(item["id"] for item in oracles["accepted_use_assertions"].values() for item in item["assertions"])
                    require(set(evidence["assertion_ids"]).issubset(assertion_ids), atom["id"], "OPTB06.ACCEPTANCE")
                    require(bool(evidence["assertion_ids"]), atom["id"], "OPTB06.ACCEPTANCE")

    for constraint in coverage["cross_constraints"]:
        require(constraint["id"] in predicate_by_id, constraint["id"], "OPTB06.ACCEPTANCE")
        for evidence in constraint["evidence"]:
            validate_predicate_evidence(constraint["id"], evidence)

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
    _validate_public_supplement(bundle, require, rows_by_id, literal_by_id, oracles, historical_session_eligible_count)
    semantic_errors = check_public_semantics(bundle)
    if semantic_errors:
        raise ValueError(semantic_errors[0])


def _validate_public_supplement(bundle, require, rows_by_id, literal_by_id, oracles, historical_session_eligible_count) -> None:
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
    require(amendment["public_tester_amendment"] == bundle["_predecessor_operation"]["public_tester_amendment"] == {"path": TESTER_AMENDMENT_PATH, "bytes": 1396, "sha256": "52fb9f7d6ba4254e1e00e3176867b48a2d1bf4e2edff8826f1ed894aa6097e81"}, "AMENDMENT", "OPTB01.INPUT_REF")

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
    phase_import = supplement["phase_contract"]["probe_import_completed"]
    base_after = [capture_by_id[case_id][1]["after_snapshot"]["at"] for case_id in supplement["phase_contract"]["base_capture_ids"]]
    probe_before = [capture_by_id[case_id][1]["before_snapshot"]["at"] for case_id in supplement["phase_contract"]["probe_capture_ids"]]
    phase_values = base_after + [phase_import["value"]] + probe_before
    require(phase_import["clock"] == "host_monotonic_seconds" and phase_import["origin"] == "host boot monotonic clock" and all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 for value in phase_values), "ST", "OPTB04.PHASE_ORDER")
    require(bool(base_after) and bool(probe_before) and max(base_after) <= phase_import["value"] <= min(probe_before), "ST", "OPTB04.PHASE_ORDER")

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
            require(correlation["capture_id"] in process_by_capture and correlation["capture_id"] in capture_by_id, correlation["capture_id"], "OPTB02.SELECTION")
            capture_correlation = process_by_capture[correlation["capture_id"]]
            capture = capture_by_id[correlation["capture_id"]][1]
            private_events = [item for item in capture["selection_evidence"]["exec_events"] if item["private_child_stdio"] is True]
            require(len(private_events) == 1 and private_events[0]["namespace_pid"] == correlation["namespace"]["pid"], correlation["capture_id"], "OPTB02.SELECTION")
            require(correlation["owner"] == capture_correlation["owner"] and correlation["attempt_id"] == capture_correlation["attempt_id"] and correlation["host"]["pid"] > 0 and correlation["namespace"]["pid"] > 0, correlation["capture_id"], "OPTB02.SELECTION")
            require(correlation["host"]["start_identity"] == correlation["namespace"]["start_identity"] and correlation["parent_host"]["pid"] == capture_correlation["host"]["pid"] and correlation["parent_host"]["start_identity"] == capture_correlation["host"]["start_identity"], correlation["capture_id"], "OPTB02.SELECTION")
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

    for capture_id, (owner, capture) in capture_by_id.items():
        if literal_by_id[capture_id]["expected_selection"] != "private":
            continue
        private_events = [item for item in capture["selection_evidence"]["exec_events"] if item["private_child_stdio"] is True]
        private_children = [item for item in correlations if item["role"] == "private_child" and item["capture_id"] == capture_id]
        require(len(private_events) == 1 and len(private_children) == 1 and private_events[0]["namespace_pid"] == private_children[0]["namespace"]["pid"], capture_id, "OPTB02.SELECTION")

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

    operation_index = {item["id"]: index for index, item in enumerate(operations)}
    support_correlations = {item["support_operation_id"]: item for item in correlations if item["role"] == "support_server"}
    episodes = {}
    http_episodes = defaultdict(list)
    for launch in (item for item in operations if item["kind"] == "server_launch"):
        correlation = support_correlations.get(launch["id"])
        require(correlation is not None, launch["id"], "OPTB05.AUDIT")
        if "--port" in launch["complete_argv"]:
            port = int(launch["complete_argv"][launch["complete_argv"].index("--port") + 1])
        else:
            identity = supplement["target_identities"].get(launch["owner"] + "#V")
            require(launch["server_name"] == "V" and identity is not None, launch["id"], "OPTB05.LIFECYCLE")
            port = identity["service_port"]
        finish = [item for item in operations if item["kind"] == "server_finish" and item["owner"] == launch["owner"] and item["attempt_id"] == launch["attempt_id"] and item["namespace_pid"] == launch["namespace_pid"]]
        require(len(finish) == 1 and operation_index[launch["id"]] < operation_index[finish[0]["id"]], launch["id"], "OPTB05.LIFECYCLE")
        first_index, last_index = operation_index[launch["id"]], operation_index[finish[0]["id"]]
        episode_http = [
            (index, item)
            for index, item in enumerate(operations)
            if first_index < index < last_index
            and item["kind"] == "support_http"
            and item["owner"] == launch["owner"]
            and item["attempt_id"] == launch["attempt_id"]
            and urlsplit(item["request"]["origin"]).port == port
        ]
        for _, item in episode_http:
            http_episodes[item["id"]].append(launch["id"])
        valid_ready = [(index, item) for index, item in episode_http if item["request"]["method"] == "GET" and item["request"]["path"] == "/api/info" and item["response"]["status"] == 200 and item["response"]["error"] is None]
        readiness_policies = [item for _, item in episode_http if item["outcome_policy"]["kind"] == "bounded startup readiness" and item["outcome_policy"]["must_reach_200_before_target"] is True]
        ready = min(valid_ready, key=lambda item: item[0]) if valid_ready else None
        if readiness_policies:
            require(ready is not None, launch["id"], "OPTB05.LIFECYCLE")
            first_ready_index = ready[0]
            setup_indexes = [index for index, item in episode_http if item["outcome_policy"]["kind"] == "fixture setup/readback"]
            require(not setup_indexes or first_ready_index < min(setup_indexes), launch["id"], "OPTB05.LIFECYCLE")
            require(ready[1]["completed"]["clock"] == "host_monotonic_seconds" and ready[1]["completed"]["origin"] == correlation["first_observed"]["origin"] and ready[1]["completed"]["value"] <= correlation["last_observed"]["value"], launch["id"], "OPTB05.AUDIT")
        for index, item in episode_http:
            if item["id"] in override_by_id:
                continue
            policy = item["outcome_policy"]
            status = item["response"]["status"]
            if status is None:
                require(item["response"]["error"] == "transport" and policy["transport_failure_allowed_only_before_readiness"] is True and ready is not None and index < ready[0], item["id"], "OPTB05.LIFECYCLE")
            else:
                require(status in policy["allowed_status"] and item["response"]["error"] is None, item["id"], "OPTB05.LIFECYCLE")
            if status == 503:
                require(policy["kind"] == "bounded startup readiness" and ready is not None and index < ready[0], item["id"], "OPTB05.LIFECYCLE")
        episodes[launch["id"]] = {"launch": launch, "correlation": correlation, "port": port, "ready": ready}
    require(all(len(matches) == 1 for matches in http_episodes.values()) and {item["id"] for item in operations if item["kind"] == "support_http"} == set(http_episodes), "SUPPORT_HTTP", "OPTB05.AUDIT")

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

    def retained_argv(binding):
        if "argv" in binding:
            return binding["argv"]
        if isinstance(binding.get("original"), dict):
            if "argv" in binding["original"]:
                return binding["original"]["argv"]
            if "argv_suffix" in binding["original"]:
                return binding["original"]["argv_suffix"]
        return binding.get("result", {}).get("argv", [])

    def scalar(value):
        if value is None or value == "":
            return value
        try:
            return int(value)
        except (TypeError, ValueError):
            try:
                return float(value)
            except (TypeError, ValueError):
                return value

    def cli_flag(param):
        return "--" + re.sub(r"(?<!^)([A-Z])", r"-\1", param).lower()

    parser_reuse_contracts = {
        "session-zero-max": {
            "owner": "session/list",
            "owner_key": "SL",
            "case_id": "SL-N-maxCount-zero",
            "flag": "--max-count",
            "candidate": 0,
            "domain": "positive integer",
            "argv_suffix": ["session", "list", "--max-count", "0"],
            "qualification": {"path": "/home/btnt51/ai/opencode/specs/rust-m0l-phase2-qualification.json", "bytes": 191550, "sha256": "42faa1c59fbae919054b66949990241667803160755b53bc4e92733a394e8483"},
            "pointer": "/capture_observation/cases/18",
        },
        "stats-zero-limit": {
            "owner": "stats",
            "owner_key": "ST",
            "case_id": "ST-N-limit-zero",
            "flag": "--limit",
            "candidate": 0,
            "domain": "positive integer",
            "argv_suffix": ["stats", "--limit", "0"],
            "qualification": {"path": "/home/btnt51/ai/opencode/specs/rust-m0l-phase2-qualification.json", "bytes": 191550, "sha256": "42faa1c59fbae919054b66949990241667803160755b53bc4e92733a394e8483"},
            "pointer": "/capture_observation/cases/14",
        },
        "stats-inline-negative-days": {
            "owner": "stats",
            "owner_key": "ST",
            "case_id": "ST-N-days-negative",
            "flag": "--days",
            "candidate": -1,
            "domain": "nonnegative integer",
            "argv_suffix": ["stats", "--days=-1"],
            "qualification": {"path": "/home/btnt51/ai/opencode/specs/rust-m0r1-cli-qualification.json", "bytes": 663651, "sha256": "4b0551bd7942ad31b116fe4cf94fce448ea2f307400e4ea182935befa777fd8d"},
            "pointer": "/capture_observation/cases/52",
        },
    }

    for binding_id, contract in parser_reuse_contracts.items():
        binding = binding_by_id[binding_id]
        accepted_assertions = oracles["accepted_use_assertions"][binding_id]["assertions"]
        require(len(accepted_assertions) == 1 and accepted_assertions[0]["id"] == binding_id + "#accepted-purpose" and accepted_assertions[0]["kind"] == "accepted_scope", binding_id, "OPTB01.REUSE_SCOPE")
        accepted_expected = accepted_assertions[0]["expected"]
        source = binding["source"]
        result = binding["result"]
        row_id, reused = reused_by_binding_id[binding_id]
        require(set(binding) == {"id", "accepted", "eligible_planned_case_ids", "original", "result", "scope", "source"} and "owner" not in binding, binding_id, "OPTB01.REUSE_SCOPE")
        require(binding["accepted"] is True and binding["scope"] == accepted_expected["original_scope"] and binding["eligible_planned_case_ids"] == [contract["case_id"]] and row_id == contract["case_id"] and reused["binding_id"] == binding_id, binding_id, "OPTB01.REUSE_SCOPE")
        require(planned_by_id[row_id]["owner"] == rows_by_id[row_id]["owner"] == mask_by_id[row_id]["owner"] == contract["owner_key"] and owner_label[contract["owner_key"]] == contract["owner"], binding_id, "OPTB01.REUSE_SCOPE")
        require(binding["original"]["argv_suffix"] == contract["argv_suffix"] and retained_argv(binding) == contract["argv_suffix"], binding_id, "OPTB01.REUSE_SCOPE")
        require(accepted_expected["owner"] is None and accepted_expected["new_u_execution_claimed"] is False and accepted_expected["semantic"].get("exit") == 1 and accepted_expected["semantic"].get("domain") == contract["domain"] and accepted_expected["semantic"].get({"--max-count": "max_count", "--limit": "limit", "--days": "days"}[contract["flag"]]) == contract["candidate"], binding_id, "OPTB01.REUSE_SCOPE")
        require(set(source) == {"qualification", "qualification_opaque", "pointer", "baseline_commit"} and source["qualification"] == contract["qualification"] and source["qualification_opaque"] is True and source["pointer"] == contract["pointer"] and source["baseline_commit"] == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", binding_id, "OPTB01.REUSE_SCOPE")
        original_streams = accepted_expected["original_streams"]
        require(result["exit"] == original_streams["exit"] == 1 and result["signal"] == original_streams["signal"] is None and result["timed_out"] == original_streams["timed_out"] is False and result["stdout"] == original_streams["stdout"] and result["stderr"] == original_streams["stderr"], binding_id, "OPTB01.REUSE_SCOPE")

    qualified_stats_use_contracts = {
        "additional-stats-project-dot-year": {
            "case": "STATS-YEAR_PROJECT",
            "case_name": "YEAR_PROJECT",
            "pointer": "/stats/operations/68",
            "argv_suffix": ["stats", "--server", "http://127.0.0.1:58857", "--year", "2025", "--project", ".", "--json"],
            "project": ".",
            "year": "2025",
            "selection": "previous_A",
            "stdout_bytes": 995,
            "stdout_sha256": "bb95a575c6fd0348e1742ac10a13cc77121b274441148a54fd67991ea23ccb08",
        },
        "additional-stats-project-id": {
            "case": "STATS-ALL_PROJECT",
            "case_name": "ALL_PROJECT",
            "pointer": "/stats/operations/81",
            "argv_suffix": ["stats", "--server", "http://127.0.0.1:58857", "--all", "--project", "3c865f14aa09234e095fe8831009454c048c52ea", "--json"],
            "project": "3c865f14aa09234e095fe8831009454c048c52ea",
            "year": None,
            "selection": "all_A",
            "stdout_bytes": 2005,
            "stdout_sha256": "47efacea6367957ced7996c6ed30ca7e062da065a24e83570f8da43f4cc9a35f",
        },
    }
    for binding_id, contract in qualified_stats_use_contracts.items():
        binding = binding_by_id[binding_id]
        expected = oracles["accepted_use_assertions"][binding_id]["assertions"][0]["expected"]
        source = binding["source"]
        result = binding["result"]
        original_argv = binding["original"]["argv"]
        command_index = original_argv.index("stats")
        qualified_case = source["qualified_case"]
        independent = binding["independent_expected"]
        semantic = expected["semantic"]
        shared_semantic_fields = {"selection", "metrics", "calendar", "project_literal", "year_literal", "source_recipe"}
        require(binding["owner"] == "stats" and binding["accepted"] is True and binding["disposition"] == "additional_accepted_use" and binding["planned_case_id"] is None and binding["new_u_execution_claimed"] is False and binding["scope"] == expected["original_scope"], binding_id, "OPTB01.REUSE_SCOPE")
        require(original_argv[command_index:] == contract["argv_suffix"] and result["argv"] == original_argv and result["cwd"] == binding["original"]["cwd"], binding_id, "OPTB01.REUSE_SCOPE")
        require(set(independent) == shared_semantic_fields and set(semantic) == shared_semantic_fields | {"exit"} and all(independent[key] == semantic[key] for key in shared_semantic_fields) and semantic["selection"] == contract["selection"] and semantic["project_literal"] == contract["project"] and semantic["year_literal"] == contract["year"] and semantic["exit"] == result["exit"] == 0, binding_id, "OPTB01.REUSE_SCOPE")
        require(set(source) == {"qualification", "qualification_opaque", "archive", "member", "member_sha256", "member_bytes", "baseline_commit", "pointer", "qualified_case"} and source["qualification"] == {"path": "/home/btnt51/ai/opencode/specs/rust-m0r1-stats-qualification.json", "bytes": 9474, "sha256": "b2c4ca57f3d50ef5d31e591ff518e6ce5212d22183150b802ba168865d511ecd"} and source["qualification_opaque"] is True and source["archive"] == {"path": "/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-stats/public-observations.tar.gz", "bytes": 194252, "sha256": "706b3b8d08addf85043160656cd34d4ca61dbab9d08d372612672c8acefde895"} and source["member"] == "m0r1-stats-v107-r4/public-projections/observations/stats-public-evidence.json" and source["member_sha256"] == "9f582b988e230a8afd0045e65f0d0785ad90925f012cd7da3ece6533c172d731" and source["member_bytes"] == 173782 and source["baseline_commit"] == "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a" and source["pointer"] == contract["pointer"], binding_id, "OPTB01.REUSE_SCOPE")
        require(qualified_case["id"] == contract["case"] and qualified_case["case"] == contract["case_name"] and qualified_case["exit"] == result["exit"] == expected["original_streams"]["exit"] == 0 and qualified_case["signal"] is result["signal"] is None and qualified_case["reaped"] is True and result["timed_out"] is False and qualified_case["stdout_bytes"] == result["stdout"]["private_bytes"] == expected["original_streams"]["stdout"]["private_bytes"] == contract["stdout_bytes"] and qualified_case["stdout_sha256"] == result["stdout"]["private_sha256"] == expected["original_streams"]["stdout"]["private_sha256"] == contract["stdout_sha256"] and qualified_case["stderr_bytes"] == result["stderr"]["private_bytes"] == expected["original_streams"]["stderr"]["private_bytes"] and qualified_case["stderr_sha256"] == result["stderr"]["private_sha256"] == expected["original_streams"]["stderr"]["private_sha256"], binding_id, "OPTB01.REUSE_SCOPE")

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
                    require(observation["observation_ref"] == row["observation"]["artifact"] and observation["observation_pointer"] == row["observation"]["pointer"] and evidence.get("id") == case_id, predicate["id"], "OPTB01.VARIANT_MAP")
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
                    if binding_id == "auth-list-conflict":
                        accepted_expected = oracles["accepted_use_assertions"][binding_id]["assertions"][0]["expected"]
                        source = binding["source"]
                        result = binding["result"]
                        require(case_id == "AU-C07" and predicate["owner"] == "AU" and predicate["purpose"] == "server-standalone conflict" and predicate["predicate_kind"] == "rejection" and predicate["expected"] == {"exit": 1, "selection": "none", "reason": "mutually exclusive server/standalone"}, predicate["id"], "OPTB01.REUSE_SCOPE")
                        require(binding["owner"] == "auth/list" and binding["accepted"] is True and binding["scope"] == "exact server/standalone mutual exclusion only, no argument-order equivalence" and binding["eligible_planned_case_ids"] == ["AU-C07"] and binding["original"]["argv_suffix"] == ["auth", "list", "--server", "http://127.0.0.1:49375", "--standalone", "--format", "json"] and retained_argv(binding) == binding["original"]["argv_suffix"], predicate["id"], "OPTB01.REUSE_SCOPE")
                        require(source["qualification"] == {"path": "/home/btnt51/ai/opencode/specs/rust-m0r1-auth-v15-qualification.json", "bytes": 3565, "sha256": "12261c875ca433dd4991863dc3c48ada69c8464e50bb6a68a221bc4a7c30a3c0"} and source["qualification_opaque"] is True and source["pointer"] == "/cases/85/steps/0", predicate["id"], "OPTB05.PRIVACY")
                        require(accepted_expected["semantic"] == {"exit": 1, "meaning": "server and standalone mutually exclusive; no order equivalence"} and accepted_expected["new_u_execution_claimed"] is False and accepted_expected["original_scope"] == binding["scope"], predicate["id"], "OPTB01.REUSE_SCOPE")
                        require(result["exit"] == 1 and result["signal"] is None and result["timed_out"] is False and result["stdout"] == {"bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"} and result["stderr"] == {"bytes": 45, "sha256": "b566fe6f4aaaeef00a93c94281ecef96a90da9b22c8d4e7b6011cdf399f4098e"}, predicate["id"], "OPTB01.REUSE_SCOPE")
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
                    accepted_expected = oracles["accepted_use_assertions"][binding_id]["assertions"][0]["expected"]
                    require(binding.get("scope") == accepted_expected["original_scope"] and accepted_expected["owner"] == owner_label[predicate["owner"]] and binding["result"] == accepted_expected["original_streams"], predicate["id"], "OPTB01.REUSE_SCOPE")

    request_contracts = supplement["request_contracts"]
    require(len(request_contracts) == 147 and len({item["id"] for item in request_contracts}) == 147, "REQUESTS", "OPTB02.SELECTION")
    request_pointer_by_case = {}
    case_by_source_pointer = {}
    used_u_receipts = defaultdict(set)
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
            if request["selection"] in ("U", "V"):
                identity = supplement["target_identities"][request["target_identity_ref"]]
                server = identity["server"]
                server_matches = [
                    item
                    for item in correlations
                    if item["role"] == "support_server"
                    and item["owner"] == owner
                    and item["attempt_id"] == capture["attempt_id"]
                    and item["host"]["pid"] == server["host_pid"]
                    and item["host"]["start_identity"] == server["start_identity"]
                    and item["namespace"]["pid"] == server["namespace_pid"]
                    and item["namespace"]["start_identity"] == server["start_identity"]
                ]
                require(identity["owner"] == owner and identity["selection"] == request["selection"] and len(server_matches) == 1, request["id"], "OPTB02.SELECTION")
                episode = episodes[server_matches[0]["support_operation_id"]]
                require(episode["port"] == identity["service_port"] and episode["ready"] is not None and episode["launch"]["complete_argv"] == server["complete_argv"] and episode["launch"]["cwd"] == server["cwd"], request["id"], "OPTB02.SELECTION")
                capture_correlation = process_by_capture[capture_id]
                ready_completed = episode["ready"][1]["completed"]
                capture_first = capture_correlation["first_observed"]
                require(ready_completed["clock"] == capture_first["clock"] == "host_monotonic_seconds" and ready_completed["origin"] == capture_first["origin"] and math.isfinite(ready_completed["value"]) and ready_completed["value"] <= capture_first["value"], request["id"], "OPTB05.LIFECYCLE")
            if request["selection"] == "U" and request["evidence_mode"] == "wire_receipts":
                matched = []
                expected = request["query_expectation"]
                query_keys = set(expected["exact"]) | set(expected.get("bounded_numeric", {}))
                for index, receipt in enumerate(receipts):
                    if index in used_u_receipts[capture_id]:
                        continue
                    if receipt["method"] != request["method"]:
                        continue
                    parsed = urlsplit(receipt["path"])
                    if parsed.path != request["path"]:
                        continue
                    actual_query = _query_multimap(receipt["path"])
                    if set(actual_query) != query_keys:
                        continue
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
                        matched.append((index, receipt))
                require(len(matched) == 1, request["id"], "OPTB02.CONNECTION_STATUS")
                receipt_index, receipt = matched[0]
                used_u_receipts[capture_id].add(receipt_index)
                authentication = request["authentication"]
                identity = supplement["target_identities"][request["target_identity_ref"]]
                require(receipt["kind"] == "proxy" and receipt["status"] == request["expected_status"], request["id"], "OPTB02.CONNECTION_STATUS")
                require(receipt["authorization"]["private_bytes"] == authentication["authorization_bytes"] and receipt["authorization"]["private_sha256"] == authentication["authorization_sha256"], request["id"], "OPTB02.CONNECTION_STATUS")
                require(any(item["port"] == identity["proxy_port"] for item in evidence["connections"]), request["id"], "OPTB02.SELECTION")
            elif request["selection"] == "none":
                require(request["path"] == "" and request["method"] == "NONE" and not receipts and not evidence["connections"], request["id"], "OPTB02.SELECTION")
            elif request["selection"] in ("V", "private"):
                require(request["evidence_mode"] != "wire_receipts", request["id"], "OPTB02.SELECTION")
                if request["selection"] == "V":
                    identity = supplement["target_identities"][request["target_identity_ref"]]
                    require(identity["owner"] == owner and identity["selection"] == "V" and any(item["port"] == identity["service_port"] for item in evidence["connections"]), request["id"], "OPTB02.SELECTION")
                if request["selection"] == "private":
                    require(any(item["private_child_stdio"] is True for item in evidence["exec_events"]), request["id"], "OPTB02.SELECTION")

    for capture_id, (owner, capture) in capture_by_id.items():
        selected = literal_by_id[capture_id]["expected_selection"]
        receipts = capture["selection_evidence"]["proxy_receipts"]
        if selected == "U":
            require(len(used_u_receipts[capture_id]) == len(receipts), capture_id, "OPTB02.CONNECTION_STATUS")
        else:
            require(not receipts, capture_id, "OPTB02.CONNECTION_STATUS")

    predicate_keys = {
        "accepted_use": {"effective", "eligible", "rows", "exit", "inference", "reason", "format", "omitted", "project", "scope", "sessions"},
        "boolean": {"flag", "effective", "spelling"},
        "connection": {"credential", "exit", "fallback", "selection", "status", "server", "spelling"},
        "format": {"format"},
        "numeric": {"alias", "effective", "exit", "rows", "model_rows", "tool_rows", "models_omitted", "tools_omitted", "supplied", "selection_rule", "value", "range"},
        "rejection": {"exit", "effective", "value", "reason", "selection", "successful_stats_request"},
        "stats": {"project", "scope", "sessions"},
    }
    declarations = {record["id"]: record["declaration"] for record in bundle["coverage"]["records"]}
    capture_requests = defaultdict(list)
    for request in request_contracts:
        for capture_id in request["capture_ids"]:
            capture_requests[capture_id].append(request)

    def decode_stdout(text):
        try:
            return json.loads(text)
        except (TypeError, ValueError):
            return None

    def stats_text_counts(text):
        lines = text.splitlines()

        def section(title, row_pattern, more_pattern):
            try:
                start = lines.index(title)
            except ValueError:
                return None, None
            rows = 0
            more = 0
            for line in lines[start + 1 :]:
                if not line.strip():
                    continue
                if line.startswith("+"):
                    match = re.match(more_pattern, line)
                    if match:
                        more = int(match.group(1))
                    break
                if line in ("TOOL RELIABILITY", "COST & TOKENS", "MODELS") and line != title:
                    break
                if re.match(row_pattern, line):
                    rows += 1
            return rows, more

        model_rows, models_omitted = section("MODELS", r"^\S+\s+\d+\s+", r"^\+(\d+) more models?$")
        tool_rows, tools_omitted = section("TOOL RELIABILITY", r"^\S+\s+\d+\s+", r"^\+(\d+) more tools?$")
        return model_rows, tool_rows, models_omitted, tools_omitted

    def predicate_actuals(predicate, observation):
        case_id = observation["planned_case_id"]
        binding_id = observation["accepted_binding_id"]
        capture = None
        binding = None
        semantic_expected = {}
        selection_expected = {}
        forms = {}
        if case_id is not None and rows_by_id[case_id]["disposition"] == "execute":
            capture = capture_by_id[case_id][1]
            case = oracles["cases"][case_id]
            assertion = next(item for item in case["assertions"] if item["kind"] == "semantic")
            selection_expected = next(item["expected"] for item in case["assertions"] if item["kind"] == "selection")
            semantic_expected = assertion["expected"].get("semantic", {})
            forms = assertion["expected"].get("forms", {})
            argv = capture["complete_argv"]
            actual_exit = capture["result"]["exit"]
            actual_selection = literal_by_id[case_id]["expected_selection"]
            fallback = bool(capture["result"]["fallback_actions"])
        else:
            if binding_id is None and case_id is not None:
                binding_id = mask_by_id[case_id]["actual_reused_observation"]["binding_id"]
            binding = binding_by_id[binding_id]
            accepted = oracles["accepted_use_assertions"][binding_id]["assertions"][0]["expected"]
            semantic_expected = accepted.get("semantic", {})
            argv = retained_argv(binding)
            actual_exit = binding.get("result", {}).get("exit", accepted.get("original_streams", {}).get("exit"))
            actual_selection = semantic_expected.get("selection", "none" if semantic_expected.get("connection") == "owned_bound_nonlistener" or binding_id == "auth-list-conflict" else None)
            fallback = None

        if capture is not None:
            raw_stdout = capture["result"]["stdout"]["text"]
        elif isinstance(binding.get("public_stdout"), str):
            raw_stdout = binding["public_stdout"]
            public_stdout_bytes = raw_stdout.encode("utf-8")
            public_stdout_descriptor = binding.get("result", {}).get("stdout", {})
            require(len(public_stdout_bytes) == public_stdout_descriptor.get("bytes") and _sha(public_stdout_bytes) == public_stdout_descriptor.get("sha256"), predicate["id"], "OPTB05.PRIVACY")
        else:
            raw_stdout = binding.get("result", {}).get("stdout", "")
        if isinstance(raw_stdout, dict):
            raw_stdout = raw_stdout.get("text", "")
        stdout_text = raw_stdout if isinstance(raw_stdout, str) else ""
        if capture is not None:
            public_diagnostic = capture["result"]["stderr"].get("public_diagnostic", "")
        else:
            raw_stderr = binding.get("result", {}).get("stderr", "")
            public_diagnostic = raw_stderr.get("public_diagnostic", raw_stderr.get("text", "")) if isinstance(raw_stderr, dict) else raw_stderr
        public_diagnostic = public_diagnostic if isinstance(public_diagnostic, str) else ""
        observed_output = decode_stdout(stdout_text)
        captured_calendar = {}
        if binding is not None:
            captured_calendar = binding.get("independent_expected", {}).get("calendar", {})
            completed_at_utc = binding.get("result", {}).get("completed_at_utc")
            if not captured_calendar and isinstance(completed_at_utc, str):
                completed = datetime.fromisoformat(completed_at_utc).astimezone(timezone.utc)
                captured_calendar = {
                    "date": completed.date().isoformat(),
                    "year": completed.year,
                    "midnight_ms": int(datetime(completed.year, completed.month, completed.day, tzinfo=timezone.utc).timestamp() * 1000),
                }
        elif predicate["owner"] == "ST":
            captured_calendar = bundle["literal_fixtures"]["ST"]["canonical"]["calendar"]
        if predicate["owner"] == "ST" and "year" not in captured_calendar and "Y" in captured_calendar:
            captured_calendar = {**captured_calendar, "year": captured_calendar["Y"]}
        if predicate["owner"] == "ST" and "date" not in captured_calendar and "D" in captured_calendar:
            captured_calendar = {**captured_calendar, "date": captured_calendar["D"]}
        if predicate["owner"] == "ST" and "midnight_ms" not in captured_calendar and "M" in captured_calendar:
            captured_calendar = {**captured_calendar, "midnight_ms": captured_calendar["M"]}
        model_rows_from_output = tool_rows_from_output = None
        models_omitted_from_output = tools_omitted_from_output = None
        if isinstance(observed_output, dict):
            if isinstance(observed_output.get("models"), list):
                model_rows_from_output = len(observed_output["models"])
            tools_output = observed_output.get("tools")
            if isinstance(tools_output, dict) and isinstance(tools_output.get("usage"), list):
                tool_rows_from_output = len(tools_output["usage"])
            observed_range = observed_output.get("range")
        else:
            model_rows_from_output, tool_rows_from_output, models_omitted_from_output, tools_omitted_from_output = stats_text_counts(stdout_text)
            observed_range = None
        if not isinstance(observed_range, dict):
            observed_range = {}
        independent_expected = binding.get("independent_expected", {}) if binding is not None else {}

        obligation_id = predicate.get("obligation_id") or ""
        record_id = obligation_id.split("#variant", 1)[0]
        param = record_id.split("param:", 1)[1] if "param:" in record_id else predicate["expected"].get("flag")
        if param:
            param = param.split("#", 1)[0]
        option = cli_flag(param) if param else None
        declaration = declarations.get(record_id, {})
        alias = predicate["expected"].get("alias")
        if alias is None and declaration.get("aliases"):
            alias = "-" + declaration["aliases"][0]
        raw_values = _option_values(argv, option, alias) if option else []
        values = [scalar(value) for value in raw_values]
        option_present = bool(option and any(token == option or token.startswith(option + "=") or token == "--no-" + option[2:] for token in argv))
        declared_default = declaration.get("default", {}).get("value")
        effective = None
        parser_contract = parser_reuse_contracts.get(binding_id)
        if parser_contract is not None:
            semantic_field = {"--max-count": "max_count", "--limit": "limit", "--days": "days"}[parser_contract["flag"]]
            if param in ("maxCount", "limit", "days") and values == [parser_contract["candidate"]] and semantic_expected.get(semantic_field) == parser_contract["candidate"] and semantic_expected.get("domain") == parser_contract["domain"] and actual_exit == 1:
                effective = values[0]

        format_values = _option_values(argv, "--format")
        format_declaration = declarations.get(record_id.split(":param:", 1)[0] + ":param:format", {})
        declared_format = format_declaration.get("default", {}).get("value")
        if format_values:
            format_value = "json" if isinstance(observed_output, (dict, list)) else ("default text" if format_values[0] == "default" else format_values[0])
        elif isinstance(observed_output, (dict, list)):
            format_value = "json"
        elif declared_format == "default":
            format_value = "default text"
        else:
            format_value = declared_format
        if binding is not None and "format" in independent_expected:
            independent_format = independent_expected["format"]
            if independent_format == "default":
                independent_format = "default text" if independent_expected.get("nonempty_owned_account_text") is True and "Owned Auth" in stdout_text and "stored" in stdout_text else None
            require(format_value == independent_format, predicate["id"], "OPTB06.ACCEPTANCE")
        if binding is not None and binding.get("id") == "additional-session-format-omitted":
            require(not format_values and format_declaration.get("default", {}).get("value") == "table" and not isinstance(observed_output, (dict, list)) and len(stdout_text.splitlines()) == 100, predicate["id"], "OPTB06.ACCEPTANCE")
        project_values = _option_values(argv, "--project")
        project_value = project_values[0] if project_values else None
        project_independent_literal = independent_expected.get("project_literal")
        project_tag = None
        scope_tag = None
        observed_sessions = observed_output.get("sessions") if isinstance(observed_output, dict) else None
        if not project_values:
            fixture_records = bundle["literal_fixtures"]["ST"]["canonical"]["base_records"] + bundle["literal_fixtures"]["ST"]["canonical"]["probe_records"] if predicate["owner"] == "ST" else []
            fixture_projects = {item.get("project") for item in fixture_records if item.get("project") is not None}
            if "all projects" in stdout_text or (isinstance(observed_output, dict) and len(fixture_projects) > 1 and isinstance(observed_sessions, int) and not isinstance(observed_sessions, bool)):
                project_tag, scope_tag = "omitted", "all projects"
        elif project_value == "" and isinstance(observed_output, dict) and observed_sessions == 0:
            project_tag, scope_tag = "", "no matching project"
        elif project_value == "." and project_independent_literal == "." and isinstance(observed_output, dict) and observed_sessions == independent_expected.get("metrics", {}).get("sessions"):
            project_tag, scope_tag = ".", "current project/year"
        elif project_value and project_value == project_independent_literal and isinstance(observed_output, dict) and observed_sessions == independent_expected.get("metrics", {}).get("sessions"):
            project_tag, scope_tag = "explicit ID", "original exact project filter"
        elif binding is not None and binding_id in qualified_stats_use_contracts:
            qualified_stats_contract = qualified_stats_use_contracts[binding_id]
            if project_value == qualified_stats_contract["project"] and independent_expected["metrics"] == semantic_expected["metrics"]:
                project_tag, scope_tag = (".", "current project/year") if project_value == "." else ("explicit ID", "original exact project filter")

        observed_rows = None
        if isinstance(observed_output, list):
            observed_rows = len(observed_output)
        elif predicate["owner"] == "SL" and stdout_text and actual_exit == 0:
            observed_rows = len(stdout_text.splitlines())
        elif binding is not None and binding.get("id") == "additional-session-format-omitted":
            observed_rows = len(stdout_text.splitlines())

        if param == "maxCount":
            if binding is not None and binding.get("id") == "additional-session-format-omitted":
                default_limit = independent_expected.get("default_max_count")
                actual_rows = len(stdout_text.splitlines())
                require(declared_default is None and not raw_values and not format_values and historical_session_eligible_count == 101 and actual_rows == default_limit == independent_expected.get("rows") == 100, predicate["id"], "OPTB06.ACCEPTANCE")
                observed_rows = actual_rows
                effective = actual_rows
            elif observed_rows is not None:
                effective = observed_rows
            elif raw_values and actual_exit != 0:
                if str(values[0]) in public_diagnostic:
                    effective = values[0]
        elif param == "limit":
            if model_rows_from_output is not None and tool_rows_from_output is not None and model_rows_from_output == tool_rows_from_output:
                effective = model_rows_from_output
        elif param in ("days", "year"):
            range_from = observed_range.get("from")
            expected_effective = predicate["expected"].get("effective")
            today_range_proven = False
            explicit_year_proven = False
            calendar_date = captured_calendar.get("date")
            calendar_midnight = captured_calendar.get("midnight_ms")
            if calendar_midnight is None and isinstance(calendar_date, str):
                calendar_midnight = int(datetime.fromisoformat(calendar_date).replace(tzinfo=timezone.utc).timestamp() * 1000)
            if param == "days" and range_from is not None and calendar_midnight is not None and values:
                if values[0] in (0, 1) and range_from == calendar_midnight:
                    today_range_proven = True
                elif len(values) == 1 and actual_exit != 0 and str(values[0]) in public_diagnostic:
                    effective = values[0]
            elif param == "days" and binding is not None and values and values[0] == 0 and actual_exit == 0 and semantic_expected.get("selection") == "today in original UTC fixture" and captured_calendar.get("date"):
                today_range_proven = True
            elif param == "year" and values and range_from is not None:
                if binding is not None:
                    year_literal = independent_expected.get("year_literal")
                    year_calendar = independent_expected.get("calendar", {})
                    selected_start = year_calendar.get("jan_previous_ms") if year_literal is not None and scalar(year_literal) == values[0] else None
                    if selected_start is not None and range_from == selected_start:
                        explicit_year_proven = 1970 <= values[0] <= 9999
                if effective is None and isinstance(values[0], int) and not isinstance(values[0], bool) and values[0] >= 1970 and range_from == _year_start_ms(values[0]):
                    effective = values[0]
                if effective is None and actual_exit != 0 and str(values[0]) in public_diagnostic:
                    effective = values[0]
            elif param == "year" and values and binding is not None and binding_id in qualified_stats_use_contracts:
                qualified_stats_contract = qualified_stats_use_contracts[binding_id]
                year_literal = independent_expected.get("year_literal")
                year_calendar = independent_expected.get("calendar", {})
                explicit_year_proven = qualified_stats_contract["year"] is not None and values == [scalar(year_literal)] and year_literal == qualified_stats_contract["year"] and year_calendar.get("jan_previous_ms") == 1735689600000 and independent_expected.get("selection") == "previous_A" and actual_exit == 0
            if param == "days" and today_range_proven:
                effective = "today" if expected_effective == "today" else values[0]
            if param == "year" and explicit_year_proven and expected_effective == "original explicit valid year":
                effective = "original explicit valid year"
        elif param in ("all", "models", "tools", "cost", "full", "json"):
            if not option_present:
                effective = declared_default if isinstance(declared_default, bool) and stdout_text else None
                if param == "all" and isinstance(observed_range, dict) and isinstance(captured_calendar.get("year"), int):
                    effective = observed_range.get("from", 0) < _year_start_ms(captured_calendar["year"])
            elif param == "json":
                effective = isinstance(observed_output, (dict, list))
            elif param == "all":
                effective = "all time" in stdout_text
            elif param == "models":
                effective = "MODELS" in stdout_text
            elif param == "tools":
                effective = "TOOL RELIABILITY" in stdout_text
            elif param == "cost":
                effective = "COST & TOKENS" in stdout_text
            elif param == "full":
                effective = "COST & TOKENS" in stdout_text and "MODELS" in stdout_text and "TOOL RELIABILITY" in stdout_text
        elif param == "standalone":
            effective = actual_selection == "private"

        if effective is None and raw_values and actual_exit != 0:
            if str(values[0]) in public_diagnostic:
                effective = values[0]

        actual_spelling = None
        if option:
            negative = "--no-" + option[2:]
            if negative in argv:
                actual_spelling = "negated"
            elif not option_present:
                actual_spelling = "omitted"
            elif values:
                actual_spelling = values[0]
            else:
                actual_spelling = "true"
        explicit_token = predicate["expected"].get("spelling")
        if isinstance(explicit_token, str) and explicit_token.startswith("--"):
            actual_spelling = explicit_token if explicit_token in argv else None

        request = next((item for item in capture_requests.get(case_id, []) if item["selection"] in ("U", "V")), None) if case_id is not None else None
        request_status = None
        credential = None
        if request is not None:
            request_status = request["expected_status"]
            authentication = request["authentication"]
            if authentication["scheme"] == "Basic" and authentication["credential_kind"] == "wrong":
                credential = "wrong Basic"
        server_values = _option_values(argv, "--server")
        server_tag = "omitted" if not server_values else "explicit valid U" if actual_selection == "U" and server_values[0] else None

        if semantic_expected.get("connection") == "owned_bound_nonlistener" and actual_exit == 1 and (public_diagnostic or (binding is not None and binding.get("accepted") is True)):
            reason = "owned bound nonlistener"
        elif predicate["id"].endswith("pre-child-placement-vs-explicitpostchild") and case_id and case_id.endswith("-C08"):
            command = "stats" if "stats" in argv else "models" if "models" in argv else "reload" if "reload" in argv else "auth" if "auth" in argv else "session"
            reason = "unrecognized pre-child server; accepted explicit post-command comparator" if actual_exit == 1 and public_diagnostic and "--server" in argv and argv.index("--server") < argv.index(command) else None
        elif actual_exit == 1 and public_diagnostic and server_values and server_values[0] == "":
            reason = "empty server URL"
        elif actual_exit == 1 and public_diagnostic and "--server" in argv and (not server_values or server_values[0] is None):
            reason = "missing server value"
        elif actual_exit == 1 and public_diagnostic and param == "project" and option in argv and (not raw_values or raw_values[0] is None):
            reason = "missing project value"
        elif actual_exit == 1 and public_diagnostic and format_values and format_values[0] == "__invalid__":
            reason = "invalid format choice"
        elif actual_exit == 1 and public_diagnostic and option and values and values[0] == "":
            reason = "empty numeric value"
        elif actual_exit == 1 and public_diagnostic and option and option in argv and (not raw_values or raw_values[0] is None):
            reason = "missing numeric value"
        elif actual_exit == 1 and public_diagnostic and sum(bool(_option_values(argv, flag)) or flag in argv for flag in ("--days", "--year", "--all")) > 1:
            reason = "mutually exclusive range selectors"
        elif binding is not None and binding.get("id") == "auth-list-conflict" and actual_exit == 1 and actual_selection == "none" and argv == ["auth", "list", "--server", "http://127.0.0.1:49375", "--standalone", "--format", "json"]:
            reason = "mutually exclusive server/standalone"
        elif actual_exit == 1 and public_diagnostic and "--server" in argv and ("--standalone" in argv or "--no-standalone" in argv or any(token.startswith("--standalone=") for token in argv)):
            reason = "mutually exclusive server/standalone"
        else:
            reason = None

        rows = observed_rows
        eligible = historical_session_eligible_count if binding is not None and binding.get("id") == "additional-session-format-omitted" else independent_expected.get("eligible")

        independent_totals = semantic_expected.get("independent_totals", {})
        metrics = semantic_expected.get("metrics", {})
        sessions = observed_output.get("sessions") if isinstance(observed_output, dict) else None
        model_rows = model_rows_from_output
        tool_rows = tool_rows_from_output
        if model_rows is None and isinstance(observed_output, dict) and isinstance(observed_output.get("models"), list):
            model_rows = len(observed_output["models"])
        if tool_rows is None and isinstance(observed_output, dict) and isinstance(observed_output.get("tools"), dict) and isinstance(observed_output["tools"].get("usage"), list):
            tool_rows = len(observed_output["tools"]["usage"])
        model_omitted = models_omitted_from_output
        tool_omitted = tools_omitted_from_output
        semantic_range = observed_range
        captured_year = captured_calendar.get("year")
        current_year_range = "current UTC year" if isinstance(captured_year, int) and not isinstance(captured_year, bool) and semantic_range.get("from") == _year_start_ms(captured_year) else None
        request_success = any(item["selection"] == "U" and item["owner"] == predicate["owner"] and item["expected_status"] == 200 and any(cid == case_id for cid in item["capture_ids"]) for item in request_contracts) if case_id is not None else False
        refusal_owner = {"MO": ("models", "models"), "RE": ("reload", "reload"), "SL": ("session-list", "session/list"), "ST": ("stats", "stats")}.get(predicate["owner"])
        if binding is not None and observation["observation_ref"]["path"] == FIXTURE_ROOT + "accepted-refusals.json":
            refusal_owner_matches = refusal_owner is not None and binding.get("accepted") is True and binding.get("owner") == refusal_owner[0] and owner_label[predicate["owner"]] == refusal_owner[1]
        else:
            refusal_owner_matches = binding is not None and binding.get("accepted") is True and (binding.get("owner") is None or binding.get("owner") == owner_label[predicate["owner"]])
        inference = "same owner/purpose only" if refusal_owner_matches and actual_exit == 1 and predicate["purpose"] == "owner-specific refused endpoint" and semantic_expected.get("connection") == "owned_bound_nonlistener" else None
        facts = {
            "accepted_use": True if binding is not None and binding.get("accepted") is True else None,
            "alias": alias if alias in argv else None,
            "credential": credential,
            "effective": effective,
            "eligible": eligible,
            "exit": actual_exit,
            "fallback": fallback,
            "flag": param,
            "format": format_value,
            "inference": inference,
            "model_rows": model_rows,
            "models_omitted": model_omitted,
            "omitted": not bool(format_values),
            "project": project_tag,
            "range": current_year_range,
            "reason": reason,
            "rows": rows,
            "selection": actual_selection,
            "selection_rule": "first supplied scalar" if len(values) > 1 and effective == values[0] else None,
            "server": server_tag,
            "sessions": sessions,
            "spelling": actual_spelling,
            "status": request_status,
            "successful_stats_request": request_success,
            "supplied": values if len(values) > 1 else None,
            "scope": scope_tag,
            "tool_rows": tool_rows,
            "tools_omitted": tool_omitted,
            "value": values[0] if values else None,
        }
        return facts

    for predicate in predicate_contracts:
        expected = predicate["expected"]
        require(predicate["predicate_kind"] in predicate_keys and set(expected).issubset(predicate_keys[predicate["predicate_kind"]]), predicate["id"], "OPTB06.ACCEPTANCE")
        for source_ref in predicate["expected_source_refs"]:
            require(source_ref["path"] in bundle["_allowed"], predicate["id"], "OPTB01.INPUT_REF")
            if source_ref["path"] in bundle["_document_bytes"]:
                source_bytes = bundle["_document_bytes"][source_ref["path"]]
                require(len(source_bytes) == source_ref["bytes"] and _sha(source_bytes) == source_ref["sha256"], predicate["id"], "OPTB01.INPUT_REF")
        observations = predicate["required_observations"]
        if len(observations) > 1:
            require(predicate["id"].endswith("pre-child-placement-vs-explicitpostchild") and observations[0]["planned_case_id"].endswith("-C08") and observations[1]["planned_case_id"].endswith("-C03"), predicate["id"], "OPTB06.ACCEPTANCE")
            comparator = predicate_actuals(predicate, observations[1])
            require(comparator["selection"] == "U" and comparator["exit"] == 0, predicate["id"], "OPTB06.ACCEPTANCE")
            observations = observations[:1]
        for observation in observations:
            facts = predicate_actuals(predicate, observation)
            for key, value in expected.items():
                if key == "effective":
                    if isinstance(value, str):
                        require(value in ("today", "original explicit valid year"), predicate["id"], "OPTB06.ACCEPTANCE")
                    elif isinstance(value, bool):
                        require(predicate["predicate_kind"] == "boolean", predicate["id"], "OPTB06.ACCEPTANCE")
                    else:
                        require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value), predicate["id"], "OPTB06.ACCEPTANCE")
                if key == "exit":
                    require(isinstance(value, int) and not isinstance(value, bool), predicate["id"], "OPTB06.ACCEPTANCE")
                if key in ("rows", "eligible", "sessions", "model_rows", "tool_rows", "models_omitted", "tools_omitted") and value is not None:
                    require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value), predicate["id"], "OPTB06.ACCEPTANCE")
                if key == "value" and value is not None:
                    if isinstance(value, str):
                        require(predicate["predicate_kind"] == "rejection" and predicate["id"].endswith("param:format#variant-3#atom-0") and value == "__invalid__", predicate["id"], "OPTB06.ACCEPTANCE")
                    else:
                        require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value), predicate["id"], "OPTB06.ACCEPTANCE")
                if key == "supplied":
                    require(isinstance(value, list) and all(isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item) for item in value), predicate["id"], "OPTB06.ACCEPTANCE")
                require(key in facts and facts[key] == value, predicate["id"], "OPTB06.ACCEPTANCE")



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
        self.assertEqual(argv.count(flag), 1)
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB03\.CARDINALITY$"):
            validate_model(changed)

    def test_negative_repeated_scalar_value_change_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if "-repeat" in item["id"] and item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        argv = capture["complete_argv"]
        flag = next(flag for flag in ("--max-count", "--days", "--year", "--limit") if argv.count(flag) == 2)
        positions = [index for index, token in enumerate(argv) if token == flag]
        argv[positions[1] + 1] = str(int(argv[positions[1] + 1]) + 1)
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

    def test_negative_extra_session_output_row_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "SL-C01")
        capture = _pointer(changed["owners"]["SL"], row["observation"]["pointer"])
        output = json.loads(capture["result"]["stdout"]["text"])

        def add_duplicate_rows(value):
            if isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
                value.append(copy.deepcopy(value[0]))
                return True
            if isinstance(value, dict):
                return any(add_duplicate_rows(item) for item in value.values())
            return False

        self.assertTrue(add_duplicate_rows(output))
        capture["result"]["stdout"]["text"] = json.dumps(output, ensure_ascii=False, separators=(",", ":"))
        data = capture["result"]["stdout"]["text"].encode("utf-8")
        capture["result"]["stdout"]["bytes"] = len(data)
        capture["result"]["stdout"]["sha256"] = _sha(data)
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^SL-C01:OPTB04\.SESSION_RESULT$"):
            validate_model(changed)

    def test_negative_reordered_auth_output_rows_are_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "AU-C03")
        capture = _pointer(changed["owners"]["AU"], row["observation"]["pointer"])
        output = json.loads(capture["result"]["stdout"]["text"])
        connections = output[0]["connections"]
        self.assertEqual([item["label"] for item in connections], ["Owned B", "Owned A"])
        connections[0], connections[1] = connections[1], connections[0]
        self.assertEqual([item["label"] for item in connections], ["Owned A", "Owned B"])
        capture["result"]["stdout"]["text"] = json.dumps(output, ensure_ascii=False, separators=(",", ":"))
        data = capture["result"]["stdout"]["text"].encode("utf-8")
        capture["result"]["stdout"]["bytes"] = len(data)
        capture["result"]["stdout"]["sha256"] = _sha(data)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^AU-C03:OPTB04\.AUTH_RESULT$"):
            validate_model(changed)

    def test_negative_stats_summary_value_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["id"] == "ST-LIMIT-DEFAULT-PROBE")
        capture = _pointer(changed["owners"]["ST"], row["observation"]["pointer"])
        output = capture["result"]["stdout"]["text"]
        number = re.search(r"\b\d+\b", output)
        self.assertIsNotNone(number)
        replacement = str(int(number.group()) + 1)
        capture["result"]["stdout"]["text"] = output[: number.start()] + replacement + output[number.end() :]
        data = capture["result"]["stdout"]["text"].encode("utf-8")
        capture["result"]["stdout"]["bytes"] = len(data)
        capture["result"]["stdout"]["sha256"] = _sha(data)
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, r"^ST-LIMIT-DEFAULT-PROBE:OPTB04\.STATS_ARITHMETIC$"):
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

    def test_negative_false_support_readiness_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        operation = next(item for item in changed["supplement"]["supporting_operations"] if item["kind"] == "support_http" and item["request"]["method"] == "GET" and item["request"]["path"] == "/api/info" and item["response"]["status"] == 200 and item["outcome_policy"]["kind"] == "bounded startup readiness")
        operation["response"]["status"] = 503
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^.+:OPTB05\.LIFECYCLE$"):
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
        observation = predicate["required_observations"][0]
        original_pointer = observation["observation_pointer"]
        identity = (observation["planned_case_id"], observation["accepted_binding_id"], tuple(observation["required_assertion_ids"]))
        observation["observation_pointer"] = "/captures/0"
        self.assertNotEqual(observation["observation_pointer"], original_pointer)
        self.assertEqual((observation["planned_case_id"], observation["accepted_binding_id"], tuple(observation["required_assertion_ids"])), identity)
        with self.assertRaisesRegex(ValueError, r"^MO#actualproxy401:OPTB01\.VARIANT_MAP$"):
            validate_model(changed)

    def test_negative_atom_evidence_pointer_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        atom = next(atom for record in changed["coverage"]["records"] for variant in record["variants"] for atom in variant["atoms"] if atom["evidence"] and atom["evidence"][0]["planned_case_id"] is not None)
        atom["evidence"][0]["observation"]["pointer"] = "/captures/invalid"
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{atom['id']}:OPTB01\.VARIANT_MAP$"):
            validate_model(changed)

    def test_negative_atom_unrelated_valid_observation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        atom = next(atom for record in changed["coverage"]["records"] for variant in record["variants"] for atom in variant["atoms"] if atom["evidence"] and atom["evidence"][0]["planned_case_id"] is not None)
        evidence = atom["evidence"][0]
        current = evidence["planned_case_id"]
        owner = next(row["owner"] for row in changed["plan"]["cases"] if row["id"] == current)
        evidence["planned_case_id"] = next(row["id"] for row in changed["plan"]["cases"] if row["owner"] == owner and row["id"] != current)
        _repair_bundle(changed, {changed["report"]["inputs"]["coverage"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{atom['id']}:OPTB01\.VARIANT_MAP$"):
            validate_model(changed)

    def test_negative_predicate_reuse_binding_mismatch_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if item["id"] == "remaining:cli:auth/list:param:format#variant-1#atom-0")
        predicate["required_observations"][0]["accepted_binding_id"] = "auth-list-conflict"
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-1#atom-0:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_planned_reuse_dual_binding_mismatch_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if any(observation["planned_case_id"] is not None and observation["accepted_binding_id"] is not None for observation in item["required_observations"]))
        observation = next(item for item in predicate["required_observations"] if item["planned_case_id"] is not None and item["accepted_binding_id"] is not None)
        observation["accepted_binding_id"] = "unrelated-binding-id"
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, rf"^{re.escape(predicate['id'])}:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_predicate_expected_fact_mismatch_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        predicate = next(item for item in changed["supplement"]["predicate_contracts"] if item["id"] == "MO#actualproxy401")
        key = next(iter(predicate["expected"]))
        predicate["expected"][key] = "not the observed public fact"
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^MO#actualproxy401:OPTB06\.ACCEPTANCE$"):
            validate_model(changed)

    def test_negative_unmatched_u_receipt_query_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        request = next(item for item in changed["supplement"]["request_contracts"] if item["id"] == "SL-C03#request#26")
        row = next(item for item in changed["report"]["rows"] if item["id"] == "SL-C03")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        expected = request["query_expectation"]
        query_keys = set(expected["exact"]) | set(expected.get("bounded_numeric", {}))
        receipts = [item for item in capture["selection_evidence"]["proxy_receipts"] if item["method"] == request["method"] and urlsplit(item["path"]).path == request["path"] and set(_query_multimap(item["path"])) == query_keys and all(_query_multimap(item["path"]).get(key) == value for key, value in expected["exact"].items())]
        self.assertEqual(len(receipts), 1)
        receipt = receipts[0]
        receipt["path"] += ("&" if "?" in receipt["path"] else "?") + "uncontracted=1"
        self.assertEqual(urlsplit(receipt["path"]).path, request["path"])
        self.assertEqual(_query_multimap(receipt["path"]), {"uncontracted": ["1"]})
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{request['id']}:OPTB02\.CONNECTION_STATUS$"):
            validate_model(changed)

    def test_negative_target_signal_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        capture["result"]["signal"] = 15
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB05\.LIFECYCLE$"):
            validate_model(changed)

    def test_negative_target_duration_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        row = next(item for item in changed["report"]["rows"] if item["disposition"] == "execute")
        capture = _pointer(changed["owners"][row["owner"]], row["observation"]["pointer"])
        capture["result"]["elapsed_seconds"] = -1
        _mark_semantic_failure(changed)
        _repair_bundle(changed, {row["observation"]["artifact"]["path"]})
        with self.assertRaisesRegex(ValueError, rf"^{row['id']}:OPTB05\.CLOCK$"):
            validate_model(changed)

    def test_negative_stats_clock_reversal_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        phase = changed["supplement"]["phase_contract"]
        base_after = [
            _pointer(changed["owners"]["ST"], next(row for row in changed["report"]["rows"] if row["id"] == case_id)["observation"]["pointer"])["after_snapshot"]["at"]
            for case_id in phase["base_capture_ids"]
        ]
        phase["probe_import_completed"]["value"] = min(base_after) - 1
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^ST:OPTB04\.PHASE_ORDER$"):
            validate_model(changed)

    def test_negative_private_child_parent_generation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        correlation = next(item for item in changed["supplement"]["process_correlations"] if item["role"] == "private_child" and item["capture_id"] == "SL-C02")
        correlation["parent_host"]["start_identity"] = "unrelated-parent-generation"
        _repair_bundle(changed, {changed["_supplement_path"]})
        with self.assertRaisesRegex(ValueError, r"^SL-C02:OPTB02\.SELECTION$"):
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

    def test_negative_historical_session_default_proof_relationships(self):
        def wrong_project(proof):
            proof["inventory"]["query"]["project"][0] = "unrelated-project"

        def wrong_projected_identity(proof):
            proof["inventory"]["selected_project_id"] = "unrelated-project"

        def wrong_filter(proof):
            proof["inventory"]["query"]["order"][0] = "asc"

        def false_inventory_eligibility(proof):
            proof["inventory"]["ordered_session_ids"].pop()

        def wrong_explicit_order(proof):
            ids = proof["explicit_101"]["ordered_row_ids"]
            ids[0], ids[1] = ids[1], ids[0]

        def wrong_omitted_prefix(proof):
            ids = proof["omitted"]["ordered_row_ids"]
            ids[0], ids[1] = ids[1], ids[0]

        def wrong_source_pointer(proof):
            proof["source"]["pointers"]["omitted_stdout"] = "/unrelated/result/stdout"

        def wrong_qualification_descriptor(proof):
            proof["source"]["qualification"]["sha256"] = "0" * 64

        def wrong_body_descriptor(proof):
            proof["inventory"]["body"]["sha256"] = "0" * 64

        def altered_body_bytes(proof):
            body = proof["inventory"]["body_base64"]
            proof["inventory"]["body_base64"] = ("A" if body[0] != "A" else "B") + body[1:]

        for mutation, expected_guard in (
            (wrong_project, "OPTB02.CONNECTION_STATUS"),
            (wrong_projected_identity, "OPTB02.CONNECTION_STATUS"),
            (wrong_filter, "OPTB02.CONNECTION_STATUS"),
            (false_inventory_eligibility, "OPTB06.ACCEPTANCE"),
            (wrong_explicit_order, "OPTB04.SESSION_RESULT"),
            (wrong_omitted_prefix, "OPTB04.SESSION_RESULT"),
            (wrong_source_pointer, "OPTB01.VARIANT_MAP"),
            (wrong_qualification_descriptor, "OPTB05.PRIVACY"),
            (wrong_body_descriptor, "OPTB05.PRIVACY"),
            (altered_body_bytes, "OPTB05.PRIVACY"),
        ):
            with self.subTest(guard=expected_guard, mutation=mutation.__name__):
                changed = copy.deepcopy(self.bundle)
                mutation(changed["qualified_session_default_proof"])
                _repair_bundle(changed, {changed["_qualified_session_default_proof_path"]})
                with self.assertRaisesRegex(ValueError, rf"^SESSION_DEFAULT_PROOF:{expected_guard}$"):
                    validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        changed["_operation"]["public_tester_amendment"] = {"path": TESTER_AMENDMENT_PATH, "bytes": 1396, "sha256": "52fb9f7d6ba4254e1e00e3176867b48a2d1bf4e2edff8826f1ed894aa6097e81"}
        with self.assertRaisesRegex(ValueError, r"^OPERATION:OPTB01\.INPUT_REF$"):
            validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        changed["_operation"]["predecessor"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, r"^OPERATION:OPTB01\.INPUT_REF$"):
            validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        changed["supplement_amendment"]["public_tester_amendment"] = {"path": TESTER_AMENDMENT_V119_PATH, "bytes": 2584, "sha256": "29cd04e439cbad7224a127736e93673264f0b1b422ce9df0f67c9f842277acd5"}
        with self.assertRaisesRegex(ValueError, r"^AMENDMENT:OPTB01\.INPUT_REF$"):
            validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        parser_ref = next(item for item in changed["report"]["inputs"]["reuse_bindings"] if any(binding["id"] == "session-zero-max" for binding in changed["_documents"][item["path"]]["bindings"]))
        parser_binding = next(item for item in changed["_documents"][parser_ref["path"]]["bindings"] if item["id"] == "session-zero-max")
        parser_binding["owner"] = "session/list"
        _repair_bundle(changed, {parser_ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^session-zero-max:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        value_ref = next(item for item in changed["report"]["inputs"]["reuse_bindings"] if any(binding["id"] == "session-max-count-one" for binding in changed["_documents"][item["path"]]["bindings"]))
        value_binding = next(item for item in changed["_documents"][value_ref["path"]]["bindings"] if item["id"] == "session-max-count-one")
        value_binding["result"]["exit"] = 1
        _repair_bundle(changed, {value_ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:session/list:param:maxCount#variant-2#atom-1:OPTB06\.ACCEPTANCE$"):
            validate_model(changed)

        changed = copy.deepcopy(self.bundle)
        changed["oracles"]["accepted_use_assertions"]["additional-stats-project-dot-year"]["assertions"][0]["expected"]["semantic"]["exit"] = 1
        oracle_path = changed["report"]["inputs"]["oracles"]["path"]
        _repair_bundle(changed, {oracle_path})
        with self.assertRaisesRegex(ValueError, r"^additional-stats-project-dot-year:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_additional_auth_format_expectation_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["additional_accepted_uses"] if any(binding["id"] == "additional-auth-format-omitted" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "additional-auth-format-omitted")
        binding["independent_expected"]["format"] = "table"
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-0#atom-0:OPTB06\.ACCEPTANCE$"):
            validate_model(changed)

    def test_negative_parser_reuse_candidate_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["reuse_bindings"] if any(binding["id"] == "stats-inline-negative-days" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "stats-inline-negative-days")
        binding["original"]["argv_suffix"][-1] = "--days=-2"
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^stats-inline-negative-days:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_parser_reuse_qualification_descriptor_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["reuse_bindings"] if any(binding["id"] == "stats-inline-negative-days" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "stats-inline-negative-days")
        binding["source"]["qualification"]["sha256"] = "0" * 64
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^stats-inline-negative-days:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_additional_accepted_stream_descriptor_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["additional_accepted_uses"] if any(binding["id"] == "additional-auth-format-omitted" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "additional-auth-format-omitted")
        binding["result"]["stdout"]["sha256"] = "0" * 64
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-0#atom-0:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_additional_accepted_owner_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["additional_accepted_uses"] if any(binding["id"] == "additional-auth-format-omitted" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "additional-auth-format-omitted")
        binding["owner"] = "stats"
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-0#atom-0:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)

    def test_negative_additional_accepted_purpose_is_rejected(self):
        changed = copy.deepcopy(self.bundle)
        ref = next(item for item in changed["report"]["inputs"]["additional_accepted_uses"] if any(binding["id"] == "additional-auth-format-omitted" for binding in changed["_documents"][item["path"]]["bindings"]))
        binding = next(item for item in changed["_documents"][ref["path"]]["bindings"] if item["id"] == "additional-auth-format-omitted")
        binding["scope"] = "default format across all auth forms"
        _repair_bundle(changed, {ref["path"]})
        with self.assertRaisesRegex(ValueError, r"^remaining:cli:auth/list:param:format#variant-0#atom-0:OPTB01\.REUSE_SCOPE$"):
            validate_model(changed)


if __name__ == "__main__":
    unittest.main()
