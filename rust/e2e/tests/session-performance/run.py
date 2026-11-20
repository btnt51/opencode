#!/usr/bin/env python3
"""Bounded public-HTTP local session performance qualification runner."""

import argparse
import hashlib
import errno
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import platform
import queue
import statistics
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.parse
from pathlib import Path


class Failure(Exception):
    def __init__(self, step, detail):
        super().__init__(detail)
        self.step = step
        self.detail = detail


def auth_header():
    password = os.environ.get("OPENCODE_PASSWORD")
    if not password:
        fail("credentials", "OPENCODE_PASSWORD was not injected")
    return "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()


class Provider:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.first_write = {}
        self.server = None
        self.thread = None
        self.address = None

    def start(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def do_POST(self):
                if self.path != "/v1/chat/completions":
                    self.send_error(404)
                    return
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                except Exception:
                    self.send_error(400)
                    return
                sid = self.headers.get("x-opencode-session")
                def is_input(message):
                    content = message.get("content")
                    if content == "M061_FIXED_INPUT":
                        return True
                    return isinstance(content, list) and "".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text") == "M061_FIXED_INPUT"
                if not sid or not any(is_input(m) for m in body.get("messages", []) if isinstance(m, dict)):
                    self.send_error(400)
                    return
                with owner.lock:
                    owner.requests.append({"session": sid, "at": time.monotonic()})
                events = [
                    {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"role": "assistant", "content": "STREAM_FIRST "}, "finish_reason": None}]},
                    {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"content": "STREAM_LAST"}, "finish_reason": None}]},
                    {"id": "root-h", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}},
                ]
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    for event in events:
                        payload = ("data: " + json.dumps(event, separators=(",", ":")) + "\n\n").encode()
                        if event["choices"][0]["delta"].get("content") == "STREAM_FIRST ":
                            with owner.lock:
                                owner.first_write[sid] = time.monotonic()
                        self.wfile.write(payload)
                        self.wfile.flush()
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = self.server.server_address
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return "http://127.0.0.1:%d" % self.server.server_address[1]

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join(timeout=2)

    def is_closed(self):
        return bool(self.address and refused(*self.address))


def fail(step, detail):
    raise Failure(step, detail)


def http(url, method="GET", payload=None, timeout=20, headers=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", "Authorization": auth_header(), **(headers or {})})
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
        return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def json_call(base, path, method="GET", payload=None):
    status, raw = http(base + path, method, payload)
    if status < 200 or status >= 300:
        fail("http", "%s returned HTTP %d" % (path.split("?")[0], status))
    try:
        return json.loads(raw)
    except Exception:
        fail("http", "%s returned invalid JSON" % path.split("?")[0])


def activate(base, q, cwd):
    attempts = []
    for attempt in range(5):
        status, raw = http(base + "/api/integration?" + q, timeout=10)
        try:
            body = json.loads(raw)
        except Exception:
            fail("PF02-activation", "integration activation returned invalid JSON")
        attempts.append({"attempt": attempt + 1, "status": status, "code": body.get("code") if isinstance(body, dict) else None, "valid_location_envelope": status == 200 and isinstance(body, dict) and body.get("location", {}).get("directory") == cwd and isinstance(body.get("data"), list)})
        if status == 200:
            if not isinstance(body, dict) or body.get("location", {}).get("directory") != cwd or not isinstance(body.get("data"), list):
                fail("PF02-activation", "integration activation response omitted location/data envelope")
            return attempts
        if status != 503 or not isinstance(body, dict) or body.get("code") not in ("service_starting", "service_stopping"):
            fail("PF02-activation", "integration activation returned unexpected status or lifecycle code")
        if attempt < 4:
            time.sleep(0.2)
    fail("PF02-activation", "integration activation exhausted five attempts")


def percentile(values, p):
    ordered = sorted(values)
    return ordered[max(0, int((p * len(ordered) + 0.999999999)) - 1)]


def summary(values):
    return {"count": len(values), "min": min(values), "median": statistics.median(values), "p95_nearest_rank": percentile(values, 0.95), "max": max(values)}


def host_info():
    cpu = {}
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() in ("model name", "Hardware", "Processor"):
                    cpu.setdefault(key.strip(), value.strip())
    except OSError:
        pass
    try:
        mem = next(line.split(":", 1)[1].strip() for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemTotal:"))
    except (OSError, StopIteration):
        mem = None
    dt_model = None
    try:
        dt_model = Path("/sys/firmware/devicetree/base/model").read_bytes().rstrip(b"\0").decode("utf-8", "replace")
    except OSError:
        pass
    try:
        cpu["cpu0_midr_el1"] = Path("/sys/devices/system/cpu/cpu0/regs/identification/midr_el1").read_text().strip()
    except OSError:
        pass
    return {"kernel": platform.release(), "system": platform.platform(), "machine": platform.machine(), "logical_cpus": os.cpu_count(), "cpu_model": cpu, "device_tree_model": dt_model, "memory_total": mem, "conditions": "single-run local qualification; no external provider"}


def refused(host, port):
    try:
        connection = socket.create_connection((host, port), timeout=1)
    except OSError as error:
        return error.errno == errno.ECONNREFUSED
    connection.close()
    return False


def wait_until_idle(base, sid, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        status, _ = http(base + "/api/experimental/session/" + urllib.parse.quote(sid, safe="") + "/wait", "POST", {}, timeout=5)
        if status == 204:
            return time.monotonic()
        if status not in (200, 202):
            fail("wait", "session wait returned HTTP %d" % status)
        time.sleep(0.05)
    fail("wait", "session did not become idle within bound")


class EventFeed:
    def __init__(self, base):
        self.base = base
        self.events = []
        self.condition = threading.Condition()
        self.event_types = {}
        self.error = None
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.response = None

    def start(self):
        self.thread.start()
        if not self.ready.wait(10):
            fail("PF03-events", "public event stream did not report server.connected")

    def _read(self):
        request = urllib.request.Request(self.base + "/api/event", headers={"Authorization": auth_header(), "Accept": "text/event-stream"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                self.response = response
                event_name, data_lines = "", []
                while not self.stop.is_set():
                    line = response.readline()
                    if not line:
                        break
                    line = line.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith("event:"):
                        event_name = line[6:].strip()
                    elif line.startswith("data:"):
                        data_lines.append(line[5:].lstrip())
                    elif not line and data_lines:
                        try:
                            payload = json.loads("\n".join(data_lines))
                            event_type = payload.get("type")
                            data = payload.get("data")
                            if isinstance(event_type, str) and isinstance(data, dict):
                                with self.condition:
                                    self.events.append({"type": event_type, "data": data, "at": time.monotonic()})
                                    self.event_types[event_type] = self.event_types.get(event_type, 0) + 1
                                    self.condition.notify_all()
                                if event_type == "server.connected":
                                    self.ready.set()
                        except Exception:
                            pass
                        event_name, data_lines = "", []
        except Exception as error:
            self.error = type(error).__name__

    def close(self):
        self.stop.set()
        if self.response:
            self.response.close()
        self.thread.join(timeout=3)

    def has_delta(self, session_ids):
        return any(e["type"] == "session.text.delta" and e["data"].get("sessionID") in session_ids and isinstance(e["data"].get("delta"), str) and e["data"].get("delta") for e in self.events)

    def first_delta_time(self, sid):
        return next((e["at"] for e in self.events if e["type"] == "session.text.delta" and e["data"].get("sessionID") == sid and isinstance(e["data"].get("delta"), str) and e["data"].get("delta")), None)

    def wait_for_delta(self, sid, timeout=5):
        end = time.monotonic() + timeout
        with self.condition:
            while True:
                found = self.first_delta_time(sid)
                if found is not None:
                    return found
                remaining = end - time.monotonic()
                if remaining <= 0:
                    return None
                self.condition.wait(remaining)

    def sanitized_summary(self, session_ids):
        with self.condition:
            return {"event_type_counts": dict(self.event_types), "stream_error_class": self.error, "matching_session_event_types": sorted({event["type"] for event in self.events if event["data"].get("sessionID") in session_ids})}


def session_create(base, cwd):
    result = json_call(base, "/api/session", "POST", {"agent": "rooth", "model": {"providerID": "rooth", "id": "local"}, "location": {"directory": cwd}, "title": "M061"})
    sid = result.get("data", {}).get("id")
    if not isinstance(sid, str) or not sid:
        fail("session-create", "session response omitted data.id")
    return sid


def one_prompt(base, provider, feed, cwd, sid, timed, barrier=None):
    if barrier:
        barrier.wait(timeout=10)
    admitted = time.monotonic()
    status, _ = http(base + "/api/session/" + urllib.parse.quote(sid, safe="") + "/prompt", "POST", {"text": "M061_FIXED_INPUT"}, timeout=20)
    post_response = time.monotonic()
    if status < 200 or status >= 300:
        fail("prompt-admission", "prompt returned HTTP %d" % status)
    idle = wait_until_idle(base, sid)
    with provider.lock:
        first = provider.first_write.get(sid)
        requests = [item for item in provider.requests if item["session"] == sid]
    if first is None:
        fail("provider-stream", "no provider first-write observed for session")
    delta = feed.wait_for_delta(sid)
    if delta is None:
        fail("PF03-events", "no matching public session.text.delta observed within 5 seconds; %s" % json.dumps(feed.sanitized_summary({sid}), sort_keys=True))
    return {"admission_monotonic": admitted, "prompt_post_response_monotonic": post_response, "provider_first_write_monotonic": first, "first_delta_monotonic": delta, "idle_monotonic": idle, "prompt_admission_latency_seconds": post_response - admitted, "admission_to_first_delta_seconds": delta - admitted, "admission_to_idle_seconds": idle - admitted, "provider_first_write_to_first_delta_seconds": delta - first, "provider_request_count": len(requests)}


def validate_state(base, sid):
    quoted = urllib.parse.quote(sid, safe="")
    messages = json_call(base, "/api/session/%s/message?order=asc&limit=20" % quoted).get("data")
    if not isinstance(messages, list):
        fail("durable-state", "message response omitted data array")
    users = [m for m in messages if m.get("type") == "user" and m.get("text") == "M061_FIXED_INPUT"]
    assistants = [m for m in messages if m.get("type") == "assistant" and m.get("finish") == "stop" and isinstance(m.get("time", {}).get("completed"), (int, float)) and "".join(part.get("text", "") for part in m.get("content", []) if part.get("type") == "text") == "STREAM_FIRST STREAM_LAST"]
    if len(users) != 1 or len(assistants) != 1:
        fail("durable-state", "expected exactly one fixed user input and completed assistant response")
    assistant = assistants[0]
    model = assistant.get("model", {})
    if assistant.get("agent") != "rooth" or not model_ref(model):
        fail("durable-state", "assistant agent/model identity differed from contract")
    if "error" in assistant:
        fail("durable-state", "assistant message reported an error")
    inbox = json_call(base, "/api/session/%s/inbox" % quoted).get("data")
    if inbox != []:
        fail("durable-state", "session inbox was not empty")
    session = json_call(base, "/api/session/%s" % quoted).get("data", {})
    model = session.get("model", {})
    if session.get("id") != sid or session.get("location", {}).get("directory") is None or session.get("agent") != "rooth" or not model_ref(model):
        fail("durable-state", "session identity/location/agent/model differed from contract")


def model_ref(model):
    return isinstance(model, dict) and model.get("providerID") == "rooth" and model.get("id") == "local" and ("variant" not in model or isinstance(model["variant"], str))


def run(args):
    out = {"result": "failed", "requirements": {"PF01": "pending", "PF02": "pending", "PF03": "pending", "PF04": "pending", "PF05": "syntax-only"}, "host": host_info()}
    provider = Provider()
    process = None
    feed = None
    base = None
    try:
        binding = json.loads(Path(args.binding).read_text())
        binary = Path(args.binary).resolve()
        expected = binding["binary"]
        data = binary.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if len(data) != expected["bytes"] or digest != expected["sha256"]:
            fail("PF01-binary", "bound executable byte count or SHA-256 mismatch")
        out["requirements"]["PF01"] = "binary verified"
        root = Path(args.owned_root).resolve()
        workspace = root / "workspace"
        config = root / "config"
        workspace.mkdir(parents=True, exist_ok=True)
        config.mkdir(parents=True, exist_ok=True)
        provider_url = provider.start()
        fixture = {"model": "rooth/local", "default_agent": "rooth", "compaction": {"auto": False}, "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1}, "title": {"disabled": True}}, "providers": {"rooth": {"package": "@opencode/ai/providers/openai-compatible", "settings": {"apiKey": "synthetic-rooth-key", "baseURL": provider_url + "/v1", "transport": "http"}, "models": {"local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}}}}}
        (config / "opencode.json").write_text(json.dumps(fixture))
        if not os.environ.get("OPENCODE_PASSWORD"):
            fail("credentials", "OPENCODE_PASSWORD was not injected")
        env = dict(os.environ, OPENCODE_CONFIG_DIR=str(config))
        process = subprocess.Popen([str(binary), "serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        ready_queue = queue.Queue()

        def read_readiness():
            found = False
            for line in process.stdout:
                if found:
                    continue
                try:
                    candidate = json.loads(line)
                    if isinstance(candidate, dict) and isinstance(candidate.get("url"), str):
                        ready_queue.put(candidate)
                        found = True
                except Exception:
                    continue

        reader = threading.Thread(target=read_readiness, daemon=True)
        reader.start()
        try:
            ready = ready_queue.get(timeout=30)
        except queue.Empty:
            if process.poll() is not None:
                fail("PF01-readiness", "server exited before readiness")
            fail("PF01-readiness", "server readiness URL not observed within bound")
        parsed = urllib.parse.urlparse(ready["url"])
        if parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
            fail("PF01-readiness", "server readiness URL was not loopback")
        base = ready["url"].rstrip("/")
        info = json_call(base, "/api/info")
        if info.get("version") != binding["version"]:
            fail("PF01-version", "server version differed from binding")
        out["server"] = {"url": base, "version": info.get("version"), "pid": info.get("pid")}
        out["requirements"]["PF01"] = "passed"
        feed = EventFeed(base)
        feed.start()
        cwd = str(workspace)
        q = urllib.parse.urlencode({"location[directory]": cwd})
        out["activation_attempts"] = activate(base, q, cwd)
        agents = json_call(base, "/api/agent?" + q).get("data", [])
        models = json_call(base, "/api/model?" + q).get("data", [])
        if not any(a.get("id") == "rooth" and a.get("mode") == "primary" and a.get("hidden") is False and a.get("steps") == 1 and model_ref(a.get("model")) for a in agents):
            fail("PF02-catalog", "required public agent absent")
        if any(a.get("id") == "title" for a in agents):
            fail("PF02-catalog", "disabled title agent appeared in inventory")
        if not any(m.get("id") == "local" and m.get("modelID") == "local" and m.get("providerID") == "rooth" and m.get("enabled") is True and isinstance(m.get("capabilities"), dict) and m["capabilities"].get("tools") is False and m["capabilities"].get("input") == ["text"] and m["capabilities"].get("output") == ["text"] for m in models):
            fail("PF02-catalog", "required public model absent")
        if provider.requests:
            fail("PF02-provider", "provider called during catalog preflight")
        out["requirements"]["PF02"] = "passed"
        serial = []
        for index in range(2 + 10):
            sid = session_create(base, cwd)
            sample = one_prompt(base, provider, feed, cwd, sid, index >= 2)
            validate_state(base, sid)
            sample["session_id"] = sid
            sample["excluded_warmup"] = index < 2
            serial.append(sample)
        serial_measured = [s for s in serial if not s["excluded_warmup"]]
        out["serial"] = {"warmups": serial[:2], "samples": serial_measured, "prompt_admission_latency_seconds": summary([s["prompt_admission_latency_seconds"] for s in serial_measured]), "admission_to_first_delta_seconds": summary([s["admission_to_first_delta_seconds"] for s in serial_measured]), "admission_to_idle_seconds": summary([s["admission_to_idle_seconds"] for s in serial_measured]), "provider_first_write_to_first_delta_seconds": summary([s["provider_first_write_to_first_delta_seconds"] for s in serial_measured])}
        batches = []
        for index in range(1 + 5):
            ids = [session_create(base, cwd) for _ in range(4)]
            failures = []
            threads = []
            results = [None] * 4
            starts = []

            def mark_start():
                starts.append(time.monotonic())

            barrier = threading.Barrier(4, action=mark_start)

            def do(index_in_batch, session_id):
                try:
                    results[index_in_batch] = one_prompt(base, provider, feed, cwd, session_id, index > 0, barrier)
                    validate_state(base, session_id)
                except Failure as error:
                    failures.append(error)

            for n, sid in enumerate(ids):
                thread = threading.Thread(target=do, args=(n, sid))
                threads.append(thread)
                thread.start()
            for thread in threads:
                thread.join(timeout=80)
            if any(thread.is_alive() for thread in threads):
                fail("PF03-batch", "batch worker exceeded bound")
            if failures:
                raise failures[0]
            finish = max(result["idle_monotonic"] for result in results)
            start = starts[0]
            with provider.lock:
                counts = {sid: sum(1 for item in provider.requests if item["session"] == sid) for sid in ids}
            if any(count != 1 for count in counts.values()):
                fail("PF04-provider-count", "a session did not make exactly one provider request")
            batches.append({"session_ids": ids, "excluded_warmup": index == 0, "started_monotonic": start, "finished_monotonic": finish, "elapsed_seconds": finish - start, "throughput_sessions_per_second": 4 / (finish - start), "sessions": results})
        batch_samples = [sample for batch in batches[1:] for sample in batch["sessions"]]
        out["batches"] = {"warmup": batches[0], "samples": batches[1:], "elapsed_seconds": summary([b["elapsed_seconds"] for b in batches[1:]]), "throughput_sessions_per_second": summary([b["throughput_sessions_per_second"] for b in batches[1:]]), "per_session_prompt_admission_latency_seconds": summary([s["prompt_admission_latency_seconds"] for s in batch_samples]), "per_session_admission_to_first_delta_seconds": summary([s["admission_to_first_delta_seconds"] for s in batch_samples]), "per_session_admission_to_idle_seconds": summary([s["admission_to_idle_seconds"] for s in batch_samples]), "per_session_provider_first_write_to_first_delta_seconds": summary([s["provider_first_write_to_first_delta_seconds"] for s in batch_samples])}
        with provider.lock:
            reqs = list(provider.requests)
        feed.close()
        if not feed.has_delta({s["session_id"] for s in serial} | {sid for batch in batches for sid in batch["session_ids"]}):
            fail("PF03-events", "no public session.text.delta with nonempty delta was observed")
        out["provider"] = {"request_count": len(reqs), "requests_by_session": {sid: sum(1 for item in reqs if item["session"] == sid) for sid in sorted({item["session"] for item in reqs})}}
        expected_count = 12 + 24
        if len(reqs) != expected_count or any(count != 1 for count in out["provider"]["requests_by_session"].values()):
            fail("PF04-provider-count", "total or per-session provider request count differed from qualification plan")
        out["requirements"]["PF03"] = "passed"
        out["requirements"]["PF04"] = "passed"
        out["result"] = "passed"
    except Failure as error:
        out["failure"] = {"step": error.step, "detail": error.detail}
    except Exception as error:
        out["failure"] = {"step": "runner", "detail": type(error).__name__}
    finally:
        if feed is not None:
            feed.close()
        provider.close()
        cleanup_errors = []
        if process is not None:
            try:
                process.stdin and process.stdin.close()
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                cleanup_errors.append("server did not exit within 15 seconds after stdin EOF")
            else:
                if process.returncode != 0:
                    cleanup_errors.append("server did not exit with status 0 after stdin EOF")
                out["cleanup"] = {"exit_code": process.returncode, "method": "stdin EOF", "reaped": process.poll() is not None}
        if base:
            server_address = urllib.parse.urlparse(base)
            if not refused(server_address.hostname, server_address.port):
                cleanup_errors.append("backend listener still accepted connections after shutdown")
        if provider.address and not provider.is_closed():
            cleanup_errors.append("provider listener still accepted connections after shutdown")
        if feed is not None and feed.thread.is_alive():
            cleanup_errors.append("public event stream reader did not end")
        if cleanup_errors:
            out["result"] = "failed"
            out["cleanup_errors"] = cleanup_errors
            if "failure" not in out:
                out["failure"] = {"step": "cleanup", "detail": "required natural shutdown checks failed"}
        Path(args.owned_root, "result.json").write_text(json.dumps(out, indent=2) + "\n")
    return 0 if out["result"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True)
    parser.add_argument("--binary", required=True)
    parser.add_argument("--owned-root", required=True)
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
