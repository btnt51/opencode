#!/usr/bin/env python3
"""Public HTTP/SSE form recipient scenario for an approved native CLI."""

import argparse
import base64
import hashlib
import http.client
import errno
import json
import os
import queue
import re
import selectors
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    root = Path(args.owned_root).resolve()
    binding = json.loads(Path(args.binding).read_text())
    binary = Path(args.binary).resolve()
    result = {
        "status": "failed",
        "baseline": binding.get("baseline"),
        "profile": binding.get("profile"),
        "operations": {},
        "fixtures": {},
        "events": [],
        "cleanup": {"exitCode": None, "reaped": False, "listenerRefused": False, "pid": None},
        "failures": [],
    }
    child = None
    sse = None
    reader = None
    event_queue = queue.Queue()
    stop_reader = threading.Event()
    server_url = None
    try:
        password = os.environ.get("OPENCODE_PASSWORD")
        if not password:
            raise ScenarioFailure("synthetic credential unavailable")
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        if digest != binding["binary"]["sha256"] or binary.stat().st_size != binding["binary"]["bytes"]:
            raise ScenarioFailure("approved CLI identity mismatch")
        version = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=10)
        result["operations"]["version"] = {"status": version.returncode, "stdout": version.stdout.strip()}
        if version.returncode != 0 or version.stdout != f"opencode v{binding['applicationVersion']}\n":
            raise ScenarioFailure("pinned CLI version mismatch")

        child = subprocess.Popen(
            [str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=str(root / "directory-one"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        )
        result["cleanup"]["pid"] = child.pid
        server_url = discover_ready(child, binding["readyCapSeconds"])
        result["operations"]["ready"] = {"status": 200, "url": server_url}
        host, port = parse_url(server_url)
        auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
        info = request_json(host, port, "GET", "/api/info", auth=auth)
        result["operations"]["apiInfo"] = {"status": info[0], "version": info[1].get("version"), "pid": info[1].get("pid")}
        if info[0] != 200 or info[1].get("version") != binding["applicationVersion"] or info[1].get("pid") != child.pid:
            raise ScenarioFailure("authenticated API info mismatch")

        sse = http.client.HTTPConnection(host, port, timeout=binding["operationCapSeconds"])
        sse.request("GET", "/api/event", headers={"Authorization": auth, "Accept": "text/event-stream"})
        sse_response = sse.getresponse()
        result["operations"]["eventStream"] = {"status": sse_response.status, "contentType": sse_response.getheader("Content-Type")}
        if sse_response.status != 200 or not (sse_response.getheader("Content-Type") or "").startswith("text/event-stream"):
            raise ScenarioFailure("event stream response mismatch")
        reader = threading.Thread(target=read_sse, args=(sse_response, event_queue, stop_reader), daemon=True)
        reader.start()
        first_event = next_sse_event(event_queue, binding["operationCapSeconds"])
        if first_event.get("type") != "server.connected":
            raise ScenarioFailure("event stream did not begin with server.connected")

        one = str((root / "directory-one").resolve())
        two = str((root / "directory-two").resolve())
        session_ids = {}
        for key, directory, title in (("A", one, "FRM session A"), ("B", one, "FRM session B"), ("C", two, "FRM session C")):
            status, payload = request_json(host, port, "POST", "/api/session", auth=auth, body={"location": {"directory": directory}, "title": title})
            result["operations"][f"session{key}"] = {"status": status}
            if status != 200 or not isinstance(payload.get("data"), dict) or not payload["data"].get("id"):
                raise ScenarioFailure(f"session {key} create failed")
            session_ids[key] = payload["data"]["id"]
        result["fixtures"]["sessions"] = {"A": session_ids["A"], "B": session_ids["B"], "C": session_ids["C"]}

        expected_a = dict(binding["formA"], sessionID=session_ids["A"])
        expected_b = dict(binding["formB"], sessionID=session_ids["B"])
        created = {}
        for key, session_key, form_body, expected in (
            ("A", "A", binding["formA"], expected_a),
            ("B", "B", binding["formB"], expected_b),
        ):
            status, payload = request_json(host, port, "POST", f"/api/session/{quote(session_ids[session_key], safe='')}/form", auth=auth, body=form_body)
            result["operations"][f"createForm{key}"] = {"status": status}
            if status != 200 or not isinstance(payload.get("data"), dict):
                raise ScenarioFailure(f"form {key} create failed")
            actual = payload["data"]
            if key == "B":
                expected["id"] = actual.get("id")
                if not isinstance(expected["id"], str) or not expected["id"].startswith("frm_"):
                    raise ScenarioFailure("generated form ID did not use frm_ prefix")
            if actual != expected:
                raise ScenarioFailure(f"form {key} Info mismatch")
            created[key] = actual
            result["fixtures"][f"form{key}"] = actual

        for key, session_key in (("A", "A"), ("B", "B")):
            form = created[key]
            detail_status, detail = request_json(host, port, "GET", f"/api/session/{quote(session_ids[session_key], safe='')}/form/{quote(form['id'], safe='')}", auth=auth)
            result["operations"][f"detail{key}"] = {"status": detail_status}
            if detail_status != 200 or detail.get("data") != dict(form, state={"status": "pending"}):
                raise ScenarioFailure(f"form {key} detail mismatch")
            owner_status, owner_list = request_json(host, port, "GET", f"/api/session/{quote(session_ids[session_key], safe='')}/form", auth=auth)
            result["operations"][f"ownerList{key}"] = {"status": owner_status}
            if owner_status != 200 or owner_list.get("data") != [form]:
                raise ScenarioFailure(f"form {key} owner list mismatch")

        for key in ("B", "C"):
            status, _ = request_json(host, port, "GET", f"/api/session/{quote(session_ids[key], safe='')}/form/{quote(created['A']['id'], safe='')}", auth=auth)
            result["operations"][f"crossLookupA{key}"] = {"status": status}
            if status != 404:
                raise ScenarioFailure(f"form A cross lookup under {key} was not 404")
        status, payload = request_json(host, port, "GET", f"/api/session/{quote(session_ids['C'], safe='')}/form", auth=auth)
        result["operations"]["ownerListC"] = {"status": status}
        if status != 200 or payload.get("data") != []:
            raise ScenarioFailure("session C form list was not empty")

        directory_one_path = "/api/form?location%5Bdirectory%5D=" + quote(one, safe="")
        directory_two_path = "/api/form?location%5Bdirectory%5D=" + quote(two, safe="")
        for label, path, expected_forms in (("directoryOne", directory_one_path, [created["A"], created["B"]]), ("directoryTwo", directory_two_path, [])):
            status, payload = request_json(host, port, "GET", path, auth=auth)
            result["operations"][f"locationList{label}"] = {"status": status}
            actual = payload.get("data") if isinstance(payload, dict) else None
            if status != 200 or not isinstance(actual, list) or sorted(item.get("id") for item in actual) != sorted(item["id"] for item in expected_forms):
                raise ScenarioFailure(f"location list {label} mismatch")
            for item in actual:
                expected = created["A"] if item.get("id") == created["A"]["id"] else created["B"]
                if item != expected:
                    raise ScenarioFailure(f"location list {label} Info mismatch")

        event_forms = []
        deadline = time.monotonic() + binding["operationCapSeconds"]
        while len(event_forms) < 2 and time.monotonic() < deadline:
            event = next_sse_event(event_queue, max(0.05, deadline - time.monotonic()))
            if event.get("type") == "form.created":
                form = event.get("data", {}).get("form") if isinstance(event.get("data"), dict) else None
                if form not in (created["A"], created["B"]):
                    raise ScenarioFailure("form.created payload mismatch")
                event_forms.append(form)
        if sorted(form["id"] for form in event_forms) != sorted((created["A"]["id"], created["B"]["id"])):
            raise ScenarioFailure("did not observe both form.created events")
        result["events"] = [{"type": "form.created", "data": {"form": form}} for form in event_forms]
        result["status"] = "passed"
    except Exception as error:
        result["failures"].append(safe_failure(error))
    finally:
        if sse:
            try:
                sse.close()
            except Exception:
                pass
        if reader:
            stop_reader.set()
            reader.join(timeout=1)
        if child:
            try:
                if child.stdin:
                    child.stdin.close()
                code = child.wait(timeout=binding["disposalCapSeconds"])
                result["cleanup"]["exitCode"] = code
                result["cleanup"]["reaped"] = True
            except Exception:
                child.kill()
                result["cleanup"]["exitCode"] = child.wait()
                result["cleanup"]["reaped"] = True
            if server_url:
                host, port = parse_url(server_url)
                try:
                    connection = http.client.HTTPConnection(host, port, timeout=2)
                    connection.request("GET", "/api/info")
                    connection.getresponse()
                    connection.close()
                except OSError as error:
                    result["cleanup"]["listenerRefused"] = error.errno == errno.ECONNREFUSED
                if not result["cleanup"]["listenerRefused"]:
                    result["failures"].append("listener remained available after shutdown")
            if result["cleanup"]["exitCode"] != 0:
                result["failures"].append("server did not exit successfully")
        if result["failures"]:
            result["status"] = "failed"
        (root / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return 0 if result["status"] == "passed" else 1


class ScenarioFailure(Exception):
    pass


def discover_ready(child, timeout):
    selector = selectors.DefaultSelector()
    selector.register(child.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    pending = b""
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise ScenarioFailure("server exited before readiness")
        if not selector.select(timeout=min(0.2, deadline - time.monotonic())):
            continue
        chunk = os.read(child.stdout.fileno(), 4096)
        if not chunk:
            continue
        pending += chunk
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            try:
                value = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            url = value.get("url") if isinstance(value, dict) else None
            if isinstance(url, str) and re.fullmatch(r"http://127\.0\.0\.1:\d+", url):
                return url
    raise ScenarioFailure("server readiness deadline exceeded")


def parse_url(url):
    match = re.fullmatch(r"http://127\.0\.0\.1:(\d+)", url)
    if not match:
        raise ScenarioFailure("unexpected readiness URL")
    return "127.0.0.1", int(match.group(1))


def request_json(host, port, method, path, auth, body=None):
    connection = http.client.HTTPConnection(host, port, timeout=15)
    headers = {"Authorization": auth, "Accept": "application/json"}
    encoded = None
    if body is not None:
        encoded = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    connection.request(method, path, body=encoded, headers=headers)
    response = connection.getresponse()
    raw = response.read()
    status = response.status
    connection.close()
    try:
        payload = json.loads(raw) if raw else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        payload = {}
    return status, payload


def read_sse(response, output, stopped):
    data_lines = []
    while not stopped.is_set():
        line = response.readline()
        if not line:
            output.put(("eof", None))
            return
        if not line.endswith(b"\n"):
            output.put(("error", "incomplete SSE line"))
            return
        if line in (b"\n", b"\r\n"):
            if data_lines:
                try:
                    payload = json.loads(b"\n".join(data_lines))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    data_lines = []
                    continue
                output.put(("event", payload))
            data_lines = []
            continue
        if line.startswith(b":"):
            continue
        field, sep, value = line.rstrip(b"\r\n").partition(b":")
        if not sep:
            continue
        if value.startswith(b" "):
            value = value[1:]
        if field == b"data":
            data_lines.append(value)
        # Unrecognized fields are ignored by the public SSE framing contract.


def next_sse_event(events, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            kind, value = events.get(timeout=max(0.01, deadline - time.monotonic()))
        except queue.Empty:
            break
        if kind == "error":
            raise ScenarioFailure("SSE framing failure")
        if kind == "eof":
            raise ScenarioFailure("SSE ended before expected event")
        if isinstance(value, dict):
            return value
        raise ScenarioFailure("SSE data payload was not an object")
    raise ScenarioFailure("SSE event deadline exceeded")


def safe_failure(error):
    if isinstance(error, ScenarioFailure):
        return str(error)
    return f"operation failed ({type(error).__name__})"


if __name__ == "__main__":
    sys.exit(main())
