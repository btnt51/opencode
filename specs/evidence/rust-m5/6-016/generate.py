import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_DIR = Path(__file__).resolve().parent
REFERENCE_SHA256 = "983b7ddc5ed30a76394b7486926279c8ef25038378865035732231eba918de86"
OPERATIONS = ["connect-list", "call", "cancel-disconnect"]
TRANSPORT_SOURCE_IDS = {
    "stdio": {
        "connect-list": ["schema", "client", "stdio", "connection", "docs"],
        "call": ["client", "registry"],
        "cancel-disconnect": ["client", "stdio", "connection"],
    },
    "streamable-http": {
        "connect-list": ["schema", "client", "connection", "docs", "m3-profile"],
        "call": ["client", "registry"],
        "cancel-disconnect": ["client", "connection"],
    },
    "client-websocket": {
        "connect-list": ["protocol", "handler", "registry", "socket", "client"],
        "call": ["registry", "client"],
        "cancel-disconnect": ["registry", "socket", "handler"],
    },
}
TRANSPORT_TEST_IDS = {
    "stdio": ["test-stdio", "test-mcp"],
    "streamable-http": ["test-mcp"],
    "client-websocket": ["test-attach", "test-endpoint"],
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

    reference_path = OUTPUT_DIR / "reference.json"
    reference_bytes = reference_path.read_bytes()
    if hashlib.sha256(reference_bytes).hexdigest() != REFERENCE_SHA256:
        raise ValueError("reference hash mismatch")
    reference = json.loads(reference_bytes)

    inputs = {}
    input_metadata = []
    for item in reference["inputs"]:
        raw = (ROOT / item["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"input hash mismatch: {item['id']}")
        content = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        inputs[item["id"]] = json.loads(content)
        input_metadata.append(
            {"id": item["id"], "path": item["path"], "sha256": item["sha256"]}
        )

    source_data = {}
    sources = []
    source_by_id = {item["id"]: item for item in reference["sources"]}
    for source_id, source in source_by_id.items():
        if source["revision"] is None:
            raw = (ROOT / source["path"]).read_bytes()
        else:
            raw = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(ROOT),
                    "show",
                    f"{source['revision']}:{source['path']}",
                ]
            )
        digest = hashlib.sha256(raw).hexdigest()
        line_count = len(raw.splitlines())
        if digest != source["sha256"] or line_count != source["line_count"]:
            raise ValueError(f"source metadata mismatch: {source_id}")
        source_data[source_id] = raw
        sources.append(
            {
                "id": source_id,
                "revision": source["revision"],
                "path": source["path"],
                "sha256": digest,
                "line_count": line_count,
            }
        )

    def value_at(input_id, pointer):
        value = inputs[input_id]
        if pointer:
            for segment in pointer.strip("/").split("/"):
                segment = segment.replace("~1", "/").replace("~0", "~")
                value = value[int(segment)] if isinstance(value, list) else value[segment]
        return value

    def json_ref(input_id, pointer):
        value_hash = hashlib.sha256(canonical(value_at(input_id, pointer))).hexdigest()
        expected = reference["field_hashes"].get(f"{input_id}#{pointer}")
        if expected != value_hash:
            raise ValueError(f"field hash mismatch: {input_id}#{pointer}")
        return {"input_id": input_id, "pointer": pointer, "sha256": value_hash}

    def source_ref(source_id, start=1, end=None):
        source = source_by_id[source_id]
        return {
            "source_id": source_id,
            "line_start": start,
            "line_end": source["line_count"] if end is None else end,
        }

    def sorted_source_refs(items):
        unique = {(item["source_id"], item["line_start"], item["line_end"]): item for item in items}
        return [unique[key] for key in sorted(unique)]

    def sorted_json_refs(items):
        unique = {(item["input_id"], item["pointer"]): item for item in items}
        return [unique[key] for key in sorted(unique)]

    transport_specs = {
        "stdio": {
            "selector": "local",
            "direction": "host-to-server",
            "endpoint": None,
            "runtime": {
                "connect-list": "source-only",
                "call": "source-only",
                "cancel-disconnect": "source-only",
            },
        },
        "streamable-http": {
            "selector": "remote",
            "direction": "host-to-server",
            "endpoint": None,
            "runtime": {
                "connect-list": "scoped-observation",
                "call": "scoped-observation",
                "cancel-disconnect": "partial-observation",
            },
        },
        "client-websocket": {
            "selector": "client-websocket",
            "direction": "client-hosted-server",
            "endpoint": "/api/experimental/client-mcp",
            "runtime": {
                "connect-list": "source-only",
                "call": "source-only",
                "cancel-disconnect": "source-only",
            },
        },
    }
    policy_id = "specs/evidence/rust-m4-mcp-policy/attempt-06.json"
    m3_reference_id = "specs/evidence/rust-m3-mcp-guidance/reference.json"
    m3_act_id = "specs/evidence/rust-m3-mcp-guidance/act.json"
    cancel_id = "specs/evidence/rust-m4-mcp-cancel/attempt-03.json"
    historical_id = "specs/rust-m0r1-mcp-list-qualification.json"

    n_ref_map = {
        ("streamable-http", "connect-list"): [
            (policy_id, "/original_reference/observed/allow/catalog"),
            (policy_id, "/original_reference/observed/allow/mcp_methods"),
            (m3_reference_id, "/connected"),
            (m3_reference_id, "/direct_tool"),
            (m3_reference_id, "/schema"),
            (m3_act_id, "/reference"),
        ],
        ("streamable-http", "call"): [
            (policy_id, "/original_reference/observed/allow/tool_result"),
        ],
        ("streamable-http", "cancel-disconnect"): [
            (cancel_id, "/original"),
            (cancel_id, "/scope_boundaries"),
            (policy_id, "/original_reference/observed/allow/mcp_methods"),
        ],
    }
    historical_ref_map = {
        ("stdio", "connect-list"): [
            (historical_id, "/cases/1"),
            (historical_id, "/cases/2"),
        ],
    }

    groups = []
    gaps = []
    transports = []
    for transport_id, spec in transport_specs.items():
        group_records = []
        for operation in OPERATIONS:
            group_id = f"M5.15.r.{transport_id}.{operation}"
            source_ids = TRANSPORT_SOURCE_IDS[transport_id][operation]
            source_refs = [
                source_ref(source_id)
                for source_id in source_ids
                if source_id not in {"docs", "m3-profile"}
            ]
            if transport_id == "stdio" and operation == "connect-list":
                source_refs.extend([source_ref("docs", 80, 89)])
            if transport_id == "streamable-http" and operation == "connect-list":
                source_refs.extend([source_ref("docs", 137, 144), source_ref("m3-profile", 70, 84)])
            test_ids = TRANSPORT_TEST_IDS[transport_id].copy()
            if transport_id == "client-websocket" and operation == "cancel-disconnect":
                test_ids.append("test-socket")
            test_refs = [source_ref(source_id) for source_id in test_ids]
            n_refs = [json_ref(input_id, pointer) for input_id, pointer in n_ref_map.get((transport_id, operation), [])]
            historical_refs = [
                json_ref(input_id, pointer)
                for input_id, pointer in historical_ref_map.get((transport_id, operation), [])
            ]
            gap_reason = None
            if transport_id == "streamable-http" and operation == "cancel-disconnect":
                gap_reason = "missing-whole-operation-deadline"
            elif spec["runtime"][operation] == "source-only":
                gap_reason = "missing-current-runtime-witness"
            gap_ids = []
            if gap_reason:
                gap_id = f"{group_id}#{gap_reason}"
                gap_ids.append(gap_id)
                gaps.append({"id": gap_id, "group_id": group_id, "reason": gap_reason})
            group_records.append(
                {
                    "id": group_id,
                    "transport_id": transport_id,
                    "operation": operation,
                    "runtime_status": spec["runtime"][operation],
                    "source_refs": sorted_source_refs(source_refs),
                    "test_refs": sorted_source_refs(test_refs),
                    "n_refs": sorted_json_refs(n_refs),
                    "historical_refs": sorted_json_refs(historical_refs),
                    "gap_ids": gap_ids,
                    "deadline_ms": None,
                }
            )
        groups.extend(group_records)
        aggregate_sources = sorted_source_refs(
            [item for group in group_records for item in group["source_refs"]]
        )
        transports.append(
            {
                "id": transport_id,
                "selector": spec["selector"],
                "direction": spec["direction"],
                "endpoint": spec["endpoint"],
                "source_refs": aggregate_sources,
                "group_ids": sorted(group["id"] for group in group_records),
            }
        )

    inputs_metadata = sorted(input_metadata, key=lambda item: item["id"])
    sources.sort(key=lambda item: item["id"])
    transports.sort(key=lambda item: item["id"])
    groups.sort(key=lambda item: item["id"])
    gaps.sort(key=lambda item: item["id"])
    counts = {
        "gaps": len(gaps),
        "groups": len(groups),
        "inputs": len(inputs_metadata),
        "sources": len(sources),
        "transports": len(transports),
    }
    document = {
        "schema_version": 1,
        "task": "M5.15.r000",
        "baseline": reference["baseline"],
        "resolution": reference["resolution"],
        "inputs": inputs_metadata,
        "sources": sources,
        "transports": transports,
        "groups": groups,
        "gaps": gaps,
        "counts": counts,
    }
    payload = canonical(document) + b"\n"
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))


if __name__ == "__main__":
    main()
