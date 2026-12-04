"""Observe public 2.3.2 retry-stream crash recovery at the M3.20.r04 boundary."""

import argparse
import base64
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, urlopen

BINARY = Path("/home/btnt51/ai/opencode/rust/target/opencode-232-linux-arm64-verified/cli-linux-arm64/bin/opencode")
BINARY_SHA256 = "8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f"
PROMPT = "Observe fixed retry crash witness M3-4-062."
MARKER = "M3_4_062_PRIMARY_MARKER"
PARTIAL = "M3_4_062_UNFINISHED_PARTIAL_DELTA"
SUCCESS = "M3_4_062_RECOVERED_SUCCESS"
FIXED_CONTENT = PROMPT + " " + MARKER


def wait(check, label, seconds=38):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(0.1)
    raise RuntimeError(label)


def fixed_content(content):
    if content == FIXED_CONTENT:
        return True
    if not isinstance(content, list):
        return False
    return any(isinstance(part, dict) and part.get("text") == FIXED_CONTENT for part in content)


def chat_stream(content):
    chunks = [
        {"id": "chatcmpl-fixture", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"role": "assistant", "content": content}, "finish_reason": None}]},
        {"id": "chatcmpl-fixture", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11}},
    ]
    return ("".join("data: " + json.dumps(chunk) + "\n\n" for chunk in chunks) + "data: [DONE]\n\n").encode()


@contextmanager
def managed(binary, project, env, log):
    with log.open("wb") as stream:
        process = subprocess.Popen(
            [str(binary), "serve", "--service", "--hostname", "127.0.0.1", "--port", "0"],
            cwd=project,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            def ready():
                if process.poll() is not None:
                    raise RuntimeError("Managed service exited before readiness")
                return re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", log.read_bytes())

            match = wait(ready, "Managed service readiness was not observed")
            yield process, match[1].decode()
        finally:
            if process.poll() is None:
                if os.getpgid(process.pid) != process.pid:
                    raise RuntimeError("Managed service did not retain its owned process group")
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(5)


def public_api(base, env, path, body=None):
    config_root = Path(env["XDG_CONFIG_HOME"])
    password = None
    for candidate in config_root.rglob("service*.json"):
        try:
            value = json.loads(candidate.read_bytes())
        except (OSError, json.JSONDecodeError):
            continue
        if value.get("password"):
            password = value["password"]
            break
    if not password:
        raise RuntimeError("Managed service credential was not available in the private profile")
    request = Request(
        base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Authorization": "Basic " + base64.b64encode(("opencode:" + password).encode()).decode(),
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def run(output):
    with BINARY.open("rb") as stream:
        actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual_hash != BINARY_SHA256:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"status": "failed", "phases": [], "failure": "binary_sha256_mismatch"}, indent=2) + "\n")
        raise RuntimeError("Pinned Original binary SHA-256 did not match")

    state = {
        "requests": [],
        "recovery_seen": threading.Event(),
        "recovery_release": threading.Event(),
        "retry_stream_flushed": threading.Event(),
        "retry_stream_release": threading.Event(),
        "other_shapes": [],
        "phase": "initial",
        "lock": threading.Lock(),
    }
    reached = []
    live = {}

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            messages = payload.get("messages", [])
            is_primary = payload.get("model") == "test-model" and any(
                message.get("role") == "user" and fixed_content(message.get("content"))
                for message in messages
            )
            if not is_primary:
                state["other_shapes"].append({"model": payload.get("model"), "stream": payload.get("stream"), "message_roles": [item.get("role") for item in messages if isinstance(item, dict)]})
                if payload.get("stream") is True:
                    body = chat_stream("fixture helper")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    self.wfile.flush()
                else:
                    body = json.dumps({"id": "chatcmpl-helper", "object": "chat.completion", "choices": [{"index": 0, "message": {"role": "assistant", "content": "fixture helper"}, "finish_reason": "stop"}]}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                return

            with state["lock"]:
                phase = state["phase"]
                record = {
                    "phase": phase,
                    "number": len([item for item in state["requests"] if item["primary"]]) + 1,
                    "path": self.path,
                    "model": payload.get("model"),
                    "messages": messages,
                    "stream": payload.get("stream"),
                }
                tracked = {"primary": True, **record}
                state["requests"].append(tracked)

            if phase == "initial" and record["number"] == 1:
                body = json.dumps({"error": {"message": "fixture busy"}}).encode()
                self.send_response(503)
                self.send_header("Content-Type", "application/json")
                self.send_header("x-should-retry", "true")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                tracked["response_status"] = 503
                tracked["retry_hint"] = "x-should-retry: true"
                return

            if phase == "initial" and record["number"] == 2:
                delta = {"choices": [{"index": 0, "delta": {"role": "assistant", "content": PARTIAL}, "finish_reason": None}]}
                chunk = ("data: " + json.dumps(delta) + "\n\n").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(chunk)
                self.wfile.flush()
                state["retry_stream_flushed"].set()
                state["retry_stream_release"].wait(55)
                tracked["response_status"] = 200
                tracked["unfinished_stream_held"] = True
                return

            if phase == "recovery":
                state["recovery_seen"].set()
                state["recovery_release"].wait(38)
                response = chat_stream(SUCCESS)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
                self.wfile.flush()
                tracked["response_status"] = 200
                return

            self.send_response(500)
            self.end_headers()

    with tempfile.TemporaryDirectory(prefix="m3-4-062-original-") as temporary, ThreadingHTTPServer(("127.0.0.1", 0), Model) as model:
        root = Path(temporary)
        project, home, temp = (root / name for name in ("project", "home", "tmp"))
        for directory in (project, home, temp):
            directory.mkdir()
        profile = {
            "update": "disable",
            "model": "test/test-model",
            "providers": {
                "test": {
                    "name": "Local fixture",
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"apiKey": "synthetic-local-token", "baseURL": f"http://127.0.0.1:{model.server_port}/v1"},
                    "models": {
                        "test-model": {
                            "name": "Local fixture",
                            "capabilities": {"tools": False, "input": ["text"], "output": ["text"]},
                            "limit": {"context": 100000, "output": 3000},
                        }
                    },
                }
            },
        }
        (project / "opencode.json").write_text(json.dumps(profile))
        env = dict(os.environ)
        env.update({"HOME": str(home), "TMPDIR": str(temp), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_DISABLE_AUTOUPDATE": "1"})
        for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
            env[key] = str(home / key)
            Path(env[key]).mkdir(parents=True, exist_ok=True)

        provider_thread = threading.Thread(target=model.serve_forever, daemon=True)
        provider_thread.start()
        observation = {"status": "running", "version": "2.3.2", "binary_sha256": actual_hash, "marker": MARKER, "partial_delta": PARTIAL, "success": SUCCESS}
        try:
            with managed(BINARY, project, env, root / "initial.log") as (first, base):
                live["base"] = base
                reached.append("initial_service_ready")
                if public_api(base, env, "/api/info")["version"] != "2.3.2":
                    raise RuntimeError("Running Original service was not version 2.3.2")
                session = public_api(base, env, "/api/session", {"title": "M3 crash continuation witness", "location": {"directory": str(project)}})["data"]
                prefix = "/api/session/" + session["id"]
                live["prefix"] = prefix
                reached.append("session_created")
                admitted = public_api(base, env, prefix + "/prompt", {"id": "msg_m3_4_062_fixed", "text": PROMPT + " " + MARKER})["data"]
                wait(lambda: state["retry_stream_flushed"].is_set(), "Retry request #2 did not flush an unfinished output delta")
                reached.append("retry_stream_flushed_and_held")
                primary = [item for item in state["requests"] if item["primary"]]
                if [item["number"] for item in primary] != [1, 2]:
                    raise RuntimeError("Expected exactly the first primary request and its real retry before owner kill")
                before_kill = public_api(base, env, prefix + "/message")["data"]
                if os.getpgid(first.pid) != first.pid:
                    raise RuntimeError("Initial service did not own its process group")
                observation["before_kill_history"] = before_kill
                observation["admitted"] = admitted
                observation["first_two_primary_requests"] = primary
                observation["retryable_error_status"] = primary[0].get("response_status")
                observation["retry_hint"] = primary[0].get("retry_hint")
                observation["partial_visible_before_kill"] = PARTIAL in json.dumps(before_kill, ensure_ascii=False)
                observation["owner_pid"] = first.pid
                observation["retry_flush_observed"] = state["retry_stream_flushed"].is_set()
                os.killpg(first.pid, signal.SIGKILL)
                if first.wait(10) != -signal.SIGKILL:
                    raise RuntimeError("Owned service did not exit from the requested SIGKILL")
                observation["owner_exit_status"] = first.returncode
                reached.append("owner_sigkill_exit_confirmed")

            with state["lock"]:
                state["phase"] = "recovery"
            with managed(BINARY, project, env, root / "reopened.log") as (second, base):
                live["base"] = base
                if second.pid == observation["owner_pid"]:
                    raise RuntimeError("Recovered service did not have a new process identity")
                wait(lambda: state["recovery_seen"].is_set(), "First recovery primary request #3 was not observed")
                reached.append("recovery_primary_observed")
                primary = [item for item in state["requests"] if item["primary"]]
                if len(primary) != 3 or primary[2]["number"] != 3:
                    raise RuntimeError("Recovery did not issue exactly the third primary request")
                observation["recovery_history"] = public_api(base, env, prefix + "/message")["data"]
                observation["recovery_primary_request"] = primary[2]
                state["recovery_release"].set()

                def completed():
                    rows = public_api(base, env, prefix + "/message")["data"]
                    return rows if SUCCESS in json.dumps(rows, ensure_ascii=False) else None

                observation["after_recovery_history"] = wait(completed, "Recovery did not complete with the deterministic provider result")
                reached.append("recovery_completed")

            count_at_terminal = len([item for item in state["requests"] if item["primary"]])
            with managed(BINARY, project, env, root / "terminal.log") as (third, base):
                live["base"] = base
                observation["terminal_reopen_history"] = public_api(base, env, prefix + "/message")["data"]
                time.sleep(2)
                terminal_count = len([item for item in state["requests"] if item["primary"]])
                if terminal_count != count_at_terminal:
                    raise RuntimeError("Terminal inert reopen issued another primary request")
                observation["terminal_primary_count_before"] = count_at_terminal
                observation["terminal_primary_count_after_barrier"] = terminal_count
                observation["terminal_reopen_pid"] = third.pid
                reached.append("terminal_reopen_inert")
            observation["request_count"] = len([item for item in state["requests"] if item["primary"]])
            observation["non_primary_request_shapes"] = state["other_shapes"]
            observation["phases"] = reached
            observation["status"] = "passed"
        except Exception as error:
            observation["status"] = "failed"
            observation["phases"] = reached
            observation["failure"] = type(error).__name__
            observation["non_primary_request_shapes"] = state["other_shapes"]
            if live.get("base") and live.get("prefix"):
                try:
                    observation["public_terminal_history"] = public_api(live["base"], env, live["prefix"] + "/message")["data"]
                except Exception:
                    pass
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(observation, indent=2, ensure_ascii=False) + "\n")
            raise RuntimeError("Original observation failed; sanitized partial record saved") from None
        finally:
            state["recovery_release"].set()
            state["retry_stream_release"].set()
            model.shutdown()
            provider_thread.join(3)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(observation, indent=2, ensure_ascii=False) + "\n")
    return observation


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.output.resolve())
    print(json.dumps({"status": "PASS", "version": result["version"], "binary_sha256": result["binary_sha256"], "primary_request_count": result["request_count"], "partial_visible_before_kill": result["partial_visible_before_kill"]}))
