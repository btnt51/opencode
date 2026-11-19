#!/usr/bin/env python3
"""Bounded public HTTP checks for form answer, rejection, and cancellation."""

import argparse
import base64
import hashlib
import json
import os
import errno
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit


CAP = 70


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(args):
    started = time.monotonic()
    deadline = started + CAP
    binding_path = Path(args.binding).resolve()
    binding = json.loads(binding_path.read_text())
    binary = Path(args.binary).resolve()
    helper = Path(__file__).resolve().parents[1] / "sse-live" / "run_scenario.py"
    root = Path(args.owned_root).resolve()
    workspace = root / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    workspace.mkdir(parents=True, exist_ok=True)
    outcomes = {"FA": {}, "FJ": {}, "FC": {}}
    statuses, events, cleanup = [], [], {}
    selected_prefixes = {}
    child = None
    stream = None
    base = None
    pipe_threads = []
    pipe_eof = {"stdout": False, "stderr": False}
    result = {"stories": outcomes, "statuses": statuses, "events": events,
              "selected_prefixes": selected_prefixes, "cleanup": cleanup}

    try:
        require(digest(binary) == binding["binary"]["sha256"], "binary digest mismatch")
        require(binary.stat().st_size == binding["binary"]["bytes"], "binary size mismatch")
        require(digest(helper) == binding["publicTestHelper"]["sha256"], "helper digest mismatch")
        require(helper.stat().st_size == binding["publicTestHelper"]["bytes"], "helper size mismatch")

        version = subprocess.run([str(binary), "--version"], cwd=workspace, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, timeout=8, check=False)
        require(version.returncode == 0 and version.stdout == b"opencode v2.0.16\n", "version check failed")

        sys.path.insert(0, str(helper.parent))
        from run_scenario import request, open_sse, parse_frame

        password = os.environ["OPENCODE_PASSWORD"]
        env = dict(os.environ)
        child = subprocess.Popen([str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
                                 cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, start_new_session=True)
        auth = base64.b64encode(("opencode:" + password).encode()).decode()

        def drain(pipe, name):
            while pipe.read(65536):
                pass
            pipe_eof[name] = True

        def start_drain(pipe, name):
            thread = threading.Thread(target=drain, args=(pipe, name), daemon=True)
            thread.start()
            pipe_threads.append(thread)

        start_drain(child.stderr, "stderr")
        ready = None
        while time.monotonic() < min(deadline, started + binding["readyCapSeconds"]):
            require(child.poll() is None, "server exited before readiness")
            readable, _, _ = select.select([child.stdout], [], [], 0.1)
            if not readable:
                continue
            line = child.stdout.readline(8193)
            if not line:
                break
            if len(line) > 8192 or not line.endswith(b"\n"):
                continue
            try:
                record = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            url = record.get("url") if isinstance(record, dict) else None
            parsed = urlsplit(url or "")
            if (parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port
                    and parsed.path in ("", "/") and not parsed.username and not parsed.password
                    and not parsed.query and not parsed.fragment):
                ready = parsed
                break
        start_drain(child.stdout, "stdout")
        require(ready is not None, "bounded server readiness failed")
        base = ready
        info_status, info = None, None
        info_deadline = min(deadline, time.monotonic() + binding["operationCapSeconds"])
        while time.monotonic() < info_deadline:
            info_status, info = request(base, auth, "GET", "/api/info", outer_deadline=info_deadline)
            if info_status != 503:
                break
            time.sleep(min(0.1, max(0, info_deadline - time.monotonic())))
        statuses.append({"operation": "info", "status": info_status})
        require(info_status == 200 and isinstance(info, dict) and info.get("version") == "2.0.16"
                and info.get("pid") == child.pid, "info response mismatch")

        session_status, session_data = request(base, auth, "POST", "/api/session",
                                               {"location": {"directory": str(workspace)}, "title": "Form terminal"},
                                               outer_deadline=deadline)
        statuses.append({"operation": "session.create", "status": session_status})
        require(session_status == 200 and isinstance(session_data, dict)
                and isinstance(session_data.get("data"), dict)
                and isinstance(session_data["data"].get("id"), str), "session creation response mismatch")
        sid = session_data["data"]["id"]
        stream = open_sse(base, auth, "/api/event", deadline)
        _, _, connected = parse_frame(stream.next_frame())
        require(isinstance(connected, dict) and connected.get("type") == "server.connected",
                "first event was not server.connected")
        events.append({"type": "server.connected"})

        forms = {}
        for key in ("answer", "reject", "cancel"):
            fid = binding["formIDs"][key]
            body = {"id": fid, "title": "Terminal form " + key, "fields": binding["fields"]}
            status, data = request(base, auth, "POST", f"/api/session/{quote(sid, safe='')}/form", body,
                                   outer_deadline=deadline)
            statuses.append({"operation": "form.create." + key, "status": status})
            expected = {"id": fid, "sessionID": sid, "title": body["title"], "fields": binding["fields"]}
            require(status == 200 and isinstance(data, dict) and data.get("data") == expected,
                    "form creation response mismatch: " + key)
            forms[key] = fid
            outcomes["FA"]["create." + key] = "pass"

        def get(path):
            status, data = request(base, auth, "GET", path, outer_deadline=deadline)
            statuses.append({"operation": "GET " + path, "status": status})
            require(status == 200, "GET failed: " + path)
            return data

        def detail(fid):
            data = get(f"/api/session/{quote(sid, safe='')}/form/{quote(fid, safe='')}")
            require(isinstance(data, dict) and isinstance(data.get("data"), dict)
                    and isinstance(data["data"].get("state"), dict), "form detail shape mismatch")
            return data["data"]

        def owner_list():
            data = get(f"/api/session/{quote(sid, safe='')}/form")
            require(isinstance(data, dict) and isinstance(data.get("data"), list), "owner list shape mismatch")
            return data["data"]

        def location_list():
            path = "/api/form?" + urlencode({"location[directory]": str(workspace)})
            data = get(path)
            require(isinstance(data, dict) and isinstance(data.get("data"), list), "location list shape mismatch")
            return data["data"]

        created_ids = set(forms.values())
        require(created_ids.issubset({x.get("id") for x in owner_list()}), "created forms missing from owner list")
        require(created_ids.issubset({x.get("id") for x in location_list()}), "created forms missing from location list")
        for fid in created_ids:
            require(detail(fid)["state"].get("status") == "pending", "created form is not pending")

        answer_id = forms["answer"]
        answer_status, answer_data = request(base, auth, "POST",
            f"/api/session/{quote(sid, safe='')}/form/{quote(answer_id, safe='')}/reply",
            {"answer": binding["answer"]}, outer_deadline=deadline)
        statuses.append({"operation": "form.reply.valid", "status": answer_status})
        require(answer_status == 204 and answer_data is None, "valid reply did not return 204")
        answered = detail(answer_id)
        require(answered["state"].get("status") == "answered"
                and answered["state"].get("answer") == binding["answer"],
                "answered form state mismatch")
        require(answer_id not in [x.get("id") for x in owner_list()], "answered form remains in owner list")
        require(answer_id not in [x.get("id") for x in location_list()], "answered form remains in location list")
        while True:
            _, _, payload = parse_frame(stream.next_frame())
            if isinstance(payload, dict) and payload.get("type") == "form.replied" and payload.get("data", {}).get("id") == answer_id:
                expected = {"id": answer_id, "sessionID": sid, "answer": binding["answer"]}
                require(payload.get("data") == expected, "form.replied payload mismatch")
                events.append({"type": payload["type"], "data": expected})
                break
        outcomes["FA"]["valid_reply"] = "pass"

        reject_id = forms["reject"]
        require(detail(reject_id)["state"].get("status") == "pending", "rejection form not initially pending")
        for case in binding["invalid"]:
            status, data = request(base, auth, "POST",
                f"/api/session/{quote(sid, safe='')}/form/{quote(reject_id, safe='')}/reply",
                {"answer": case["answer"]}, outer_deadline=deadline)
            statuses.append({"operation": "form.reject." + case["id"], "status": status})
            require(status == 400 and isinstance(data, dict) and data.get("_tag") == "FormInvalidAnswerError"
                    and data.get("id") == reject_id and data.get("message") == case["message"],
                    "rejection response mismatch: " + case["id"])
            require(detail(reject_id)["state"].get("status") == "pending", "rejected form state changed")
            require(reject_id in [x.get("id") for x in owner_list()], "rejected form missing from owner list")
            outcomes["FJ"][case["id"]] = "pass"

        barrier_id = binding["formIDs"]["barrier"]
        barrier_body = {"id": barrier_id, "title": "Terminal form barrier", "fields": binding["fields"]}
        barrier_status, barrier_data = request(base, auth, "POST",
            f"/api/session/{quote(sid, safe='')}/form", barrier_body, outer_deadline=deadline)
        statuses.append({"operation": "form.create.barrier", "status": barrier_status})
        require(barrier_status == 200 and isinstance(barrier_data, dict)
                and isinstance(barrier_data.get("data"), dict)
                and barrier_data["data"].get("id") == barrier_id,
                "barrier form creation response mismatch")
        selected_prefixes["FJ_before_sentinel"] = []
        rejected_replies_before_barrier = 0
        barrier_seen = False
        for _ in range(128):
            _, _, payload = parse_frame(stream.next_frame())
            if not isinstance(payload, dict):
                continue
            event_type = payload.get("type")
            data = payload.get("data")
            if event_type in ("form.replied", "form.created") and isinstance(data, dict):
                selected_prefixes["FJ_before_sentinel"].append({"type": event_type, "data": data})
            if event_type == "form.replied" and isinstance(data, dict) and data.get("id") == reject_id:
                rejected_replies_before_barrier += 1
            created_form = data.get("form") if isinstance(data, dict) else None
            if (event_type == "form.created" and isinstance(created_form, dict)
                    and created_form.get("id") == barrier_id):
                barrier_seen = True
                events.append({"type": event_type, "data": {"form": created_form}})
                break
        require(barrier_seen, "form.created barrier event not observed")
        require(rejected_replies_before_barrier == 0, "rejected form emitted a reply before sentinel barrier")
        outcomes["FJ"]["pre_sentinel_barrier"] = "pass"

        status, _ = request(base, auth, "POST",
            f"/api/session/{quote(sid, safe='')}/form/{quote(reject_id, safe='')}/reply",
            {"answer": binding["answer"]}, outer_deadline=deadline)
        statuses.append({"operation": "form.reject.sentinel", "status": status})
        require(status == 204, "valid sentinel reply did not return 204")
        selected_prefixes["FJ_after_sentinel"] = []

        cancel_id = forms["cancel"]
        cancel_path = f"/api/session/{quote(sid, safe='')}/form/{quote(cancel_id, safe='')}"
        cancel_status, _ = request(base, auth, "DELETE", cancel_path, outer_deadline=deadline)
        statuses.append({"operation": "form.cancel", "status": cancel_status})
        require(cancel_status == 204, "cancel did not return 204")
        require(detail(cancel_id)["state"].get("status") == "cancelled", "cancelled state mismatch")
        require(cancel_id not in [x.get("id") for x in owner_list()], "cancelled form remains in owner list")
        require(cancel_id not in [x.get("id") for x in location_list()], "cancelled form remains in location list")
        rejected_reply_events = []
        cancel_event_seen = False
        for _ in range(128):
            _, _, payload = parse_frame(stream.next_frame())
            if not isinstance(payload, dict):
                continue
            event_type = payload.get("type")
            data = payload.get("data")
            if event_type in ("form.replied", "form.cancelled") and isinstance(data, dict):
                selected_prefixes["FJ_after_sentinel"].append({"type": event_type, "data": data})
            if event_type == "form.replied" and isinstance(data, dict) and data.get("id") == reject_id:
                rejected_reply_events.append(data)
            if event_type == "form.cancelled" and isinstance(data, dict) and data.get("id") == cancel_id:
                expected = {"id": cancel_id, "sessionID": sid}
                require(data == expected, "form.cancelled payload mismatch")
                events.append({"type": event_type, "data": expected})
                cancel_event_seen = True
                break
        require(cancel_event_seen, "cancellation barrier event not observed")
        require(len(rejected_reply_events) == 1, "rejected row did not have exactly one success event")
        expected_rejected = {"id": reject_id, "sessionID": sid, "answer": binding["answer"]}
        require(rejected_reply_events[0] == expected_rejected, "sentinel event payload mismatch")
        events.append({"type": "form.replied", "data": expected_rejected})
        outcomes["FJ"]["sentinel"] = "pass"
        repeat_status, _ = request(base, auth, "DELETE", cancel_path, outer_deadline=deadline)
        statuses.append({"operation": "form.cancel.repeat", "status": repeat_status})
        require(repeat_status == 409, "repeat cancel did not return 409")
        outcomes["FC"].update({"cancel": "pass", "repeat": "pass"})
        result["ok"] = True
    except Exception as error:
        result["ok"] = False
        result["failure"] = str(error)[:300]
    finally:
        if stream is not None:
            try:
                stream.close()
            except Exception:
                cleanup["stream_close"] = "failed"
        if child is not None:
            try:
                child.stdin.close()
            except Exception:
                pass
            if child.poll() is None:
                try:
                    child.wait(timeout=10)
                except Exception:
                    child.send_signal(signal.SIGINT)
                    try:
                        child.wait(timeout=3)
                    except Exception:
                        child.kill()
                        try:
                            child.wait(timeout=3)
                        except Exception:
                            pass
            cleanup["returncode"] = child.poll()
            cleanup["reaped"] = child.poll() is not None
            for thread in pipe_threads:
                thread.join(timeout=2)
            cleanup["stdout_eof"] = pipe_eof["stdout"]
            cleanup["stderr_eof"] = pipe_eof["stderr"]
            if base is not None:
                try:
                    socket.create_connection((base.hostname, base.port), timeout=0.2).close()
                    cleanup["connection_refused"] = False
                except OSError as error:
                    cleanup["connection_refused"] = error.errno == errno.ECONNREFUSED
            cleanup["pass"] = (cleanup.get("returncode") == 0 and cleanup.get("reaped")
                               and cleanup.get("stdout_eof") and cleanup.get("stderr_eof")
                               and cleanup.get("connection_refused"))
            if cleanup["pass"] is False:
                result["ok"] = False
                result.setdefault("failure", "server cleanup contract failed")

        out = root / "result.json"
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result.get("ok") else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
