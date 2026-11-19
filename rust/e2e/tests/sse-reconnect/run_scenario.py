#!/usr/bin/env python3
"""Public HTTP test for durable SSE replay after reconnect."""

import argparse
import base64
import hashlib
import importlib.util
import errno
import json
import os
import queue
import subprocess
import socket
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote


def run(args):
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))

    helper_path = Path(__file__).resolve().parents[1] / "sse-live" / "run_scenario.py"
    helper_digest = hashlib.sha256(helper_path.read_bytes()).hexdigest()
    helper_ref = binding.get("publicTestHelper", {})
    if helper_digest != helper_ref.get("sha256") or helper_path.stat().st_size != helper_ref.get("bytes"):
        raise ValueError("approved public helper digest or size mismatch")
    spec = importlib.util.spec_from_file_location("approved_sse_test_helper", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)

    profile = binding["runtimeProfile"]
    binary = Path(args.binary).resolve()
    expected_binary = (binding_path.parents[3] / binding["binary"]["path"]).resolve()
    if binary != expected_binary or not binary.is_file():
        raise ValueError("binary path does not match approved binding")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
        raise ValueError("approved executable digest or size mismatch")
    entrypoint = Path(args.server_entrypoint).resolve()
    entrypoint_ref = binding["entrypoint"]
    if not entrypoint.is_file() or hashlib.sha256(entrypoint.read_bytes()).hexdigest() != entrypoint_ref["sha256"] or entrypoint.stat().st_size != entrypoint_ref["bytes"]:
        raise ValueError("copied entrypoint digest or size mismatch")

    titles = binding["titles"]
    captures = binding["captures"]
    result = {
        "status": "failed",
        "baseline": binding["baseline"],
        "profile": profile,
        "sessionID": None,
        "operations": [],
        "selected": {"initial": [], "replacement": []},
        "prefixes": {},
        "scope": {"match": "durable.aggregateID equals created sessionID", "volatile": "exclude session seq 2 from replacement connection prefix"},
        "closeCompletedAt": None,
        "cleanup": {"pid": None, "exitCode": None, "reaped": False, "listenerRefused": False},
    }
    child = None
    streams = []
    deadline = time.monotonic() + binding["outerCapSeconds"]
    try:
        version = subprocess.run([str(binary), "--version"], capture_output=True, timeout=binding["operationCapSeconds"], check=False)
        if version.returncode != 0 or version.stdout.decode("utf-8") != binding["bunVersion"] + "\n" or version.stderr:
            raise helper.ScenarioError("binding", "pinned Bun version check failed")
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            raise helper.ScenarioError("launch", "synthetic password was not supplied")
        child = subprocess.Popen(
            [str(binary), "--no-env-file", "run", str(entrypoint)], cwd=workspace,
            env=os.environ.copy(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0,
        )
        result["cleanup"]["pid"] = child.pid
        stdout_queue = queue.Queue(maxsize=1)
        stdout_stats = helper.pipe_stats()
        stderr_stats = helper.pipe_stats()
        pipe_lock = threading.Lock()
        stdout_thread = threading.Thread(target=helper.drain_pipe, args=(child.stdout, stdout_stats, pipe_lock, stdout_queue, profile, child.pid), daemon=True)
        stderr_thread = threading.Thread(target=helper.drain_pipe, args=(child.stderr, stderr_stats, pipe_lock, None, profile, child.pid), daemon=True)
        stdout_thread.start()
        stderr_thread.start()
        try:
            state, ready = stdout_queue.get(timeout=binding["readyCapSeconds"])
        except queue.Empty:
            raise helper.ScenarioError("ready", "valid readiness record timed out")
        if state != "ready":
            raise helper.ScenarioError("ready", "server did not provide valid readiness")
        from urllib.parse import urlsplit
        base = urlsplit(ready["url"])
        if ready.get("profile") != profile or ready.get("pid") != child.pid or ready.get("version") != binding["applicationVersion"]:
            raise helper.ScenarioError("ready", "readiness profile, PID, or version mismatch")
        auth = base64.b64encode(("opencode:" + password).encode()).decode("ascii")

        info_deadline = min(deadline, time.monotonic() + binding["readyCapSeconds"])
        while time.monotonic() < info_deadline:
            try:
                status, info = helper.request(base, auth, "GET", "/api/info", timeout=2, outer_deadline=deadline)
                if status == 200 and isinstance(info, dict) and info.get("pid") == child.pid and info.get("version") == binding["applicationVersion"]:
                    result["operations"].append({"name": "readiness-info", "status": status, "completedAt": time.time()})
                    break
            except (OSError, TimeoutError):
                time.sleep(0.1)
        else:
            raise helper.ScenarioError("readiness", "authenticated API info did not confirm readiness")

        session_path = "/api/session"
        started = time.time()
        status, data = helper.request(base, auth, "POST", session_path, {"location": {"directory": str(workspace)}, "title": titles["initial"]}, outer_deadline=deadline)
        result["operations"].append({"name": "create", "status": status, "submittedAt": started, "completedAt": time.time()})
        if status != binding["expected"]["createStatus"]:
            raise helper.ScenarioError("create", "session creation status mismatch")
        session = data.get("data", {}) if isinstance(data, dict) else {}
        session_id = session.get("id")
        if not isinstance(session_id, str) or not session_id:
            raise helper.ScenarioError("create", "session response omitted ID")
        result["sessionID"] = session_id
        encoded_id = quote(session_id, safe="")

        def patch(name, title_key):
            submitted = time.time()
            status, _ = helper.request(base, auth, "PATCH", "/api/session/" + encoded_id, {"title": titles[title_key]}, outer_deadline=deadline)
            result["operations"].append({"name": name, "status": status, "submittedAt": submitted, "completedAt": time.time()})
            if status != binding["expected"]["updateStatus"]:
                raise helper.ScenarioError(name, "session update status mismatch")

        patch("before", "before")
        durable = helper.open_sse(base, auth, "/api/experimental/session/" + encoded_id + "/log?after=0&follow=true", deadline)
        streams.append(("durable-initial.sse", durable))
        volatile = helper.open_sse(base, auth, "/api/event", deadline)
        streams.append(("volatile-initial.sse", volatile))
        result["prefixes"][captures[0]] = {"openedAt": time.time(), "mediaType": durable.media_type}
        result["prefixes"][captures[2]] = {"openedAt": time.time(), "mediaType": volatile.media_type}
        initial = []
        connected = False
        initial_connected_id = None
        while len(initial) < 2 or not connected:
            for label, stream in (("durable", durable), ("volatile", volatile)):
                if label == "durable" and len(initial) >= 2 or label == "volatile" and connected:
                    continue
                frame = stream.next_frame()
                event, event_id, payload = helper.parse_frame(frame)
                record = payload if isinstance(payload, dict) else {}
                if label == "volatile" and payload is not None and not connected:
                    if record.get("type") != "server.connected" or not record.get("id"):
                        raise helper.ScenarioError("volatile-initial", "first volatile application event was not server.connected with an ID")
                    connected = True
                    initial_connected_id = record["id"]
                    result["prefixes"][captures[2]]["connected"] = {"event": event, "id": event_id, "applicationID": initial_connected_id, "payload": payload, "receivedAt": stream.last_received_at}
                if label == "durable" and record.get("durable", {}).get("aggregateID") == session_id:
                    seq = record["durable"].get("seq")
                    if seq not in (1,) or record.get("type") != "session.renamed" or record.get("data", {}).get("sessionID") != session_id or record.get("data", {}).get("title") != titles["before"] or record["durable"].get("version") != 1 or not record.get("id"):
                        raise helper.ScenarioError("initial", "initial durable rename did not match contract")
                    initial.append({"discriminator": "rename1", "seq": seq, "id": record["id"], "receivedAt": stream.last_received_at, "payload": payload})
                if label == "durable" and record.get("type") == "log.synced" and record.get("aggregateID") == session_id:
                    if set(record) != {"type", "aggregateID", "seq"} or record.get("seq") != 1:
                        raise helper.ScenarioError("initial", "initial sync marker sequence mismatch")
                    initial.append({"discriminator": "synced1", "seq": 1, "receivedAt": stream.last_received_at, "payload": payload})
        if [item["discriminator"] for item in initial] != ["rename1", "synced1"]:
            raise helper.ScenarioError("initial", "initial rename and sync marker were not observed")
        result["selected"]["initial"] = initial
        for filename, stream in (("durable-initial.sse", durable), ("volatile-initial.sse", volatile)):
            result["prefixes"][captures[0] if filename.startswith("durable") else captures[2]]["bytes"] = len(stream.raw)

        for _, stream in streams:
            name = "durable-initial.sse" if stream is durable else "volatile-initial.sse"
            (root / name).write_bytes(stream.raw)
            key = captures[0] if name.startswith("durable") else captures[2]
            result["prefixes"][key]["bytes"] = len(stream.raw)
            stream.close()
        streams.clear()
        result["closeCompletedAt"] = time.time()
        patch("disconnected", "disconnected")

        durable = helper.open_sse(base, auth, "/api/experimental/session/" + encoded_id + "/log?after=1&follow=true", deadline)
        streams.append(("durable-reconnect.sse", durable))
        volatile = helper.open_sse(base, auth, "/api/event", deadline)
        streams.append(("volatile-reconnect.sse", volatile))
        result["prefixes"][captures[1]] = {"openedAt": time.time(), "mediaType": durable.media_type}
        result["prefixes"][captures[3]] = {"openedAt": time.time(), "mediaType": volatile.media_type}
        replacement = []
        connected = False
        replacement_connected_id = None
        while len(replacement) < 2 or not connected:
            for label, stream in (("durable", durable), ("volatile", volatile)):
                if label == "durable" and len(replacement) >= 2 or label == "volatile" and connected:
                    continue
                frame = stream.next_frame()
                event, event_id, payload = helper.parse_frame(frame)
                record = payload if isinstance(payload, dict) else {}
                if label == "volatile" and payload is not None and not connected:
                    if record.get("type") != "server.connected" or not record.get("id"):
                        raise helper.ScenarioError("volatile-reconnect", "first volatile application event was not server.connected with an ID")
                    connected = True
                    replacement_connected_id = record["id"]
                    if replacement_connected_id == initial_connected_id:
                        raise helper.ScenarioError("volatile-reconnect", "replacement connection reused the initial application ID")
                    result["prefixes"][captures[3]]["connected"] = {"event": event, "id": event_id, "applicationID": replacement_connected_id, "payload": payload, "receivedAt": stream.last_received_at}
                if label == "durable" and record.get("durable", {}).get("aggregateID") == session_id:
                    seq = record["durable"].get("seq")
                    if seq == 1:
                        raise helper.ScenarioError("reconnect", "replayed seq1 despite after=1")
                    if seq != 2 or record.get("type") != "session.renamed" or record.get("data", {}).get("sessionID") != session_id or record.get("data", {}).get("title") != titles["disconnected"] or record["durable"].get("version") != 1 or not record.get("id"):
                        raise helper.ScenarioError("reconnect", "replacement durable rename mismatch")
                    replacement.append({"discriminator": "rename2", "seq": seq, "id": record["id"], "receivedAt": stream.last_received_at, "payload": payload})
                if label == "durable" and record.get("type") == "log.synced" and record.get("aggregateID") == session_id:
                    if set(record) != {"type", "aggregateID", "seq"} or record.get("seq") != 2:
                        raise helper.ScenarioError("reconnect", "replacement sync marker sequence mismatch")
                    replacement.append({"discriminator": "synced2", "seq": 2, "receivedAt": stream.last_received_at, "payload": payload})
        if [item["discriminator"] for item in replacement] != ["rename2", "synced2"]:
            raise helper.ScenarioError("reconnect", "replacement rename and sync marker were not observed")
        if replacement[0]["id"] == initial[0]["id"]:
            raise helper.ScenarioError("reconnect", "replacement application event ID was not unique")
        result["selected"]["replacement"] = replacement

        patch("after", "after")
        shared_id = None
        volatile_seq2 = False
        durable_seq3 = None
        volatile_seq3 = None
        while durable_seq3 is None or volatile_seq3 is None:
            for label, stream in (("durable", durable), ("volatile", volatile)):
                if label == "durable" and durable_seq3 is not None or label == "volatile" and volatile_seq3 is not None:
                    continue
                frame = stream.next_frame()
                event, event_id, payload = helper.parse_frame(frame)
                record = payload if isinstance(payload, dict) else {}
                meta = record.get("durable", {})
                matches = record.get("data", {}).get("sessionID") == session_id and meta.get("aggregateID") == session_id
                if label == "volatile" and matches and meta.get("seq") == 2:
                    volatile_seq2 = True
                    raise helper.ScenarioError("volatile-prefix", "replacement volatile prefix contained seq2")
                if record.get("type") == "session.renamed" and matches and meta.get("seq") == 3:
                    if record.get("data", {}).get("title") != titles["after"] or not record.get("id"):
                        raise helper.ScenarioError("live", "seq3 rename payload mismatch")
                    if shared_id is None:
                        shared_id = record["id"]
                    if record["id"] != shared_id:
                        raise helper.ScenarioError("live", "seq3 application ID differed across transports")
                    observation = {"seq": 3, "id": record["id"], "receivedAt": stream.last_received_at, "event": event, "payload": payload}
                    if label == "durable":
                        durable_seq3 = observation
                    else:
                        volatile_seq3 = observation
        if volatile_seq2:
            raise helper.ScenarioError("volatile-prefix", "seq2 appeared in replacement volatile stream")
        result["selected"]["seq3"] = {"durable": durable_seq3, "volatile": volatile_seq3, "sharedID": shared_id}
        for name, stream in streams:
            result["prefixes"][captures[1] if name.startswith("durable") else captures[3]]["bytes"] = len(stream.raw)
            result["prefixes"][captures[1] if name.startswith("durable") else captures[3]]["lastFrameAt"] = stream.last_received_at
            (root / name).write_bytes(stream.raw)
        for _, stream in streams:
            stream.close()
        streams.clear()
        child.stdin.close()
        result["cleanup"]["exitCode"] = child.wait(timeout=binding["disposalCapSeconds"])
        result["cleanup"]["reaped"] = True
        try:
            probe = socket.create_connection((base.hostname, base.port), timeout=2)
            probe.close()
        except OSError as error:
            result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
        if result["cleanup"]["exitCode"] != 0 or not result["cleanup"]["listenerRefused"]:
            raise helper.ScenarioError("cleanup", "server disposal evidence did not meet contract")
        result["status"] = "passed"
    except helper.ScenarioError as error:
        result["failure"] = {"phase": error.phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"phase": "runner", "message": type(error).__name__}
    finally:
        for name, stream in streams:
            try:
                (root / name).write_bytes(stream.raw)
                stream.close()
            except OSError:
                pass
        if child is not None and child.stdin and not child.stdin.closed:
            child.stdin.close()
        if child is not None and child.poll() is None:
            child.kill()
            try:
                child.wait(timeout=binding["disposalCapSeconds"])
            except subprocess.TimeoutExpired:
                pass
        if child is not None and child.poll() is not None:
            result["cleanup"]["exitCode"] = child.returncode
            result["cleanup"]["reaped"] = True
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
