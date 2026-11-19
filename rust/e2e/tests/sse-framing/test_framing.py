#!/usr/bin/env python3
"""Public-contract checker for captured Unicode SSE framing evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import sys


def parse_sse(raw, chunk_size):
    """Parse SSE frames from bytes, assembling complete frames before UTF-8 decode."""
    pending = bytearray()
    frames = []
    for offset in range(0, len(raw), chunk_size):
        pending.extend(raw[offset : offset + chunk_size])
        while True:
            boundary = pending.find(b"\n\n")
            if boundary < 0:
                break
            frame = bytes(pending[:boundary])
            del pending[: boundary + 2]
            text = frame.decode("utf-8", errors="strict")
            data = []
            event = None
            event_id = None
            comments = []
            data_line_count = 0
            non_comment_line_count = 0
            for line in text.split("\n"):
                if line.startswith(":"):
                    comments.append(line[1:].lstrip(" "))
                    continue
                if not line:
                    continue
                non_comment_line_count += 1
                field, separator, value = line.partition(":")
                if separator and value.startswith(" "):
                    value = value[1:]
                if field == "data":
                    data_line_count += 1
                    data.append(value if separator else "")
                elif field == "event":
                    event = value if separator else ""
                elif field == "id":
                    event_id = value if separator else ""
            if data:
                payload = json.loads("\n".join(data))
                frames.append({"event": event or "message", "id": event_id, "payload": payload, "comments": comments, "dataLineCount": data_line_count, "nonCommentLineCount": non_comment_line_count})
    if pending:
        raise ValueError("incomplete final SSE frame")
    return frames


def add(case_results, requirement, condition, field):
    case_results.append({"requirement": requirement, "field": field, "passed": bool(condition)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    cases = []
    findings = []
    counts = {"durableFrames": 0, "volatileFrames": 0, "partitionParses": 0}
    status = "passed"
    try:
        manifest_path = args.manifest.resolve(strict=True)
        root = manifest_path.parents[3]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        def referenced(key):
            ref = manifest[key]
            path = (root / ref["path"]).resolve(strict=True)
            if not path.is_relative_to(root):
                raise ValueError("reference escapes checkout root")
            raw = path.read_bytes()
            add(cases, "UF01", len(raw) == ref["bytes"], f"{key}.bytes")
            add(cases, "UF01", hashlib.sha256(raw).hexdigest() == ref["sha256"], f"{key}.sha256")
            return raw

        binding_raw = referenced("binding")
        binding = json.loads(binding_raw.decode("utf-8", errors="strict"))
        observation = json.loads(referenced("observation").decode("utf-8", errors="strict"))
        durable_raw = referenced("durableBody")
        volatile_raw = referenced("volatileBody")
        outer = json.loads(referenced("outer").decode("utf-8", errors="strict"))
        namespace = json.loads(referenced("namespace").decode("utf-8", errors="strict"))
        add(cases, "UF01", manifest.get("version") == 1 and manifest.get("task") == "M0.39.r03", "manifest.identity")
        add(cases, "UF01", isinstance(binding.get("titles", {}).get("unicode"), str), "binding.unicode-title")
        add(cases, "UF01", binding.get("runtimeProfile") == "server-process-bun-persist", "binding.runtime-profile")
        add(cases, "UF01", binding.get("options", {}).get("events", {}).get("persist") is True, "binding.event-persistence")

        durable_capture = observation["durable"]
        volatile_capture = observation["volatile"]
        add(cases, "UF02", durable_capture["mediaType"].lower().split(";")[0] == "text/event-stream", "durable.mediaType")
        add(cases, "UF02", volatile_capture["mediaType"].lower().split(";")[0] == "text/event-stream", "volatile.mediaType")
        durable = parse_sse(durable_raw, len(durable_raw) + 1)
        volatile = parse_sse(volatile_raw, len(volatile_raw) + 1)
        counts["durableFrames"] = len(durable)
        counts["volatileFrames"] = len(volatile)
        durable_events = [frame for frame in durable if frame["payload"].get("type") != "log.synced"]
        volatile_events = [frame for frame in volatile if frame["payload"].get("type") != "log.synced"]
        for req, events in (("UF03", durable), ("UF04", volatile)):
            add(cases, req, all(frame["event"] == "message" and frame["id"] is None for frame in events), "ordinary.default-event-no-id")
        add(cases, "UF04", bool(volatile_events) and volatile_events[0]["payload"].get("type") == "server.connected", "volatile.first-application-event")
        add(cases, "UF04", all(frame["payload"].get("type") != "heartbeat" for frame in volatile_events), "volatile.heartbeat-excluded")

        wanted = binding["titles"]["unicode"]
        add(cases, "UF05", "\r\n" in wanted and "\n" in wanted.replace("\r\n", "") and "\ufffd" not in wanted, "binding.unicode-title-scalars-and-line-endings")
        marker_index = next((index for index, frame in enumerate(durable) if frame["payload"].get("type") == "log.synced"), None)
        marker = durable[marker_index]["payload"] if marker_index is not None else None
        renames = [frame["payload"] for frame in durable if frame["payload"].get("type") == "session.renamed"]
        volatile_renames = [frame["payload"] for frame in volatile if frame["payload"].get("type") == "session.renamed"]
        selected = next((payload for payload in renames if payload.get("durable", {}).get("seq") == 3 and payload.get("data", {}).get("title") == wanted), None)
        volatile_selected = next((payload for payload in volatile_renames if payload.get("data", {}).get("title") == wanted), None)
        selected_index = next((index for index, frame in enumerate(durable) if frame["payload"] is selected), None)
        durable_selected_frame = durable[selected_index] if selected_index is not None else None
        volatile_selected_frame = next((frame for frame in volatile if frame["payload"] is volatile_selected), None)
        observation_session = observation["sessionID"]
        add(cases, "UF05", marker is not None and marker.get("seq") == 1 and marker.get("aggregateID") == observation_session, "durable.synced-marker")
        add(cases, "UF05", selected is not None, "durable.rename-seq3-exact-title")
        add(cases, "UF05", volatile_selected is not None, "volatile.rename-exact-title")
        add(cases, "UF05", marker_index is not None and selected_index is not None and marker_index < selected_index, "durable.marker-before-rename")
        for frame, field in ((durable_selected_frame, "durable.rename-wire-shape"), (volatile_selected_frame, "volatile.rename-wire-shape")):
            add(cases, "UF05", frame is not None and frame["dataLineCount"] == 1 and frame["nonCommentLineCount"] == 1 and frame["event"] == "message" and frame["id"] is None, field)
        if selected and volatile_selected:
            add(cases, "UF05", selected.get("id") == volatile_selected.get("id"), "rename.application-id")
            add(cases, "UF05", bool(selected.get("id")) and selected.get("data", {}).get("sessionID") == volatile_selected.get("data", {}).get("sessionID") == observation_session, "rename.session-identity")
            add(cases, "UF05", selected.get("data", {}).get("title") == volatile_selected.get("data", {}).get("title") == wanted, "rename.title")
            add(cases, "UF05", selected.get("durable", {}).get("seq") == volatile_selected.get("durable", {}).get("seq") == 3, "rename.sequence")
            add(cases, "UF05", selected.get("durable", {}).get("aggregateID") == volatile_selected.get("durable", {}).get("aggregateID") == observation_session, "rename.shared-event-id")

        for size in (1, 3, 7):
            chunked_durable = parse_sse(durable_raw, size)
            chunked_volatile = parse_sse(volatile_raw, size)
            counts["partitionParses"] += 2
            add(cases, "UF06", chunked_durable == durable, f"durable.partition-{size}")
            add(cases, "UF06", chunked_volatile == volatile, f"volatile.partition-{size}")
            if selected:
                chunk_title = next((frame["payload"].get("data", {}).get("title") for frame in chunked_durable if frame["payload"].get("type") == "session.renamed" and frame["payload"].get("durable", {}).get("seq") == 3), None)
                add(cases, "UF06", chunk_title == wanted and "\ufffd" not in (chunk_title or ""), f"unicode.partition-{size}")

        add(cases, "UF06", observation.get("status") == "passed", "observation.status")
        cleanup = observation["cleanup"]
        add(cases, "UF06", cleanup.get("exitCode") == 0 and cleanup.get("reaped") is True and cleanup.get("listenerRefused") is True, "cleanup.receipt")
        add(cases, "UF06", outer.get("exitCode") == 0 and outer.get("rootAbsent") is True and outer.get("timedOut") is False, "outer.receipt")
        add(cases, "UF06", namespace.get("link_address_acceptance") is True and namespace.get("route_acceptance") is True, "namespace.receipt")
    except Exception as error:
        # Report only a public field and exception category, never a traceback or source detail.
        status = "failed"
        findings.append({"requirement": "UF01", "field": "manifest-or-capture-validation", "error": type(error).__name__})

    failed = [case for case in cases if not case["passed"]]
    if failed:
        status = "failed"
        findings.extend({"requirement": case["requirement"], "field": case["field"]} for case in failed)
    report = {"status": status, "cases": cases, "counts": counts, "findings": findings}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({"status": status, "cases": len(cases), "findings": len(findings)}, separators=(",", ":")))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
