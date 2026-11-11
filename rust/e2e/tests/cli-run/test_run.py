"""Public reference tests for the deterministic `opencode run` contract."""

import base64
import datetime
import hashlib
import http.server
import json
import os
import signal
import socket
import subprocess
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


class Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address):
        super().__init__(address, ProviderHandler)
        self.requests = []
        self.lock = threading.Lock()
        self.first_flushed = threading.Event()
        self.release = threading.Event()
        self.release.set()
        self.hold_state = {}
        self.hold_lock = threading.Lock()
        self.active_handlers = 0
        self.handler_lock = threading.Lock()
        self.handler_sequence = 0
        self.handler_records = {}

    def start_handler(self, case):
        with self.handler_lock:
            self.handler_sequence += 1
            handler_id = "%s:%s" % (self.handler_sequence, case)
            self.active_handlers += 1
            self.handler_records[handler_id] = {"handler_id": handler_id, "case": case, "handler_thread": threading.current_thread(), "handler_started_monotonic": time.monotonic(), "handler_body_finished": False, "handler_completed": False, "response_status": None, "release_event_received": False, "wait_timed_out": False, "response_write_error": False, "exception_type": None, "exception_text": None}
        return handler_id

    def note_handler_error(self, handler_id, error):
        with self.handler_lock:
            handler = self.handler_records[handler_id]
            handler["exception_type"] = type(error).__name__
            handler["exception_text"] = str(error)
            handler["response_write_error"] = handler["response_status"] is not None and isinstance(error, OSError)

    def complete_handler(self, handler_id):
        with self.handler_lock:
            handler = self.handler_records[handler_id]
            handler["handler_body_finished"] = True
            handler["handler_body_finished_monotonic"] = time.monotonic()
            self.active_handlers -= 1
        self.record_callback()


def _partial_bytes(error):
    value = getattr(error, "partial", b"")
    if not value and hasattr(error, "reason"):
        value = getattr(error.reason, "partial", b"")
    if isinstance(value, bytes):
        return value
    if isinstance(value, bytearray):
        return bytes(value)
    if isinstance(value, str):
        return value.encode()
    return b""


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def handle_error(self, _request, _client_address):
        return

    def _unexpected_route(self):
        case = self.server.current_case
        handler_id = self.server.start_handler(case)
        summary = {"case": case, "method": self.command, "path": self.path, "body_sha256": hashlib.sha256(b"").hexdigest(), "body_length": 0}
        with self.server.lock:
            self.server.requests.append((summary, b""))
        try:
            self.server.record_callback()
            with self.server.handler_lock:
                self.server.handler_records[handler_id]["response_status"] = 404
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
        except BaseException as error:
            self.server.note_handler_error(handler_id, error)
            self.server.record_callback()
            raise
        finally:
            self.server.complete_handler(handler_id)

    def do_GET(self):
        self._unexpected_route()

    def do_PUT(self):
        self._unexpected_route()

    def do_PATCH(self):
        self._unexpected_route()

    def do_DELETE(self):
        self._unexpected_route()

    def do_HEAD(self):
        self._unexpected_route()

    def do_OPTIONS(self):
        self._unexpected_route()

    def do_TRACE(self):
        self._unexpected_route()

    def do_CONNECT(self):
        self._unexpected_route()

    def do_POST(self):
        case = self.server.current_case
        handler_id = self.server.start_handler(case)
        try:
            self._do_post(case, handler_id)
        except BaseException as error:
            self.server.note_handler_error(handler_id, error)
            self.server.record_callback()
            raise
        finally:
            self.server.complete_handler(handler_id)

    def _do_post(self, case, handler_id):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        summary = {
            "case": case,
            "method": self.command,
            "path": self.path,
            "body_sha256": hashlib.sha256(body).hexdigest(),
            "body_length": len(body),
        }
        with self.server.lock:
            self.server.requests.append((summary, body))
        self.server.record_callback()
        if self.path != "/v1/chat/completions":
            with self.server.handler_lock:
                self.server.handler_records[handler_id]["response_status"] = 404
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return
        if case == "FAILURE":
            payload = json.dumps({"error": {"message": "RUN_PROVIDER_FAILURE", "type": "invalid_request_error", "code": "invalid_request_error"}}).encode()
            with self.server.handler_lock:
                self.server.handler_records[handler_id]["response_status"] = 400
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)
            self.close_connection = True
            return
        index = {"PLAIN": "RUN_PLAIN", "JSON": "RUN_JSON", "CONTINUE": "RUN_CONTINUE", "FORK": "RUN_FORK", "FILE": "RUN_FILE", "INTERRUPT": "RUN_INTERRUPT"}[case]
        first = {"id": "run-reference", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"role": "assistant", "content": index + "_FIRST "}, "finish_reason": None}]}
        last = {"id": "run-reference", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {"content": index + "_LAST"}, "finish_reason": None}]}
        finish = {"id": "run-reference", "object": "chat.completion.chunk", "created": 1, "model": "local", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}}
        with self.server.handler_lock:
            self.server.handler_records[handler_id]["response_status"] = 200
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(("data: " + json.dumps(first) + "\n\n").encode())
        self.wfile.flush()
        self.server.first_flushed.set()
        if case == "INTERRUPT":
            with self.server.hold_lock:
                self.server.hold_state[case] = {"handler_id": handler_id, "first_flushed": True, "waiting_for_release": True}
            released = self.server.release.wait(60)
            with self.server.hold_lock:
                self.server.hold_state[case] = {"handler_id": handler_id, "first_flushed": True, "waiting_for_release": False, "released": released, "release_event_received": released, "wait_timed_out": not released, "handler_done": False}
            with self.server.handler_lock:
                self.server.handler_records[handler_id]["release_event_received"] = released
                self.server.handler_records[handler_id]["wait_timed_out"] = not released
            self.close_connection = True
            return
        if case == "JSON":
            with self.server.hold_lock:
                self.server.hold_state[case] = {"handler_id": handler_id, "first_flushed": True, "waiting_for_release": True}
            released = self.server.release.wait(60)
            with self.server.hold_lock:
                self.server.hold_state[case] = {"handler_id": handler_id, "first_flushed": True, "waiting_for_release": False, "released": released, "release_event_received": released, "wait_timed_out": not released, "handler_done": False}
            with self.server.handler_lock:
                self.server.handler_records[handler_id]["release_event_received"] = released
                self.server.handler_records[handler_id]["wait_timed_out"] = not released
        for event in (last, finish):
            self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        self.close_connection = True


class TestRun(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(self._cleanup_inner)
        self.inner.setUp()
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.inner.evidence["run"] = {"cases": [], "http": [], "provider_requests": [], "service": [], "preflight": []}
        self.inner.evidence_path = self.inner.artifact_dir / "run-public-evidence.json"
        self.evidence = self.inner.evidence["run"]
        self.evidence["disclosed_sequence_counterexamples"] = [
            {"case": "JSON", "actual_types": ["step_start", "text"], "functional_verdict": "FAIL", "provenance": "tester_brief_v1.0.7"},
            {"case": "FILE", "actual_types": ["text"], "functional_verdict": "FAIL", "provenance": "tester_brief_v1.0.7"},
        ]
        self.http_private_records = []
        http_private_path = self.inner.artifact_dir / "run-http-responses-private.json"
        http_private_path.write_text("[]")
        self.evidence["http_private_file"] = http_private_path.name
        self.evidence["http_private_sha256"] = hashlib.sha256(http_private_path.read_bytes()).hexdigest()
        self.command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self._save()
        self._run_preflights()
        self.provider = Provider(("127.0.0.1", 0))
        self.provider.record_callback = self._record_provider
        self.provider.current_case = "PLAIN"
        self._record_provider()
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.addCleanup(self._cleanup_provider)
        self.provider_url = "http://127.0.0.1:%s" % self.provider.server_address[1]
        self.config_path = Path(self.inner.environment["OPENCODE_CONFIG_DIR"]) / "opencode.json"
        self.global_config = self.config_path.read_bytes() if self.config_path.exists() else None
        self.bootstrap_config = self.inner.bootstrap / "opencode.json"
        self.bootstrap_bytes = self.bootstrap_config.read_bytes() if self.bootstrap_config.exists() else None
        self.addCleanup(self._restore_config)
        self._save_private_config()
        self._write_config()
        self.runtime_config_bytes = self.config_path.read_bytes()
        self._save_private_config(self.runtime_config_bytes)
        self._start_service()
        self._activate_and_preflight()
        self.info_before = self._json("GET", "/api/info")
        self._assert_server_info(self.info_before)
        self.evidence["server_identity_before"] = {key: self.info_before[key] for key in ("pid", "version", "urls")}
        self._save()

    def _cleanup_inner(self):
        self.assertTrue(self.inner.doCleanups())

    def _save(self):
        self.inner._save_evidence()

    def _run_preflights(self):
        preflight_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        preflight = self.inner._run(preflight_argv, self.inner.bootstrap, timeout=90)
        preflight["argv"] = preflight_argv
        preflight["cwd"] = str(Path(self.inner.bootstrap).resolve())
        self.evidence["preflight"].append({"kind": "source_service_status", **preflight})
        self._assert_process_lifecycle(preflight)
        self.assertEqual((preflight["exit"], preflight["stdout"], preflight["stderr"]), (0, "stopped\n", ""))
        version_argv = self.command + ["--version"]
        version = self.inner._run(version_argv, self.inner.bootstrap, timeout=60)
        version["argv"] = version_argv
        version["cwd"] = str(Path(self.inner.bootstrap).resolve())
        self.evidence["preflight"].append({"kind": "cli_version", **version})
        self._assert_process_lifecycle(version)
        self.assertEqual((version["exit"], version["stdout"], version["stderr"]), (0, "opencode vlocal\n", ""))
        self._save()

    def _save_private_config(self, runtime_config_bytes=None):
        private_path = self.inner.artifact_dir / "run-config-private.json"
        private_path.write_text(json.dumps({
            "global_before_base64": None if self.global_config is None else base64.b64encode(self.global_config).decode(),
            "bootstrap_before_base64": None if self.bootstrap_bytes is None else base64.b64encode(self.bootstrap_bytes).decode(),
            "runtime_config_base64": None if runtime_config_bytes is None else base64.b64encode(runtime_config_bytes).decode(),
        }, indent=2))
        self.evidence["global_config_before_sha256"] = None if self.global_config is None else hashlib.sha256(self.global_config).hexdigest()
        self.evidence["bootstrap_config_before_sha256"] = None if self.bootstrap_bytes is None else hashlib.sha256(self.bootstrap_bytes).hexdigest()
        self.evidence["runtime_config_sha256"] = None if runtime_config_bytes is None else hashlib.sha256(runtime_config_bytes).hexdigest()
        self.evidence["config_private_file"] = private_path.name
        self.evidence["config_private_sha256"] = hashlib.sha256(private_path.read_bytes()).hexdigest()
        self._save()

    def _url(self, path):
        return self.service_url.rstrip("/") + path

    def _http(self, method, path, body=None, timeout=10):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self._url(path), data=data, method=method)
        request.add_header("Authorization", "Basic " + base64.b64encode(b"opencode:mcp-list-test-password").decode())
        if data is not None:
            request.add_header("Content-Type", "application/json")
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                try:
                    raw = response.read()
                    record = {"method": method, "path": path, "status": response.status, "body": raw.decode("utf-8", "replace"), "body_base64": base64.b64encode(raw).decode(), "elapsed_seconds": time.monotonic() - started}
                except Exception as error:
                    partial = _partial_bytes(error)
                    record = {"method": method, "path": path, "status": response.status, "body": partial.decode("utf-8", "replace"), "body_base64": base64.b64encode(partial).decode(), "read_error": str(error), "read_error_type": type(error).__name__, "elapsed_seconds": time.monotonic() - started}
                    self._record_http(record)
                    raise
        except urllib.error.HTTPError as error:
            try:
                raw = error.read()
                record = {"method": method, "path": path, "status": error.code, "body": raw.decode("utf-8", "replace"), "body_base64": base64.b64encode(raw).decode(), "elapsed_seconds": time.monotonic() - started}
            except Exception as read_error:
                partial = _partial_bytes(read_error)
                record = {"method": method, "path": path, "status": error.code, "body": partial.decode("utf-8", "replace"), "body_base64": base64.b64encode(partial).decode(), "read_error": str(read_error), "read_error_type": type(read_error).__name__, "elapsed_seconds": time.monotonic() - started}
                self._record_http(record)
                raise
        except urllib.error.URLError as error:
            partial = _partial_bytes(error.reason)
            record = {"method": method, "path": path, "status": None, "body": partial.decode("utf-8", "replace"), "body_base64": base64.b64encode(partial).decode(), "transport_error": str(error.reason), "transport_error_type": type(error.reason).__name__, "elapsed_seconds": time.monotonic() - started}
            self._record_http(record)
            raise
        except Exception as error:
            partial = _partial_bytes(error)
            record = {"method": method, "path": path, "status": None, "body": partial.decode("utf-8", "replace"), "body_base64": base64.b64encode(partial).decode(), "transport_error": str(error), "transport_error_type": type(error).__name__, "elapsed_seconds": time.monotonic() - started}
            self._record_http(record)
            raise
        self._record_http(record)
        return record

    def _record_http(self, record):
        self.http_private_records.append(record)
        private_path = self.inner.artifact_dir / "run-http-responses-private.json"
        private_path.write_text(json.dumps(self.http_private_records, indent=2))
        summary = {key: record[key] for key in ("method", "path", "status", "elapsed_seconds") if key in record}
        body_bytes = base64.b64decode(record.get("body_base64", ""))
        summary["body_length"] = len(body_bytes)
        summary["body_sha256"] = hashlib.sha256(body_bytes).hexdigest()
        if "read_error" in record:
            summary["read_error_type"] = record["read_error_type"]
        if "transport_error" in record:
            summary["transport_error_type"] = record["transport_error_type"]
        self.evidence["http"].append(summary)
        self.evidence["http_private_file"] = private_path.name
        self.evidence["http_private_sha256"] = hashlib.sha256(private_path.read_bytes()).hexdigest()
        self._save()

    def _json(self, method, path, body=None, timeout=10):
        record = self._http(method, path, body, timeout=timeout)
        self.assertEqual(record["status"], 200, {"method": method, "path": path, "status": record["status"]})
        return json.loads(record["body"])

    def _start_service(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        self.service_port = port
        try:
            for args in (["set", "hostname", "127.0.0.1"], ["set", "port", str(port)], ["set", "password", "mcp-list-test-password"]):
                record = self.inner._service_command(args, timeout=90)
                public_args = ["set", "password", "<synthetic>"] if args[1] == "password" else args
                self.evidence["service"].append({"args": public_args, **record})
                self._assert_process_lifecycle(record)
                self.assertEqual(record["exit"], 0, record)
                self._save()
        finally:
            sock.close()
        self.inner.service_maybe_started = True
        started = self.inner._service_command(["start"], timeout=90)
        self.evidence["service"].append({"args": ["start"], **started})
        self._save()
        self._assert_process_lifecycle(started)
        self.assertEqual(started["exit"], 0, started)
        status = self.inner._service_status()
        self.evidence["service"].append({"args": ["status"], **status})
        self._save()
        self._assert_process_lifecycle(status)
        self.assertEqual(status["exit"], 0, status)
        self.assertEqual(status["stderr"], "")
        self.service_url = "http://127.0.0.1:%s" % self.service_port
        self.assertEqual(status["stdout"], self.service_url + "\n")

    def _write_config(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps({
            "model": "rooth/local", "default_agent": "rooth", "compaction": {"auto": False},
            "agents": {"rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1}, "title": {"disabled": True}},
            "providers": {"rooth": {"package": "@opencode/ai/providers/openai-compatible", "settings": {"apiKey": "synthetic-rooth-key", "baseURL": self.provider_url + "/v1", "transport": "http"}, "models": {"local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}}}},
        }))

    def _activate_and_preflight(self):
        cwd = str(self.inner.bootstrap.resolve())
        query = urllib.parse.urlencode({"location[directory]": cwd})
        integration = None
        for attempt in range(5):
            response = self._http("GET", "/api/integration?" + query)
            if response["status"] == 200:
                integration = json.loads(response["body"])
                break
            self.assertEqual(response["status"], 503, {"method": "GET", "path": "/api/integration?" + query, "status": response["status"]})
            lifecycle = json.loads(response["body"])
            self.assertIsInstance(lifecycle, dict)
            self.assertIn(lifecycle.get("code"), ("service_starting", "service_stopping"))
            if attempt < 4:
                time.sleep(0.2)
        self.assertIsNotNone(integration, "Location activation did not return a complete 200 response after five bounded attempts")
        self.assertEqual(integration["location"]["directory"], cwd)
        plugins = self._json("GET", "/api/plugin?" + query)
        self.assertEqual(plugins["location"]["directory"], cwd)
        for plugin_id in ("opencode.config.agent", "opencode.config.provider"):
            matches = [item for item in plugins["data"] if item["id"] == plugin_id]
            self.assertTrue(matches)
            self.assertTrue(all(item["state"]["status"] == "active" for item in matches))
        self.assertFalse(any(item["state"]["status"] == "failed" for item in plugins["data"]))
        for endpoint, required in (("agent", {"id": "rooth", "mode": "primary", "hidden": False, "steps": 1, "model": {"providerID": "rooth", "id": "local"}}), ("model", {"id": "local", "modelID": "local", "providerID": "rooth", "enabled": True, "capabilities": {"tools": False, "input": ["text"], "output": ["text"]}})):
            result = self._json("GET", "/api/" + endpoint + "?" + query)
            self.assertEqual(result["location"]["directory"], cwd)
            matching = [item for item in result["data"] if self._contains_fields(item, required)]
            self.assertTrue(matching)
            self._assert_model_identity(matching[0]["model"] if endpoint == "agent" else matching[0])
            if endpoint == "agent":
                self.assertNotIn("title", [item["id"] for item in result["data"]])
        self.assertEqual(self.provider.requests, [])

    def _contains_fields(self, value, required):
        return all(self._contains_fields(value.get(key), expected) if isinstance(expected, dict) else value.get(key) == expected for key, expected in required.items())

    def _run(self, case, args, cwd=None, input_text=None):
        self.provider.current_case = case
        argv = self.command + ["run", "--model", "rooth/local", "--agent", "rooth"] + args
        command_cwd = cwd or self.inner.bootstrap
        record = self.inner._run(argv, command_cwd, timeout=60, input_text=input_text)
        record["argv"] = argv
        record["cwd"] = str(Path(command_cwd).resolve())
        record["case"] = case
        self.evidence["cases"].append(record)
        self._save()
        self._assert_process_lifecycle(record)
        return record

    def _assert_process_lifecycle(self, record):
        self.assertTrue(record["process_started"])
        self.assertTrue(record["reaped"])
        self.assertFalse(record["timed_out"])

    def _session_list(self):
        query = urllib.parse.urlencode({"directory": str(self.inner.bootstrap.resolve()), "order": "desc", "limit": 20})
        return self._json("GET", "/api/session?" + query)["data"]

    def _detail(self, session_id):
        return self._json("GET", "/api/session/" + urllib.parse.quote(session_id, safe=""))["data"]

    def _messages(self, session_id):
        query = urllib.parse.urlencode({"order": "asc", "limit": 200})
        return self._json("GET", "/api/session/" + urllib.parse.quote(session_id, safe="") + "/message?" + query)["data"]

    def _active(self, timeout=10):
        return self._json("GET", "/api/session/active", timeout=timeout)["data"]

    def _inbox(self, session_id, timeout=10):
        return self._json("GET", "/api/session/" + session_id + "/inbox", timeout=timeout)["data"]

    def _assert_jsonl_shape(self, record, expected_text, session_id=None):
        lines = record["stdout"].splitlines()
        events = []
        try:
            for line in lines:
                if line:
                    events.append(json.loads(line))
        except json.JSONDecodeError:
            kinds = [event.get("type") for event in events]
            self.evidence.setdefault("functional_verdicts", []).append({"case": record["case"], "verdict": "FAIL", "missing_events": [kind for kind in ("step_start", "text", "step_finish") if kind not in kinds], "actual_types": kinds, "sequence_valid": False, "parse_error": True})
            self._save()
            self.fail("JSONL output contained an invalid JSON line")
        kinds = [event.get("type") for event in events]
        allowed_sequences = (["step_start", "text", "step_finish"], ["step_start", "text"], ["text"])
        framing_valid = record["stdout"].endswith("\n") and "" not in lines
        sequence_valid = kinds in allowed_sequences and framing_valid
        missing_events = [kind for kind in ("step_start", "text", "step_finish") if kind not in kinds]
        functional = sequence_valid and kinds == ["step_start", "text", "step_finish"]
        verdict = {"case": record["case"], "verdict": "PASS" if functional else "FAIL", "missing_events": missing_events, "actual_types": kinds, "sequence_valid": sequence_valid, "framing_valid": framing_valid}
        self.evidence.setdefault("functional_verdicts", []).append(verdict)
        self._save()
        self.assertTrue(framing_valid)
        self.assertIn(kinds, allowed_sequences)
        by_type = {event["type"]: event for event in events}
        text_event = by_type["text"]
        self.assertEqual(text_event["part"]["type"], "text")
        self.assertEqual(text_event["part"]["text"], expected_text)
        self.assertIsInstance(text_event["part"]["time"]["start"], (int, float))
        self.assertIsInstance(text_event["part"]["time"]["end"], (int, float))
        self.assertTrue(all(isinstance(event["timestamp"], (int, float)) for event in events))
        self.assertTrue(all(isinstance(event["sessionID"], str) for event in events))
        self.assertTrue(all(event["part"]["sessionID"] == event["sessionID"] for event in events))
        self.assertTrue(all(isinstance(event["part"]["messageID"], str) for event in events))
        self.assertTrue(all(event["part"]["messageID"] == text_event["part"]["messageID"] for event in events))
        self.assertTrue(all(isinstance(event["part"]["id"], str) and event["part"]["id"] for event in events))
        if session_id:
            self.assertTrue(all(event["sessionID"] == session_id for event in events))
        if "step_start" in by_type:
            self.assertEqual(by_type["step_start"]["part"]["type"], "step-start")
        if functional:
            finish = by_type["step_finish"]["part"]
            self.assertEqual(finish["type"], "step-finish")
            self.assertEqual(finish["reason"], "stop")
            self.assertEqual(finish["cost"], 0)
            self.assertEqual(finish["tokens"], {"input": 10, "output": 4, "reasoning": 0, "cache": {"read": 0, "write": 0}})
        verdict["missing_events"] = missing_events
        self._save()
        return events

    def _assert_completed(self, session_id, user_text, assistant_text):
        detail = self._detail(session_id)
        self.assertEqual(detail["id"], session_id)
        self.assertEqual(detail["location"]["directory"], str(self.inner.bootstrap.resolve()))
        self.assertEqual(detail["agent"], "rooth")
        self._assert_model_identity(detail["model"])
        self.assertEqual(detail["outcome"], "succeeded")
        messages = self._messages(session_id)
        users = [message for message in messages if message.get("type") == "user"]
        assistants = [message for message in messages if message.get("type") == "assistant" and message.get("time", {}).get("completed") is not None]
        self.assertEqual(sum(message.get("text") == user_text for message in users), 1)
        matching = [message for message in assistants if "".join(part.get("text", "") for part in message.get("content", []) if part.get("type") == "text") == assistant_text]
        self.assertEqual(len(matching), 1)
        assistant = matching[0]
        self.assertEqual(assistant.get("finish"), "stop")
        self.assertEqual(assistant.get("agent"), "rooth")
        self._assert_model_identity(assistant.get("model"))
        self.assertIsInstance(assistant["time"]["completed"], (int, float))
        self.assertIsInstance(assistant["time"]["created"], (int, float))
        self.assertTrue(any(message.get("type") == "user" and message.get("text") == user_text and isinstance(message.get("time", {}).get("created"), (int, float)) for message in users))
        self.assertEqual(self._inbox(session_id), [])
        return messages

    def _assert_model_identity(self, value):
        self.assertEqual(value["providerID"], "rooth")
        self.assertEqual(value["id"], "local")
        if "variant" in value:
            self.assertIsInstance(value["variant"], str)

    def _assert_server_info(self, info):
        self.assertEqual(info["version"], "local")
        self.assertIsInstance(info["pid"], int)
        self.assertGreater(info["pid"], 0)
        self.assertIsInstance(info["urls"], list)
        self.assertTrue(all(isinstance(url, str) for url in info["urls"]))
        self.assertTrue(any(url.rstrip("/") == self.service_url.rstrip("/") for url in info["urls"]))

    def test_run_public_reference(self):
        self.assertEqual(self._session_list(), [])
        plain = self._run("PLAIN", ["--title", "RUN_PLAIN", "RUN_PLAIN_INPUT"])
        self.assertEqual((plain["exit"], plain["stdout"], plain["stderr"]), (0, "RUN_PLAIN_FIRST RUN_PLAIN_LAST\n", "\x1b[0m\n> rooth · local\n"))
        plain_sessions = self._session_list()
        self.assertEqual(len(plain_sessions), 1)
        plain_id = plain_sessions[0]["id"]
        self._assert_completed(plain_id, "RUN_PLAIN_INPUT", "RUN_PLAIN_FIRST RUN_PLAIN_LAST")

        json_run, held_json_id = self._held_json()
        self.assertEqual((json_run["exit"], json_run["stderr"]), (0, ""))
        self.assertEqual(len(self._provider_records("JSON")), 1)
        events = self._assert_jsonl_shape(json_run, "RUN_JSON_FIRST RUN_JSON_LAST", held_json_id)
        json_id = events[0]["sessionID"]
        self.assertEqual(json_id, held_json_id)
        json_messages = self._assert_completed(json_id, "RUN_JSON_INPUT", "RUN_JSON_FIRST RUN_JSON_LAST")
        self.assertEqual(next(message["id"] for message in json_messages if message.get("type") == "assistant" and "".join(part.get("text", "") for part in message.get("content", []) if part.get("type") == "text") == "RUN_JSON_FIRST RUN_JSON_LAST"), events[0]["part"]["messageID"])

        self.assertEqual(self._session_list()[0]["id"], json_id)
        before_continue = self._json("GET", "/api/experimental/session/" + json_id + "/export")["data"]
        self.assertEqual(before_continue["info"]["id"], json_id)
        continue_run = self._run("CONTINUE", ["--format", "json", "--continue", "RUN_CONTINUE_INPUT"])
        self.assertEqual((continue_run["exit"], continue_run["stderr"]), (0, ""))
        self.assertEqual(self._session_list()[0]["id"], json_id)
        self.assertEqual(self._detail(json_id)["id"], before_continue["info"]["id"])
        continue_events = self._assert_jsonl_shape(continue_run, "RUN_CONTINUE_FIRST RUN_CONTINUE_LAST", json_id)
        self.assertEqual(continue_events[0]["sessionID"], json_id)
        continue_messages = self._assert_completed(json_id, "RUN_CONTINUE_INPUT", "RUN_CONTINUE_FIRST RUN_CONTINUE_LAST")
        self.assertEqual(next(message["id"] for message in continue_messages if message.get("type") == "assistant" and "".join(part.get("text", "") for part in message.get("content", []) if part.get("type") == "text") == "RUN_CONTINUE_FIRST RUN_CONTINUE_LAST"), continue_events[0]["part"]["messageID"])
        after_continue = self._json("GET", "/api/experimental/session/" + json_id + "/export")["data"]
        self.assertEqual(after_continue["info"]["id"], json_id)
        self.assertEqual(after_continue["messages"][:len(before_continue["messages"])], before_continue["messages"])
        appended = after_continue["messages"][len(before_continue["messages"]):]
        self.assertEqual(sum(message.get("type") == "user" and message.get("text") == "RUN_CONTINUE_INPUT" for message in appended), 1)
        self.assertEqual(sum(message.get("type") == "assistant" and message.get("time", {}).get("completed") is not None for message in appended), 1)

        fork_run = self._run("FORK", ["--format", "json", "--session", json_id, "--fork", "RUN_FORK_INPUT"])
        self.assertEqual((fork_run["exit"], fork_run["stderr"]), (0, ""))
        fork_events = self._assert_jsonl_shape(fork_run, "RUN_FORK_FIRST RUN_FORK_LAST")
        fork_id = fork_events[0]["sessionID"]
        self.assertNotEqual(fork_id, json_id)
        fork_info = self._detail(fork_id)
        self.assertEqual(fork_info["fork"]["sessionID"], json_id)
        self.assertIsNone(fork_info.get("parentID"))
        source_messages = after_continue["messages"]
        self.assertEqual(fork_info["fork"]["boundary"], {"type": "through", "messageID": source_messages[-1]["id"]})
        fork_export = self._json("GET", "/api/experimental/session/" + fork_id + "/export")["data"]
        fork_messages = fork_export["messages"]
        copied = fork_messages[:len(source_messages)]
        source_ids = {message["id"] for message in source_messages}
        copied_ids = {message["id"] for message in copied}
        self.assertEqual(len(copied), len(source_messages))
        self.assertTrue(source_ids.isdisjoint(copied_ids))
        for source, clone in zip(source_messages, copied):
            self.assertEqual({key: value for key, value in clone.items() if key != "id"}, {key: value for key, value in source.items() if key != "id"})
            self.assertNotEqual(clone["id"], source["id"])
        self.assertEqual(len({message["id"] for message in copied}), len(copied))
        fork_appended = fork_messages[len(source_messages):]
        self.assertEqual(sum(message.get("type") == "user" and message.get("text") == "RUN_FORK_INPUT" for message in fork_appended), 1)
        self.assertEqual(sum(message.get("type") == "assistant" and message.get("time", {}).get("completed") is not None for message in fork_appended), 1)
        fork_complete_messages = self._assert_completed(fork_id, "RUN_FORK_INPUT", "RUN_FORK_FIRST RUN_FORK_LAST")
        self.assertEqual(next(message["id"] for message in fork_complete_messages if message.get("type") == "assistant" and "".join(part.get("text", "") for part in message.get("content", []) if part.get("type") == "text") == "RUN_FORK_FIRST RUN_FORK_LAST"), fork_events[0]["part"]["messageID"])
        self.assertEqual(self._json("GET", "/api/experimental/session/" + json_id + "/export")["data"], after_continue)

        file_path = self.inner.root / "owned.txt"
        file_path.write_bytes(b"ATTACH_MARKER")
        file_run = self._run("FILE", ["--format", "json", "--title", "RUN_FILE", "--file", str(file_path.resolve()), "RUN_FILE_INPUT"])
        self.assertEqual((file_run["exit"], file_run["stderr"]), (0, ""))
        file_events = self._assert_jsonl_shape(file_run, "RUN_FILE_FIRST RUN_FILE_LAST")
        file_id = file_events[0]["sessionID"]
        file_messages = self._assert_completed(file_id, "RUN_FILE_INPUT\n\n<file name=\"owned.txt\">\nATTACH_MARKER\n</file>", "RUN_FILE_FIRST RUN_FILE_LAST")
        self.assertEqual(next(message["id"] for message in file_messages if message.get("type") == "assistant" and "".join(part.get("text", "") for part in message.get("content", []) if part.get("type") == "text") == "RUN_FILE_FIRST RUN_FILE_LAST"), file_events[0]["part"]["messageID"])

        interrupt = self._start_interrupt()
        self.assertEqual((interrupt["exit"], interrupt["stderr"]), (130, ""))
        self.assertTrue(interrupt["stdout"].endswith("\n"))
        self.assertNotIn("", interrupt["stdout"].splitlines())
        interrupt_events = [json.loads(line) for line in interrupt["stdout"].splitlines() if line]
        self.assertEqual([event.get("type") for event in interrupt_events], ["step_start"])
        interrupted_id = interrupt["public_session_id"]
        self.assertEqual(interrupt_events[0]["sessionID"], interrupted_id)
        self.assertEqual(interrupt_events[0]["part"]["type"], "step-start")
        self.assertEqual(interrupt_events[0]["part"]["sessionID"], interrupted_id)
        self.assertEqual(interrupt_events[0]["part"]["messageID"], interrupt["held_assistant_id"])
        self.assertTrue(interrupt_events[0]["part"]["id"])
        self.assertIsInstance(interrupt_events[0]["timestamp"], (int, float))
        self.assertFalse(interrupt["assistant_completed_before_sigint"])
        self.assertIsNone(interrupt["incomplete_assistant_finish"])
        drain_deadline = time.monotonic() + 10
        drain = None
        while time.monotonic() < drain_deadline:
            remaining = max(0.001, drain_deadline - time.monotonic())
            active = self._active(timeout=min(10, remaining))
            inbox = self._inbox(interrupted_id, timeout=min(10, max(0.001, drain_deadline - time.monotonic())))
            if active == {} and inbox == []:
                drain = {"active": active, "inbox": inbox, "observed_before_release": True}
                break
            time.sleep(min(0.1, max(0, drain_deadline - time.monotonic())))
        self.assertIsNotNone(drain, "active execution and inbox did not drain before releasing held provider response")
        self.evidence["interrupt_drain"] = drain
        hold_evidence = self.evidence["held_streams"]["INTERRUPT"]
        hold_evidence["release_reason"] = "active_and_inbox_drained"
        self._save()
        handler_id = hold_evidence["at_signal"]["handler_id"]
        self.provider.release.set()
        self.assertTrue(self._confirm_handler_completion(handler_id, timeout=10))
        with self.provider.hold_lock:
            release_state = dict(self.provider.hold_state.get("INTERRUPT", {}))
        hold_evidence["after_release"] = release_state
        self._save()
        self.assertTrue(release_state.get("released"))
        self.assertFalse(release_state.get("wait_timed_out"))
        self.assertTrue(release_state.get("handler_done"))
        interrupted_detail = self._detail(interrupted_id)
        self.assertEqual(interrupted_detail["outcome"], "interrupted")
        self.assertEqual(interrupted_detail["id"], interrupted_id)
        self.assertEqual(interrupted_detail["location"]["directory"], str(self.inner.bootstrap.resolve()))
        interrupted_messages = self._messages(interrupted_id)
        interrupted_users = [message for message in interrupted_messages if message.get("type") == "user"]
        self.assertEqual(len(interrupted_users), 1)
        self.assertEqual(interrupted_users[0].get("text"), "RUN_INTERRUPT_INPUT")
        self.assertIsInstance(interrupted_users[0]["time"]["created"], (int, float))
        aborted = [message for message in interrupted_messages if message.get("type") == "assistant"]
        self.assertEqual(len(aborted), 1)
        self.assertEqual(aborted[0]["id"], interrupt["held_assistant_id"])
        self.assertEqual("".join(part.get("text", "") for part in aborted[0].get("content", []) if part.get("type") == "text"), "RUN_INTERRUPT_FIRST ")
        self.assertEqual(aborted[0]["finish"], "error")
        self.assertEqual(aborted[0]["error"], {"type": "aborted", "message": "Step interrupted"})
        self.assertEqual(aborted[0].get("agent"), "rooth")
        self._assert_model_identity(aborted[0].get("model"))
        self.assertIsInstance(aborted[0]["time"]["created"], (int, float))
        self.assertIsInstance(aborted[0]["time"]["completed"], (int, float))

        failure = self._run("FAILURE", ["--format", "json", "--title", "RUN_FAILURE", "RUN_FAILURE_INPUT"])
        self.assertEqual((failure["exit"], failure["stderr"]), (1, ""))
        failure_events = [json.loads(line) for line in failure["stdout"].splitlines() if line]
        self.assertTrue(failure["stdout"].endswith("\n"))
        self.assertNotIn("", failure["stdout"].splitlines())
        failure_types = [event.get("type") for event in failure_events]
        functional = failure_types == ["step_start", "error"]
        self.evidence.setdefault("functional_verdicts", []).append({
            "case": "FAILURE",
            "verdict": "PASS" if functional else "FAIL",
            "missing_events": [] if functional else ["step_start"],
            "actual_types": failure_types,
            "sequence_valid": failure_types in (["step_start", "error"], ["error"]),
        })
        self._save()
        self.assertIn(failure_types, (["step_start", "error"], ["error"]))
        expected_error = {"type": "provider.invalid-request", "message": "RUN_PROVIDER_FAILURE", "status": 400}
        error_event = failure_events[-1]
        self.assertEqual(error_event["error"], expected_error)
        self.assertEqual(error_event["type"], "error")
        self.assertIsInstance(error_event["sessionID"], str)
        failed_id = error_event["sessionID"]
        self.assertIsInstance(error_event["timestamp"], (int, float))
        if functional:
            start_event = failure_events[0]
            self.assertEqual(start_event["type"], "step_start")
            self.assertEqual(start_event["part"]["type"], "step-start")
            self.assertEqual(start_event["part"]["sessionID"], failed_id)
            self.assertIsInstance(start_event["part"]["id"], str)
            self.assertTrue(start_event["part"]["id"])
            self.assertIsInstance(start_event["timestamp"], (int, float))
        failed_messages = self._messages(failed_id)
        failed_users = [message for message in failed_messages if message.get("type") == "user"]
        self.assertEqual(len(failed_users), 1)
        self.assertEqual(failed_users[0].get("text"), "RUN_FAILURE_INPUT")
        self.assertIsInstance(failed_users[0]["time"]["created"], (int, float))
        failed_assistant = [message for message in failed_messages if message.get("type") == "assistant"]
        self.assertEqual(len(failed_assistant), 1)
        if functional:
            self.assertEqual(start_event["part"]["messageID"], failed_assistant[0]["id"])
        self.assertEqual(failed_assistant[0].get("agent"), "rooth")
        self._assert_model_identity(failed_assistant[0].get("model"))
        self.assertEqual(failed_assistant[0].get("content"), [])
        self.assertEqual(failed_assistant[0].get("finish"), "error")
        self.assertEqual(failed_assistant[0].get("error"), expected_error)
        self.assertIsInstance(failed_assistant[0]["time"]["completed"], (int, float))
        self.assertIsInstance(failed_assistant[0]["time"]["created"], (int, float))
        failed_detail = self._detail(failed_id)
        self.assertEqual(failed_detail["outcome"], "failed")
        self.assertEqual(failed_detail["id"], failed_id)
        self.assertEqual(failed_detail["location"]["directory"], str(self.inner.bootstrap.resolve()))
        self.assertEqual(failed_detail["agent"], "rooth")
        self._assert_model_identity(failed_detail["model"])
        self.assertEqual(self._inbox(failed_id), [])
        self.assertEqual(self._active(), {})
        info_after = self._json("GET", "/api/info")
        self._assert_server_info(info_after)
        self.evidence["server_identity_after"] = {key: info_after[key] for key in ("pid", "version", "urls")}
        self.assertEqual(self.evidence["server_identity_after"], self.evidence["server_identity_before"])
        self.assertEqual(len(self.provider.requests), 7)
        self.assertEqual([record[0]["path"] for record in self.provider.requests], ["/v1/chat/completions"] * 7)
        self.assertEqual([record[0]["method"] for record in self.provider.requests], ["POST"] * 7)
        self.assertEqual([record[0]["case"] for record in self.provider.requests], ["PLAIN", "JSON", "CONTINUE", "FORK", "FILE", "INTERRUPT", "FAILURE"])
        expected_request_markers = {
            "PLAIN": "RUN_PLAIN_INPUT", "JSON": "RUN_JSON_INPUT", "CONTINUE": "RUN_CONTINUE_INPUT",
            "FORK": "RUN_FORK_INPUT", "FILE": "RUN_FILE_INPUT", "INTERRUPT": "RUN_INTERRUPT_INPUT",
            "FAILURE": "RUN_FAILURE_INPUT",
        }
        for summary, body in self.provider.requests:
            request = json.loads(body)
            users = [message for message in request.get("messages", []) if message.get("role") == "user"]
            self.assertTrue(users)
            self.assertIn(expected_request_markers[summary["case"]], json.dumps(users[-1].get("content")))
            if summary["case"] == "FILE":
                self.assertIn("ATTACH_MARKER", json.dumps(users[-1].get("content")))
        self.evidence["config_sha256"] = hashlib.sha256(self.config_path.read_bytes()).hexdigest()
        self.evidence["bootstrap_config_sha256"] = hashlib.sha256(self.bootstrap_config.read_bytes()).hexdigest()
        self.evidence["global_config_before_sha256"] = None if self.global_config is None else hashlib.sha256(self.global_config).hexdigest()
        self.evidence["bootstrap_config_before_sha256"] = None if self.bootstrap_bytes is None else hashlib.sha256(self.bootstrap_bytes).hexdigest()
        self.assertEqual(self.config_path.read_bytes(), self.runtime_config_bytes)
        if self.bootstrap_bytes is not None:
            self.assertEqual(self.bootstrap_config.read_bytes(), self.bootstrap_bytes)
        config_private = self.inner.artifact_dir / "run-config-private.json"
        config_private.write_text(json.dumps({
            "global_before_base64": None if self.global_config is None else base64.b64encode(self.global_config).decode(),
            "bootstrap_before_base64": None if self.bootstrap_bytes is None else base64.b64encode(self.bootstrap_bytes).decode(),
            "runtime_config_base64": base64.b64encode(self.config_path.read_bytes()).decode(),
        }, indent=2))
        self.evidence["config_private_file"] = config_private.name
        self.evidence["config_private_sha256"] = hashlib.sha256(config_private.read_bytes()).hexdigest()
        self._save()

    def _provider_records(self, case):
        with self.provider.lock:
            return [record for record in self.provider.requests if record[0]["case"] == case]

    def _record_provider(self):
        with self.provider.lock:
            requests = list(self.provider.requests)
        with self.provider.handler_lock:
            handlers = [dict(record) for record in self.provider.handler_records.values()]
        self.evidence["provider_requests"] = [record[0] for record in requests]
        safe_handlers = [{key: value for key, value in handler.items() if key not in ("handler_thread", "exception_text")} for handler in handlers]
        private_handlers = [{key: value for key, value in handler.items() if key != "handler_thread"} for handler in handlers]
        self.evidence["provider_handlers"] = safe_handlers
        private_path = self.inner.artifact_dir / "run-provider-requests-private.json"
        private_path.write_text(json.dumps({"requests": [{"summary": record[0], "body_base64": base64.b64encode(record[1]).decode()} for record in requests], "handlers": private_handlers}, indent=2))
        self.evidence["provider_private_file"] = private_path.name
        self.evidence["provider_private_sha256"] = hashlib.sha256(private_path.read_bytes()).hexdigest()
        self._save()

    def _confirm_handler_completion(self, handler_id, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self.provider.handler_lock:
                handler = dict(self.provider.handler_records[handler_id])
            if handler["handler_body_finished"] and not handler["handler_thread"].is_alive():
                handler["handler_thread"].join(timeout=0)
                with self.provider.handler_lock:
                    self.provider.handler_records[handler_id]["handler_completed"] = True
                    self.provider.handler_records[handler_id]["handler_exit_observed_monotonic"] = time.monotonic()
                    case = self.provider.handler_records[handler_id]["case"]
                with self.provider.hold_lock:
                    state = self.provider.hold_state.get(case)
                    if state and state.get("handler_id") == handler_id:
                        state["handler_done"] = True
                self._record_provider()
                return True
            time.sleep(0.05)
        return False

    def _held_json(self):
        self.provider.current_case = "JSON"
        self.provider.first_flushed.clear()
        self.provider.release.clear()
        result = {}
        error = []

        def run():
            try:
                result["record"] = self._run("JSON", ["--format", "json", "--title", "RUN_JSON", "RUN_JSON_INPUT"])
            except BaseException as exc:
                error.append(exc)

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        observation_error = None
        session = None
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if self.provider.first_flushed.is_set():
                    matches = [item for item in self._session_list() if item.get("title") == "RUN_JSON"]
                    if matches:
                        candidate = matches[0]
                        messages = self._messages(candidate["id"])
                        active = self._active()
                        incomplete = [message for message in messages if message.get("type") == "assistant" and message.get("time", {}).get("completed") is None and message.get("finish") is None]
                        users = [message for message in messages if message.get("type") == "user" and message.get("text") == "RUN_JSON_INPUT"]
                        with self.provider.hold_lock:
                            hold_state = dict(self.provider.hold_state.get("JSON", {}))
                        if candidate["id"] in active and active[candidate["id"]].get("type") == "running" and incomplete and len(users) == 1 and hold_state.get("waiting_for_release"):
                            session = candidate
                            session["held_assistant_id"] = incomplete[-1]["id"]
                            self.evidence.setdefault("held_streams", {}).setdefault("JSON", {})["at_public_hold"] = {"session_id": candidate["id"], "assistant_id": incomplete[-1]["id"], "state": hold_state}
                            self._save()
                            break
                if not worker.is_alive():
                    break
                time.sleep(0.05)
        except BaseException as exc:
            observation_error = exc
        finally:
            release_reason = "public_hold_observed" if session is not None and observation_error is None else "bounded_cleanup_after_observation_failure"
            self.evidence.setdefault("held_streams", {}).setdefault("JSON", {})["release_reason"] = release_reason
            self._save()
            self.provider.release.set()
            worker.join(timeout=65)
        self.assertFalse(worker.is_alive(), "JSON run worker did not finish within its bounded command deadline")
        with self.provider.hold_lock:
            hold_state = dict(self.provider.hold_state.get("JSON", {}))
        self.assertTrue(hold_state.get("handler_id"))
        self.assertTrue(self._confirm_handler_completion(hold_state["handler_id"], timeout=10))
        with self.provider.hold_lock:
            hold_state = dict(self.provider.hold_state.get("JSON", {}))
        self.evidence.setdefault("held_streams", {}).setdefault("JSON", {})["after_release"] = hold_state
        self._save()
        if error:
            raise error[0]
        if observation_error is not None:
            raise observation_error
        self.assertIsNotNone(session, "held JSON stream did not produce public active/incomplete assistant state")
        self.assertTrue(hold_state.get("first_flushed"))
        self.assertTrue(hold_state.get("released"))
        self.assertFalse(hold_state.get("wait_timed_out"))
        self.assertTrue(hold_state.get("handler_done"))
        self.assertEqual(result["record"]["process_started"], True)
        self.assertTrue(result["record"]["reaped"])
        self.assertFalse(result["record"]["timed_out"])
        return result["record"], session["id"]

    def _start_interrupt(self):
        self.provider.current_case = "INTERRUPT"
        self.provider.first_flushed.clear()
        self.provider.release.clear()
        started = time.monotonic()
        command = self.command + ["run", "--model", "rooth/local", "--agent", "rooth", "--format", "json", "--title", "RUN_INTERRUPT", "RUN_INTERRUPT_INPUT"]
        command_cwd = str(Path(self.inner.bootstrap).resolve())
        record = {"case": "INTERRUPT", "argv": command, "cwd": command_cwd, "process_started": False, "fallback": [], "sigint_sent_count": 0, "actions": []}
        self.evidence["cases"].append(record)
        private_stream_path = self.inner.artifact_dir / "run-interrupt-streams-private.json"
        private_stream_observations = []
        private_stream_path.write_text("[]")
        record["stream_private_file"] = private_stream_path.name
        record["stream_private_sha256"] = hashlib.sha256(private_stream_path.read_bytes()).hexdigest()
        self._save()

        def save_timeout_streams(error, phase):
            def encode(value):
                if value is None:
                    return None
                if isinstance(value, str):
                    value = value.encode("utf-8", "surrogatepass")
                if isinstance(value, bytearray):
                    value = bytes(value)
                return base64.b64encode(value).decode() if isinstance(value, bytes) else None

            private_stream_observations.append({"phase": phase, "stdout": encode(error.output), "stderr": encode(error.stderr)})
            private_stream_path.write_text(json.dumps(private_stream_observations, indent=2))
            record["stream_private_sha256"] = hashlib.sha256(private_stream_path.read_bytes()).hexdigest()
            self._save()

        process = None
        session = None
        observation_error = None
        try:
            launch_started = time.monotonic()
            try:
                process = subprocess.Popen(command, cwd=command_cwd, env=dict(self.inner.environment), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            except BaseException as error:
                record["launch_error"] = {"type": type(error).__name__, "message": str(error)}
                record["actions"].append({"action": "launch", "started_monotonic": launch_started, "completed_monotonic": time.monotonic(), "result": "error"})
                raise
            record["process_started"] = True
            record["actions"].append({"action": "launch", "started_monotonic": launch_started, "completed_monotonic": time.monotonic(), "result": "started"})
            self._save()
            deadline = time.monotonic() + 15
            try:
                while time.monotonic() < deadline:
                    if self.provider.first_flushed.is_set():
                        matches = [item for item in self._session_list() if item.get("title") == "RUN_INTERRUPT"]
                        if matches:
                            candidate = matches[0]
                            active = self._active()
                            messages = self._messages(candidate["id"])
                            assistant = [message for message in messages if message.get("type") == "assistant" and message.get("time", {}).get("completed") is None and message.get("finish") is None]
                            users = [message for message in messages if message.get("type") == "user" and message.get("text") == "RUN_INTERRUPT_INPUT"]
                            with self.provider.hold_lock:
                                hold_state = dict(self.provider.hold_state.get("INTERRUPT", {}))
                            if candidate["id"] in active and active[candidate["id"]].get("type") == "running" and assistant and len(users) == 1 and hold_state.get("waiting_for_release"):
                                session = candidate
                                record["held_assistant_id"] = assistant[-1]["id"]
                                record["assistant_completed_before_sigint"] = False
                                record["incomplete_assistant_finish"] = assistant[-1].get("finish")
                                self.evidence.setdefault("held_streams", {}).setdefault("INTERRUPT", {})["at_public_hold"] = {"session_id": candidate["id"], "assistant_id": assistant[-1]["id"], "state": hold_state}
                                self._save()
                                break
                    if process.poll() is not None:
                        break
                    time.sleep(0.05)
            except BaseException as error:
                observation_error = error
                record["observation_error"] = {"type": type(error).__name__, "message": str(error)}
            if session is not None and observation_error is None:
                record["public_session_id"] = session["id"]
                record["alive_before_sigint"] = process.poll() is None
                if record["alive_before_sigint"]:
                    action_started = time.monotonic()
                    try:
                        process.send_signal(signal.SIGINT)
                        record["sigint_sent_count"] = 1
                        record["actions"].append({"action": "sigint", "signal": signal.SIGINT, "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "sent"})
                    except BaseException as error:
                        observation_error = error
                        record["actions"].append({"action": "sigint", "signal": signal.SIGINT, "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "error", "error_type": type(error).__name__, "error": str(error)})
                else:
                    record["fallback"].append("process_exited_before_sigint")
            if process.poll() is None and (session is None or observation_error is not None):
                record["fallback"].append("terminate")
                action_started = time.monotonic()
                try:
                    process.terminate()
                    record["actions"].append({"action": "terminate", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "sent"})
                except BaseException as error:
                    record["actions"].append({"action": "terminate", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "error", "error_type": type(error).__name__, "error": str(error)})
                    if observation_error is None:
                        observation_error = error
            initial_wait_started = time.monotonic()
            try:
                stdout, stderr = process.communicate(timeout=15 if session is not None and observation_error is None else 2)
                record.update({"exit": process.returncode, "stdout": stdout, "stderr": stderr, "timed_out": False, "reaped": process.poll() is not None, "signal": -process.returncode if process.returncode < 0 else None})
                record["actions"].append({"action": "communicate", "started_monotonic": initial_wait_started, "completed_monotonic": time.monotonic(), "result": "completed"})
            except subprocess.TimeoutExpired as timeout_error:
                save_timeout_streams(timeout_error, "initial_communicate")
                record["timed_out"] = True
                record["fallback"].append("terminate")
                action_started = time.monotonic()
                try:
                    process.terminate()
                    record["actions"].append({"action": "terminate", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "sent"})
                except BaseException as error:
                    record["actions"].append({"action": "terminate", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "error", "error_type": type(error).__name__, "error": str(error)})
                    if observation_error is None:
                        observation_error = error
                terminate_wait_started = time.monotonic()
                try:
                    stdout, stderr = process.communicate(timeout=2)
                    record.update({"exit": process.returncode, "stdout": stdout, "stderr": stderr, "reaped": process.poll() is not None, "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None})
                    record["actions"].append({"action": "communicate_after_terminate", "started_monotonic": terminate_wait_started, "completed_monotonic": time.monotonic(), "result": "completed"})
                except subprocess.TimeoutExpired as terminate_timeout:
                    save_timeout_streams(terminate_timeout, "communicate_after_terminate")
                    record["fallback"].append("kill")
                    action_started = time.monotonic()
                    try:
                        process.kill()
                        record["actions"].append({"action": "kill", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "sent"})
                    except BaseException as error:
                        record["actions"].append({"action": "kill", "started_monotonic": action_started, "completed_monotonic": time.monotonic(), "result": "error", "error_type": type(error).__name__, "error": str(error)})
                        if observation_error is None:
                            observation_error = error
                    kill_wait_started = time.monotonic()
                    try:
                        stdout, stderr = process.communicate(timeout=2)
                        record.update({"exit": process.returncode, "stdout": stdout, "stderr": stderr, "reaped": process.poll() is not None, "signal": -process.returncode if process.returncode is not None and process.returncode < 0 else None})
                        record["actions"].append({"action": "communicate_after_kill", "started_monotonic": kill_wait_started, "completed_monotonic": time.monotonic(), "result": "completed"})
                    except subprocess.TimeoutExpired as kill_timeout:
                        save_timeout_streams(kill_timeout, "communicate_after_kill")
                        record["actions"].append({"action": "communicate_after_kill", "started_monotonic": kill_wait_started, "completed_monotonic": time.monotonic(), "result": "timeout"})
                        record["terminal_wait_error"] = {"type": type(kill_timeout).__name__, "message": str(kill_timeout)}
                        if observation_error is None:
                            observation_error = kill_timeout
            self._save()
        except BaseException as error:
            if "launch_error" not in record and observation_error is None:
                record["operation_error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            if process is not None:
                try:
                    code = process.poll()
                    record["reaped"] = code is not None
                    record["exit"] = code
                    record["signal"] = -code if code is not None and code < 0 else None
                except BaseException as error:
                    record["reaped"] = False
                    record["exit"] = None
                    record["lifecycle_observation_error"] = {"type": type(error).__name__, "message": str(error)}
            record["elapsed_seconds"] = time.monotonic() - started
            record["completed_monotonic"] = time.monotonic()
            record["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            record["stream_private_sha256"] = hashlib.sha256(private_stream_path.read_bytes()).hexdigest()
            self._save()
        if observation_error is not None:
            record["observation_error"] = {"type": type(observation_error).__name__, "message": str(observation_error)}
            self._save()
            raise observation_error
        self.assertIsNotNone(session, "held provider chunk and public active/incomplete assistant state were not observed")
        self.assertTrue(record["process_started"])
        self.assertTrue(record["reaped"])
        self.assertEqual(record["sigint_sent_count"], 1)
        self.assertTrue(record["alive_before_sigint"])
        self.assertEqual(record["fallback"], [])
        self.assertFalse(record["timed_out"])
        with self.provider.hold_lock:
            hold_state = dict(self.provider.hold_state.get("INTERRUPT", {}))
        self.evidence.setdefault("held_streams", {}).setdefault("INTERRUPT", {})["at_signal"] = hold_state
        self._save()
        return record

    def _cleanup_provider(self):
        self.provider.release.set()
        deadline = time.monotonic() + 10
        states = {}
        while time.monotonic() < deadline:
            with self.provider.handler_lock:
                pending = [dict(record) for record in self.provider.handler_records.values() if not record["handler_completed"] and record["handler_body_finished"] and not record["handler_thread"].is_alive()]
            for handler in pending:
                self._confirm_handler_completion(handler["handler_id"], timeout=0.1)
            with self.provider.hold_lock:
                states = {key: dict(value) for key, value in self.provider.hold_state.items()}
            with self.provider.handler_lock:
                active_handlers = self.provider.active_handlers
                handlers = [dict(record) for record in self.provider.handler_records.values()]
            if active_handlers == 0 and all(handler["handler_completed"] for handler in handlers) and all(state.get("handler_done") for state in states.values()):
                break
            time.sleep(0.05)
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=2)
        with self.provider.handler_lock:
            active_handlers = self.provider.active_handlers
            handlers = [dict(record) for record in self.provider.handler_records.values()]
        self.evidence["provider_cleanup"] = {"cleanup_release_set": True, "hold_states": states, "handler_records": [{key: value for key, value in handler.items() if key not in ("handler_thread", "exception_text")} for handler in handlers], "active_handlers": active_handlers, "listener_reaped": not self.provider_thread.is_alive()}
        self._save()
        self.assertEqual(active_handlers, 0)
        self.assertTrue(all(handler["handler_completed"] for handler in handlers))
        self.assertFalse(self.provider_thread.is_alive())

    def _restore_config(self):
        if self.global_config is None:
            self.config_path.unlink(missing_ok=True)
        else:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_bytes(self.global_config)
