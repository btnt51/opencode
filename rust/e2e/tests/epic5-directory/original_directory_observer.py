#!/usr/bin/env python3
"""Capture Original's public directory-read behavior using only local fixtures."""

import argparse
import datetime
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
    (project / "cases" / "lines.txt").write_text("".join("L%04d\n" % number for number in range(1, 2201)), encoding="utf-8")
    (project / "cases" / "wide.txt").write_text(("x" * 300 + "\n") * 200, encoding="utf-8")
    (project / "cases" / "long.txt").write_text("q" * 2001 + "\n", encoding="utf-8")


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
                elif case_id == "MISS01" and request_index == 3:
                    response_body = sse_chunk({
                        "id": "directory-" + case_id,
                        "object": "chat.completion.chunk",
                        "created": 1,
                        "model": "local",
                        "choices": [{"index": 0, "delta": {"role": "assistant", "content": "NEXT_DONE"}, "finish_reason": None}],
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


def register_read(server, provider, state, case_id, args, expected_model_content=None, report=None):
    state.active_case = case_id
    state.calls[case_id] = args
    messages = []
    result = {"arguments": args, "history_messages": messages, "provider_requests": [], "session_id": None}
    primary_failure = None
    try:
        location = urllib.parse.urlencode({"location[directory]": str(server["project"])})
        api(server["url"], server["password"], "GET", "/api/integration?" + location)
        session = api(server["url"], server["password"], "POST", "/api/session", {
            "agent": "rooth", "model": {"providerID": "rooth", "id": "local"},
            "location": {"directory": str(server["project"])},
            "permissions": [{"action": "*", "resource": "*", "effect": "allow"}],
        })["data"]
        session_id = session["id"]
        result["session_id"] = session_id
        api(server["url"], server["password"], "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {
            "text": "Inspect the requested file and report its contents.", "resume": True,
        })
        route = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=100"
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            messages = api(server["url"], server["password"], "GET", route)["data"]
            result["history_messages"] = messages
            case_requests = [item for item in provider.requests if item["case_id"] == case_id]
            result["provider_requests"] = case_requests
            if any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages) and len(case_requests) >= 2:
                break
            if report is not None:
                report["cases"][case_id] = result
                write_report(state.output_path, report)
            time.sleep(0.1)
    except BaseException as error:
        primary_failure = error
        raise
    finally:
        messages = result["history_messages"]
        tool_items = [part for item in messages for part in item.get("content", []) if part.get("type") == "tool" and part.get("name") == "read"]
        tool = tool_items[0] if tool_items else {}
        model_content = "\n".join(part.get("text", "") for part in tool.get("state", {}).get("content", []) if part.get("type") == "text")
        case_requests = [item for item in provider.requests if item["case_id"] == case_id]
        second_messages = case_requests[1].get("messages", []) if len(case_requests) > 1 else []
        result.update({
            "call_id": tool.get("id"), "model_content": model_content,
            "tool_status": tool.get("state", {}).get("status"),
            "provider_content": provider.calls.get(case_id + "_content"),
            "provider_request_count": len(case_requests), "provider_requests": case_requests,
            "provider_second_messages": second_messages,
            "assistant_call_ids": [call.get("id") for item in second_messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])],
            "second_request_tool_call_ids": [item.get("tool_call_id") for item in second_messages if item.get("role") == "tool"],
            "assistant_contents": [part.get("text") for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "text"],
            "assistant_completed": any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages),
        })
        entries = model_content.splitlines()[1:]
        result["entries"] = [entry for entry in entries if not entry.startswith("[Output truncated.")]
        if report is not None:
            report["cases"][case_id] = result
            try:
                write_report(state.output_path, report)
            except Exception as error:
                if primary_failure is None:
                    raise
                if hasattr(primary_failure, "add_note"):
                    primary_failure.add_note("Original PAGE observation persistence failed: " + type(error).__name__)

    if not result["assistant_completed"]:
        raise RuntimeError("public session history did not reach a completed assistant message")
    if len(tool_items) != 1 or result["tool_status"] != "completed":
        raise RuntimeError("public session history did not contain one completed read result")
    if result["call_id"] != "read-call-" + case_id:
        raise RuntimeError("public session history did not preserve the registered call ID")
    if result["provider_content"] != model_content:
        raise RuntimeError("the second public provider request did not receive the public read result")
    if len(case_requests) != 2:
        raise RuntimeError("expected exactly two public provider requests")
    if expected_model_content is not None:
        if model_content != expected_model_content:
            raise RuntimeError("Original public " + case_id + " model content did not match the accepted page")
        if "[Output truncated. Continue reading with offset:" in expected_model_content and not model_content.endswith(expected_model_content.rsplit("\n", 1)[-1]):
            raise RuntimeError("Original public " + case_id + " continuation marker did not match")
        if result["assistant_call_ids"].count("read-call-" + case_id) != 1 or "read-call-" + case_id not in result["second_request_tool_call_ids"]:
            raise RuntimeError("Original public " + case_id + " second provider request did not preserve both call IDs")
        if not result["assistant_contents"] or result["assistant_contents"][-1] != "FILE_DONE":
            raise RuntimeError("Original public " + case_id + " did not finish with FILE_DONE")
    return result


def expected_page_model_content(case_id):
    if case_id == "PAGE01":
        path, start, end = "cases/lines.txt", 1, 2000
        rows = ["L%04d" % number for number in range(start, end + 1)]
        next_offset = 2001
    elif case_id == "PAGE02":
        path, start, end = "cases/lines.txt", 2001, 2200
        rows = ["L%04d" % number for number in range(start, end + 1)]
        next_offset = None
    elif case_id == "PAGE03":
        path, start, end = "cases/wide.txt", 1, 170
        rows = ["x" * 300 for _ in range(start, end + 1)]
        next_offset = 171
    else:
        path, start, end = "cases/long.txt", 1, 1
        rows = ["q" * 2000 + "... (line truncated to 2000 chars)"]
        next_offset = None
    rendered = ["%d: %s" % (start + index, row) for index, row in enumerate(rows)]
    if next_offset is not None:
        rendered.append("[Output truncated. Continue reading with offset: %d]" % next_offset)
    return "Read file %s, lines %d-%d\n%s" % (path, start, end, "\n".join(rendered))


def register_invalid_utf8_read(server, provider, state, report):
    case_id = "ENC01"
    args = {"path": "cases/invalid.txt", "offset": 1, "limit": 10}
    state.active_case = case_id
    state.calls[case_id] = args
    messages = []
    result = {"arguments": args, "history_messages": messages, "provider_requests": [], "session_id": None}
    primary_failure = None
    try:
        location = urllib.parse.urlencode({"location[directory]": str(server["project"])})
        api(server["url"], server["password"], "GET", "/api/integration?" + location)
        session = api(server["url"], server["password"], "POST", "/api/session", {
            "agent": "rooth", "model": {"providerID": "rooth", "id": "local"},
            "location": {"directory": str(server["project"])},
            "permissions": [{"action": "*", "resource": "*", "effect": "allow"}],
        })["data"]
        session_id = session["id"]
        result["session_id"] = session_id
        api(server["url"], server["password"], "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {
            "text": "Read the requested file.", "resume": True,
        })
        route = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=100"
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            messages = api(server["url"], server["password"], "GET", route)["data"]
            result["history_messages"] = messages
            case_requests = [item for item in provider.requests if item["case_id"] == case_id]
            result["provider_requests"] = case_requests
            if any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages) and len(case_requests) >= 2:
                break
            time.sleep(0.1)
    except BaseException as error:
        primary_failure = error
        raise
    finally:
        messages = result["history_messages"]
        tool_items = [part for item in messages for part in item.get("content", []) if part.get("type") == "tool" and part.get("name") == "read"]
        tool = tool_items[0] if tool_items else {}
        model_content = "\n".join(part.get("text", "") for part in tool.get("state", {}).get("content", []) if part.get("type") == "text")
        case_requests = [item for item in provider.requests if item["case_id"] == case_id]
        second_messages = case_requests[1].get("messages", []) if len(case_requests) > 1 else []
        result.update({
            "call_id": tool.get("id"),
            "model_content": model_content,
            "tool_status": tool.get("state", {}).get("status"),
            "provider_content": provider.calls.get(case_id + "_content"),
            "provider_request_count": len(case_requests),
            "provider_requests": case_requests,
            "provider_second_messages": second_messages,
            "assistant_call_ids": [call.get("id") for item in second_messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])],
            "second_request_tool_call_ids": [item.get("tool_call_id") for item in second_messages if item.get("role") == "tool"],
            "assistant_contents": [part.get("text") for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "text"],
            "assistant_completed": any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages),
        })
        report["cases"][case_id] = result
        try:
            write_report(state.output_path, report)
        except Exception as error:
            if primary_failure is None:
                raise
            if hasattr(primary_failure, "add_note"):
                primary_failure.add_note("Original observation persistence failed: " + type(error).__name__)
    return result


def register_missing_read(server, provider, state, report):
    case_id = "MISS01"
    args = {"path": "cases/missing-da77f4975c0049df84df93372a80f2f9.txt"}
    state.active_case = case_id
    state.calls[case_id] = args
    location = urllib.parse.urlencode({"location[directory]": str(server["project"])})
    api(server["url"], server["password"], "GET", "/api/integration?" + location)
    session = api(server["url"], server["password"], "POST", "/api/session", {
        "agent": "rooth", "model": {"providerID": "rooth", "id": "local"},
        "location": {"directory": str(server["project"])},
        "permissions": [{"action": "*", "resource": "*", "effect": "allow"}],
    })["data"]
    session_id = session["id"]
    route = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?order=asc&limit=100"
    api(server["url"], server["password"], "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {"text": "Read the requested file.", "resume": True})
    deadline = time.monotonic() + 10
    messages = []
    while time.monotonic() < deadline:
        messages = api(server["url"], server["password"], "GET", route)["data"]
        if any(item.get("type") == "assistant" and item.get("finish") == "stop" for item in messages) and len([item for item in provider.requests if item["case_id"] == case_id]) >= 2:
            break
        time.sleep(0.1)
    tools = [part for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "tool" and part.get("name") == "read"]
    tool = tools[0] if tools else {}
    state_error = tool.get("state", {}).get("error", {})
    case_requests = [item for item in provider.requests if item.get("case_id") == case_id]
    second_request = case_requests[1] if len(case_requests) > 1 else {}
    second_messages = second_request.get("messages", [])
    error_message = state_error.get("message") if isinstance(state_error.get("message"), str) else ""
    projected = {"arguments": args, "call_id": tool.get("id"), "tool_status": tool.get("state", {}).get("status"),
                 "tool_error_message": {"length": len(error_message), "sha256": hashlib.sha256(error_message.encode("utf-8")).hexdigest()},
                 "assistant_contents": [part.get("text") for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "text"],
                 "second_request_tool_messages": [{"tool_call_id": item.get("tool_call_id"), "content_length": len(item.get("content", "")) if isinstance(item.get("content"), str) else 0, "content_sha256": hashlib.sha256(item.get("content", "").encode("utf-8") if isinstance(item.get("content"), str) else b"").hexdigest()} for item in second_messages if item.get("role") == "tool"],
                 "second_request_tool_calls": [call for item in second_messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])]}
    report["cases"][case_id] = projected
    write_report(state.output_path, report)
    expected_error = "File not found: " + args["path"]
    expected_model_error = json.dumps({"error": {"type": "tool.execution", "message": expected_error}, "content": []}, separators=(",", ":"))
    second_tool = next((item for item in second_messages if item.get("role") == "tool"), {})
    second_calls = [call for item in second_messages if item.get("role") == "assistant" for call in item.get("tool_calls", [])]
    if projected["tool_status"] != "error" or state_error.get("message") != expected_error:
        raise RuntimeError("Original public read error did not match the accepted missing-path contract")
    if projected["call_id"] != "read-call-" + case_id or second_tool.get("tool_call_id") != projected["call_id"] or second_tool.get("content") != expected_model_error:
        raise RuntimeError("Original provider continuation did not receive the registered missing read error")
    if not any(call.get("id") == projected["call_id"] for call in second_calls):
        raise RuntimeError("Original provider continuation did not preserve the missing read call ID")
    if projected["assistant_contents"][-1:] != ["FILE_DONE"]:
        raise RuntimeError("Original model did not complete the first missing-read request")
    api(server["url"], server["password"], "POST", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt", {"text": "Continue with the next check.", "resume": True})
    deadline = time.monotonic() + 10
    messages = []
    while time.monotonic() < deadline:
        messages = api(server["url"], server["password"], "GET", route)["data"]
        assistant_text = [part.get("text") for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "text"]
        if assistant_text and assistant_text[-1] == "NEXT_DONE" and len([item for item in provider.requests if item["case_id"] == case_id]) >= 3:
            break
        time.sleep(0.1)
    projected["assistant_contents_after_next"] = [part.get("text") for item in messages if item.get("type") == "assistant" for part in item.get("content", []) if part.get("type") == "text"]
    case_requests = [item for item in provider.requests if item.get("case_id") == case_id]
    third_request = case_requests[2] if len(case_requests) > 2 else {}
    projected["provider_request_count"] = len(case_requests)
    projected["third_request_roles"] = [item.get("role") for item in third_request.get("messages", [])]
    report["cases"][case_id] = projected
    write_report(state.output_path, report)
    if projected["assistant_contents_after_next"][-1:] != ["NEXT_DONE"] or projected["provider_request_count"] != 3:
        raise RuntimeError("Original fresh prompt did not complete with the third provider request")
    return projected


def write_report(path, report):
    pathlib.Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--missing-only", action="store_true")
    parser.add_argument("--invalid-utf8-only", action="store_true")
    parser.add_argument("--read-bounds-only", action="store_true")
    parser.add_argument("--ready-timeout", type=float)
    args = parser.parse_args()
    project = pathlib.Path(args.project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.output).resolve().parent.mkdir(parents=True, exist_ok=True)
    make_fixtures(project)
    if args.invalid_utf8_only:
        (project / "cases" / "invalid.txt").write_bytes(bytes((0x41, 0xFF, 0x42, 0x0A)))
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
        "startup": {"started_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "ready": False, "early_exit": False},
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
            "rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 4 if args.missing_only else 2},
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
    started_monotonic = time.monotonic()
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
        ready_timeout = args.ready_timeout if args.ready_timeout is not None else (60 if args.missing_only else 15)
        deadline = time.monotonic() + ready_timeout
        while time.monotonic() < deadline:
            try:
                candidate = ready.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if candidate is None:
                report["startup"].update({"elapsed_ms": round((time.monotonic() - started_monotonic) * 1000), "early_exit": True, "exit_code": process.poll()})
                write_report(args.output, report)
                raise RuntimeError("Original exited before announcing a loopback server address")
            if marker in candidate:
                line = candidate.strip()
                break
        report["startup"].update({"elapsed_ms": round((time.monotonic() - started_monotonic) * 1000), "ready": line is not None, "early_exit": process.poll() is not None and line is None, "exit_code": process.poll() if line is None else None})
        if line is None:
            write_report(args.output, report)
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
        if args.read_bounds_only:
            provider.output_path = args.output
            bounds = (
                ("PAGE01", {"path": "cases/lines.txt", "offset": 1, "limit": 3000}),
                ("PAGE02", {"path": "cases/lines.txt", "offset": 2001, "limit": 3000}),
                ("PAGE03", {"path": "cases/wide.txt", "offset": 1, "limit": 2000}),
                ("PAGE04", {"path": "cases/long.txt", "offset": 1, "limit": 10}),
            )
            for case_id, arguments in bounds:
                report["cases"][case_id] = register_read(
                    server, provider, provider, case_id, arguments,
                    expected_model_content=expected_page_model_content(case_id), report=report,
                )
                report["cases"][case_id].update({"fixture_before": before, "fixture_after": snapshot(project)})
                write_report(args.output, report)
            report["provider_requests_per_case"] = {case_id: len([item for item in provider.requests if item["case_id"] == case_id]) for case_id, _ in bounds}
            if provider.errors:
                raise RuntimeError("local provider public protocol check failed")
        elif args.invalid_utf8_only:
            provider.output_path = args.output
            report["cases"]["ENC01"] = register_invalid_utf8_read(server, provider, provider, report)
            report["cases"]["ENC01"].update({
                "fixture_before": before,
                "fixture_after": snapshot(project),
                "fixture_bytes_hex": (project / "cases" / "invalid.txt").read_bytes().hex(),
            })
            write_report(args.output, report)
            report["provider_requests_per_case"] = {"ENC01": len([item for item in provider.requests if item["case_id"] == "ENC01"])}
            observed = report["cases"]["ENC01"]
            expected_content = "Read file cases/invalid.txt, lines 1-1\n1: A�B"
            if observed["call_id"] != "read-call-ENC01" or observed["tool_status"] != "completed" or not observed["assistant_completed"]:
                raise RuntimeError("Original public invalid-UTF-8 read did not publish one completed read result")
            if observed["model_content"] != expected_content or observed["provider_content"] != expected_content or observed["provider_request_count"] != 2:
                raise RuntimeError("Original public invalid-UTF-8 read did not match its accepted model-visible result")
            if "read-call-ENC01" not in observed["assistant_call_ids"] or "read-call-ENC01" not in observed["second_request_tool_call_ids"]:
                raise RuntimeError("Original second provider request did not preserve the read call IDs")
            if not observed["assistant_contents"] or observed["assistant_contents"][-1] != "FILE_DONE":
                raise RuntimeError("Original model did not complete with the exact FILE_DONE response")
            if observed["fixture_before"] != observed["fixture_after"] or observed["fixture_bytes_hex"] != "41ff420a":
                raise RuntimeError("Original invalid-UTF-8 fixture changed during the public read")
            if provider.errors:
                raise RuntimeError("local provider public protocol check failed")
        elif args.missing_only:
            provider.output_path = args.output
            report["cases"]["MISS01"] = register_missing_read(server, provider, provider, report)
            write_report(args.output, report)
            report["provider_requests_per_case"] = {"MISS01": len([item for item in provider.requests if item["case_id"] == "MISS01"])}
            if provider.errors:
                raise RuntimeError("local provider public protocol check failed")
        else:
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
