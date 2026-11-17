"""Public preparation-package checks for M0.29.c.

These checks validate only the frozen input package. They do not run fixtures,
applications, or claim that capture-required behavior has been observed.
"""

import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path


PACKAGE_FILES = (
    "input-manifest.json",
    "obligations.json",
    "case-plan.json",
    "execution-mask.json",
    "reuse-bindings.json",
    "predicate-contracts.json",
    "fixtures.json",
    "observation-schema.json",
)
NORMATIVE_FILE = "original-obligations-source.json"
MANIFEST_BYTES = 13558
MANIFEST_SHA256 = "cce80cedd251fc785eeae9a5ae2a55b1d75f234d7cad248d0150426011a6ea0a"
NORMATIVE_BYTES = 330590
NORMATIVE_SHA256 = "7e55b6b0e9cceda2e2939fc1d44b000e4eb97de6eea28751d334990c4cada69e"
ALLOWED_GUARDS = {
    "OPTC01.DECLARATION",
    "OPTC01.VARIANT",
    "OPTC01.REUSE_SCOPE",
    "OPTC02.SELECTION",
    "OPTC03.ANSWER",
    "OPTC04.LITERAL",
    "OPTC04.RESET",
    "OPTC05.INPUT_REF",
    "OPTC05.PRIVACY",
    "OPTC05.SCHEMA",
    "OPTC06.READINESS",
}
REUSE_ROWS = {
    "F01": "auth-login-answer-single",
    "F06": "auth-login-answer-omitted",
    "F08": "auth-login-answer-repeated",
    "F09": "auth-login-answer-malformed",
    "mcp-auth-missing-name": "mcp-auth-name-omitted",
    "mcp-logout-missing-name": "mcp-logout-name-omitted",
    "qualified-mcp-auth-8": "mcp-auth-name-valid",
    "qualified-mcp-logout-14": "mcp-logout-name-valid",
}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _reject(subject, guard):
    raise ValueError(f"{subject}:{guard}")


def _read_json(path, subject):
    try:
        raw = Path(path).read_bytes()
        return json.loads(raw), raw
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{subject}:OPTC05.INPUT_REF") from error


def _same_declared_locator(actual_path, expected_path):
    same_path = actual_path == expected_path
    root = "/home/btnt51/ai/opencode/"
    if isinstance(expected_path, str) and expected_path.startswith(root):
        same_path = same_path or actual_path == expected_path[len(root) :]
    return same_path


def _same_public_ref(actual, expected):
    return (
        isinstance(actual, dict)
        and isinstance(expected, dict)
        and _same_declared_locator(actual.get("path"), expected.get("path"))
        and actual.get("bytes") == expected.get("bytes")
        and actual.get("sha256") == expected.get("sha256")
    )


def _resolve_declared_literals(argv, case, recipe, normalization):
    resolved = []
    u_endpoint = next((profile.get("endpoint") for profile in recipe.get("profiles", []) if profile.get("id") == "U"), None)
    for token in argv:
        refused = recipe.get("refused_endpoint")
        replacements = {
            "$U": u_endpoint,
            "$MCP_URL": normalization.get("MCP_URL_literal"),
        }
        if "$REFUSED" in token:
            if (
                not isinstance(refused, dict)
                or type(refused.get("port")) is not int
                or not 1 <= refused["port"] <= 65535
                or refused.get("precondition") != "reserve-then-release-owned-port-and-observe-no-listener"
            ):
                _reject(case, "OPTC04.LITERAL")
            replacements["$REFUSED"] = f"http://127.0.0.1:{refused['port']}"
        for marker, value in replacements.items():
            if marker in token:
                if not value:
                    _reject(case, "OPTC04.LITERAL")
                token = token.replace(marker, value)
        resolved.append(token)
    return resolved


def _result_projection(result):
    return {key: result.get(key) for key in ("exit_code", "signal", "timed_out", "output_limited")}


def _reuse_purpose_matches(binding_id, purpose):
    expected = {
        "F01": ("a=b", "consumed"),
        "F06": ("hidden default", "base"),
        "F08": ("last", "repeated"),
        "F09": ("malformed", "rejected"),
        "mcp-auth-missing-name": ("required-positional-name-omission-only",),
        "mcp-logout-missing-name": ("required-positional-name-omission-only",),
    }.get(binding_id, ())
    if binding_id == "qualified-mcp-auth-8":
        return isinstance(purpose, dict) and purpose.get("kind") == "valid-name-genuine-auth" and purpose.get("name") == "owned" and "no empty-name" in purpose.get("scope", "")
    if binding_id == "qualified-mcp-logout-14":
        return isinstance(purpose, dict) and purpose.get("kind") == "valid-name-genuine-logout" and purpose.get("name") == "owned" and "no empty-name" in purpose.get("scope", "")
    return isinstance(purpose, str) and all(term in purpose for term in expected)


def _reuse_qualification_matches(binding_id, contract, binding):
    qualification = binding.get("qualification", {})
    if contract.get("schema") == "legacy-cli-parser-process-descriptor":
        witness = binding.get("source_witness", {})
        judgment = witness.get("qualification_judgment", {})
        judgment_value = judgment.get("value", {})
        expected_pointer = {
            "mcp-auth-missing-name": "/judgments/48",
            "mcp-logout-missing-name": "/judgments/49",
        }.get(binding_id)
        return (
            qualification.get("status") == "accepted"
            and qualification.get("capture_case_qualification") == "unproven"
            and _same_public_ref(qualification.get("source"), contract.get("qualification"))
            and expected_pointer is not None
            and judgment.get("pointer") == expected_pointer
            and bool(judgment_value.get("id"))
            and bool(judgment_value.get("owner"))
            and judgment_value.get("reference_qualified") is True
            and judgment_value.get("rust_qualified") is False
            and (binding.get("qualification_judgment") is None or binding.get("qualification_judgment") == judgment)
        )
    if contract.get("schema") == "qualified-form-process-step":
        return (
            qualification.get("accepted") is contract.get("qualification_accepted")
            and _same_public_ref(qualification.get("source"), contract.get("qualification"))
        )
    return False


def load_public_bundle(manifest_path: str) -> dict:
    """Read the exact public allowlist and verify its frozen descriptors."""
    manifest_file = Path(manifest_path)
    if manifest_file.name != "input-manifest.json":
        _reject("input-manifest", "OPTC05.PRIVACY")
    manifest, manifest_raw = _read_json(manifest_file, "input-manifest")
    if len(manifest_raw) != MANIFEST_BYTES or _digest(manifest_raw) != MANIFEST_SHA256:
        _reject("input-manifest", "OPTC05.INPUT_REF")

    base = manifest_file.parent
    expected_documents = set(PACKAGE_FILES) - {"input-manifest.json"}
    documents = manifest.get("documents")
    if not isinstance(documents, dict) or set(documents) != expected_documents:
        _reject("input-manifest", "OPTC05.PRIVACY")

    decoded = {}
    raw_documents = {"input-manifest.json": manifest_raw}
    for name in PACKAGE_FILES[1:]:
        ref = documents.get(name)
        if not isinstance(ref, dict) or ref.get("path") != name:
            _reject(name, "OPTC05.PRIVACY")
        path = base / name
        try:
            raw = path.read_bytes()
        except OSError as error:
            raise ValueError(f"{name}:OPTC05.INPUT_REF") from error
        if len(raw) != ref.get("bytes") or _digest(raw) != ref.get("sha256"):
            _reject(name, "OPTC05.INPUT_REF")
        try:
            decoded[name] = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ValueError(f"{name}:OPTC05.INPUT_REF") from error
        raw_documents[name] = raw

    normative_ref = manifest.get("normative_source")
    if not isinstance(normative_ref, dict) or normative_ref.get("path") != NORMATIVE_FILE:
        _reject("normative_source", "OPTC05.PRIVACY")
    if normative_ref.get("bytes") != NORMATIVE_BYTES or normative_ref.get("sha256") != NORMATIVE_SHA256:
        _reject("normative_source", "OPTC05.INPUT_REF")
    normative_path = base / NORMATIVE_FILE
    try:
        normative_raw = normative_path.read_bytes()
    except OSError as error:
        raise ValueError(f"{NORMATIVE_FILE}:OPTC05.INPUT_REF") from error
    if len(normative_raw) != NORMATIVE_BYTES or _digest(normative_raw) != NORMATIVE_SHA256:
        _reject(NORMATIVE_FILE, "OPTC05.INPUT_REF")
    try:
        normative_source = json.loads(normative_raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"{NORMATIVE_FILE}:OPTC05.INPUT_REF") from error

    return {
        "manifest": manifest,
        "obligations": decoded["obligations.json"],
        "plan": decoded["case-plan.json"],
        "mask": decoded["execution-mask.json"],
        "reuse": decoded["reuse-bindings.json"],
        "predicates": decoded["predicate-contracts.json"],
        "fixtures": decoded["fixtures.json"],
        "observation_schema": decoded["observation-schema.json"],
        "normative_source": normative_source,
        "document_bytes": raw_documents,
        "normative_source_bytes": normative_raw,
    }


def validate_inputs(bundle: dict) -> None:
    """Validate public inputs without reading files or executing fixture data."""
    try:
        manifest = bundle["manifest"]
        obligations = bundle["obligations"]
        plan = bundle["plan"]
        mask = bundle["mask"]
        reuse = bundle["reuse"]
        predicates = bundle["predicates"]
        fixtures = bundle["fixtures"]
        schema = bundle["observation_schema"]
        source = bundle["normative_source"]
    except (KeyError, TypeError):
        _reject("bundle", "OPTC05.SCHEMA")

    document_bytes = bundle.get("document_bytes", {})
    document_refs = manifest.get("documents")
    if (
        not isinstance(document_refs, dict)
        or set(document_refs) != set(PACKAGE_FILES) - {"input-manifest.json"}
        or set(document_bytes) != set(PACKAGE_FILES)
        or manifest.get("normative_source", {}).get("path") != NORMATIVE_FILE
        or manifest.get("normative_source", {}).get("bytes") != NORMATIVE_BYTES
        or manifest.get("normative_source", {}).get("sha256") != NORMATIVE_SHA256
        or bundle.get("normative_source_bytes") is None
        or len(bundle["normative_source_bytes"]) != NORMATIVE_BYTES
        or _digest(bundle["normative_source_bytes"]) != NORMATIVE_SHA256
    ):
        _reject("bundle", "OPTC05.PRIVACY")
    for name, ref in document_refs.items():
        if ref.get("path") != name:
            _reject(name, "OPTC05.PRIVACY")
        raw = document_bytes.get(name)
        if raw is None or len(raw) != ref.get("bytes") or _digest(raw) != ref.get("sha256"):
            _reject(name, "OPTC05.INPUT_REF")

    if manifest.get("task") != "M0.29.c" or manifest.get("version") != "1.1.4" or manifest.get("baseline_commit") != source.get("baseline_commit"):
        _reject("manifest", "OPTC05.SCHEMA")
    if manifest.get("counts") != {"records": 21, "variants": 65, "planned_rows": 80}:
        _reject("manifest", "OPTC05.SCHEMA")
    normative_counts = source.get("counts", {})
    if (
        normative_counts.get("records") != 21
        or normative_counts.get("variants") != 65
        or normative_counts.get("planned_rows") != 80
        or normative_counts.get("execute") != 72
        or normative_counts.get("accepted_reuse") != 8
        or manifest.get("execute_count") != 72
        or manifest.get("accepted_reuse_count") != 8
    ):
        _reject("normative_source", "OPTC05.SCHEMA")

    records = obligations.get("records", [])
    original_records = source.get("original_records", [])
    if records != original_records or len(records) != 21:
        _reject("obligations", "OPTC01.DECLARATION")

    variant_bindings = obligations.get("variant_bindings", [])
    contracts = source.get("variant_contracts", {})
    variant_map = {item.get("id"): item for item in variant_bindings}
    if len(variant_bindings) != 65 or len(variant_map) != 65 or len(contracts) != 65:
        _reject("obligations", "OPTC01.VARIANT")
    record_map = {item.get("id"): item for item in records}
    for variant_id, contract in contracts.items():
        item = variant_map.get(variant_id)
        if not item or item.get("literal_variant") != contract.get("literal_variant"):
            _reject(variant_id, "OPTC01.VARIANT")
        planned = set(item.get("planned_case_ids", []))
        required = set(contract.get("required_case_ids", []))
        if not required.issubset(planned):
            _reject(variant_id, "OPTC01.VARIANT")
        record_id = contract.get("record_id")
        if record_id not in record_map or item.get("record_id", record_id) != record_id:
            _reject(variant_id, "OPTC01.VARIANT")

    cases = plan.get("cases", [])
    mask_rows = mask.get("rows", [])
    case_contracts = {item.get("id"): item for item in source.get("case_contracts", [])}
    case_map = {item.get("id"): item for item in cases}
    mask_map = {item.get("case_id"): item for item in mask_rows}
    if len(cases) != 80 or len(case_map) != 80 or len(mask_rows) != 80 or len(mask_map) != 80:
        _reject("case-plan", "OPTC05.SCHEMA")
    if set(case_map) != set(case_contracts) or set(mask_map) != set(case_map):
        _reject("case-plan", "OPTC05.SCHEMA")

    for case_id, case in case_map.items():
        contract = case_contracts[case_id]
        reset_id = case.get("reset_recipe_id")
        recipe = next((item for item in fixtures.get("reset_recipes", []) if item.get("id") == reset_id), {})
        expected_argv = _resolve_declared_literals(contract.get("argv_contract", []), case_id, recipe, source.get("normalization", {}))
        if case.get("argv") != expected_argv:
            _reject(case_id, "OPTC04.LITERAL")
        if case.get("disposition") != contract.get("disposition") or mask_map[case_id].get("disposition") != contract.get("disposition"):
            _reject(case_id, "OPTC01.REUSE_SCOPE")
        expected_outcome = "capture_required" if contract.get("disposition") == "execute" else "qualified_historical_observation"
        if case.get("outcome_status") != expected_outcome:
            _reject(case_id, "OPTC06.READINESS")
        selection = case.get("selection_contract", {})
        requirement = contract.get("selection_requirement")
        expected_profile = {"V": "V", "private": "private", "U_if_admitted": "U"}.get(requirement)
        if expected_profile and (
            selection.get("selected_profile") != expected_profile
            or selection.get("evidence") != "actual-endpoint-and-public-account-readbacks"
        ):
            _reject(case_id, "OPTC02.SELECTION")
        if requirement == "U_if_admitted" and selection.get("client_environment_profile") != "V":
            _reject(case_id, "OPTC02.SELECTION")
        if requirement == "private" and selection.get("client_environment_profile") != "private":
            _reject(case_id, "OPTC02.SELECTION")

    for variant_id, contract in contracts.items():
        item = variant_map[variant_id]
        record_id = contract.get("record_id")
        variant_index = contract.get("variant_index")
        for case_id in set(item.get("planned_case_ids", [])):
            case = case_map.get(case_id)
            purposes = case.get("purposes", []) if case else []
            if not case or not any(purpose.get("record_id") == record_id and variant_index in purpose.get("variant_indexes", []) for purpose in purposes):
                _reject(variant_id, "OPTC01.VARIANT")

    reset_recipes = {item.get("id"): item for item in fixtures.get("reset_recipes", [])}
    reset_contracts = {item.get("id"): item for item in source.get("reset_contracts", [])}
    if len(reset_recipes) != 72 or set(reset_recipes) != set(reset_contracts):
        _reject("reset_recipes", "OPTC04.RESET")
    for reset_id, recipe in reset_recipes.items():
        contract = reset_contracts[reset_id]
        if (
            recipe.get("fresh_root") != contract.get("fresh_root")
            or recipe.get("before_each_row") != contract.get("before_each_row")
            or recipe.get("copy_credential_storage") == contract.get("never_copy_credential_storage")
        ):
                _reject(reset_id, "OPTC04.RESET")
        case_id = contract.get("case_id")
        if case_map.get(case_id, {}).get("reset_recipe_id") != reset_id:
            _reject(reset_id, "OPTC04.RESET")

    operation_locations = {}
    for reset_id, recipe in reset_recipes.items():
        for profile in recipe.get("profiles", []):
            for index, operation in enumerate(profile.get("operations", [])):
                operation_locations[operation.get("id")] = {
                    "reset_id": reset_id,
                    "profile": profile.get("id"),
                    "index": index,
                    "operation": operation,
                }
    typed_bindings = fixtures.get("typed_bindings", [])
    binding_names = [item.get("name") for item in typed_bindings]
    if not typed_bindings or len(binding_names) != len(set(binding_names)):
        _reject("typed_bindings", "OPTC02.SELECTION")
    for binding in typed_bindings:
        if binding.get("type") == "credential_id":
            producer = binding.get("producer_operation")
            readback = binding.get("readback_operation")
            producer_location = operation_locations.get(producer)
            readback_location = operation_locations.get(readback)
            constraints = set(binding.get("constraints", []))
            consumers = binding.get("argv_consumers", [])
            positions = binding.get("permitted_credential_positions", [])
            if not producer_location or not readback_location or producer_location["reset_id"] != readback_location["reset_id"] or producer_location["profile"] != readback_location["profile"]:
                _reject(binding.get("name", "typed_binding"), "OPTC02.SELECTION")
            case_id = producer_location["reset_id"].removesuffix(".reset")
            if case_id not in case_map or case_map[case_id].get("reset_recipe_id") != producer_location["reset_id"]:
                _reject(binding.get("name", "typed_binding"), "OPTC02.SELECTION")
            requirement = binding.get("requirement", "auth-profile-credential-seed")
            producer_operation = producer_location["operation"]
            target = operation_locations.get(producer_operation.get("alias_of")) if producer_operation.get("alias_of") else next(
                (
                    entry
                    for entry in operation_locations.values()
                    if entry["reset_id"] == producer_location["reset_id"]
                    and entry["profile"] == producer_location["profile"]
                    and entry["operation"].get("kind") == "cli"
                    and entry["operation"].get("argv") == case_map[case_id].get("argv")
                ),
                None,
            )
            if requirement == "conditional-on-target-success-never-a-pretarget-setup-requirement":
                target_operation = target["operation"] if target else {}
                valid_order = (
                    producer_operation.get("alias_of") == target_operation.get("id")
                    and target_operation.get("producer_alias") == producer
                    and readback_location["index"] > target["index"]
                    and not consumers
                    and not positions
                    and {"nonempty", "stable-after-restart"}.issubset(constraints)
                    and binding.get("selector", {}).get("method") == "oauth"
                )
            elif requirement == "required-setup-binding":
                valid_order = (
                    bool(target)
                    and producer_location["index"] < readback_location["index"] < target["index"]
                    and {"nonempty", "stable-after-restart"}.issubset(constraints)
                    and binding.get("selector", {}).get("method") == "oauth"
                )
            else:
                valid_order = (
                    producer_location["index"] < readback_location["index"]
                    and binding.get("selector", {}).get("integration_id")
                    and {"nonempty", "distinct-from-existing", "stable-after-binding"}.issubset(constraints)
                )
            if (
                not valid_order
                or { (x.get("case_id"), x.get("operation_id"), x.get("position")) for x in consumers }
                != { (x.get("case_id"), x.get("operation_id"), x.get("position")) for x in positions }
                or any(
                    consumer.get("case_id") not in case_map
                    or consumer.get("operation_id") != f"{consumer.get('case_id')}.target"
                    or consumer.get("permitted_type") != binding.get("type")
                    or consumer.get("position", -1) < 0
                    or consumer.get("position", -1) >= len(case_map.get(consumer.get("case_id"), {}).get("argv", []))
                    or case_map.get(consumer.get("case_id"), {}).get("argv", [])[consumer.get("position", -1)] != {"binding": binding.get("name")}
                    or case_map.get(consumer.get("case_id"), {}).get("reset_recipe_id") != producer_location["reset_id"]
                    or case_map.get(consumer.get("case_id"), {}).get("selection_contract", {}).get("selected_profile") != producer_location["profile"]
                    for consumer in consumers
                )
            ):
                _reject(binding.get("name", "typed_binding"), "OPTC02.SELECTION")
        elif binding.get("type") == "integration_id":
            selector = binding.get("selector", {})
            readback_location = operation_locations.get(binding.get("readback_operation"))
            if (
                not readback_location
                or readback_location["reset_id"].removesuffix(".reset") not in case_map
                or not binding.get("readback_operation", "").endswith(".mcp-list")
                or readback_location["operation"].get("kind") != "http"
                or readback_location["operation"].get("method") != "GET"
                or readback_location["operation"].get("path") != "/api/mcp"
                or selector != {"field": "integrationID", "membership": "sole-match", "name": "owned"}
                or "producer_operation" in binding
            ):
                _reject(binding.get("name", "typed_binding"), "OPTC02.SELECTION")
        else:
            _reject(binding.get("name", "typed_binding"), "OPTC02.SELECTION")

    expected_reuse = source.get("reuse_contracts", [])
    bindings = reuse.get("bindings", [])
    if len(expected_reuse) != 8 or reuse.get("accepted_reuse_count") != 8:
        _reject("reuse-bindings", "OPTC01.REUSE_SCOPE")
    reused = {item.get("id"): item for item in bindings if item.get("eligible_row")}
    if len(reused) != 8:
        _reject("reuse-bindings", "OPTC01.REUSE_SCOPE")
    for contract in expected_reuse:
        binding_id = contract.get("binding_id")
        binding = reused.get(binding_id)
        if (
            not binding
            or binding.get("eligible_row") != REUSE_ROWS.get(binding_id)
            or binding.get("source_witness") != contract
            or not _reuse_purpose_matches(binding_id, binding.get("purpose"))
        ):
            _reject(binding_id or "reuse", "OPTC01.REUSE_SCOPE")
        result = contract.get("result", {})
        if contract.get("schema") == "legacy-mcp-managed-command":
            member = contract.get("report_member", {})
            required_result = (
                "exit_code",
                "duration_seconds",
                "stdout_sha256",
                "stderr_sha256",
                "fallback_termination",
                "reaped",
                "signal",
                "timed_out",
                "termination",
            )
            actual_result = binding.get("result_descriptor", {})
            if (
                binding.get("argv") != contract.get("argv")
                or binding.get("full_argv") != contract.get("full_argv")
                or binding.get("original_launcher_argv") != contract.get("full_argv", [])[: len(binding.get("original_launcher_argv", []))]
                or binding.get("runtime_prefix") != contract.get("runtime_prefix")
                or binding.get("cwd") != contract.get("cwd")
                or binding.get("environment_overlay") != contract.get("environment")
                or binding.get("pointer") != contract.get("observation_pointer")
                or not _same_public_ref(binding.get("qualification", {}).get("source"), contract.get("qualification"))
                or binding.get("qualification_observation_pointer") != contract.get("qualification_pointer")
                or not _same_public_ref(binding.get("archive"), contract.get("report_archive"))
                or binding.get("member") != {"path": member.get("name"), "bytes": member.get("bytes"), "sha256": member.get("sha256")}
                or binding.get("result_descriptor", {}).get("kind") != "legacy-mcp-managed-command"
                or any(actual_result.get(key) != result.get(key) for key in required_result)
                or binding.get("stream_descriptors", {}).get("stdout", {}).get("sha256") != result.get("stdout_sha256")
                or binding.get("stream_descriptors", {}).get("stderr", {}).get("sha256") != result.get("stderr_sha256")
                or binding.get("qualification", {}).get("accepted") is not contract.get("qualification_accepted")
                or binding.get("state_evidence") is None
                or binding.get("new_execution_claimed") is not False
                or binding.get("new_u_execution_claimed") is not False
                or binding.get("new_endpoint_execution_claimed") is not False
            ):
                _reject(binding_id, "OPTC01.REUSE_SCOPE")
            continue

        expected_marker = contract.get("marker")
        marker_after = expected_marker.get("after") if expected_marker else None
        marker_projection = binding.get("marker")
        marker_snapshots = binding.get("marker_snapshots")
        result_kind = "process" if contract.get("schema") == "qualified-form-process-step" else "legacy-process-descriptor"
        if marker_after is not None and marker_projection is not None:
            marker_projection_matches = all(marker_projection.get(key) == marker_after.get(key) for key in ("path", "mode")) and marker_projection.get("sha256") == (marker_after.get("body") or {}).get("sha256")
        else:
            marker_projection_matches = marker_after is None and marker_projection is None
        if (
            binding.get("argv") != contract.get("argv")
            or binding.get("cwd") != contract.get("cwd")
            or binding.get("pointer") != contract.get("observation_pointer")
            or not _same_public_ref(binding.get("qualification", {}).get("source"), contract.get("qualification"))
            or not _same_declared_locator(binding.get("artifact"), (contract.get("report_archive") or {}).get("path"))
            or binding.get("member") != (contract.get("report_member") or {}).get("name")
            or binding.get("original_environment") != contract.get("environment")
            or binding.get("result_descriptor", {}).get("kind") != result_kind
            or {key: binding.get("result_descriptor", {}).get(key) for key in _result_projection(result)} != _result_projection(result)
            or binding.get("account_observations") != contract.get("account_observations")
            or binding.get("stream_descriptors") != {name: result.get(name) for name in ("stdout", "stderr") if name in result}
            or not marker_projection_matches
            or (expected_marker is not None and marker_snapshots != {"before": expected_marker.get("before"), "after": expected_marker.get("after")})
            or not _reuse_qualification_matches(binding_id, contract, binding)
            or (contract.get("qualification_pointer") is not None and binding.get("qualification_observation_pointer") != contract.get("qualification_pointer"))
            or (contract.get("report_member") is not None and not _same_declared_locator(binding.get("member"), contract.get("report_member", {}).get("name")))
            or (contract.get("report_archive") is not None and not _same_declared_locator(binding.get("artifact"), contract.get("report_archive", {}).get("path")))
            or binding.get("new_execution_claimed") is not False
            or binding.get("new_u_execution_claimed") is not False
        ):
            _reject(binding_id, "OPTC01.REUSE_SCOPE")

    predicate_ids = {item.get("id") for item in predicates.get("predicates", [])}
    if not schema.get("required") or not schema.get("properties") or not predicate_ids:
        _reject("observation-schema", "OPTC05.SCHEMA")
    predicate_map = {item.get("id"): item for item in predicates.get("predicates", [])}
    for case in cases:
        if not case.get("predicate_ids") or not set(case["predicate_ids"]).issubset(predicate_ids):
            _reject(case.get("id", "case"), "OPTC05.SCHEMA")
        for predicate_id in case["predicate_ids"]:
            predicate = predicate_map[predicate_id]
            contract = predicate.get("contract", {})
            if predicate.get("outcome_status") != case.get("outcome_status"):
                _reject(predicate_id, "OPTC05.SCHEMA")
            if "argv" in contract and contract["argv"] != case.get("argv"):
                _reject(predicate_id, "OPTC05.SCHEMA")

    if manifest.get("runtime_ready") is not True or manifest.get("execute_count") != 72 or manifest.get("accepted_reuse_count") != 8:
        _reject("manifest", "OPTC06.READINESS")
    if len(cases) != 80 or sum(item.get("disposition") == "execute" for item in cases) != 72 or sum(item.get("disposition") == "accepted_reuse" for item in cases) != 8:
        _reject("case-plan", "OPTC06.READINESS")
    if not isinstance(manifest.get("unresolved"), list):
        _reject("manifest", "OPTC06.READINESS")


class PublicBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest_path = os.environ.get("ROOT_OPTION_AUTH_MCP_INPUT_MANIFEST_PATH")

    def test_public_bundle_validates_against_independent_anchors(self):
        if not self.manifest_path:
            self.fail("ROOT_OPTION_AUTH_MCP_INPUT_MANIFEST_PATH is required")
        bundle = load_public_bundle(self.manifest_path)
        self.assertIsNone(validate_inputs(bundle))
        self.assertEqual(len(bundle["obligations"]["records"]), 21)
        self.assertEqual(len(bundle["obligations"]["variant_bindings"]), 65)
        self.assertEqual(len(bundle["plan"]["cases"]), 80)

    def test_lost_variant_uses_variant_guard(self):
        bundle = load_public_bundle(self.manifest_path)
        changed = copy.deepcopy(bundle)
        changed["obligations"]["variant_bindings"].pop()
        with self.assertRaisesRegex(ValueError, r"^obligations:OPTC01\.VARIANT$"):
            validate_inputs(changed)

    def test_ineligible_reuse_purpose_uses_reuse_scope_guard(self):
        bundle = load_public_bundle(self.manifest_path)
        changed = copy.deepcopy(bundle)
        changed["reuse"]["bindings"][0]["purpose"] = "unqualified purpose"
        with self.assertRaises(ValueError) as raised:
            validate_inputs(changed)
        self.assertEqual(str(raised.exception).rsplit(":", 1)[-1], "OPTC01.REUSE_SCOPE")

    def test_changed_literal_uses_literal_guard(self):
        bundle = load_public_bundle(self.manifest_path)
        changed = copy.deepcopy(bundle)
        changed["plan"]["cases"][0]["argv"][-1] = "v=changed"
        with self.assertRaises(ValueError) as raised:
            validate_inputs(changed)
        self.assertEqual(str(raised.exception).rsplit(":", 1)[-1], "OPTC04.LITERAL")

    def test_changed_reset_uses_reset_guard(self):
        bundle = load_public_bundle(self.manifest_path)
        changed = copy.deepcopy(bundle)
        changed["fixtures"]["reset_recipes"][0]["fresh_root"] += "/changed"
        with self.assertRaises(ValueError) as raised:
            validate_inputs(changed)
        self.assertEqual(str(raised.exception).rsplit(":", 1)[-1], "OPTC04.RESET")

    def test_broken_readable_ref_uses_input_ref_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            source_dir = Path(self.manifest_path).parent
            for name in PACKAGE_FILES:
                (Path(directory) / name).write_bytes((source_dir / name).read_bytes())
            (Path(directory) / NORMATIVE_FILE).write_bytes((source_dir / NORMATIVE_FILE).read_bytes())
            target = Path(directory) / "obligations.json"
            target.write_bytes(target.read_bytes() + b" ")
            with self.assertRaises(ValueError) as raised:
                load_public_bundle(str(Path(directory) / "input-manifest.json"))
            self.assertEqual(str(raised.exception).rsplit(":", 1)[-1], "OPTC05.INPUT_REF")

    def test_undeclared_readable_path_uses_privacy_guard(self):
        bundle = load_public_bundle(self.manifest_path)
        changed = copy.deepcopy(bundle)
        changed["manifest"]["documents"]["private-source.json"] = {
            "path": "../private-source.json",
            "bytes": 1,
            "sha256": "0" * 64,
        }
        with self.assertRaises(ValueError) as raised:
            validate_inputs(changed)
        self.assertEqual(str(raised.exception).rsplit(":", 1)[-1], "OPTC05.PRIVACY")

    def test_runtime_readiness_is_not_parameter_acceptance(self):
        bundle = load_public_bundle(self.manifest_path)
        self.assertTrue(all(case["outcome_status"] == "capture_required" for case in bundle["plan"]["cases"] if case["disposition"] == "execute"))
        self.assertEqual(bundle["manifest"]["lifecycle"]["runtime_go"], "Root approval after complete fixture/schema/input validation and review CLEAR")


if __name__ == "__main__":
    unittest.main()
