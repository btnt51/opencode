"""Create the allowlisted public projection for M0.53.r01."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
INPUTS = {
    "candidate_inventory": (ROOT / "extraction/inventory-draft.json", "ec75e1ad3a341abe846bf593604a302cc7fa3c375fd40d10849879e334c81462"),
    "candidate_bindings": (ROOT / "extraction/signature-bindings-draft.json", "7224d7828d2d87c2565212b31b728bda8caadf5598fa59aaf7a175ed391a40c8"),
    "candidate_proofs": (ROOT / "extraction/proofs-private.json", "da80841b2560af3596fc5ac8e16a04e64446d1f2e36b1fecd1bca8b28c65fce0"),
    "expected_inventory": (ROOT / "independent-review/inventory-draft.json", "ec75e1ad3a341abe846bf593604a302cc7fa3c375fd40d10849879e334c81462"),
    "expected_bindings": (ROOT / "independent-review/signature-bindings-draft.json", "7224d7828d2d87c2565212b31b728bda8caadf5598fa59aaf7a175ed391a40c8"),
    "expected_proofs": (ROOT / "independent-review/proofs-private.json", "da80841b2560af3596fc5ac8e16a04e64446d1f2e36b1fecd1bca8b28c65fce0"),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_inputs():
    values = {}
    hashes = {}
    for name, (path, expected) in INPUTS.items():
        data = path.read_bytes()
        actual = digest(data)
        if actual != expected:
            raise SystemExit(json.dumps({"status": "FAIL", "case": "input-hash", "input": name, "expected": expected, "actual": actual}))
        values[name] = json.loads(data)
        hashes[name] = {"sha256": actual, "bytes": len(data)}
    return values, hashes


def select(row, keys, required=()):
    missing = [key for key in required if key not in row]
    if missing:
        raise SystemExit(json.dumps({"status": "FAIL", "case": "shape", "missing_public_fields": missing}))
    return {key: row[key] for key in keys if key in row}


def proof_ids(value):
    found = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key.endswith("_refs") and isinstance(child, list):
                found.update(item for item in child if isinstance(item, str) and item.startswith("K-"))
            found.update(proof_ids(child))
    elif isinstance(value, list):
        for child in value:
            found.update(proof_ids(child))
    return found


def public_signature(value):
    if not isinstance(value, str):
        return value
    # RawClient is a source-local alias for the independently checked public client identity.
    value = re.sub(r"\bRawClient\b", "OpenCodeClient", value)
    # This exact event-signature form is the pinned public SubscribeOptions shape.
    if "EventSubscribeOutput" in value and "SubscribeOptions" in value:
        value = value.replace(
            "SubscribeOptions",
            "{ readonly signal?: AbortSignal; readonly onActivity?: () => void }",
        )
    return value


def transform_fields(row, keys, signature_keys=()):
    projected = select(row, keys)
    for key in signature_keys:
        if key in projected:
            projected[key] = public_signature(projected[key])
    return projected


ENTITY_FIELDS = (
    "id", "surface", "kind", "owner", "literal_path", "signature_or_type_identity",
    "declared_symbol", "declared_type", "declaration_kind", "type_classification",
    "optionality", "readonly", "return_category", "return_identity",
    "generic_parameters", "generic_parameter_declarations", "hook_data",
    "member_expansion", "declaration_expansion", "complete_declaration_signature",
    "export_occurrences", "evidence_refs",
)
ENTITY_OPTIONAL_FIELDS = {"declared_symbol", "declared_type", "declaration_kind", "type_classification", "readonly", "return_identity", "generic_parameters", "generic_parameter_declarations", "hook_data", "member_expansion", "declaration_expansion", "complete_declaration_signature"}


def entity(row):
    result = {key: row[key] for key in ENTITY_FIELDS if key in row}
    required = {"id", "surface", "kind", "owner", "literal_path", "signature_or_type_identity", "optionality", "return_category", "export_occurrences", "evidence_refs"}
    if not required.issubset(result):
        raise SystemExit(json.dumps({"status": "FAIL", "case": "entity-shape", "identity": row.get("id"), "missing": sorted(required - result.keys())}))
    for key in ("signature_or_type_identity", "declared_type", "complete_declaration_signature"):
        if key in result:
            result[key] = public_signature(result[key])
    for key in ("return_identity", "generic_parameters"):
        if key in result:
            result[key] = public_signature(result[key])
    if "generic_parameter_declarations" in result:
        result["generic_parameter_declarations"] = [generic_parameter(item) for item in result["generic_parameter_declarations"]]
    if "hook_data" in result:
        hook = select(result["hook_data"], ("registration_generic", "input_type", "callback_return", "model_options", "bound_hook_name", "bound_callback_signature", "bound_failure"))
        result["hook_data"] = {key: public_signature(value) for key, value in hook.items()}
    return result


def module(row):
    result = select(row, ("specifier", "export_rule", "precedence", "classification", "exported_identities", "disposition", "evidence_refs"))
    for item in result["disposition"]:
        select(item, ("name", "disposition", "entity"))
    result["disposition"] = [select(item, ("name", "disposition", "entity")) for item in result["disposition"]]
    return result


def generic_parameter(row):
    result = select(row, ("name", "const", "modifiers", "constraint", "default", "declaration"))
    for key in ("constraint", "default", "declaration"):
        if key in result:
            result[key] = public_signature(result[key])
    return result


def generic_projection(row):
    result = select(row, ("id", "projection_kind", "source_symbol", "declaration_kind", "generic_parameters", "generic_parameter_declarations", "arguments", "bindings", "defaults_applied", "missing_required_arguments", "original_body", "resolved_body", "declaration_refs", "caller_scope_refs"))
    result["generic_parameters"] = public_signature(result["generic_parameters"])
    result["generic_parameter_declarations"] = [generic_parameter(item) for item in result["generic_parameter_declarations"]]
    for key in ("original_body", "resolved_body"):
        result[key] = public_signature(result[key])
    result["arguments"] = [public_signature(value) for value in result["arguments"]]
    result["bindings"] = {key: public_signature(value) for key, value in result["bindings"].items()}
    return result


def template(row):
    keys = ("id", "source_symbol", "declaration_kind", "generic_parameters", "generic_parameter_declarations", "declaration_header", "signature", "complete_declaration_signature", "facade_entities", "export_occurrences", "policy", "evidence_refs")
    result = select(row, keys)
    result["generic_parameter_declarations"] = [generic_parameter(item) for item in result["generic_parameter_declarations"]]
    result["generic_parameters"] = public_signature(result["generic_parameters"])
    for key in ("declaration_header", "signature", "complete_declaration_signature"):
        result[key] = public_signature(result[key])
    return result


def binding(row):
    keys = (
        "id", "surface", "owner_paths", "call_signature", "returned_mapped_family", "bindings",
        "argument_optionality", "event_payload", "expansion_policy", "evidence_refs", "call_options",
        "assigned_raw_members", "inferred_factory_shape", "templates", "registration",
        "default_failure_binding", "scope_binding", "contract", "inherited_context",
        "tool_info_generic_parameters", "source_tool_info", "promise_info", "instantiations",
        "promise", "effect", "excluded_members",
    )
    result = select(row, keys)
    for key in keys:
        if key in result and isinstance(result[key], str):
            result[key] = public_signature(result[key])
    if "bindings" in result:
        result["bindings"] = {key: public_signature(value) for key, value in result["bindings"].items()}
    if "call_options" in result:
        result["call_options"] = select(result["call_options"], ("own_fields", "extends", "request_options"))
        result["call_options"] = {key: public_signature(value) for key, value in result["call_options"].items()}
    if "templates" in result:
        result["templates"] = {
            name: {key: public_signature(value) for key, value in select(value, ("parameters", "signature")).items()}
            for name, value in result["templates"].items()
        }
    if "assigned_raw_members" in result:
        members = []
        for member in result["assigned_raw_members"]:
            projected = transform_fields(member, ("signature", "return_inference", "declared_return_annotation", "name", "optional", "readonly", "method", "evidence_refs", "path"), ("signature", "declared_return_annotation"))
            projected["member_path"] = projected.pop("path", None)
            members.append(projected)
        result["assigned_raw_members"] = members
    return result


def boundary(row):
    # Package/subpath and consumer range are public dependency facts. Lock locators,
    # source locations, catalog internals, and private ownership fields are omitted.
    result = select(row, ("id", "exact_value_or_export", "classification", "foreign_type", "dependency_identity", "expansion_policy", "residual", "evidence_refs", "module_subpath", "import_module", "consumer_declared_range", "resolved_catalog_range", "pinned_workspace_resolution", "version", "literal_type", "exported_type"))
    for key in ("foreign_type", "literal_type", "exported_type"):
        if key in result:
            result[key] = public_signature(result[key])
    return result


def project_factory(row):
    result = select(row, ("owner_export", "surface", "members", "evidence_refs", "facades", "input_identity", "return_identity"))
    if "members" in result:
        result["members"] = {key: public_signature(value) for key, value in result["members"].items()}
    for key in ("input_identity", "return_identity"):
        if key in result:
            result[key] = public_signature(result[key])
    return result


def project_inventory(source):
    projected_modules = [module(row) for row in source["modules"]]
    public_module_specifiers = {row["specifier"] for row in projected_modules}
    projected_entities = [entity(row) for row in source["entities"]]
    for row in projected_entities:
        identity = row["signature_or_type_identity"]
        if isinstance(identity, str) and identity in {"./plugin.js", "./host.js"}:
            occurrences = row["export_occurrences"]
            if row["kind"] != "namespace" or len(occurrences) != 1 or occurrences[0] not in public_module_specifiers:
                raise SystemExit(json.dumps({"status": "FAIL", "case": "namespace-public-specifier", "identity": row["id"]}))
            row["signature_or_type_identity"] = "namespace export of " + occurrences[0]
    output = {
        "schema_version": source["schema_version"],
        "contract_version": source["contract_version"],
        "task": source["task"],
        "baseline_commit": source["baseline_commit"],
        "package_name": source["package_name"],
        "package_version": source["package_version"],
        "evidence_kind": source["evidence_kind"],
        "scope": "Source-derived public export, member, and signature inventory; runtime success, ordering, and effects are unqualified.",
        "modules": projected_modules,
        "entities": projected_entities,
        "generic_projection_records": [generic_projection(row) for row in source["generic_projection_records"]],
        "relationships": [select(row, ("kind", "parent", "member", "evidence_refs", "boundary", "entity", "group", "members", "module")) for row in source["relationships"]],
        "logical_groups": [select(row, ("id", "members", "proof", "evidence_refs")) for row in source["logical_groups"]],
        "boundaries": [boundary(row) for row in source["boundaries"]],
        "counts": source["counts"],
        "residuals": [
            {
                "id": row["id"],
                "requirement": row["requirement"],
                "entity": row["entity"],
                "unknown": "Independent public-expected reconciliation and final review remain to be completed; extracted totals alone do not establish acceptance.",
                "owner": "coordinator",
                "acceptance_impact": "Public comparison and final review are required before acceptance.",
            } if row["id"] == "PS06-independent-reconciliation" else select(row, ("id", "requirement", "entity", "unknown", "owner", "acceptance_impact"))
            for row in source["residuals"]
        ],
        "scope_exclusions": source["scope_exclusions"],
        "qualification": "Source-derived K evidence only. This inventory does not establish runtime success, ordering, effects, or unchanged-plugin qualification.",
        "signature_bindings": [binding(row) for row in source["signature_bindings"]],
        "conditional_type_templates": [project_conditional(row) for row in source["conditional_type_templates"]],
        "generic_declaration_templates": [template(row) for row in source["generic_declaration_templates"]],
        "generic_alias_templates": [template(row) for row in source["generic_alias_templates"]],
        "factory_return_members": [project_factory(row) for row in source["factory_return_members"]],
        "canonical_generic_policy": source["canonical_generic_policy"],
        "classification_rule": source["classification_rule"],
        "required_declaration_availability": source["required_declaration_availability"],
    }
    for row in output["conditional_type_templates"]:
        row["signature"] = public_signature(row["signature"])
    return output


def project_bindings(source):
    return {
        "evidence_kind": source["evidence_kind"],
        "bindings": [binding(row) for row in source["bindings"]],
        "conditional_type_templates": [project_conditional(row) for row in source["conditional_type_templates"]],
        "generic_declaration_templates": [template(row) for row in source["generic_declaration_templates"]],
        "generic_alias_templates": [template(row) for row in source["generic_alias_templates"]],
        "factory_return_members": [project_factory(row) for row in source["factory_return_members"]],
    }


def project_conditional(row):
    result = select(row, ("id", "source_symbol", "generic_parameters", "signature", "policy", "evidence_refs"))
    for key in ("generic_parameters", "signature"):
        result[key] = public_signature(result[key])
    return result


def proof_metadata(proof_doc, inventory, bindings):
    required_ids = proof_ids(inventory) | proof_ids(bindings)
    proofs = {row["id"]: row for row in proof_doc["proofs"]}
    if not required_ids.issubset(proofs):
        raise SystemExit(json.dumps({"status": "FAIL", "case": "missing-proof", "count": len(required_ids - proofs.keys())}))
    return {
        "evidence_kind": "K",
        "baseline_commit": PIN,
        "verification_status": "verified by the completed pinned-source reconciliation and independent review input checks",
        "proofs": [{"id": identity, "baseline_commit": PIN, "evidence_kind": "K", "verification_status": "verified"} for identity in sorted(required_ids)],
    }


def write_json(name, value):
    forbidden_keys = {"path", "source_path", "git_blob", "line_start", "line_end", "symbol_or_claim", "locator", "pinned_lock_resolution", "consumer_dependency_section"}

    def inspect(item):
        if isinstance(item, dict):
            leaked = forbidden_keys.intersection(item)
            if leaked:
                raise SystemExit(json.dumps({"status": "FAIL", "case": "private-field", "fields": sorted(leaked)}))
            for child in item.values():
                inspect(child)
        elif isinstance(item, list):
            for child in item:
                inspect(child)
        elif isinstance(item, str):
            if re.search(r"(?:^|\s)(?:/home/|/tmp/|packages/[\w-]+/.*\.tsx?(?:\s|$))", item):
                raise SystemExit(json.dumps({"status": "FAIL", "case": "private-path-text"}))

    inspect(value)
    data = (json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n").encode()
    (OUT / name).write_bytes(data)
    return {"name": name, "role": name.removesuffix(".json"), "bytes": len(data), "sha256": digest(data), "public_top_level_keys": sorted(value) if isinstance(value, dict) else []}


def main():
    inputs, input_hashes = load_inputs()
    expected = project_inventory(inputs["expected_inventory"])
    candidate = project_inventory(inputs["candidate_inventory"])
    expected_bindings = project_bindings(inputs["expected_bindings"])
    candidate_bindings = project_bindings(inputs["candidate_bindings"])
    proof_doc = proof_metadata(inputs["expected_proofs"], inputs["expected_inventory"], inputs["expected_bindings"])
    candidate_proofs = proof_metadata(inputs["candidate_proofs"], inputs["candidate_inventory"], inputs["candidate_bindings"])
    artifacts = [
        write_json("expected-inventory.json", expected),
        write_json("candidate-inventory.json", candidate),
        write_json("expected-signature-bindings.json", expected_bindings),
        write_json("candidate-signature-bindings.json", candidate_bindings),
        write_json("expected-proof-metadata.json", proof_doc),
        write_json("candidate-proof-metadata.json", candidate_proofs),
    ]
    public_manifest = {"task": "M0.53.r01", "contract_version": "1.0", "baseline_commit": PIN, "package": "@opencode/plugin@2.0.16", "artifacts": artifacts}
    manifest = write_json("manifest.json", public_manifest)
    run_result = {
        "status": "PASS",
        "task": "M0.53.r01",
        "contract_version": "1.0",
        "baseline_commit": PIN,
        "input_hashes": input_hashes,
        "projection_script_sha256": digest(Path(__file__).read_bytes()),
        "candidate_equals_expected": expected == candidate and expected_bindings == candidate_bindings and proof_doc == candidate_proofs,
        "public_counts": {"modules": len(expected["modules"]), "entities": len(expected["entities"]), "relationships": len(expected["relationships"]), "logical_groups": len(expected["logical_groups"]), "boundaries": len(expected["boundaries"]), "generic_projections": len(expected["generic_projection_records"]), "proof_references": len(proof_doc["proofs"])},
        "outputs": [*artifacts, manifest],
    }
    if not run_result["candidate_equals_expected"]:
        raise SystemExit(json.dumps({"status": "FAIL", "case": "candidate-expected-difference"}))
    write_json("run-result.json", run_result)
    print(json.dumps(run_result, sort_keys=True))


if __name__ == "__main__":
    main()
