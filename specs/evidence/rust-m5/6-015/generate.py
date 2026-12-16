import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "3dbbedeefe0c21445b3d7fd7994cc6b37f1cc0fd0fb388218dadb6dd23ea84e2"
RECON_PATH = "specs/evidence/rust-m0r4-legacy-reconciliation/reconciliation.json"
PIN_PATH = "specs/evidence/rust-m0r1-legacy-plugin-pin/catalog.json"
INVENTORY_PATH = "specs/evidence/rust-m0r3-legacy-plugin/catalog.json"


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

    reference_path = OUTPUT_DIR / "reference.json"
    reference_bytes = reference_path.read_bytes()
    if hashlib.sha256(reference_bytes).hexdigest() != REFERENCE_SHA256:
        raise ValueError("reference hash mismatch")
    reference = json.loads(reference_bytes)

    inputs = {}
    input_metadata = []
    for item in reference["inputs"]:
        path = Path(item["path"])
        raw = (ROOT / path).read_bytes() if not path.is_absolute() else path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input hash mismatch: {item['id']}")
        content = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        inputs[item["id"]] = json.loads(content)
        input_metadata.append(
            {"id": item["id"], "path": item["path"], "sha256": item["sha256"]}
        )

    def value_at(input_id, pointer):
        value = inputs[input_id]
        if not pointer:
            return value
        for segment in pointer.lstrip("/").split("/"):
            segment = segment.replace("~1", "/").replace("~0", "~")
            value = value[int(segment)] if isinstance(value, list) else value[segment]
        return value

    def ref(input_id, pointer):
        value_hash = hashlib.sha256(canonical(value_at(input_id, pointer))).hexdigest()
        expected = reference["field_hashes"].get(f"{input_id}#{pointer}")
        if expected != value_hash:
            raise ValueError(f"field hash mismatch: {input_id}#{pointer}")
        return {"input_id": input_id, "pointer": pointer, "sha256": value_hash}

    def parse_ref(value):
        input_id, pointer = value.split("#", 1)
        return ref(input_id, pointer)

    def unique_refs(refs):
        by_key = {(item["input_id"], item["pointer"]): item for item in refs}
        return [by_key[key] for key in sorted(by_key)]

    reconciliation = inputs[RECON_PATH]
    pin_catalog = inputs[PIN_PATH]
    inventory = inputs[INVENTORY_PATH]
    leaves = reconciliation["leaves"]
    leaf_indexes = {leaf["id"]: index for index, leaf in enumerate(leaves)}

    scenarios = []
    entrypoints = []
    groups = []
    operations = []
    template_for_category = {
        "entrypoint": "entrypoint",
        "hook": "hooks-options",
        "option": "hooks-options",
        "tool": "tools-bunshell",
    }
    facet_status = {"N": "execute", "K-only": "contract-only", "not-applicable": "excluded"}

    for leaf in leaves:
        leaf_index = leaf_indexes[leaf["id"]]
        leaf_ref = ref(RECON_PATH, f"/leaves/{leaf_index}")
        contract_ref = parse_ref(leaf["contractRef"])
        observation_refs = [
            ref(RECON_PATH, f"/leaves/{leaf_index}/observations/{index}")
            for index in range(len(leaf["observations"]))
        ]
        facet_refs = [
            ref(RECON_PATH, f"/leaves/{leaf_index}/facets/{facet}")
            for facet in leaf["facets"]
        ]
        scenarios.append(
            {
                "id": leaf["id"],
                "category": leaf["category"],
                "refs": unique_refs([leaf_ref, contract_ref, *observation_refs, *facet_refs]),
            }
        )
        if leaf["category"] == "entrypoint":
            entrypoints.append(
                {
                    "id": leaf["id"],
                    "refs": unique_refs([leaf_ref, contract_ref]),
                }
            )

        template = template_for_category[leaf["category"]]
        group_id = f"M5.14.r.{leaf['id']}.{template}"
        operation_ids = [f"{group_id}#{kind}" for kind in ("normal", "errors", "order", "dispose")]
        groups.append(
            {
                "id": group_id,
                "fixture_id": leaf["id"],
                "template": template,
                "operation_ids": sorted(operation_ids),
            }
        )
        normal_refs = []
        normal_witnesses = set()
        for observation_index, observation in enumerate(leaf["observations"]):
            normal_refs.append(
                ref(RECON_PATH, f"/leaves/{leaf_index}/observations/{observation_index}")
            )
            if observation.get("witness"):
                normal_witnesses.add(observation["witness"])
            normal_refs.extend(
                parse_ref(value)
                for key, value in observation.items()
                if key.endswith("Ref") and isinstance(value, str)
            )
        operations.append(
            {
                "id": operation_ids[0],
                "group_id": group_id,
                "kind": "normal",
                "disposition": "execute",
                "refs": unique_refs(normal_refs),
                "witness_ids": sorted(normal_witnesses),
            }
        )
        for operation_index, facet_name in enumerate(("errors", "order", "dispose"), start=1):
            facet = leaf["facets"][facet_name]
            aspect_refs = [
                ref(RECON_PATH, f"/leaves/{leaf_index}/facets/{facet_name}")
            ]
            aspect_refs.extend(parse_ref(value) for value in facet.get("refs", []))
            operations.append(
                {
                    "id": operation_ids[operation_index],
                    "group_id": group_id,
                    "kind": facet_name,
                    "disposition": facet_status[facet["status"]],
                    "refs": unique_refs(aspect_refs),
                    "witness_ids": sorted(facet.get("witnesses", [])),
                }
            )

    entrypoint_exports = {item["subpath"]: index for index, item in enumerate(pin_catalog["plugin"]["exports"])}
    inventory_exports = {item["subpath"]: index for index, item in enumerate(inventory["exports"])}
    if set(entrypoint_exports) != set(inventory_exports):
        raise ValueError("export subpath sets differ")
    exports = []
    for subpath in sorted(entrypoint_exports):
        pin_index = entrypoint_exports[subpath]
        inventory_index = inventory_exports[subpath]
        exports.append(
            {
                "id": subpath,
                "refs": unique_refs(
                    [
                        ref(PIN_PATH, f"/plugin/exports/{pin_index}"),
                        ref(INVENTORY_PATH, f"/exports/{inventory_index}"),
                    ]
                ),
            }
        )

    witnesses = []
    for witness_id, witness in reconciliation["witnesses"].items():
        witness_refs = [ref(RECON_PATH, f"/witnesses/{witness_id}")]
        witness_refs.extend(parse_ref(value) for value in witness["refs"])
        witnesses.append({"id": witness_id, "refs": unique_refs(witness_refs)})

    lanes = []
    lane_templates = {
        "SDK": "auth-sdk",
        "auth": "auth-sdk",
        "TUI": "entrypoint",
        "shell": "tools-bunshell",
    }
    for lane_name, lane in reconciliation["lanes"].items():
        lane_ref = ref(RECON_PATH, f"/lanes/{lane_name}")
        lanes.append(
            {
                "id": lane_name,
                "refs": [lane_ref],
            }
        )
        group_id = f"M5.14.r.lane:{lane_name}.{lane_templates[lane_name]}"
        operation_id = f"{group_id}#lane"
        groups.append(
            {
                "id": group_id,
                "fixture_id": f"lane:{lane_name}",
                "template": lane_templates[lane_name],
                "operation_ids": [operation_id],
            }
        )
        operations.append(
            {
                "id": operation_id,
                "group_id": group_id,
                "kind": "lane",
                "disposition": "execute",
                "refs": [lane_ref],
                "witness_ids": sorted(lane["witnesses"]),
            }
        )

    corpus_packages = reconciliation["corpus"]["packages"]
    unchanged_corpus_ref = parse_ref(corpus_packages[0]["immutableIdentityRef"])
    unchanged_corpus_input = unchanged_corpus_ref["input_id"]
    unchanged_corpus = inputs[unchanged_corpus_input]
    packages = []
    for package_index, corpus_package in enumerate(corpus_packages):
        identity_ref = parse_ref(corpus_package["immutableIdentityRef"])
        identity_index = int(identity_ref["pointer"].split("/")[2])
        identity = unchanged_corpus["plugins"][identity_index]
        root_entry = identity["entrypoints"]["."]
        package_id = f"package:{corpus_package['name']}@{corpus_package['version']}"
        package_refs = [
            ref(RECON_PATH, f"/corpus/packages/{package_index}"),
            parse_ref(corpus_package["observationRef"]),
            parse_ref(corpus_package["runtimeBindingRef"]),
            identity_ref,
            ref(unchanged_corpus_input, f"/plugins/{identity_index}/entrypoints/.")
        ]
        package_refs = unique_refs(package_refs)
        packages.append(
            {
                "id": package_id,
                "name": corpus_package["name"],
                "version": corpus_package["version"],
                "command": corpus_package["command"],
                "root_path": root_entry["path"],
                "root_sha256": root_entry["sha256"],
                "archive_sha256": corpus_package["sha256"],
                "refs": package_refs,
            }
        )
        group_id = f"M5.14.r.{package_id}.entrypoint"
        operation_id = f"{group_id}#package-entrypoint"
        groups.append(
            {
                "id": group_id,
                "fixture_id": package_id,
                "template": "entrypoint",
                "operation_ids": [operation_id],
            }
        )
        operations.append(
            {
                "id": operation_id,
                "group_id": group_id,
                "kind": "package-entrypoint",
                "disposition": "execute",
                "refs": package_refs,
                "witness_ids": [],
            }
        )

    direnv = reconciliation["corpus"]["direnv"]
    exclusions = [
        {
            "id": "direnv",
            "refs": unique_refs(
                [
                    ref(RECON_PATH, "/corpus/direnv"),
                    parse_ref(direnv["identityRef"]),
                ]
            ),
        }
    ]

    pins = []

    def add_pin(input_id, pointer, source, kind):
        pins.append(
            {
                "id": f"{input_id}#{pointer}",
                "kind": kind,
                "path": source["path"],
                "bytes": source.get("bytes"),
                "sha256": source["sha256"],
                "refs": [ref(input_id, pointer)],
            }
        )

    binding_inputs = [
        item["id"]
        for item in reference["inputs"]
        if "binding-" in item["id"] and item["id"].endswith(".json")
    ]
    for input_id in binding_inputs:
        binding = inputs[input_id]
        for index, source in enumerate(binding.get("pinnedSources", [])):
            add_pin(input_id, f"/pinnedSources/{index}", source, "bound-file")

    qualification_id = "specs/evidence/rust-m0r2-legacy-plugin-behavior/remaining-six/qualification-candidate.json"
    add_pin(qualification_id, "/source", inputs[qualification_id]["source"], "bound-file")

    runtime_binding_id = "specs/evidence/rust-m0r2-legacy-plugin-behavior/runtime-binding-attempt17.json"
    runtime_binding = inputs[runtime_binding_id]
    for fixture_index, fixture in enumerate(runtime_binding["pluginFixtures"]):
        base = f"/pluginFixtures/{fixture_index}"
        add_pin(runtime_binding_id, f"{base}/archive", fixture["archive"], "package-archive")
        add_pin(runtime_binding_id, f"{base}/fixtureLock", fixture["fixtureLock"], "bound-file")
        if fixture.get("nativeBinary"):
            add_pin(runtime_binding_id, f"{base}/nativeBinary", fixture["nativeBinary"], "bound-file")

    for package_index in range(len(corpus_packages)):
        identity_pointer = f"/plugins/{package_index}/entrypoints/."
        identity_entry = unchanged_corpus["plugins"][package_index]["entrypoints"]["."]
        add_pin(
            unchanged_corpus_input,
            identity_pointer,
            {"path": identity_entry["path"], "sha256": identity_entry["sha256"]},
            "plugin-file",
        )

    scenarios.sort(key=lambda item: item["id"])
    entrypoints.sort(key=lambda item: item["id"])
    exports.sort(key=lambda item: item["id"])
    packages.sort(key=lambda item: item["id"])
    lanes.sort(key=lambda item: item["id"])
    witnesses.sort(key=lambda item: item["id"])
    groups.sort(key=lambda item: item["id"])
    operations.sort(key=lambda item: item["id"])
    exclusions.sort(key=lambda item: item["id"])
    pins.sort(key=lambda item: item["id"])
    counts = {
        "entrypoints": len(entrypoints),
        "exclusions": len(exclusions),
        "exports": len(exports),
        "groups": len(groups),
        "inputs": len(input_metadata),
        "lanes": len(lanes),
        "operations": len(operations),
        "packages": len(packages),
        "pins": len(pins),
        "scenarios": len(scenarios),
        "witnesses": len(witnesses),
    }
    document = {
        "schema_version": 1,
        "task": "M5.14.r000",
        "baseline": reference["baseline"],
        "profile": reference["profile"],
        "inputs": sorted(input_metadata, key=lambda item: item["id"]),
        "scenarios": scenarios,
        "entrypoints": entrypoints,
        "exports": exports,
        "packages": packages,
        "lanes": lanes,
        "pins": pins,
        "witnesses": witnesses,
        "groups": groups,
        "operations": operations,
        "exclusions": exclusions,
        "counts": counts,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
