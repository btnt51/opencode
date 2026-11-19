#!/usr/bin/env python3
"""Bounded public HTTP test for form state durability across process restart."""

import argparse
import base64
import errno
import hashlib
import http.client
import importlib.util
import json
import os
import queue
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit


def run(args):
    root = Path(args.owned_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    workspace = root / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    helper_path = Path(__file__).resolve().parents[1] / "sse-live" / "run_scenario.py"
    helper_ref = binding["publicTestHelper"]
    if hashlib.sha256(helper_path.read_bytes()).hexdigest() != helper_ref["sha256"] or helper_path.stat().st_size != helper_ref["bytes"]:
        raise ValueError("approved public helper digest or size mismatch")
    spec = importlib.util.spec_from_file_location("approved_sse_test_helper", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)

    binary = Path(args.binary).resolve()
    expected_binary = (binding_path.parents[3] / binding["binary"]["path"]).resolve()
    if binary != expected_binary or not binary.is_file():
        raise ValueError("binary path does not match approved binding")
    if hashlib.sha256(binary.read_bytes()).hexdigest() != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
        raise ValueError("approved executable digest or size mismatch")
    entrypoint = Path(args.server_entrypoint).resolve()
    entrypoint_ref = binding["entrypoint"]
    if not entrypoint.is_file() or hashlib.sha256(entrypoint.read_bytes()).hexdigest() != entrypoint_ref["sha256"] or entrypoint.stat().st_size != entrypoint_ref["bytes"]:
        raise ValueError("copied entrypoint digest or size mismatch")

    result = {
        "status": "failed",
        "baseline": binding["baseline"],
        "profile": binding["runtimeProfile"],
        "sessionID": None,
        "processes": [],
        "operations": [],
        "forms": {},
        "baselineSnapshot": None,
        "afterFormsSnapshot": None,
        "restartSnapshot": None,
        "cleanup": {"pid": None, "status": "pending", "fallback": "not-used"},
    }
    children = []
    deadline = time.monotonic() + binding["outerCapSeconds"]
    env = os.environ.copy()
    try:
        if env.get("OPENCODE_TEST_ROOT") != str(root) or not env.get("OPENCODE_PASSWORD"):
            raise helper.ScenarioError("binding", "owned root or synthetic password is unavailable")
        version = subprocess.run([str(binary), "--version"], capture_output=True, timeout=binding["operationCapSeconds"], check=False)
        if version.returncode != 0 or version.stdout.decode("utf-8") != binding["bunVersion"] + "\n" or version.stderr:
            raise helper.ScenarioError("binding", "pinned Bun version check failed")

        auth = base64.b64encode(("opencode:" + env["OPENCODE_PASSWORD"]).encode("utf-8")).decode("ascii")
        session_id = None
        baseline = None
        expected_forms = {}
        form_keys = ("P", "A", "R", "C")
        for boot in (1, 2):
            child = subprocess.Popen(
                [str(binary), "--no-env-file", "run", str(entrypoint)],
                cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, bufsize=0,
            )
            children.append(child)
            process = {"pid": child.pid, "boot": boot, "readiness": None, "info": None, "cleanup": {"eof": False, "exitCode": None, "reaped": False, "listenerRefused": False}, "scope": []}
            result["processes"].append(process)
            stdout_queue = queue.Queue(maxsize=1)
            stdout_stats = helper.pipe_stats()
            stderr_stats = helper.pipe_stats()
            pipe_lock = threading.Lock()
            stdout_thread = threading.Thread(target=helper.drain_pipe, args=(child.stdout, stdout_stats, pipe_lock, stdout_queue, binding["runtimeProfile"], child.pid), daemon=True)
            stderr_thread = threading.Thread(target=helper.drain_pipe, args=(child.stderr, stderr_stats, pipe_lock, None, binding["runtimeProfile"], child.pid), daemon=True)
            stdout_thread.start()
            stderr_thread.start()
            remaining = min(binding["readyCapSeconds"], deadline - time.monotonic())
            if remaining <= 0:
                raise helper.ScenarioError("deadline", "outer deadline exceeded")
            try:
                state, ready = stdout_queue.get(timeout=remaining)
            except queue.Empty:
                raise helper.ScenarioError("ready", "valid readiness record timed out")
            if state != "ready":
                raise helper.ScenarioError("ready", "server did not provide valid readiness")
            base = urlsplit(ready["url"])
            if ready.get("profile") != binding["runtimeProfile"] or ready.get("pid") != child.pid or ready.get("version") != binding["applicationVersion"]:
                raise helper.ScenarioError("ready", "readiness profile, PID, or version mismatch")
            process["readiness"] = ready

            info_deadline = min(deadline, time.monotonic() + binding["readyCapSeconds"])
            while time.monotonic() < info_deadline:
                try:
                    status, info = helper.request(base, auth, "GET", "/api/info", timeout=2, outer_deadline=deadline)
                    if status == 200 and isinstance(info, dict) and info.get("pid") == child.pid and info.get("version") == binding["applicationVersion"]:
                        process["info"] = {"status": status, "pid": info["pid"], "version": info["version"]}
                        break
                except (OSError, http.client.HTTPException):
                    time.sleep(0.1)
            if process["info"] is None:
                raise helper.ScenarioError("readiness", "authenticated API info did not confirm readiness")

            sid_path = "/api/session/" + quote(session_id, safe="") if session_id else None
            if boot == 1:
                status, data = helper.request(base, auth, "POST", "/api/session", {"location": {"directory": str(workspace)}, "title": binding["title"]}, outer_deadline=deadline)
                if status != 200 or not isinstance(data, dict) or not isinstance(data.get("data"), dict):
                    raise helper.ScenarioError("session-create", "session create response mismatch")
                info = data["data"]
                session_id = info.get("id")
                if not isinstance(session_id, str) or not session_id or info.get("title") != binding["title"]:
                    raise helper.ScenarioError("session-create", "session ID or title mismatch")
                result["sessionID"] = session_id
                sid_path = "/api/session/" + quote(session_id, safe="")
                status, readback = helper.request(base, auth, "GET", sid_path, outer_deadline=deadline)
                if status != 200 or not isinstance(readback, dict) or readback.get("data", {}).get("id") != session_id or readback.get("data", {}).get("title") != binding["title"]:
                    raise helper.ScenarioError("session-read", "created session readback mismatch")
                baseline = snapshot(helper, base, auth, session_id, binding, deadline)
                result["baselineSnapshot"] = baseline

                for key in form_keys:
                    fid = binding["formIDs"][key]
                    form_body = {"id": fid, "title": binding["title"] + " " + key, "fields": binding["fields"]}
                    form_info = {**form_body, "sessionID": session_id}
                    status, created = helper.request(base, auth, "POST", sid_path + "/form", form_body, outer_deadline=deadline)
                    if status != 200 or created != {"data": form_info}:
                        raise helper.ScenarioError("form-create", "form creation response mismatch")
                    expected_forms[key] = form_info
                    result["forms"][key] = {"id": fid, "create": created, "detail": None, "operation": None}

                for key in form_keys:
                    fid = binding["formIDs"][key]
                    status, detail = helper.request(base, auth, "GET", sid_path + "/form/" + quote(fid, safe=""), outer_deadline=deadline)
                    if status != 200 or not isinstance(detail, dict) or not isinstance(detail.get("data"), dict) or detail["data"].get("state") != {"status": "pending"}:
                        raise helper.ScenarioError("form-detail-before-operation", "new form was not pending")
                    result["forms"][key]["detail"] = detail

                for key, body, expected_status, expected_body in (("A", {"answer": binding["answer"]}, 204, None), ("R", {"answer": {}}, 400, binding["rejected"])):
                    fid = binding["formIDs"][key]
                    status, response_raw = request_raw(base, auth, "POST", sid_path + "/form/" + quote(fid, safe="") + "/reply", body, deadline)
                    response = json.loads(response_raw.decode("utf-8")) if response_raw else None
                    if status != expected_status or response != expected_body or (expected_status == 204 and response_raw != b""):
                        raise helper.ScenarioError("form-reply", "form reply response mismatch")
                    result["forms"][key]["operation"] = {"status": status, "body": response}
                fid = binding["formIDs"]["C"]
                status, response_raw = request_raw(base, auth, "DELETE", sid_path + "/form/" + quote(fid, safe=""), None, deadline)
                if status != 204 or response_raw != b"":
                    raise helper.ScenarioError("form-cancel", "form cancellation response mismatch")
                response = None
                result["forms"]["C"]["operation"] = {"status": status, "body": response}

                for key, state in (("P", {"status": "pending"}), ("A", {"status": "answered", "answer": binding["answer"]}), ("R", {"status": "pending"}), ("C", {"status": "cancelled"})):
                    fid = binding["formIDs"][key]
                    status, detail = helper.request(base, auth, "GET", sid_path + "/form/" + quote(fid, safe=""), outer_deadline=deadline)
                    if status != 200 or not isinstance(detail, dict) or detail.get("data", {}).get("state") != state:
                        raise helper.ScenarioError("form-state", "form state after operation mismatch")
                    result["forms"][key]["detail"] = detail
                owner_status, owner = helper.request(base, auth, "GET", sid_path + "/form", outer_deadline=deadline)
                location_path = "/api/form?" + urlencode({"location[directory]": str(workspace)})
                location_status, location = helper.request(base, auth, "GET", location_path, outer_deadline=deadline)
                owner_forms = owner.get("data") if isinstance(owner, dict) else None
                location_forms = location.get("data") if isinstance(location, dict) else None
                pending = [expected_forms["P"], expected_forms["R"]]
                if owner_status != 200 or location_status != 200 or not isinstance(owner_forms, list) or not isinstance(location_forms, list) or sorted(owner_forms, key=lambda x: x.get("id", "")) != sorted(pending, key=lambda x: x["id"]) or sorted(location_forms, key=lambda x: x.get("id", "")) != sorted(pending, key=lambda x: x["id"]):
                    raise helper.ScenarioError("form-lists", "pending form lists did not match P and R")
                result["pendingLists"] = {"owner": owner, "location": location}
                result["afterFormsSnapshot"] = snapshot(helper, base, auth, session_id, binding, deadline)
                if result["afterFormsSnapshot"] != baseline:
                    raise helper.ScenarioError("durability", "form operations changed session export or log")
            else:
                sid_path = "/api/session/" + quote(session_id, safe="")
                status, readback = helper.request(base, auth, "GET", sid_path, outer_deadline=deadline)
                if status != 200 or not isinstance(readback, dict) or readback.get("data", {}).get("id") != session_id or readback.get("data", {}).get("title") != binding["title"]:
                    raise helper.ScenarioError("restart-session", "session did not persist across restart")
                result["restartSnapshot"] = snapshot(helper, base, auth, session_id, binding, deadline)
                if result["restartSnapshot"] != baseline:
                    raise helper.ScenarioError("restart-snapshot", "session export or log changed across restart")
                for key in form_keys:
                    fid = binding["formIDs"][key]
                    status, response = helper.request(base, auth, "GET", sid_path + "/form/" + quote(fid, safe=""), outer_deadline=deadline)
                    expected = {"_tag": "FormNotFoundError", "id": fid, "message": "Form not found: " + fid}
                    if status != 404 or response != expected:
                        raise helper.ScenarioError("restart-form", "old form detail did not return the bound 404")
                owner_status, owner = helper.request(base, auth, "GET", sid_path + "/form", outer_deadline=deadline)
                location_path = "/api/form?" + urlencode({"location[directory]": str(workspace)})
                location_status, location = helper.request(base, auth, "GET", location_path, outer_deadline=deadline)
                owner_forms = owner.get("data") if isinstance(owner, dict) else None
                location_forms = location.get("data") if isinstance(location, dict) else None
                if owner_status != 200 or location_status != 200 or owner_forms != [] or location_forms != []:
                    raise helper.ScenarioError("restart-lists", "pending form lists were not empty after restart")
                result["restartPendingLists"] = {"owner": owner, "location": location}

            if boot == 1 and not (root / "data" / "opencode.db").is_file():
                raise helper.ScenarioError("database", "owned SQLite database did not persist before restart")
            if boot == 2 and result["processes"][0]["pid"] == child.pid:
                raise helper.ScenarioError("restart-pid", "restart did not use a distinct process")
            if child.stdin and not child.stdin.closed:
                child.stdin.close()
            process["cleanup"]["exitCode"] = child.wait(timeout=binding["disposalCapSeconds"])
            process["cleanup"]["reaped"] = True
            stdout_thread.join(timeout=binding["disposalCapSeconds"])
            stderr_thread.join(timeout=binding["disposalCapSeconds"])
            if stdout_thread.is_alive() or stderr_thread.is_alive():
                raise helper.ScenarioError("cleanup", "process output drains did not finish within the disposal bound")
            process["cleanup"]["eof"] = stdout_stats["categories"].get("eof", 0) > 0 and stderr_stats["categories"].get("eof", 0) > 0
            probe = None
            try:
                probe = socket.create_connection((base.hostname, base.port), timeout=2)
                probe.close()
            except OSError as error:
                process["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
            if process["cleanup"]["exitCode"] != 0 or not process["cleanup"]["eof"] or not process["cleanup"]["listenerRefused"]:
                raise helper.ScenarioError("cleanup", "server shutdown evidence did not meet contract")
            if boot == 2:
                result["cleanup"].update({"pid": child.pid, "status": "passed"})

            marker_path = root / "host-scope.jsonl"
            lines = marker_path.read_text(encoding="utf-8").splitlines()
            markers = [json.loads(line) for line in lines if line]
            try:
                validate_markers(markers, child.pid, binding)
            except (KeyError, TypeError, ValueError) as error:
                raise helper.ScenarioError("scope", "host-scope marker validation failed: " + type(error).__name__)
            process["scope"] = markers
            if boot == 1:
                (root / "host-scope-first.jsonl").write_bytes(marker_path.read_bytes())
                marker_path.unlink()
            else:
                (root / "cleanup.pid").write_text(str(child.pid) + "\n", encoding="utf-8")

        result["status"] = "passed"
    except helper.ScenarioError as error:
        result["failure"] = {"status": "failed", "key": error.phase, "message": str(error)}
    except Exception as error:
        result["failure"] = {"status": "failed", "key": "runner", "message": type(error).__name__}
    finally:
        for child in children:
            if child.poll() is None:
                result["cleanup"]["fallback"] = "used"
                if child.stdin and not child.stdin.closed:
                    child.stdin.close()
                child.kill()
                try:
                    child.wait(timeout=binding["disposalCapSeconds"])
                except subprocess.TimeoutExpired:
                    pass
    if result["status"] != "passed" and result["cleanup"]["status"] == "pending":
        result["cleanup"]["status"] = "failed"
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


def snapshot(helper, base, auth, session_id, binding, deadline):
    encoded_id = quote(session_id, safe="")
    status, exported = helper.request(base, auth, "GET", "/api/experimental/session/" + encoded_id + "/export", outer_deadline=deadline)
    if status != 200 or not isinstance(exported, dict) or not isinstance(exported.get("data"), dict):
        raise helper.ScenarioError("snapshot-export", "session export response mismatch")
    info = exported["data"].get("info", {})
    if info.get("id") != session_id or info.get("title") != binding["title"] or exported["data"].get("messages") != []:
        raise helper.ScenarioError("snapshot-export", "session export did not contain the expected empty session")

    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=min(10, max(0.1, deadline - time.monotonic())))
    conn.request("GET", "/api/experimental/session/" + encoded_id + "/log?follow=false", headers={"Authorization": "Basic " + auth, "Accept": "text/event-stream"})
    response = conn.getresponse()
    raw = response.read(1_000_001)
    media_type = response.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
    status = response.status
    response.close()
    conn.close()
    if status != 200 or media_type != "text/event-stream" or len(raw) > 1_000_000:
        raise helper.ScenarioError("snapshot-log", "session log response mismatch")
    frames = [frame for frame in raw.replace(b"\r\n", b"\n").split(b"\n\n") if frame.strip()]
    payloads = [helper.parse_frame(frame + b"\n\n")[2] for frame in frames]
    if len(payloads) != 2:
        raise helper.ScenarioError("snapshot-log", "session log did not contain exactly two payloads")
    created, synced = payloads
    if not isinstance(created, dict) or created.get("type") != "session.created" or created.get("data", {}).get("sessionID") != session_id or created.get("data", {}).get("title") != binding["title"] or created.get("durable", {}).get("aggregateID") != session_id or created.get("durable", {}).get("seq") != 0:
        raise helper.ScenarioError("snapshot-log", "session.created payload mismatch")
    if synced != {"type": "log.synced", "aggregateID": session_id, "seq": 0}:
        raise helper.ScenarioError("snapshot-log", "log.synced payload mismatch")
    return {"export": exported, "log": {"status": status, "mediaType": media_type, "payloads": payloads}}


def request_raw(base, auth, method, path, body, deadline):
    timeout = min(10, deadline - time.monotonic())
    if timeout <= 0:
        raise TimeoutError("outer deadline exceeded")
    conn = http.client.HTTPConnection(base.hostname, base.port, timeout=timeout)
    headers = {"Authorization": "Basic " + auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=encoded, headers=headers)
    response = conn.getresponse()
    raw = response.read(1_000_001)
    status = response.status
    response.close()
    conn.close()
    if len(raw) > 1_000_000:
        raise ValueError("HTTP response size limit exceeded")
    return status, raw


def validate_markers(markers, pid, binding):
    expected = ("before-app-disposal", "after-app-disposal")
    if len(markers) != 2 or any(not isinstance(marker, dict) or marker.get("pid") != pid for marker in markers):
        raise ValueError("expected two host-scope markers for the child PID")
    if tuple(marker.get("event") for marker in markers) != expected:
        raise ValueError("host-scope markers were not the ordered disposal pair")
    before = datetime.fromisoformat(markers[0]["at"].replace("Z", "+00:00"))
    after = datetime.fromisoformat(markers[1]["at"].replace("Z", "+00:00"))
    elapsed = (after - before).total_seconds()
    if elapsed < 0 or elapsed > binding["disposalCapSeconds"]:
        raise ValueError("host-scope marker interval exceeded the disposal bound")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    parser.add_argument("--server-entrypoint", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
