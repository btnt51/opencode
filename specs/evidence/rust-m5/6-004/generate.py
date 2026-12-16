import argparse
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
SDK_IDS = ["aihubmix", "sap-ai-core", "qvac", "salad-cloud", "merge-gateway", "watsonx", "gitlab", "claude-agent"]
OPS = ["models", "abort", "resources", "errors", "stream"]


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
    rp = OUT / "reference.json"
    if hashlib.sha256(rp.read_bytes()).hexdigest() != "64b9e248df81ae217cbd5b82973630e009bff55f3578a42715e9f5277280d0fd":
        raise ValueError("reference hash mismatch")
    ref = json.loads(rp.read_text())
    data = {}
    metas = []
    for item in ref["inputs"]:
        if item["git_blob"]:
            object_spec = f"{ref['revisions']['verified_release']}:{item['path']}"
            blob = subprocess.check_output(
                ["git", "-C", str(ROOT), "rev-parse", object_spec]
            ).decode().strip()
            if blob != item["git_blob"]:
                raise ValueError(f"git blob mismatch: {item['id']}")
            raw = subprocess.check_output(
                ["git", "-C", str(ROOT), "cat-file", "blob", blob]
            )
        else:
            raw = (ROOT / item["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input hash mismatch: {item['id']}")
        meta = {
            "id": item["id"],
            "path": item["path"],
            "sha256": item["sha256"],
            "git_blob": item["git_blob"],
        }
        metas.append(meta)
        try:
            content = gzip.decompress(raw) if item["path"].endswith(".gz") else raw
            data[item["id"]] = json.loads(content)
        except (json.JSONDecodeError, UnicodeDecodeError):
            data[item["id"]] = raw.decode("utf-8", errors="replace")
    def refobj(role, iid, pointer=""):
        return {"role": role, "input_id": iid, "pointer": pointer}

    def refs(*items):
        return sorted(items, key=lambda x: (x["role"], x["input_id"], x["pointer"]))

    catalog = data["catalog"]["normalized"]
    scenarios = {x["id"]: x for x in data["providers"]["scenarios"]}
    protocol_ids = data["protocols"]["handoffs"][0]["cell_ids"]
    handoff_cells = [
        {
            "id": cid,
            "ref": refobj("handoff", "protocols", f"/handoffs/0/cell_ids/{i}"),
        }
        for i, cid in enumerate(protocol_ids)
    ]
    case_defs = {}
    selected = ["provider-stock:69", "provider-stock:73"] + [f"core-stock:{i}" for i in range(180, 187)] + [f"core-stock:{i}" for i in range(244, 252)]
    for case_id in selected:
        s = scenarios[case_id]
        case_defs[case_id] = {
            "id": case_id,
            "title": s["title"],
            "revision": ref["revisions"]["current_characterization"],
            "ref": refobj(
                "receipt",
                "provider-tests" if case_id.startswith("provider") else "core-tests",
                s["evidence"]["pointer"],
            ),
            "scope": "gitlab-hook"
            if 244 <= int(case_id.split(":")[1]) <= 251
            else "shared-loader",
        }
    for i, title in enumerate(data["adapter-tests"]["passingTitles"]):
        case_id = f"aisdk-original8:{i}"
        case_defs[case_id] = {
            "id": case_id,
            "title": title,
            "revision": ref["revisions"]["current_characterization"],
            "ref": refobj("receipt", "adapter-tests", f"/passingTitles/{i}"),
            "scope": "native-exclusion"
            if title.startswith("AISDKNative >")
            else "shared-adapter",
        }
    cases = sorted(case_defs.values(), key=lambda x: x["id"])

    providers = []
    fixture_pins = []
    catalog_indexes = {entry["info"]["id"]: (i, entry) for i, entry in enumerate(catalog)}
    core_manifest = data["core"]
    core_dep_version = core_manifest["dependencies"]["@ai-sdk/provider"]
    claude_sdk_version = core_manifest["peerDependencies"]["@anthropic-ai/claude-agent-sdk"]
    gitlab_dep_version = core_manifest["dependencies"]["gitlab-ai-provider"]
    claude_sdk_optional = core_manifest["peerDependenciesMeta"]["@anthropic-ai/claude-agent-sdk"]["optional"]
    lock_text = data["lock"]
    lock_dependencies = {
        "@ai-sdk/provider": core_dep_version,
        "@anthropic-ai/claude-agent-sdk": claude_sdk_version,
        "gitlab-ai-provider": gitlab_dep_version,
    }
    for package_name, version in lock_dependencies.items():
        lock_entry = f'"{package_name}": ["{package_name}@{version}"'
        if lock_entry not in lock_text:
            raise ValueError(f"lock dependency not found: {package_name}@{version}")
    if not claude_sdk_optional:
        raise ValueError("Claude SDK peer is not optional")
    for sdk_id in SDK_IDS:
        is_claude = sdk_id == "claude-agent"
        provider_id = "claude-agent" if is_claude else sdk_id
        index, catalog_entry = catalog_indexes.get(sdk_id, (None, {}))
        effective = catalog_entry.get("info", {}).get("package", "")
        package = effective.removeprefix("aisdk:") if effective else "@opencode/claude-agent"
        model_count = None if is_claude else sum(
            model.get("package", catalog_entry["info"]["package"])
            == "aisdk:" + package
            for model in catalog_entry.get("models", [])
        )
        registry_data = data.get(f"registry:{sdk_id}")
        registry_latest = registry_data["dist-tags"]["latest"] if registry_data else None
        registry_pkg = registry_data["versions"][registry_latest] if registry_data else None
        requirement_field = "peerDependencies" if sdk_id == "merge-gateway" else "dependencies"
        provider_requirement = registry_pkg.get(requirement_field, {}).get("@ai-sdk/provider") if registry_pkg else None
        provider_version = gitlab_dep_version if sdk_id == "gitlab" else None
        if is_claude:
            category, version_kind, install_spec = "internal", "internal", None
        elif sdk_id == "gitlab":
            category, version_kind, install_spec = "catalog", "lock", None
        else:
            category, version_kind, install_spec = "catalog", "runtime-resolved", package
        deps = [f"@ai-sdk/provider@{core_dep_version}"]
        if is_claude:
            deps.append(f"@anthropic-ai/claude-agent-sdk@{claude_sdk_version}")
        conditions = ["runtime-qualification-required"]
        gaps = ["runtime-not-qualified"]
        if not is_claude and sdk_id != "gitlab":
            conditions.append("catalog-declared")
            gaps.append("baseline-version-unpinned")
            if provider_requirement and provider_requirement.startswith("^4."):
                gaps.append("fixture-provider-major-conflict")
        if sdk_id == "gitlab": conditions.append("builtin-hook")
        if is_claude:
            conditions += ["implicit-local-location-required", "local-spawner-required"]
        provider_refs = [refobj("implementation", "sdk"), refobj("implementation", "core"), refobj("lock", "lock")]
        if not is_claude:
            provider_refs.append(refobj("catalog", "catalog", f"/normalized/{index}/info"))
        if sdk_id in SDK_IDS[:6]:
            factory_ref = refobj("implementation", "factory")
            dynamic_ref = refobj("implementation", "sap" if sdk_id == "sap-ai-core" else "dynamic")
            provider_refs += [factory_ref, dynamic_ref, refobj("registry", f"registry:{sdk_id}", f"/versions/{registry_latest}")]
        elif sdk_id == "gitlab": provider_refs.append(refobj("implementation", "gitlab-hook"))
        else: provider_refs += [refobj("implementation", "claude"), refobj("implementation", "claude-provider"), refobj("implementation", "claude-registration")]
        providers.append(
            {
                "id": provider_id,
                "package": package,
                "category": category,
                "catalog_model_count": model_count,
                "version": provider_version,
                "version_kind": version_kind,
                "implementation_identity": {
                    "package": "@opencode/core",
                    "version": "2.3.2",
                    "revision": ref["revisions"]["verified_release"],
                }
                if is_claude
                else None,
                "dependencies": sorted(deps),
                "install_spec": install_spec,
                "conditions": sorted(conditions),
                "gaps": sorted(gaps),
                "refs": refs(*provider_refs),
            }
        )
        if sdk_id in SDK_IDS[:6]:
            compatibility = "metadata-major-conflict" if provider_requirement and provider_requirement.startswith("^4.") else "runtime-unqualified"
            fixture_pins.append(
                {
                    "id": sdk_id,
                    "package": registry_data["name"],
                    "version": registry_latest,
                    "integrity": registry_pkg["dist"]["integrity"],
                    "basis": "registry-latest-capture",
                    "captured_date": registry_data["captured_date"],
                    "registry_ref": refobj(
                        "registry", f"registry:{sdk_id}", f"/versions/{registry_latest}"
                    ),
                    "provider_requirement": {
                        "field": requirement_field,
                        "range": provider_requirement,
                    },
                    "compatibility": compatibility,
                    "runtime_executed": False,
                }
            )

    operations = []
    for sdk_id in SDK_IDS:
        provider_id = "claude-agent" if sdk_id == "claude-agent" else sdk_id
        provider = next(p for p in providers if p["id"] == provider_id)
        for op in OPS:
            if op == "models":
                source_ids = ["provider-stock:69", "provider-stock:73"] + [f"core-stock:{i}" for i in range(180, 187)]
                if sdk_id == "gitlab": source_ids += [f"core-stock:{i}" for i in range(244, 252)]
            else: source_ids = []
            if op == "models": cell_ids = []
            elif op == "abort": cell_ids = ["protocol:ai-sdk#stream.cancel"]
            elif op == "resources": cell_ids = ["protocol:ai-sdk#stream.cancel", "protocol:ai-sdk#stream.eof"]
            elif op == "errors": cell_ids = ["protocol:ai-sdk#provider.error"]
            else: cell_ids = [x for x in protocol_ids if x not in ["protocol:ai-sdk#stream.cancel", "protocol:ai-sdk#provider.error"]]
            operations.append({"id": f"M5.04.r.{sdk_id}.{op}", "sdk_id": sdk_id, "operation": op, "source_case_ids": sorted(source_ids), "handoff_cell_ids": sorted(cell_ids), "evidence_scope": "provider-specific-contract" if sdk_id == "gitlab" and op == "models" else "shared-contract", "conditions": sorted(provider["conditions"]), "gaps": sorted(provider["gaps"]), "runtime_executed": False, "rust_qualified": False, "version_ref": f"fixture_pins/{sdk_id}" if sdk_id in SDK_IDS[:6] else f"providers/{provider_id}"})

    native_text = data["native"]
    packages = dict(re.findall(r'"([^"\n]+)"\s*:\s*"([^"\n]+)"', native_text[native_text.index("const PACKAGES"):native_text.index("const protocols")]))
    exclusions = [{"id": key, "owner": "M5.03", "target": value, "ref": refobj("implementation", "native")} for key, value in packages.items()]
    exclusions += [{"id": "host-specific", "owner": "M5.03", "target": "HOSTS", "ref": refobj("implementation", "native")}, {"id": "azure-chat", "owner": "M5.03", "target": "@opencode/ai/providers/azure/chat", "ref": refobj("implementation", "native")}, {"id": "mantle", "owner": "M5.03", "target": "mantle", "ref": refobj("implementation", "native")}]
    legacy_text = native_text[native_text.index("const LEGACY_VERTEX"):native_text.index("function resolve")]
    legacy = dict(re.findall(r'"([^"\n]+)"\s*:\s*"([^"\n]+)"', legacy_text))
    exclusions.append({"id": "legacy-native-aliases", "owner": "M5.03", "target": legacy, "ref": refobj("implementation", "native")})

    boundaries = [{"id": "custom", "official_unversioned": "@ai-v6", "explicit_spec": "preserve", "factory": "create*", "language": "hook-or-sdk.languageModel", "runtime_executed": False, "refs": refs(refobj("implementation", "dynamic"), refobj("implementation", "factory"), refobj("implementation", "sdk"))}]
    record_arrays = [providers, operations, fixture_pins, cases, exclusions, handoff_cells, boundaries]
    for records in record_arrays:
        records.sort(key=lambda x: x["id"])
    document = {"schema_version": 1, "document_role": "manifest", "story": "6-004", "task": "M5.04.r000", "evidence_kind": "K", "runtime_executed": False, "rust_qualified": False, "revisions": ref["revisions"], "inputs": sorted(metas, key=lambda x: x["id"]), "counts": ref["expected_counts"], "providers": providers, "operations": operations, "fixture_pins": fixture_pins, "cases": cases, "exclusions": exclusions, "handoff_cells": handoff_cells, "boundaries": boundaries}
    payload = canonical(document) + b"\n"
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
