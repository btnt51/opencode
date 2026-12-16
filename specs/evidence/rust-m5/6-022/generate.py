import argparse
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CASES_PATH = "specs/rust-m5-extensions-cases-v1.0.json"
CASES_SHA256 = "ba063c43280cf8f743f5d39195b981622a8aba631dca07a58ef806889c5534e3"
BASELINE = {
    "version": "2.3.2",
    "revision": "0cb1d0f04eade50562487292f53f5146cb07734d",
}
GROUP_KIND_BY_STATUS = {
    "s": ["success"],
    "f": ["failure-policy"],
    "b": ["failure-policy", "success"],
}
NORMALIZED_KIND = {
    "normal": "normal",
    "effect": "normal",
    "mechanism": "error",
    "control": "scope",
}
GROUP_KIND_BY_PRIOR = {
    "normal": ["success"],
    "effect": ["success"],
    "mechanism": ["failure-policy"],
    "control": ["failure-policy", "success"],
}


def canonical(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    cases_path = ROOT / CASES_PATH
    cases_bytes = cases_path.read_bytes()
    if hashlib.sha256(cases_bytes).hexdigest() != CASES_SHA256:
        raise ValueError("extensions cases hash mismatch")
    cases_spec = json.loads(cases_bytes)

    input_data = {}
    input_metadata = []
    for input_path, revision in cases_spec["inputs"].items():
        raw = (ROOT / input_path).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        payload = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        input_data[input_path] = json.loads(payload)
        input_metadata.append(
            {"id": input_path, "path": input_path, "sha256": digest, "revision": revision}
        )

    sources = []
    source_by_id = {}
    for source_id, path in cases_spec["sources"].items():
        raw = subprocess.check_output(
            ["git", "-C", str(ROOT), "show", f"{BASELINE['revision']}:{path}"]
        )
        _source_text[source_id] = raw.decode("utf-8")
        entry = {
            "id": source_id,
            "revision": BASELINE["revision"],
            "path": path,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "line_count": len(raw.splitlines()),
        }
        sources.append(entry)
        source_by_id[source_id] = entry

    def value_at(input_id, pointer):
        value = input_data[input_id]
        if pointer:
            for segment in pointer.strip("/").split("/"):
                segment = segment.replace("~1", "/").replace("~0", "~")
                value = value[int(segment)] if isinstance(value, list) else value[segment]
        return value

    def input_ref(input_id, pointer):
        input_id = cases_spec["prior"].get(input_id, input_id)
        value = value_at(input_id, pointer)
        return {
            "input_id": input_id,
            "pointer": pointer,
            "sha256": hashlib.sha256(canonical(value)).hexdigest(),
        }

    def inherited_ref(reference):
        result = input_ref(reference["input_id"], reference["pointer"])
        if result["sha256"] != reference["sha256"]:
            raise ValueError(f"inherited reference hash mismatch: {reference}")
        return result

    def source_ref(source_id, line_start=1, line_end=None):
        source = source_by_id[source_id]
        return {
            "source_id": source_id,
            "line_start": line_start,
            "line_end": source["line_count"] if line_end is None else line_end,
        }

    operation_names = cases_spec["operations"]
    operation_codes = {operation_id: code for code, operation_id in operation_names.items()}
    operations_by_id = {operation_id: [] for operation_id in operation_names.values()}
    bindings_by_id = {}
    def operation_for_callable(callable_record):
        domain = callable_record["domain"]
        if domain.startswith("editor."):
            return f"{domain}.{callable_record['method']}"
        return f"plugin.{domain}.{callable_record['method']}"

    m5_prior_paths = {
        "promise": "specs/evidence/rust-m5/6-011/manifest.json.gz",
        "effect": "specs/evidence/rust-m5/6-012/manifest.json.gz",
    }
    m5_prior_data = {
        mode: input_data[path] for mode, path in m5_prior_paths.items()
    }
    expected_tasks = {"promise": "M5.09.r000", "effect": "M5.10.r000"}
    for mode, manifest in m5_prior_data.items():
        if manifest.get("task") != expected_tasks[mode]:
            raise ValueError(f"unexpected {mode} prior task: {manifest.get('task')}")

    for mode, manifest in m5_prior_data.items():
        prior_path = m5_prior_paths[mode]
        for callable_index, callable_record in enumerate(manifest["callables"]):
            domain = callable_record["domain"]
            if domain not in {"websearch", "reference", "editor.websearch", "editor.reference"}:
                continue
            operation_id = operation_for_callable(callable_record)
            if operation_id not in operations_by_id:
                raise ValueError(f"prior callable does not map to an operation: {callable_record['id']}")
            binding_id = callable_record["id"]
            binding = {
                "id": binding_id,
                "operation_id": operation_id,
                "mode": mode,
                "refs": [input_ref(prior_path, f"/callables/{callable_index}")],
            }
            bindings_by_id[binding_id] = binding
            operations_by_id[operation_id].append(binding_id)

    for operation_id in operation_names.values():
        if operation_id in operations_by_id and operations_by_id[operation_id]:
            continue
        surface, identifier = operation_id.split(".", 1)
        if surface == "http":
            method, path = cases_spec["http"][operation_codes[operation_id]]
            binding = {
                "id": operation_id,
                "operation_id": operation_id,
                "mode": "http",
                "refs": [],
                "identifier": identifier,
                "method": method,
                "path": path,
            }
        else:
            binding = {
                "id": operation_id,
                "operation_id": operation_id,
                "mode": "model" if surface == "model" else "codemode",
                "refs": [],
            }
        bindings_by_id[operation_id] = binding
        operations_by_id[operation_id].append(operation_id)

    prior_parent_lookup = {}
    for prior_name, prior in m5_prior_data.items():
        for collection in ("mechanisms", "controls", "scenarios"):
            for index, row in enumerate(prior.get(collection, [])):
                row_ref = row["ref"]
                prior_parent_lookup.setdefault(
                    (
                        cases_spec["prior"].get(row_ref["input_id"], row_ref["input_id"]),
                        row_ref["pointer"],
                    ),
                    [],
                ).append((prior_name, collection, index, row))

    merged_cases = {}

    def add_case(
        case_id,
        operation_ids,
        group_kinds,
        kind,
        variant,
        refs=None,
        source_refs=None,
        test_refs=None,
        n_refs=None,
        historical_refs=None,
        scope_incompatible=False,
    ):
        if case_id not in merged_cases:
            merged_cases[case_id] = {
                "id": case_id,
                "operation_ids": set(),
                "group_kinds": set(),
                "kind": kind,
                "variant": variant,
                "refs": {},
                "source_refs": {},
                "test_refs": {},
                "n_refs": {},
                "historical_refs": {},
                "scope_incompatible": False,
            }
        record = merged_cases[case_id]
        if record["kind"] != kind or record["variant"] != variant:
            raise ValueError(f"conflicting case classification: {case_id}")
        record["operation_ids"].update(operation_ids)
        record["group_kinds"].update(group_kinds)
        for field, values in (
            ("refs", refs or []),
            ("source_refs", source_refs or []),
            ("test_refs", test_refs or []),
            ("n_refs", n_refs or []),
            ("historical_refs", historical_refs or []),
        ):
            for value in values:
                if field in {"refs", "n_refs", "historical_refs"}:
                    key = (value["input_id"], value["pointer"])
                else:
                    key = (value["source_id"], value["line_start"], value["line_end"])
                record[field][key] = value
        record["scope_incompatible"] |= scope_incompatible

    def add_prior_case(prior_case, operation_id):
        case_ref = prior_case["ref"]
        source_ref_record = inherited_ref(case_ref)
        shared_parents = prior_parent_lookup.get(
            (source_ref_record["input_id"], case_ref["pointer"]), []
        )
        original_kind = prior_case["kind"]
        if original_kind not in NORMALIZED_KIND:
            raise ValueError(f"unexpected selected prior case kind: {original_kind}")
        normalized_kind = NORMALIZED_KIND[original_kind]
        group_kinds = GROUP_KIND_BY_PRIOR[original_kind]
        parent_refs = [source_ref_record]
        for parent_name, collection, row_index, row in shared_parents:
            parent_path = m5_prior_paths[parent_name]
            parent_refs.append(input_ref(parent_path, f"/{collection}/{row_index}"))
        add_case(
            prior_case["id"],
            [operation_id],
            group_kinds,
            normalized_kind,
            original_kind,
            refs=parent_refs,
            n_refs=parent_refs if original_kind in {"normal", "effect"} else [],
            scope_incompatible=bool(shared_parents),
        )
        for parent_name, collection, row_index, row in shared_parents:
            for child in row.get("cases", []):
                child_ref = child["ref"]
                child_input_ref = inherited_ref(child_ref)
                child_original_kind = child["kind"]
                child_kind = NORMALIZED_KIND.get(child_original_kind)
                child_group_kinds = GROUP_KIND_BY_PRIOR.get(child_original_kind)
                if child_kind is None or child_group_kinds is None:
                    raise ValueError(f"unexpected shared child kind: {child_original_kind}")
                add_case(
                    child["id"],
                    [operation_id],
                    child_group_kinds,
                    child_kind,
                    child_original_kind,
                    refs=[child_input_ref],
                    n_refs=[child_input_ref],
                    scope_incompatible=True,
                )

    for mode, prior in m5_prior_data.items():
        prior_path = m5_prior_paths[mode]
        for callable_record in prior["callables"]:
            if callable_record["id"] not in bindings_by_id:
                continue
            operation_id = bindings_by_id[callable_record["id"]]["operation_id"]
            for prior_case in callable_record["cases"]:
                add_prior_case(prior_case, operation_id)
            if mode != "effect":
                continue
            scope_case_ids = set(callable_record.get("lifetime_case_ids", []))
            scope_case_ids.update(callable_record.get("scope", {}).get("case_ids", []))
            for scope_case_id in scope_case_ids:
                scope_index = next(
                    index
                    for index, scope_case in enumerate(prior["scope_cases"])
                    if scope_case["id"] == scope_case_id
                )
                scope_case = prior["scope_cases"][scope_index]
                scope_ref = input_ref(prior_path, f"/scope_cases/{scope_index}")
                add_case(
                    scope_case_id,
                    [operation_id],
                    ["failure-policy", "success"],
                    "scope",
                    None,
                    refs=[scope_ref],
                    n_refs=[inherited_ref(item) for item in scope_case["n_refs"]],
                    historical_refs=[
                        inherited_ref(item)
                        for item in scope_case["historical_n_refs"]
                    ],
                    scope_incompatible=True,
                )

    def operation_ids_from_codes(codes):
        result = []
        for code in codes.split():
            if code not in operation_names:
                raise ValueError(f"unknown operation code: {code}")
            result.append(operation_names[code])
        return sorted(set(result))

    def group_kinds_from_status(status):
        return GROUP_KIND_BY_STATUS[status]

    for case_id, contract in cases_spec["contracts"].items():
        codes, kind, status, source_ids, variant, observations = contract
        operation_ids = operation_ids_from_codes(codes)
        source_refs = [source_ref(source_id) for source_id in source_ids.split()]
        n_refs = []
        if observations:
            observation_source = observations[0]
            input_id = (
                "specs/evidence/rust-m3-codemode/reference.json"
                if observation_source == "codemode"
                else "specs/evidence/rust-m3-reference-guidance/reference.json"
            )
            n_refs = [input_ref(input_id, f"/{field}") for field in observations[1:]]
        add_case(
            case_id,
            operation_ids,
            group_kinds_from_status(status),
            kind,
            variant,
            source_refs=source_refs,
            n_refs=n_refs,
        )

    case_variants = cases_spec["variants"]
    for test_key, specification in cases_spec["test_map"].items():
        codes, kind, status = specification
        category, line_text = test_key.split(":", 1)
        line_number = int(line_text)
        operation_ids = operation_ids_from_codes(codes)
        source_ids = cases_spec["test_sources"][category].split()
        test_source_id = f"test-{category}"
        source_line = source_line_text(test_source_id, line_number)
        title_match = re.search(r'(?P<quote>["`])(?P<title>.*?)(?P=quote)', source_line)
        if test_key == "jobs:354":
            title = "name"
        else:
            if title_match is None:
                raise ValueError(f"test title missing from pinned line: {test_key}")
            title = title_match.group("title")
        variant_parameters = case_variants.get(test_key)
        variants = variant_parameters if variant_parameters is not None else [None]
        for variant_index, parameter in enumerate(variants, start=1):
            case_id = f"test.{test_key}"
            if variant_parameters is not None:
                case_id += f".{variant_index}"
            variant = {"title": title, "parameter": parameter}
            add_case(
                case_id,
                operation_ids,
                group_kinds_from_status(status),
                kind,
                variant,
                source_refs=[source_ref(source_id) for source_id in source_ids],
                test_refs=[source_ref(test_source_id, line_number, line_number)],
            )

    for operation_id, binding_ids in operations_by_id.items():
        if not binding_ids:
            raise ValueError(f"operation has no binding: {operation_id}")
    operation_records = []
    for operation_id in sorted(operation_names.values()):
        operation_records.append(
            {
                "id": operation_id,
                "surface": operation_id.split(".", 1)[0],
                "binding_ids": sorted(operations_by_id[operation_id]),
                "case_ids": [],
            }
        )

    gaps = []
    case_records = []
    for case_id, record in merged_cases.items():
        refs = sorted(record["refs"].values(), key=lambda item: (item["input_id"], item["pointer"]))
        n_refs = sorted(record["n_refs"].values(), key=lambda item: (item["input_id"], item["pointer"]))
        historical_refs = sorted(
            record["historical_refs"].values(), key=lambda item: (item["input_id"], item["pointer"])
        )
        source_refs = sorted(
            record["source_refs"].values(),
            key=lambda item: (item["source_id"], item["line_start"], item["line_end"]),
        )
        test_refs = sorted(
            record["test_refs"].values(),
            key=lambda item: (item["source_id"], item["line_start"], item["line_end"]),
        )
        operation_ids = sorted(record["operation_ids"])
        group_kinds = sorted(record["group_kinds"])
        if record["scope_incompatible"]:
            gap_id = f"{case_id}#scope-incompatible"
            gaps.append({"id": gap_id, "case_id": case_id, "reason": "scope-incompatible"})
        elif not n_refs and not case_id.startswith("diagnostic."):
            gap_id = f"{case_id}#missing-current-runtime"
            gaps.append({"id": gap_id, "case_id": case_id, "reason": "missing-current-runtime"})
        case_records.append(
            {
                "id": case_id,
                "operation_ids": operation_ids,
                "group_kinds": group_kinds,
                "kind": record["kind"],
                "variant": record["variant"],
                "refs": refs,
                "source_refs": source_refs,
                "test_refs": test_refs,
                "n_refs": n_refs,
                "historical_refs": historical_refs,
            }
        )

    operations_by_record = {item["id"]: item for item in operation_records}
    for case in case_records:
        for operation_id in case["operation_ids"]:
            operations_by_record[operation_id]["case_ids"].append(case["id"])
    for operation in operation_records:
        operation["case_ids"] = sorted(set(operation["case_ids"]))

    groups = []
    for operation in operation_records:
        for group_kind in ("success", "failure-policy"):
            case_ids = sorted(
                case["id"]
                for case in case_records
                if operation["id"] in case["operation_ids"] and group_kind in case["group_kinds"]
            )
            group_id = f"M5.20.r.{operation['id']}.{group_kind}"
            gap_ids = sorted(
                gap["id"] for gap in gaps if gap["case_id"] in set(case_ids)
            )
            groups.append(
                {
                    "id": group_id,
                    "operation_id": operation["id"],
                    "kind": group_kind,
                    "case_ids": case_ids,
                    "gap_ids": gap_ids,
                }
            )
    for group in groups:
        for case_id in group["case_ids"]:
            case = next(item for item in case_records if item["id"] == case_id)
            if group["kind"] not in case["group_kinds"] or group["operation_id"] not in case["operation_ids"]:
                raise ValueError(f"case/group mismatch: {case_id}")

    exclusions = []
    for exclusion_id, (reason, source_ids) in cases_spec["exclusions"].items():
        exclusions.append(
            {
                "id": exclusion_id,
                "reason": reason,
                "refs": [],
                "source_refs": sorted(
                    (source_ref(source_id) for source_id in source_ids.split()),
                    key=lambda item: (
                        item["source_id"], item["line_start"], item["line_end"]
                    ),
                ),
            }
        )

    inputs = sorted(input_metadata, key=lambda item: item["id"])
    sources.sort(key=lambda item: item["id"])
    bindings = sorted(bindings_by_id.values(), key=lambda item: item["id"])
    operation_records.sort(key=lambda item: item["id"])
    case_records.sort(key=lambda item: item["id"])
    groups.sort(key=lambda item: item["id"])
    gaps.sort(key=lambda item: item["id"])
    exclusions.sort(key=lambda item: item["id"])
    counts = {
        "bindings": len(bindings),
        "cases": len(case_records),
        "exclusions": len(exclusions),
        "gaps": len(gaps),
        "groups": len(groups),
        "inputs": len(inputs),
        "operations": len(operation_records),
        "sources": len(sources),
    }
    document = {
        "schema_version": 1,
        "task": "M5.20.r000",
        "baseline": BASELINE,
        "inputs": inputs,
        "sources": sources,
        "operations": operation_records,
        "bindings": bindings,
        "cases": case_records,
        "groups": groups,
        "gaps": gaps,
        "exclusions": exclusions,
        "counts": counts,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


def source_line_text(source_id, line_number):
    return _source_text[source_id].splitlines()[line_number - 1]


_source_text = {}


if __name__ == "__main__":
    main()
