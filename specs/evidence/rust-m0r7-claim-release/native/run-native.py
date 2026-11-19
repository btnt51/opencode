"""Exercise Session claim release through the pinned public server and local SQLite."""

import argparse
import base64
from datetime import datetime
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


READINESS_SECONDS = 30
CASE_SECONDS = 20
DISPOSAL_SECONDS = 10
REOPEN_OBSERVATION_SECONDS = 5


def digest_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    return digest_bytes(Path(path).read_bytes())


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def wait_until(predicate, timeout, description):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(description)


class Provider:
    def __init__(self):
        self.lock = threading.Lock()
        self.received = []
        self.gates = {}
        self.current = None
        self.httpd = None
        self.thread = None

    def start(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                body = self.rfile.read(size)
                with owner.lock:
                    item = owner.current if self.path == "/v1/responses" else None
                    if item is None:
                        owner.received.append(
                            {"path": self.path, "status": 503, "unexpected": True, "bodySHA256": digest_bytes(body)}
                        )
                        self.send_response(503)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    item["calls"] += 1
                    item["received"].set()
                    owner.received.append({
                        "case": item["name"],
                        "method": self.command,
                        "path": self.path,
                        "loopbackClient": self.client_address[0] in ("127.0.0.1", "::1"),
                        "authorizationPresent": bool(self.headers.get("Authorization")),
                        "bodySHA256": digest_bytes(body),
                        "status": item["status"],
                    })
                if not item["received"].wait(CASE_SECONDS):
                    self.close_connection = True
                    return
                if not item["release"].wait(CASE_SECONDS):
                    self.close_connection = True
                    return
                if item["status"] is None:
                    self.close_connection = True
                    try:
                        self.connection.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    self.connection.close()
                    return
                response = json.dumps(item["body"]).encode()
                self.send_response(item["status"])
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                try:
                    self.wfile.write(response)
                except OSError:
                    pass

            def log_message(self, _format, *_args):
                return

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, name="owned-provider", daemon=True)
        self.thread.start()
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def prepare(self, case, name, status, body):
        gate = {
            "name": name,
            "status": status,
            "body": body,
            "calls": 0,
            "received": threading.Event(),
            "release": threading.Event(),
        }
        with self.lock:
            self.gates[case] = gate
        return gate

    def select(self, gate):
        with self.lock:
            self.current = gate

    def count(self):
        with self.lock:
            return len(self.received)

    def snapshot(self):
        with self.lock:
            return list(self.received)

    def close(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
        if self.thread:
            self.thread.join(timeout=2)


def server_process(binary, entrypoint, root, env, label):
    output = root / f"{label}-stdout.jsonl"
    errors = root / f"{label}-stderr.log"
    with output.open("wb") as out, errors.open("wb") as err:
        process = subprocess.Popen(
            [str(binary), "run", str(entrypoint)],
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
    start = None
    try:
        start = wait_until(
            lambda: read_start(output, process),
            READINESS_SECONDS,
            "Server did not publish a matching ready address within the bound",
        )
        base = start["url"]
        info = wait_until(
            lambda: read_server_info(base, process.pid),
            READINESS_SECONDS,
            "Authenticated server readiness was not confirmed within the bound",
        )
    except BaseException:
        try:
            stop_process(process, start, root, label)
        except BaseException:
            pass
        raise
    return {"process": process, "start": start, "info": info, "stdout": output, "stderr": errors}


def read_start(path, process):
    if process.poll() is not None:
        raise RuntimeError("Server exited before readiness")
    try:
        if path.stat().st_size > 1_000_000:
            raise RuntimeError("Server startup output exceeded its bound")
        lines = path.read_bytes().splitlines()
    except FileNotFoundError:
        return None
    for line in lines:
        if len(line) > 65535:
            continue
        try:
            value = json.loads(line)
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(value, dict):
            continue
        if value.get("profile") != "server-process-bun-persist" or value.get("version") != "2.0.16":
            continue
        if value.get("pid") != process.pid or not isinstance(value.get("url"), str):
            continue
        parsed = urllib.parse.urlparse(value["url"])
        if (
            parsed.scheme != "http"
            or parsed.hostname != "127.0.0.1"
            or not parsed.port
            or parsed.path not in ("", "/")
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError("Server did not bind the expected owned loopback address")
        return value
    return None


def read_server_info(base, expected_pid):
    try:
        status, raw = authenticated(base + "/api/info")
    except urllib.error.URLError:
        return None
    if status == 401:
        raise RuntimeError("Synthetic loopback server credentials were rejected")
    if status != 200:
        return None
    try:
        info = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    if (
        not isinstance(info, dict)
        or info.get("version") != "2.0.16"
        or info.get("pid") != expected_pid
        or base not in info.get("urls", [])
    ):
        return None
    return {"version": info["version"], "pid": info["pid"], "urlPresent": True}

def assert_listener_closed(start):
    address = urllib.parse.urlparse(start["url"])
    try:
        with socket.create_connection((address.hostname, address.port), timeout=0.25):
            raise RuntimeError("Owned listener remained open after server disposal")
    except OSError:
        return


def stop_process(server, start, root, label):
    if server.stdin and not server.stdin.closed:
        server.stdin.close()
    try:
        server.wait(timeout=DISPOSAL_SECONDS)
    except subprocess.TimeoutExpired:
        server.terminate()
        try:
            server.wait(timeout=2)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=2)
        raise TimeoutError("Server did not exit naturally after EOF")
    if server.returncode != 0:
        raise RuntimeError("Server returned a nonzero exit status")
    if start is None:
        return {"exitCode": server.returncode, "reaped": True, "readyAddressObserved": False}
    assert_listener_closed(start)
    markers_path = root / "host-scope.jsonl"
    markers = [json.loads(line) for line in markers_path.read_text().splitlines()]
    if len(markers) != 2 or [item["event"] for item in markers] != [
        "before-app-disposal",
        "after-app-disposal",
    ]:
        raise RuntimeError("Expected both application disposal markers")
    if not start or any(item["pid"] != start["pid"] for item in markers):
        raise RuntimeError("Application disposal marker PID did not match this server")
    timestamps = [datetime.fromisoformat(item["at"].replace("Z", "+00:00")) for item in markers]
    elapsed = (timestamps[1] - timestamps[0]).total_seconds()
    if not 0 <= elapsed <= DISPOSAL_SECONDS:
        raise TimeoutError("Application disposal markers exceeded the bound")
    return {
        "label": label,
        "pid": start["pid"],
        "exitCode": server.returncode,
        "reaped": server.poll() is not None,
        "markers": markers,
        "disposalSeconds": elapsed,
        "stdoutSHA256": digest(root / f"{label}-stdout.jsonl"),
        "stderrSHA256": digest(root / f"{label}-stderr.log"),
    }


def authenticated(url, method="GET", payload=None):
    password = os.environ.get("OPENCODE_PASSWORD")
    if not password:
        raise RuntimeError("Synthetic server credential is unavailable")
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": "Basic " + base64.b64encode(f"opencode:{password}".encode()).decode(),
            "Accept": "application/json",
            **({"Content-Type": "application/json"} if body is not None else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise RuntimeError("Server response exceeded the bounded evidence size")
            return response.status, raw
    except urllib.error.HTTPError as error:
        raw = error.read(2_000_001)
        return error.code, raw


def api(base, method, route, payload=None, expected=(200,)):
    status, raw = authenticated(base + route, method, payload)
    if status not in expected:
        raise RuntimeError(f"Unexpected public API status {status} for {method} {route}")
    if status == 204 or not raw:
        return status, None
    try:
        return status, json.loads(raw)
    except (ValueError, UnicodeDecodeError) as error:
        raise RuntimeError("Public API returned a non-JSON response") from error


def database_snapshot(database, session_ids):
    uri = f"file:{urllib.parse.quote(str(database))}?mode=ro"
    with sqlite3.connect(uri, uri=True, timeout=1) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only = ON")
        sessions = {}
        for session_id in session_ids:
            row = connection.execute(
                "SELECT id, time_suspended, resume_attempts FROM session_v2 WHERE id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Expected owned Session was missing from the read-only projection")
            sessions[session_id] = {
                "claimPresent": row["time_suspended"] is not None,
                "resumeAttempts": row["resume_attempts"],
            }
        events = {}
        for session_id in session_ids:
            rows = connection.execute(
                "SELECT seq, type, data FROM event WHERE aggregate_id = ? ORDER BY seq",
                (session_id,),
            ).fetchall()
            events[session_id] = [
                {"seq": row["seq"], "type": row["type"], "data": json.loads(row["data"])} for row in rows
            ]
        return {"sessions": sessions, "events": events}


def session_route(session_id, suffix):
    return "/api/session/" + urllib.parse.quote(session_id, safe="") + suffix


def create_session(base, session_id, title, workspace):
    _, result = api(base, "POST", "/api/session", {
        "id": session_id,
        "title": title,
        "model": {"providerID": "fixture", "id": "fixture-model"},
        "location": {"directory": str(workspace)},
    })
    if result.get("data", {}).get("id") != session_id:
        raise RuntimeError("Public Session creation returned an unexpected identity")


def prompt(base, session_id, message_id, text):
    _, result = api(base, "POST", session_route(session_id, "/prompt"), {"id": message_id, "text": text})
    if result.get("data", {}).get("id") != message_id:
        raise RuntimeError("Public prompt admission returned an unexpected identity")


def wait_idle(base, session_id):
    api(base, "POST", "/api/experimental/session/" + urllib.parse.quote(session_id, safe="") + "/wait", expected=(204,))


def is_event_family(event_type, family):
    return event_type == family or event_type.startswith(family + ".")


def lifecycle_events(events):
    families = (
        "session.execution.started",
        "session.execution.failed",
        "session.execution.interrupted",
    )
    return [event for event in events if any(is_event_family(event["type"], family) for family in families)]


def wait_for_claim(database, session_id):
    def active():
        snapshot = database_snapshot(database, [session_id])
        return snapshot if snapshot["sessions"][session_id]["claimPresent"] else None

    return wait_until(active, CASE_SECONDS, "The durable claim was not observable before releasing the provider")


def wait_for_terminal(database, session_id, expected_type):
    def terminal():
        snapshot = database_snapshot(database, [session_id])
        events = snapshot["events"][session_id]
        return snapshot if any(is_event_family(item["type"], expected_type) for item in events) else None

    return wait_until(terminal, CASE_SECONDS, "Expected terminal execution event did not arrive")


def run_case(base, database, provider, workspace, session_id, title, prompt_id, text, case, kind):
    create_session(base, session_id, title, workspace)
    gate = provider.prepare(
        case,
        kind,
        400 if kind == "provider-failure" else None,
        {"error": {
            "message": "CL controlled invalid request",
            "type": "invalid_request_error",
            "code": "invalid_request",
        }} if kind == "provider-failure" else None,
    )
    before_count = provider.count()
    provider.select(gate)
    prompt(base, session_id, prompt_id, text)
    if not gate["received"].wait(CASE_SECONDS):
        raise TimeoutError("Controlled provider did not receive the selected request")
    request_record = provider.snapshot()[-1]
    if request_record.get("case") != kind or not request_record["loopbackClient"]:
        raise RuntimeError("Provider request did not match the controlled local case")
    if gate["calls"] != 1 or provider.count() != before_count + 1:
        raise RuntimeError("A Session produced an unexpected number of provider requests")
    active = wait_for_claim(database, session_id)
    events_before_release = active["events"][session_id]
    starts_before_release = [
        item for item in events_before_release
        if is_event_family(item["type"], "session.execution.started")
    ]
    if len(starts_before_release) != 1:
        raise RuntimeError("Expected one versioned durable start event while the claim was active")

    interruption = None
    if kind == "user-interruption":
        _, result = api(base, "POST", session_route(session_id, "/interrupt"))
        interruption = result.get("interrupted") is True
        if not interruption:
            raise RuntimeError("Public interrupt did not accept the active execution")
        terminal_type = "session.execution.interrupted"
        reason = "user"
    else:
        terminal_type = "session.execution.failed"
        reason = None

    gate["release"].set()
    wait_idle(base, session_id)
    terminal = wait_for_terminal(database, session_id, terminal_type)
    final = terminal["sessions"][session_id]
    if final["claimPresent"] or final["resumeAttempts"] != 0:
        raise RuntimeError("Terminal execution retained a recovery claim or attempt counter")
    selected = lifecycle_events(terminal["events"][session_id])
    if kind == "provider-failure":
        failure = next(item for item in selected if is_event_family(item["type"], terminal_type))
        actual_error = failure["data"].get("error", {})
        if actual_error.get("type") != "provider.invalid-request":
            raise RuntimeError("Provider failure did not preserve the typed invalid-request outcome")
        if actual_error.get("message") != "CL controlled invalid request":
            raise RuntimeError("Provider failure did not retain the controlled public message")
    if kind == "user-interruption":
        event = next(item for item in selected if is_event_family(item["type"], terminal_type))
        if event["data"].get("reason") != reason:
            raise RuntimeError("Interrupted terminal event did not preserve the user reason")

    status, messages = api(base, "GET", session_route(session_id, "/message"))
    if status != 200 or not isinstance(messages.get("data"), list):
        raise RuntimeError("Public message projection could not be read")
    active_status, active_result = api(base, "GET", "/api/session/active")
    if session_id in active_result.get("data", {}):
        raise RuntimeError("Terminal Session remained in the public active set")
    matching_terminal = [item for item in selected if is_event_family(item["type"], terminal_type)]
    if len(matching_terminal) != 1:
        raise RuntimeError("Expected exactly one versioned terminal event for this execution")
    relevant = lifecycle_events(terminal["events"][session_id])
    if len([item for item in relevant if is_event_family(item["type"], "session.execution.started")]) != 1:
        raise RuntimeError("Expected exactly one execution start event for this Session")
    if len([item for item in relevant if is_event_family(item["type"], "session.execution.failed")]) != (1 if kind == "provider-failure" else 0):
        raise RuntimeError("Execution failure event count did not match the selected case")
    if len([item for item in relevant if is_event_family(item["type"], "session.execution.interrupted")]) != (1 if kind == "user-interruption" else 0):
        raise RuntimeError("Execution interruption event count did not match the selected case")
    return {
        "sessionID": session_id,
        "messageID": prompt_id,
        "case": kind,
        "providerRequest": request_record,
        "during": active["sessions"][session_id],
        "startEvent": starts_before_release[0],
        "terminalEvents": matching_terminal,
        "after": final,
        "publicInterruptAccepted": interruption,
        "publicWaitStatus": 204,
        "publicActiveStatus": active_status,
        "publicMessageCount": len(messages["data"]),
        "providerCallsAfterTerminal": provider.count(),
    }


def main(binding_path, binary, owned_root, entrypoint):
    root = owned_root.resolve(strict=True)
    binary = binary.resolve(strict=True)
    entrypoint = entrypoint.resolve(strict=True)
    env = os.environ.copy()
    for name in ("home", "config", "data", "cache", "state", "runtime", "tmp", "workspace"):
        path = root / name
        path.mkdir(exist_ok=True)
        if not path.is_dir():
            raise RuntimeError("Owned runtime path is not a directory")
    database = root / "data" / "opencode.db"
    config = root / "config" / "opencode.json"
    provider = Provider()
    provider_url = provider.start()
    document = {
        "model": "fixture/fixture-model",
        "compaction": {"auto": False},
        "providers": {
            "fixture": {
                "package": "@opencode/ai/providers/openai",
                "settings": {"apiKey": "fixture", "baseURL": provider_url + "/v1", "transport": "http"},
                "models": {
                    "fixture-model": {
                        "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                        "limit": {"context": 200000, "output": 32000},
                    }
                },
            }
        },
    }
    config.write_text(json.dumps(document, indent=2) + "\n")
    start_records = []
    outcomes = []
    stage = "initialize-owned-runtime"
    first = None
    second = None
    first_scope_copy = root / "server-1-host-scope.jsonl"
    try:
        stage = "start-first-server"
        first = server_process(binary, entrypoint, root, env, "server-1")
        start_records.append(first["start"])
        base = first["start"]["url"]
        wait_until(
            lambda: database if database.is_file() else None,
            READINESS_SECONDS,
            "Owned server database was not created",
        )
        stage = "provider-failure-case"
        outcomes.append(run_case(
            base, database, provider, root / "workspace",
            "ses_cl_failure", "CL failure", "msg_cl_failure", "CL_FAILURE", "failure", "provider-failure",
        ))
        stage = "user-interruption-case"
        outcomes.append(run_case(
            base, database, provider, root / "workspace",
            "ses_cl_user", "CL user", "msg_cl_user", "CL_USER", "user", "user-interruption",
        ))
        stage = "capture-first-server-terminals"
        first_before = database_snapshot(database, ["ses_cl_failure", "ses_cl_user"])
        if any(value["claimPresent"] or value["resumeAttempts"] != 0 for value in first_before["sessions"].values()):
            raise RuntimeError("Claims were not clear before the first server exited")
        lifecycle_types = (
            "session.execution.started",
            "session.execution.failed",
            "session.execution.interrupted",
        )
        terminal_lifecycle_before_exit = {
            session_id: [
                (event["seq"], event["type"])
                for event in first_before["events"][session_id]
                if any(is_event_family(event["type"], family) for family in lifecycle_types)
            ]
            for session_id in ("ses_cl_failure", "ses_cl_user")
        }
        provider_count_before_first_exit = provider.count()
        if provider_count_before_first_exit != 2:
            raise RuntimeError("Expected exactly two controlled provider requests before first server exit")
        stage = "dispose-first-server"
        first_shutdown = stop_process(first["process"], first["start"], root, "server-1")
        first_scope_copy.write_bytes((root / "host-scope.jsonl").read_bytes())
        (root / "host-scope.jsonl").unlink()
        first = None

        stage = "reopen-second-server"
        second = server_process(binary, entrypoint, root, env, "server-2")
        start_records.append(second["start"])
        reopened = wait_until(
            lambda: database_snapshot(database, ["ses_cl_failure", "ses_cl_user"]),
            READINESS_SECONDS,
            "The reopened Session database was not readable",
        )
        active_status, active_result = api(second["start"]["url"], "GET", "/api/session/active")
        if any(session_id in active_result.get("data", {}) for session_id in ("ses_cl_failure", "ses_cl_user")):
            raise RuntimeError("A terminal Session restarted during recovery observation")
        provider_count_after_reopen = provider.count()
        if provider_count_after_reopen != provider_count_before_first_exit:
            raise RuntimeError("Provider received work during server reopen")
        counts_before = provider_count_after_reopen
        event_ids_before = {
            session_id: [
                (event["seq"], event["type"])
                for event in reopened["events"][session_id]
                if any(is_event_family(event["type"], family) for family in lifecycle_types)
            ]
            for session_id in ("ses_cl_failure", "ses_cl_user")
        }
        wait_idle(second["start"]["url"], "ses_cl_failure")
        wait_idle(second["start"]["url"], "ses_cl_user")
        stage = "observe-reopened-sessions"
        time.sleep(REOPEN_OBSERVATION_SECONDS)
        after_window = database_snapshot(database, ["ses_cl_failure", "ses_cl_user"])
        _, active_after = api(second["start"]["url"], "GET", "/api/session/active")
        counts_after = provider.count()
        event_ids_after = {
            session_id: [
                (event["seq"], event["type"])
                for event in after_window["events"][session_id]
                if any(is_event_family(event["type"], family) for family in lifecycle_types)
            ]
            for session_id in ("ses_cl_failure", "ses_cl_user")
        }
        if any(value["claimPresent"] or value["resumeAttempts"] != 0 for value in after_window["sessions"].values()):
            raise RuntimeError("A recovery claim or counter reappeared after reopen")
        if any(session_id in active_after.get("data", {}) for session_id in ("ses_cl_failure", "ses_cl_user")):
            raise RuntimeError("The reopened server reports a terminal Session as active")
        if counts_before != 2 or counts_after != 2 or counts_after != provider_count_before_first_exit:
            raise RuntimeError("Reopen observation changed the exact two-request provider count")
        if event_ids_before != terminal_lifecycle_before_exit or event_ids_after != terminal_lifecycle_before_exit:
            raise RuntimeError("Reopen observation changed terminal lifecycle events")
        stage = "dispose-second-server"
        second_shutdown = stop_process(second["process"], second["start"], root, "server-2")
        second = None
        markers = [json.loads(line) for line in (root / "host-scope.jsonl").read_text().splitlines()]
        first_markers = [json.loads(line) for line in first_scope_copy.read_text().splitlines()]
        if [item["event"] for item in markers] != ["before-app-disposal", "after-app-disposal"]:
            raise RuntimeError("Second persistent server left incomplete disposal markers")
        if [item["event"] for item in first_markers] != ["before-app-disposal", "after-app-disposal"]:
            raise RuntimeError("First persistent server left incomplete disposal markers")
        provider.close()
        assert_listener_closed({"url": provider_url})
        save(root / "result.json", {
            "status": "passed",
            "runtime": {"applicationVersion": "2.0.16", "bunVersion": "1.4.2"},
            "bindingSHA256": digest(binding_path),
            "binarySHA256": digest(binary),
            "entrypointSHA256": digest(entrypoint),
            "configSHA256": digest(config),
            "database": {"owned": True, "path": "<owned-root>/data/opencode.db"},
            "provider": {
                "ownedLoopback": True,
                "requestCount": provider.count(),
                "requests": provider.snapshot(),
            },
            "cases": outcomes,
            "firstExit": first_shutdown,
            "firstScopeMarkers": first_markers,
            "reopen": {
                "secondPID": start_records[1]["pid"],
                "sameDatabase": True,
                "sameConfig": True,
                "ready": True,
                "activeStatus": active_status,
                "activeAfterObservation": active_after.get("data", {}),
                "observationSeconds": REOPEN_OBSERVATION_SECONDS,
                "providerCountBeforeFirstExit": provider_count_before_first_exit,
                "providerCountAfterReopenReady": provider_count_after_reopen,
                "providerCountAfterObservation": counts_after,
                "executionLifecycleBefore": event_ids_before,
                "executionLifecycleAfter": event_ids_after,
                "claimsAfter": after_window["sessions"],
            },
            "secondExit": second_shutdown,
            "cleanup": {
                "pid": start_records[1]["pid"],
                "disposalCapSeconds": DISPOSAL_SECONDS,
                "providerClosed": True,
            },
        })
    except BaseException as error:
        failure_reasons = {
            "RuntimeError": "bounded scenario assertion failed",
            "TimeoutError": "bounded operation timed out",
            "OperationalError": "owned read-only database observation failed",
            "URLError": "owned loopback HTTP operation failed",
        }
        save(root / "result.json", {
            "status": "failed",
            "stage": stage,
            "failureKind": type(error).__name__,
            "failureReason": failure_reasons.get(type(error).__name__, "bounded scenario operation failed"),
            "serverPIDs": [item["pid"] for item in start_records],
            "providerRequestCount": provider.count(),
        })
        raise
    finally:
        for server in (first, second):
            if server is not None:
                try:
                    stop_process(server["process"], server["start"], root, "server-1" if server is first else "server-2")
                except BaseException:
                    if server["process"].poll() is None:
                        server["process"].kill()
                        server["process"].wait()
        provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    parser.add_argument("--server-entrypoint", required=True, type=Path)
    arguments = parser.parse_args()
    main(arguments.binding, arguments.binary, arguments.owned_root, arguments.server_entrypoint)
