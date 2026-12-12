#!/usr/bin/env python3
"""Capture Original's public directory-read behavior using only local fixtures."""

import argparse
import base64
import hashlib
import http.server
import json
import os
import pathlib
import queue
import signal
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def snapshot(root):
    result = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[rel] = {"type": "symlink", "target": os.readlink(path)}
        elif path.is_dir():
            result[rel] = {"type": "directory"}
        else:
            result[rel] = {
                "type": "file",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
    return result


def make_fixtures(project):
    directory = project / "cases" / "dir"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "d").mkdir(exist_ok=True)
    (directory / "a.txt").write_text("a\n", encoding="utf-8")
    (directory / "b.txt").write_text("b\n", encoding="utf-8")
    (directory / "link").symlink_to("a.txt")
    mixed = project / "cases" / "mixed"
    mixed.mkdir(parents=True, exist_ok=True)
    for name in (".hidden", "A.txt", "a.txt", "ä.txt", "z.txt"):
        (mixed / name).write_text(name + "\n", encoding="utf-8")
    (mixed / "d").mkdir(exist_ok=True)


def sse_chunk(value):
    return "data: " + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n\n"


class ProviderState:
    def __init__(self):
        self.active_case = None
        self.calls = {}
        self.requests = []
        self.errors = []
        self.lock = threading.Lock()


def provider_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, _format, *_args):
            return

        def do_POST(self):
            if self.path != "/v1/chat/completions":
                self.send_error(404)
                return
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            with state.lock:
                case_id = state.active_case
                if not case_id:
                    state.errors.append("provider request received without an active case")
                    self.send_error(500)
                    return
                messages = body.get("messages", [])
                state.requests.append({"case_id": case_id, "messages": messages})
                request_index = len([item for item in state.requests if item["case_id"] == case_id])
                if request_index == 1:
                    response_body = sse_chunk({
                        "id": "directory-" + case_id,
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": "local",
                        "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{
                            "index": 0,
                            "id": "read-call-" + case_id,
                            "type": "function",
                            "function": {"name": "read", "arguments": json.dumps(state.calls[case_id], separators=(",", ":"))},
                        }]}, "finish_reason": None}],
                    })
                    response_body += sse_chunk({
                        "id": "directory-" + case_id,
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": "local",
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
                    }) + "data: [DONE]\n\n"
                elif request_index == 2:
                    tool_message = next((item for item in reversed(messages) if item.get("role") == "tool"), None)
                    if not tool_message or tool_message.get("tool_call_id") != "read-call-" + case_id:
                        state.errors.append("tool continuation did not preserve the public call ID")
                    state.calls[case_id + "_content"] = tool_message.get("content") if tool_message else None
                    response_body = sse_chunk({
                        "id": "directory-" + case_id,
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": "local",
                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": "FILE_DONE"}, "finish_reason": None}],
                    })
                    response_body += sse_chunk({
                        "id": "directory-" + case_id,
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": "local",
                        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                    }) + "data: [DONE]\n\n"
                else:
                    state.errors.append("unexpected extra provider request")
                    self.send_error(500)
                    return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(response_body.encode("utf-8"))))
            self.end_headers()
            self.wfile.write(response_body.encode("utf-8"))
            self.wfile.flush()

    return Handler


def api(base, password, method, route, payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(base + route, data=data, method=method)
    token = base64.b64encode(("opencode:" + password).encode()).decode()
    request.add_header("Authorization", "Basic " + token)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def register_read(server, provider, state, case_id, args):
    state.active_case = case_id
    state.calls[case_id] = args
    location = urllib.parse.urlencode({"location[directory]": str(server["project"])})
    api(server["url"], server["password"], "GET", "/api/integration?" + location)
    session = api(server["url"], server["password"], "POST", "/api/session", {
        "agent": "rooth",
        "model": {"providerID": "rooth", "id": "local"},
        "location": {"directory": str(server["project"])},
        "permissions": [{"action": "*", "resource": "*", "effect": "allow"}],
    })["data"]
    session_id = session["id"]
    api(server["url"], server["password"], "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {
        "text": "Inspect the requested directory and report its entries.", "resume": True,
    })
    route = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=100"
    deadline = time.monotonic() + 10
    messages = []
    while time.monotonic() < deadline:
        messages = api(server["url"], server["password"], "GET", route)["data"]
        completed = any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages)
        if completed and len([item for item in provider.requests if item["case_id"] == case_id]) >= 2:
            break
        time.sleep(0.1)
    if not any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages):
        raise RuntimeError("public session history did not reach a completed assistant message")
    tool_items = [part for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "tool" and part.get("name") == "read"]
    if len(tool_items) != 1 or tool_items[0].get("state", {}).get("status") != "completed":
        raise RuntimeError("public session history did not contain one completed read result")
    texts = [part.get("text", "") for part in tool_items[0]["state"].get("content", []) if part.get("type") == "text"]
    model_content = "\n".join(texts)
    if tool_items[0].get("id") != "read-call-" + case_id:
        raise RuntimeError("public session history did not preserve the registered call ID")
    if provider.calls.get(case_id + "_content") != model_content:
        raise RuntimeError("the second public provider request did not receive the public read result")
    if len([item for item in provider.requests if item["case_id"] == case_id]) != 2:
        raise RuntimeError("expected exactly two public provider requests")
    entries = model_content.splitlines()[1:]
    entries = [entry for entry in entries if not entry.startswith("[Output truncated.")]
    return {"arguments": args, "call_id": tool_items[0]["id"], "model_content": model_content, "entries": entries}


def write_report(path, report):
    pathlib.Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    project = pathlib.Path(args.project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.output).resolve().parent.mkdir(parents=True, exist_ok=True)
    make_fixtures(project)
    before = snapshot(project)
    report = {
        "source": "Original 2.3.2 public HTTP observer",
        "original_executable": str(pathlib.Path(args.original).resolve()),
        "project": str(project),
        "environment": {
            "LANG": "C.UTF-8",
            "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "OPENCODE_DISABLE_AUTOUPDATE": "1",
            "bind": "127.0.0.1",
            "profile": "isolated temporary XDG directories",
            "provider": "local OpenAI-compatible HTTP fixture",
        },
        "cases": {},
    }
    owned = tempfile.TemporaryDirectory(prefix="epic5-original-")
    profile = pathlib.Path(owned.name)
    for name in ("config", "state", "cache", "data", "tmp"):
        (profile / name).mkdir()
    provider = ProviderState()
    provider_socket = socket.socket()
    provider_socket.bind(("127.0.0.1", 0))
    provider_port = provider_socket.getsockname()[1]
    provider_socket.close()
    provider_server = http.server.ThreadingHTTPServer(("127.0.0.1", provider_port), provider_handler(provider))
    provider_thread = threading.Thread(target=provider_server.serve_forever, daemon=True)
    provider_thread.start()
    reader = None
    config = {
        "model": "rooth/local",
        "default_agent": "rooth",
        "compaction": {"auto": False},
        "agents": {
            "rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 2},
            "title": {"disabled": True},
        },
        "providers": {
            "rooth": {
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"apiKey": "synthetic-rooth-key", "baseURL": "http://127.0.0.1:" + str(provider_port) + "/v1", "transport": "http"},
                "models": {"local": {"capabilities": {"tools": True, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}},
            }
        },
    }
    (profile / "config" / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
    env = os.environ.copy()
    env.update({
        "HOME": owned.name,
        "TMPDIR": str(profile / "tmp"),
        "XDG_CONFIG_HOME": str(profile / "config"),
        "XDG_STATE_HOME": str(profile / "state"),
        "XDG_CACHE_HOME": str(profile / "cache"),
        "XDG_DATA_HOME": str(profile / "data"),
        "LANG": "C.UTF-8",
        "OPENCODE_CONFIG_DIR": str(profile / "config"),
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
    })
    process = subprocess.Popen(
        [args.original, "serve", "--service", "--hostname", "127.0.0.1", "--port", "0"],
        cwd=project, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
        start_new_session=True,
    )
    server = {"project": project}
    try:
        ready = queue.Queue()
        def capture_stdout():
            for output_line in process.stdout:
                ready.put(output_line)
            ready.put(None)

        reader = threading.Thread(target=capture_stdout, daemon=True)
        reader.start()
        marker = "server listening on http://"
        deadline = time.monotonic() + 15
        line = None
        while time.monotonic() < deadline:
            try:
                candidate = ready.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if candidate is None:
                raise RuntimeError("Original exited before announcing a loopback server address")
            if marker in candidate:
                line = candidate.strip()
                break
        if line is None:
            raise RuntimeError("Original did not announce a loopback server address before the readiness deadline")
        server["url"] = line[line.index(marker) + len(marker):].strip()
        if not server["url"].startswith("127.0.0.1:"):
            raise RuntimeError("Original announced a non-loopback server address")
        server["url"] = "http://" + server["url"]
        password = None
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and password is None:
            for candidate in (profile / "config").rglob("service*.json"):
                try:
                    password = json.loads(candidate.read_text(encoding="utf-8")).get("password")
                except (OSError, json.JSONDecodeError):
                    continue
            if password is None:
                time.sleep(0.05)
        if not password:
            raise RuntimeError("Original owned profile did not publish its local service credential")
        server["password"] = password
        report["cases"]["DIR01_offset_2_limit_2"] = register_read(server, provider, provider, "DIR01A", {"path": "cases/dir", "offset": 2, "limit": 2})
        write_report(args.output, report)
        report["cases"]["DIR01_offset_4_limit_2"] = register_read(server, provider, provider, "DIR01B", {"path": "cases/dir", "offset": 4, "limit": 2})
        write_report(args.output, report)
        expected = {
            "DIR01_offset_2_limit_2": "Read directory cases/dir, entries 2-3\na.txt\nb.txt\n[Output truncated. Continue reading with offset: 4]",
            "DIR01_offset_4_limit_2": "Read directory cases/dir, entries 4-4\nlink",
        }
        for case_id, content in expected.items():
            if report["cases"][case_id]["model_content"] != content:
                raise RuntimeError("Original public DIR01 model content did not match the accepted contract")
        report["cases"]["DIR04_mixed_unpaged"] = register_read(server, provider, provider, "DIR04", {"path": "cases/mixed"})
        write_report(args.output, report)
        report["provider_requests_per_case"] = {case_id: len([item for item in provider.requests if item["case_id"] == case_id]) for case_id in ("DIR01A", "DIR01B", "DIR04")}
        if provider.errors:
            raise RuntimeError("local provider public protocol check failed")
    finally:
        started = time.monotonic()
        if os.getpgid(process.pid) == process.pid:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
                method = "owned process group SIGTERM"
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    raise RuntimeError("owned Original process group could not be reaped after SIGKILL")
                method = "owned process group SIGTERM, then SIGKILL fallback"
        else:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=1)
                method = "owned process SIGTERM fallback"
            else:
                method = "process exited before cleanup"
        if process.stdout:
            process.stdout.close()
        if reader:
            reader.join(timeout=1)
        report["cleanup"] = {
            "agent_exit": process.returncode,
            "method": method,
            "elapsed_ms": round((time.monotonic() - started) * 1000),
        }
        provider_server.shutdown()
        provider_server.server_close()
        provider_thread.join(timeout=1)
        report["cleanup"]["provider_closed"] = not provider_thread.is_alive()
        after = snapshot(project)
        report["fixture_unchanged"] = before == after
        write_report(args.output, report)
        owned.cleanup()
    write_report(args.output, report)
    if not report.get("fixture_unchanged"):
        raise RuntimeError("owned fixture changed during Original observation")
    if report["cleanup"].get("method") not in ("owned process group SIGTERM", "process exited before cleanup"):
        raise RuntimeError("Original required forced process cleanup")
    print(json.dumps({"status": "pass", "output": str(pathlib.Path(args.output).resolve()), "cases": sorted(report["cases"]), "fixture_unchanged": report["fixture_unchanged"], "cleanup": report["cleanup"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
