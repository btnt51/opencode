#!/usr/bin/env python3
"""Owned-profile cancellation and service-recovery timing runner."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import platform
import queue
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


OUTER_CAP = 305.0
STARTUP_CAP = 30.0
OPERATION_CAP = 20.0
CLEANUP_CAP = 15.0
OUTER_WORK_CAP = OUTER_CAP - CLEANUP_CAP
PROMPT = "M061_CANCEL_RECOVERY"
EXPECTED = "STREAM_FIRST STREAM_LAST"
RESTART_TEXT = "The server restarted while you were working. Continue from where you left off without repeating completed work."


class Failure(Exception):
    pass


def outer_timeout(_signum, _frame):
    raise Failure("outer execution exceeded its bound")


def probe_listener(url, connector=socket.create_connection, timeout=1.0):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.port is None:
        return {"address": parsed.hostname if parsed.hostname == "127.0.0.1" else None, "port": parsed.port, "status": "invalid_target"}
    address = parsed.hostname
    port = parsed.port
    try:
        connection = connector((address, port), timeout=timeout)
    except Exception as exc:
        status = "connection_refused" if type(exc) is ConnectionRefusedError else "timeout" if isinstance(exc, TimeoutError) else "other_error"
        return {"address": address, "port": port, "status": status}
    try:
        connection.close()
    except Exception:
        return {"address": address, "port": port, "status": "other_error"}
    return {"address": address, "port": port, "status": "connected"}


def require_connection_refused(url, connector=socket.create_connection):
    receipt = probe_listener(url, connector=connector)
    if receipt["status"] != "connection_refused":
        raise Failure("owned loopback listener did not refuse a direct TCP connection")
    return receipt


def prepare_owned_paths(owned_root):
    if not owned_root.is_absolute() or not owned_root.is_dir():
        raise Failure("launcher-owned root must be an existing absolute directory")
    root = owned_root.resolve(strict=True)
    skeleton = {name: root / name for name in ("home", "config", "data", "cache", "state", "runtime", "tmp", "workspace")}
    for path in skeleton.values():
        if not path.is_dir() or path.resolve(strict=True).parent != root:
            raise Failure("launcher-owned directory skeleton is incomplete")
    child = Path(tempfile.mkdtemp(prefix="session-cancel-recovery-", dir=root))
    workspace = child / "workspace"
    profiles = child / "profiles"
    workspace.mkdir()
    profiles.mkdir()
    if child.resolve(strict=True).parent != root or not workspace.is_dir() or not profiles.is_dir():
        raise Failure("exclusive per-run directories were not created under the owned root")
    return {"root": root, "child": child, "workspace": workspace, "profiles": profiles, "skeleton": skeleton}


class ProviderFixture(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        self.cv = threading.Condition()
        self.requests = []
        self.release = set()
        super().__init__(("127.0.0.1", 0), ProviderHandler)

    def await_request(self, session_id, sequence, timeout):
        deadline = time.monotonic() + timeout
        with self.cv:
            while True:
                match = [item for item in self.requests if item["session_id"] == session_id]
                if len(match) >= sequence:
                    return match[sequence - 1]
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise Failure("provider request barrier timed out")
                self.cv.wait(remaining)

    def unblock(self, session_id, sequence):
        with self.cv:
            self.release.add((session_id, sequence))
            self.cv.notify_all()


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("content-length", "0"))
            body = json.loads(self.rfile.read(size))
        except Exception:
            self.send_error(400)
            return
        session_id = self.headers.get("x-opencode-session")
        if not isinstance(session_id, str) or not session_id:
            self.send_error(400)
            return
        content = request_prompt(body)
        if content != PROMPT:
            self.send_error(400)
            return
        fixture = self.server
        with fixture.cv:
            sequence = 1 + sum(item["session_id"] == session_id for item in fixture.requests)
            fixture.requests.append({"session_id": session_id, "sequence": sequence, "received_at": time.monotonic()})
            fixture.cv.notify_all()
            while (session_id, sequence) not in fixture.release:
                fixture.cv.wait(0.1)
                if self.connection.fileno() < 0:
                    return
        events = [
            {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"role": "assistant", "content": "STREAM_FIRST "}, "finish_reason": None}]},
            {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"content": "STREAM_LAST"}, "finish_reason": None}]},
            {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}},
        ]
        payload = "".join("data: " + json.dumps(event, separators=(",", ":")) + "\n\n" for event in events) + "data: [DONE]\n\n"
        encoded = payload.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        try:
            self.wfile.write(encoded)
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            return


def request_prompt(body):
    messages = body.get("messages") if isinstance(body, dict) else None
    if not isinstance(messages, list):
        return None
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        content = message.get("content")
        if isinstance(content, str):
            if content == PROMPT:
                return PROMPT
        if isinstance(content, list):
            parts = [part.get("text") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)]
            if PROMPT in parts or "".join(parts) == PROMPT:
                return PROMPT
    return None


def read_binding(repo, binding_path, binary_path):
    binding = json.loads(binding_path.read_text())
    expected_binary = binding["binary"]
    expected_fixture = binding["fixture"]
    if binding.get("tupleId") != "B01" or binding.get("version") != "2.0.16":
        raise Failure("binding does not select the required B01 2.0.16 runtime")
    for label, path, record in (
        ("binary", binary_path, expected_binary),
        ("fixture", repo / expected_fixture["path"], expected_fixture),
    ):
        if not path.is_file():
            raise Failure(f"{label} file is missing")
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        if label == "binary" and size != record["bytes"]:
            raise Failure("binary size does not match binding")
        if digest.hexdigest() != record["sha256"]:
            raise Failure(f"{label} hash does not match binding")
    return binding


class Server:
    def __init__(self, binary, profile, fixture_url, port=0):
        self.binary = binary
        self.profile = profile
        self.fixture_url = fixture_url
        self.proc = None
        self.pid = None
        self.url = None
        self.password = None
        self.lines = queue.Queue()

    def env(self):
        env = dict(os.environ)
        for key in tuple(env):
            if key.startswith("OPENCODE_"):
                env.pop(key)
        self.profile.mkdir(parents=True, exist_ok=True)
        dirs = {
            "HOME": self.profile / "home",
            "XDG_CONFIG_HOME": self.profile / "xdg-config",
            "XDG_DATA_HOME": self.profile / "xdg-data",
            "XDG_CACHE_HOME": self.profile / "xdg-cache",
            "XDG_STATE_HOME": self.profile / "xdg-state",
            "XDG_RUNTIME_DIR": self.profile / "xdg-runtime",
            "OPENCODE_CONFIG_DIR": self.profile / "config",
        }
        for value in dirs.values():
            value.mkdir(parents=True, exist_ok=True)
        dirs["XDG_RUNTIME_DIR"].chmod(0o700)
        config = {
            "model": "rooth/local",
            "default_agent": "rooth",
            "compaction": {"auto": False},
            "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1}, "title": {"disabled": True}},
            "providers": {"rooth": {"package": "@opencode/ai/providers/openai-compatible", "settings": {"apiKey": "synthetic-rooth-key", "baseURL": self.fixture_url + "/v1", "transport": "http"}, "models": {"local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}}}},
        }
        config_path = dirs["OPENCODE_CONFIG_DIR"] / "opencode.json"
        config_path.write_text(json.dumps(config))
        env.update({key: str(value) for key, value in dirs.items()})
        return env

    def start(self):
        deadline = time.monotonic() + STARTUP_CAP
        env = self.env()
        self.spawn_at = time.monotonic()
        self.proc = subprocess.Popen([str(self.binary), "serve", "--service", "--hostname", "127.0.0.1", "--port", "0"], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
        self.pid = self.proc.pid
        reader = threading.Thread(target=self._read_stdout, daemon=True)
        reader.start()
        try:
            line = self.lines.get(timeout=max(0.01, deadline - time.monotonic()))
        except queue.Empty:
            raise Failure("service startup readiness timed out")
        if line is None:
            raise Failure("service exited before readiness")
        prefix = "server listening on http://127.0.0.1:"
        if not line.startswith(prefix):
            raise Failure("service emitted an invalid readiness line")
        self.url = line[len("server listening on "):]
        parsed = urllib.parse.urlparse(self.url)
        if parsed.hostname != "127.0.0.1" or parsed.scheme != "http" or parsed.port is None:
            raise Failure("service readiness URL is outside the owned loopback interface")
        self.password = self._get_password(env, max(0.01, deadline - time.monotonic()))
        info = self.api("GET", "/api/info", timeout=min(OPERATION_CAP, max(0.01, deadline - time.monotonic())))
        if info.status != 200 or not isinstance(info.body, dict):
            raise Failure("public readiness check failed")
        data = info.body
        if data.get("version") != "2.0.16" or data.get("pid") != self.proc.pid or not isinstance(data.get("urls"), list) or self.url not in data["urls"]:
            raise Failure("public readiness identity did not match the bound service")
        if time.monotonic() > deadline:
            raise Failure("service startup exceeded its bound")
        return time.monotonic()

    def _read_stdout(self):
        sent = False
        for line in self.proc.stdout:
            clean = line.rstrip("\r\n")
            if not sent and clean.startswith("server listening on "):
                self.lines.put(clean)
                sent = True
        if not sent:
            self.lines.put(None)

    def _get_password(self, env, timeout):
        run = subprocess.run([str(self.binary), "service", "get", "password"], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=timeout, check=False)
        if run.returncode != 0:
            raise Failure("owned service password command failed")
        value = run.stdout.strip()
        if not value or "\n" in value or "\r" in value:
            raise Failure("owned service password command returned invalid output")
        return value

    def api(self, method, path, body=None, timeout=OPERATION_CAP):
        raw = None if body is None else json.dumps(body).encode()
        auth = base64.b64encode(("opencode:" + self.password).encode()).decode()
        req = urllib.request.Request(self.url + path, data=raw, method=method, headers={"Authorization": "Basic " + auth, **({"Content-Type": "application/json"} if raw is not None else {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                payload = response.read()
                decoded = decode_json(payload)
                return Response(response.status, decoded)
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            return Response(exc.code, decode_json(payload))

    def stop(self):
        if not self.pid and (not self.proc or self.proc.poll() is not None):
            return
        deadline = time.monotonic() + CLEANUP_CAP
        if self.proc and self.proc.poll() is not None:
            self.pid = None
            return
        if self.pid:
            try:
                os.kill(self.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        elif self.proc:
            self.proc.terminate()
        while time.monotonic() < deadline:
            if self.proc and self.proc.poll() is not None and (not self.pid or self.proc.pid == self.pid):
                self.pid = None
                return
            if self.pid:
                try:
                    os.kill(self.pid, 0)
                except ProcessLookupError:
                    self.pid = None
                    if self.proc and self.proc.poll() is None:
                        self.proc.terminate()
                        try:
                            self.proc.wait(timeout=max(0.01, deadline - time.monotonic()))
                        except subprocess.TimeoutExpired:
                            pass
                    return
            else:
                self.pid = None
                return
            time.sleep(0.05)
        raise Failure("owned service process did not exit within cleanup bound")

    def kill_abruptly(self):
        if not self.proc or not self.pid or self.proc.pid != self.pid:
            raise Failure("owned service PID did not match its launched process")
        killed_pid = self.pid
        os.kill(killed_pid, signal.SIGKILL)
        try:
            exit_code = self.proc.wait(timeout=CLEANUP_CAP)
        except subprocess.TimeoutExpired:
            raise Failure("SIGKILLed owned service was not reaped within cleanup bound")
        self.pid = None
        try:
            os.kill(killed_pid, 0)
        except ProcessLookupError:
            pass
        else:
            raise Failure("owned service PID remained present after reap")
        return {"killed_pid": killed_pid, "exit_code": exit_code, "reaped": True}

    def assert_closed(self):
        if not self.url:
            raise Failure("owned service URL was unavailable for the direct TCP check")
        return require_connection_refused(self.url)


class Response:
    def __init__(self, status, body):
        self.status = status
        self.body = body


def decode_json(payload):
    if not payload:
        return None
    try:
        return json.loads(payload)
    except Exception:
        return None


def record_diagnostic(diagnostics, stage, status, code, envelope_ok, fixture):
    if len(diagnostics) >= 256:
        return
    allowed_codes = {"service_starting", "service_stopping", "accepted", "bad_envelope", "unexpected_status", "transport_error", "matched", "timeout", "interrupted", "idle"}
    safe_code = code if isinstance(code, str) and code in allowed_codes else None
    diagnostics.append({"stage": stage, "status": status if isinstance(status, int) else None, "code": safe_code, "envelope_ok": bool(envelope_ok), "provider_request_count": len(fixture.requests) if fixture else 0})


def public_call(server, method, path, body, stage, diagnostics, fixture, timeout=OPERATION_CAP):
    try:
        response = server.api(method, path, body, timeout=timeout)
    except Exception:
        record_diagnostic(diagnostics, stage, None, "transport_error", False, fixture)
        raise Failure("public request failed")
    return response


def elapsed_pair(start, end):
    seconds = end - start
    if not math.isfinite(seconds) or seconds < 0:
        raise Failure("invalid monotonic timing pair")
    return {"start_monotonic": start, "end_monotonic": end, "seconds": seconds}


def stats(values):
    ordered = sorted(values)
    if not ordered:
        raise Failure("sample set is empty")
    rank = max(1, math.ceil(0.95 * len(ordered)))
    return {"count": len(ordered), "min": min(ordered), "max": max(ordered), "mean": statistics.mean(ordered), "median": statistics.median(ordered), "population_sd": statistics.pstdev(ordered), "p95_nearest_rank": ordered[rank - 1]}


def session_call(server, method, path, body=None, expected=(200,), diagnostics=None, fixture=None, stage="public_read"):
    diagnostics = diagnostics if diagnostics is not None else []
    response = public_call(server, method, path, body, stage, diagnostics, fixture)
    envelope_ok = response.status in expected and (response.status == 204 or isinstance(response.body, dict))
    code = "accepted" if envelope_ok else "unexpected_status" if response.status not in expected else "bad_envelope"
    record_diagnostic(diagnostics, stage, response.status, code, envelope_ok, fixture)
    if not envelope_ok:
        raise Failure("public endpoint response did not satisfy its contract")
    return response


def location_query(workspace):
    return urllib.parse.urlencode({"location[directory]": str(workspace)})


def validate_location_body(body, workspace):
    return isinstance(body, dict) and isinstance(body.get("location"), dict) and body["location"].get("directory") == str(workspace) and isinstance(body.get("data"), list)


def activate_location(server, workspace, diagnostics, fixture):
    query = location_query(workspace)
    integration_ok = False
    for attempt in range(5):
        response = public_call(server, "GET", "/api/integration?" + query, None, "location_activation", diagnostics, fixture, timeout=10)
        code = response.body.get("code") if isinstance(response.body, dict) else None
        if response.status == 200:
            integration_ok = validate_location_body(response.body, workspace)
            record_diagnostic(diagnostics, "location_activation", response.status, "accepted" if integration_ok else "bad_envelope", integration_ok, fixture)
            if not integration_ok:
                raise Failure("Location activation response did not satisfy its contract")
            break
        retryable = response.status == 503 and code in ("service_starting", "service_stopping")
        record_diagnostic(diagnostics, "location_activation", response.status, code if retryable else "unexpected_status", retryable, fixture)
        if not retryable:
            raise Failure("Location activation returned a non-retryable response")
        if attempt < 4:
            time.sleep(0.2)
    if not integration_ok:
        raise Failure("Location activation retry limit was reached")

    for route, stage in (("/api/plugin?" + query, "plugin_catalog"), ("/api/agent?" + query, "agent_catalog"), ("/api/model?" + query, "model_catalog")):
        response = public_call(server, "GET", route, None, stage, diagnostics, fixture)
        envelope_ok = response.status == 200 and validate_location_body(response.body, workspace)
        if stage == "plugin_catalog" and envelope_ok:
            entries = response.body["data"]
            entries_valid = all(isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("state"), dict) and isinstance(item["state"].get("status"), str) for item in entries)
            statuses = {item.get("id"): item.get("state", {}).get("status") for item in entries if isinstance(item, dict) and isinstance(item.get("state"), dict)}
            envelope_ok = entries_valid and statuses.get("opencode.config.agent") == "active" and statuses.get("opencode.config.provider") == "active" and all(value != "failed" for value in statuses.values())
        if stage == "agent_catalog" and envelope_ok:
            entries = response.body["data"]
            root_agent = next((item for item in entries if isinstance(item, dict) and item.get("id") == "rooth"), None)
            agent_model = root_agent.get("model") if isinstance(root_agent, dict) else None
            envelope_ok = isinstance(root_agent, dict) and root_agent.get("mode") == "primary" and root_agent.get("hidden") is False and root_agent.get("steps") == 1 and isinstance(agent_model, dict) and agent_model.get("providerID") == "rooth" and agent_model.get("id") == "local" and not any(isinstance(item, dict) and item.get("id") == "title" for item in entries)
        if stage == "model_catalog" and envelope_ok:
            entries = response.body["data"]
            model = next((item for item in entries if isinstance(item, dict) and item.get("providerID") == "rooth" and item.get("id") == "local"), None)
            capabilities = model.get("capabilities") if isinstance(model, dict) else None
            envelope_ok = isinstance(model, dict) and model.get("modelID") == "local" and model.get("enabled") is True and isinstance(capabilities, dict) and capabilities.get("tools") is False and capabilities.get("input") == ["text"] and capabilities.get("output") == ["text"]
        record_diagnostic(diagnostics, stage, response.status, "accepted" if envelope_ok else "bad_envelope" if response.status == 200 else "unexpected_status", envelope_ok, fixture)
        if not envelope_ok:
            raise Failure("Location catalog did not satisfy its public contract")


def poll_idle(server, session_id, diagnostics, fixture, timeout=OPERATION_CAP, stage="wait"):
    deadline = time.monotonic() + timeout
    path = "/api/experimental/session/" + urllib.parse.quote(session_id, safe="") + "/wait"
    last_status = None
    while time.monotonic() < deadline:
        response = public_call(server, "POST", path, None, stage, diagnostics, fixture, timeout=min(OPERATION_CAP, max(0.01, deadline - time.monotonic())))
        last_status = response.status
        if response.status == 204:
            record_diagnostic(diagnostics, stage, response.status, "idle", True, fixture)
            return time.monotonic()
        if response.status not in (200, 202):
            record_diagnostic(diagnostics, stage, response.status, "unexpected_status", False, fixture)
            raise Failure("public wait endpoint returned an unexpected status")
        time.sleep(0.05)
    record_diagnostic(diagnostics, stage, last_status, "timeout", False, fixture)
    raise Failure("public wait endpoint did not reach idle before timeout")


def create_prompt(server, workspace, diagnostics, fixture):
    created = session_call(server, "POST", "/api/session", {"location": {"directory": str(workspace)}, "agent": "rooth", "model": {"providerID": "rooth", "id": "local"}}, (200,), diagnostics, fixture, "session_create")
    data = created.body.get("data") if isinstance(created.body, dict) else None
    if not isinstance(data, dict) or not isinstance(data.get("id"), str):
        record_diagnostic(diagnostics, "session_create", created.status, "bad_envelope", False, fixture)
        raise Failure("public session creation response omitted its Session ID")
    session_id = data["id"]
    prompt = session_call(server, "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {"text": PROMPT}, (200,), diagnostics, fixture, "prompt_admission")
    if not isinstance(prompt.body.get("data"), dict):
        record_diagnostic(diagnostics, "prompt_admission", prompt.status, "bad_envelope", False, fixture)
        raise Failure("public prompt response omitted its data envelope")
    return session_id


def public_messages(server, session_id):
    path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=20"
    response = session_call(server, "GET", path)
    data = response.body.get("data") if isinstance(response.body, dict) else None
    if not isinstance(data, list):
        raise Failure("public message response omitted its data array")
    return data


def verify_user(messages):
    users = [item for item in messages if isinstance(item, dict) and item.get("type") == "user" and item.get("text") == PROMPT]
    if len(users) != 1 or not isinstance(users[0].get("id"), str):
        raise Failure("public message history did not contain exactly one matching user message")
    return users[0]["id"]


def verify_recovered(server, session_id, original_user_id, diagnostics, fixture):
    message_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=20"
    history_response = session_call(server, "GET", message_path, diagnostics=diagnostics, fixture=fixture, stage="recovery_history")
    messages = history_response.body.get("data")
    history_shape_ok = isinstance(messages, list)
    record_diagnostic(diagnostics, "recovery_history_validation", history_response.status, "accepted" if history_shape_ok else "bad_envelope", history_shape_ok, fixture)
    if not history_shape_ok:
        raise Failure("recovery history response did not contain a data array")
    matching = [item for item in messages if isinstance(item, dict) and item.get("type") == "user" and item.get("text") == PROMPT]
    user_ok = len(matching) == 1 and matching[0].get("id") == original_user_id
    record_diagnostic(diagnostics, "recovery_user_identity", history_response.status, "accepted" if user_ok else "bad_envelope", user_ok, fixture)
    if not user_ok:
        raise Failure("recovery did not preserve the original user message identity")
    notices = [item for item in messages if isinstance(item, dict) and item.get("type") == "synthetic" and isinstance(item.get("metadata"), dict) and item["metadata"].get("notice") == "restart"]
    notice_ok = len(notices) == 1 and notices[0].get("description") == "Continuing after restart" and notices[0].get("text") == RESTART_TEXT
    record_diagnostic(diagnostics, "recovery_restart_notice", history_response.status, "accepted" if notice_ok else "bad_envelope", notice_ok, fixture)
    if not notice_ok:
        raise Failure("public message history did not contain exactly one documented restart notice")
    assistants = [item for item in messages if isinstance(item, dict) and item.get("type") == "assistant" and item.get("finish") == "stop"]
    assistant_model = assistants[0].get("model") if len(assistants) == 1 else None
    completion_ok = len(assistants) == 1 and assistants[0].get("agent") == "rooth" and isinstance(assistant_model, dict) and assistant_model.get("providerID") == "rooth" and assistant_model.get("id") == "local"
    assistant_text = "".join(part.get("text", "") for msg in assistants for part in msg.get("content", []) if isinstance(part, dict) and part.get("type") == "text")
    completion_ok = completion_ok and assistant_text == EXPECTED
    record_diagnostic(diagnostics, "recovery_completion", history_response.status, "accepted" if completion_ok else "bad_envelope", completion_ok, fixture)
    if not completion_ok:
        raise Failure("public history did not contain exactly one completed rooth response")
    session_response = session_call(server, "GET", "/api/session/" + urllib.parse.quote(session_id, safe=""), diagnostics=diagnostics, fixture=fixture, stage="recovery_session_id")
    session = session_response.body
    info = session.get("data") if isinstance(session, dict) else None
    info_model = info.get("model") if isinstance(info, dict) else None
    identity_ok = isinstance(info, dict) and info.get("id") == session_id and info.get("agent") == "rooth" and isinstance(info_model, dict) and info_model.get("providerID") == "rooth" and info_model.get("id") == "local"
    record_diagnostic(diagnostics, "recovery_session_identity", session_response.status, "accepted" if identity_ok else "bad_envelope", identity_ok, fixture)
    if not identity_ok:
        raise Failure("public Session identity did not survive recovery")
    inbox_response = session_call(server, "GET", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/inbox", diagnostics=diagnostics, fixture=fixture, stage="recovery_inbox")
    inbox_ok = isinstance(inbox_response.body, dict) and inbox_response.body.get("data") == []
    record_diagnostic(diagnostics, "recovery_inbox_validation", inbox_response.status, "accepted" if inbox_ok else "bad_envelope", inbox_ok, fixture)
    if not inbox_ok:
        raise Failure("public inbox was not empty after recovery")
    return True


def one_cancel(server, fixture, workspace, warmup, diagnostics):
    session_id = create_prompt(server, workspace, diagnostics, fixture)
    try:
        provider_request = fixture.await_request(session_id, 1, OPERATION_CAP)
        record_diagnostic(diagnostics, "provider_barrier", None, "matched", True, fixture)
    except Failure:
        record_diagnostic(diagnostics, "provider_barrier", None, "timeout", False, fixture)
        raise
    messages = public_messages(server, session_id)
    user_id = verify_user(messages)
    before = time.monotonic()
    response = session_call(server, "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/interrupt", None, (200,), diagnostics, fixture, "interrupt")
    after = time.monotonic()
    if not isinstance(response.body, dict) or response.body.get("interrupted") is not True:
        raise Failure("public interrupt endpoint did not confirm interruption")
    record_diagnostic(diagnostics, "interrupt", response.status, "interrupted" if response.body.get("interrupted") is True else "bad_envelope", response.body.get("interrupted") is True, fixture)
    if response.body.get("interrupted") is not True:
        raise Failure("public interrupt endpoint did not confirm interruption")
    idle = poll_idle(server, session_id, diagnostics, fixture)
    final_messages = public_messages(server, session_id)
    if verify_user(final_messages) != user_id:
        raise Failure("cancellation changed the original user message identity")
    if sum(item["session_id"] == session_id for item in fixture.requests) != 1:
        raise Failure("cancellation issued an unexpected provider request count")
    fixture.unblock(session_id, 1)
    return {"phase": "warmup" if warmup else "sample", "session_id": session_id, "original_user_id": user_id, "provider_request": {"session_id": provider_request["session_id"], "sequence": provider_request["sequence"], "received_at": provider_request["received_at"]}, "pre_interrupt": before, "interrupt_response": after, "idle": idle, "response": elapsed_pair(before, after), "interrupt_to_idle": elapsed_pair(before, idle), "idle_after_response": elapsed_pair(after, idle)}


def server_for(binary, profile, fixture):
    return Server(binary, profile, "http://127.0.0.1:" + str(fixture.server_address[1]))


def one_recovery(server, fixture, workspace, warmup, diagnostics, refusal_receipts):
    session_id = create_prompt(server, workspace, diagnostics, fixture)
    try:
        original_request = fixture.await_request(session_id, 1, OPERATION_CAP)
        record_diagnostic(diagnostics, "provider_barrier", None, "matched", True, fixture)
    except Failure:
        record_diagnostic(diagnostics, "provider_barrier", None, "timeout", False, fixture)
        raise
    original_user_id = verify_user(public_messages(server, session_id))
    killed = server.kill_abruptly()
    closed = server.assert_closed()
    refusal_receipts.append(closed)
    fixture.unblock(session_id, 1)
    restarted = Server(server.binary, server.profile, server.fixture_url)
    try:
        readiness = restarted.start()
        activate_location(restarted, workspace, diagnostics, fixture)
        try:
            recovered = fixture.await_request(session_id, 2, OPERATION_CAP)
            record_diagnostic(diagnostics, "recovered_provider_barrier", None, "matched", True, fixture)
        except Failure:
            record_diagnostic(diagnostics, "recovered_provider_barrier", None, "timeout", False, fixture)
            raise
        recovered_request = recovered["received_at"]
        fixture.unblock(session_id, 2)
        idle = poll_idle(restarted, session_id, diagnostics, fixture, stage="recovery_wait")
        completion_gate = verify_recovered(restarted, session_id, original_user_id, diagnostics, fixture)
        if sum(item["session_id"] == session_id for item in fixture.requests) != 2:
            raise Failure("recovery issued an unexpected provider request count")
        spawn_start = restarted.spawn_at
        return restarted, {"phase": "warmup" if warmup else "sample", "session_id": session_id, "original_user_id": original_user_id, "original_provider_request": {"session_id": original_request["session_id"], "sequence": original_request["sequence"], "received_at": original_request["received_at"]}, "recovered_provider_request": {"session_id": recovered["session_id"], "sequence": recovered["sequence"], "received_at": recovered["received_at"]}, "killed_pid": killed["killed_pid"], "kill_exit_code": killed["exit_code"], "reaped": killed["reaped"], "listener_refused": closed["status"] == "connection_refused", "completion_gate": completion_gate, "cleanup_gate": killed["reaped"] and closed["status"] == "connection_refused", "pre_spawn": spawn_start, "authenticated_readiness": readiness, "recovered_request": recovered_request, "idle": idle, "restart": elapsed_pair(spawn_start, readiness), "recovered_request_from_spawn": elapsed_pair(spawn_start, recovered_request), "idle_from_spawn": elapsed_pair(spawn_start, idle)}
    except Exception:
        try:
            restarted.stop()
            restarted.assert_closed()
            record_diagnostic(diagnostics, "recovery_error_cleanup", None, "accepted", True, fixture)
        except Exception:
            record_diagnostic(diagnostics, "recovery_error_cleanup", None, "bad_envelope", False, fixture)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    signal.signal(signal.SIGALRM, outer_timeout)
    signal.setitimer(signal.ITIMER_REAL, OUTER_WORK_CAP)
    repo = Path(__file__).resolve().parents[4]
    output = args.owned_root / "result.json" if args.owned_root.is_absolute() and args.owned_root.is_dir() else None
    result = {"status": "failed", "requirement": "1-093/M0.61.r02", "stage": "arguments", "input": {"prompt": PROMPT, "expected_text": EXPECTED}, "host": {"system": platform.system(), "release": platform.release(), "machine": platform.machine(), "python": platform.python_version()}, "timing": {"outer_cap_seconds": OUTER_CAP, "startup_cap_seconds": STARTUP_CAP, "operation_cap_seconds": OPERATION_CAP, "cleanup_cap_seconds": CLEANUP_CAP}, "warmups": {"cancel": [], "recovery": []}, "samples": {"cancel": [], "recovery": []}, "diagnostics": [], "tcp_refusal_receipts": [], "tcp_negative_control": {"status": "not_run", "passed": False}, "gates": {"cancel_service_reaped": False, "cancel_listener_closed": False, "recovery_completion": False, "recovery_previous_processes_reaped": False, "recovery_previous_listeners_closed": False, "recovery_final_service_reaped": False, "recovery_final_listener_closed": False, "error_path_cleanup": "not_exercised", "fixture_listener_closed": False, "refusal_receipts_exactly_nine": False}, "provider_request_count": 0}
    fixture = None
    fixture_thread = None
    paths = None
    binding = None
    current = None
    fixture_url = None
    fixture_closed = False
    try:
        if not args.binding.is_absolute() or not args.binary.is_absolute() or not args.owned_root.is_absolute():
            raise Failure("binding, binary, and owned root must be absolute paths")
        if platform.system() != "Linux" or platform.machine().lower() not in ("aarch64", "arm64"):
            raise Failure("B01 runtime requires Linux ARM64")
        result["stage"] = "binding_preflight"
        binding = read_binding(repo, args.binding, args.binary)
        result.update({"tuple_id": binding["tupleId"], "version": binding["version"], "attempt": binding["attempt"]})
        result["stage"] = "owned_path_preparation"
        paths = prepare_owned_paths(args.owned_root)
        result["stage"] = "fixture_setup"
        fixture = ProviderFixture()
        fixture_thread = threading.Thread(target=fixture.serve_forever, daemon=True)
        fixture_thread.start()
        fixture_url = "http://127.0.0.1:" + str(fixture.server_address[1])
        control = probe_listener(fixture_url)
        result["tcp_negative_control"] = {**control, "passed": control["status"] == "connected"}
        if not result["tcp_negative_control"]["passed"]:
            raise Failure("owned fixture listener failed the active-listener negative control")
        result["stage"] = "cancel_startup"
        current = server_for(args.binary, paths["profiles"] / "cancel", fixture)
        current.start()
        activate_location(current, paths["workspace"], result["diagnostics"], fixture)
        result["stage"] = "cancellation_warmups"
        result["warmups"]["cancel"] = [one_cancel(current, fixture, paths["workspace"], True, result["diagnostics"]) for _ in range(2)]
        result["stage"] = "cancellation_samples"
        result["samples"]["cancel"] = [one_cancel(current, fixture, paths["workspace"], False, result["diagnostics"]) for _ in range(10)]
        current.stop()
        cancel_closed = current.assert_closed()
        result["tcp_refusal_receipts"].append(cancel_closed)
        result["gates"]["cancel_service_reaped"] = True
        result["gates"]["cancel_listener_closed"] = cancel_closed["status"] == "connection_refused"
        result["stage"] = "recovery_startup"
        current = server_for(args.binary, paths["profiles"] / "recovery", fixture)
        current.start()
        activate_location(current, paths["workspace"], result["diagnostics"], fixture)
        result["stage"] = "recovery_warmup"
        for _ in range(1):
            current, item = one_recovery(current, fixture, paths["workspace"], True, result["diagnostics"], result["tcp_refusal_receipts"])
            result["warmups"]["recovery"].append(item)
        result["stage"] = "recovery_samples"
        for _ in range(5):
            current, item = one_recovery(current, fixture, paths["workspace"], False, result["diagnostics"], result["tcp_refusal_receipts"])
            result["samples"]["recovery"].append(item)
        current.stop()
        recovery_closed = current.assert_closed()
        result["tcp_refusal_receipts"].append(recovery_closed)
        result["gates"]["recovery_final_service_reaped"] = True
        result["gates"]["recovery_final_listener_closed"] = recovery_closed["status"] == "connection_refused"
        current = None
        fixture.shutdown()
        fixture.server_close()
        fixture_closed = True
        fixture_receipt = require_connection_refused(fixture_url)
        result["tcp_refusal_receipts"].append(fixture_receipt)
        fixture_thread.join(timeout=CLEANUP_CAP)
        if fixture_thread.is_alive():
            raise Failure("owned fixture listener did not close")
        result["gates"]["fixture_listener_closed"] = fixture_receipt["status"] == "connection_refused"
        result["gates"]["recovery_completion"] = len(result["warmups"]["recovery"]) == 1 and len(result["samples"]["recovery"]) == 5 and all(item.get("completion_gate") is True for item in result["warmups"]["recovery"] + result["samples"]["recovery"])
        result["gates"]["recovery_previous_processes_reaped"] = all(item.get("cleanup_gate") is True for item in result["warmups"]["recovery"] + result["samples"]["recovery"])
        result["gates"]["recovery_previous_listeners_closed"] = all(item.get("listener_refused") is True for item in result["warmups"]["recovery"] + result["samples"]["recovery"])
        result["gates"]["refusal_receipts_exactly_nine"] = len(result["tcp_refusal_receipts"]) == 9
        if not result["gates"]["refusal_receipts_exactly_nine"]:
            raise Failure("the run did not collect exactly nine connection-refusal receipts")
        if time.monotonic() - started > OUTER_CAP:
            raise Failure("outer execution exceeded its bound")
        result["statistics"] = {
            "cancel_interrupt_seconds": stats([item["response"]["seconds"] for item in result["samples"]["cancel"]]),
            "cancel_idle_seconds": stats([item["interrupt_to_idle"]["seconds"] for item in result["samples"]["cancel"]]),
            "recovery_restart_seconds": stats([item["restart"]["seconds"] for item in result["samples"]["recovery"]]),
            "recovery_request_seconds": stats([item["recovered_request_from_spawn"]["seconds"] for item in result["samples"]["recovery"]]),
            "recovery_idle_seconds": stats([item["idle_from_spawn"]["seconds"] for item in result["samples"]["recovery"]]),
        }
        result["provider_request_count"] = len(fixture.requests)
        if result["provider_request_count"] != 24:
            raise Failure("total provider request count did not match the benchmark scenarios")
        result["status"] = "passed"
        result["stage"] = "complete"
    except Exception:
        result["failed_stage"] = result["stage"]
        result["gates"]["error_path_cleanup"] = "exercised"
        result["error"] = "public acceptance assertion failed"
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result["cleanup_stage"] = "final_cleanup"
        if fixture and not fixture_closed:
            if fixture_thread and fixture_thread.is_alive():
                fixture.shutdown()
            fixture.server_close()
            fixture_closed = True
            if fixture_url:
                fixture_receipt = probe_listener(fixture_url)
                if fixture_receipt["status"] == "connection_refused":
                    result["tcp_refusal_receipts"].append(fixture_receipt)
                    result["gates"]["fixture_listener_closed"] = True
        if fixture_thread and fixture_thread.is_alive():
            fixture_thread.join(timeout=1)
        if fixture and (not fixture_thread or not fixture_thread.is_alive()):
            result["gates"]["fixture_listener_closed"] = True
        if current and current.pid:
            try:
                current.stop()
                result["gates"]["error_path_service_reaped"] = True
                current.assert_closed()
                result["gates"]["error_path_listener_closed"] = True
            except Exception:
                pass
        result["outer_seconds"] = time.monotonic() - started
        if fixture:
            result["provider_request_count"] = len(fixture.requests)
        if output:
            output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Failure:
        print("session cancel/recovery: public acceptance assertion failed", file=sys.stderr)
        sys.exit(1)
    except Exception:
        print("session cancel/recovery: unexpected sanitized failure", file=sys.stderr)
        sys.exit(1)
