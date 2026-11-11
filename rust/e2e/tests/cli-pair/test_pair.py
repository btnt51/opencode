"""Public black-box contract checks for ``opencode pair``.

The coordinator runs this test in the isolated source-development fixture.  The
test intentionally retains complete observations only in its private artifact.
"""

import base64
import hashlib
import http.client
import http.server
import json
import os
import re
import socket
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import test_mcp_list


PASSWORD = "mcp-list-test-password"
USERNAME = "opencode"
QR_ALPHABET = {" ", "▀", "▄", "█"}


class PairResponder(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    requests = []
    lock = threading.Lock()

    def do_GET(self):
        with self.lock:
            self.requests.append({"method": self.command, "path": self.path, "status": 404})
        self.send_response(404, "Not Found")
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def do_POST(self):
        self.do_GET()

    do_HEAD = do_GET
    do_PUT = do_GET
    do_PATCH = do_GET
    do_DELETE = do_GET
    do_OPTIONS = do_GET
    do_TRACE = do_GET
    do_CONNECT = do_GET

    def log_message(self, format, *args):
        return


class CountingHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    requests = []
    lock = threading.Lock()

    def _record(self):
        with self.lock:
            self.requests.append({"method": self.command, "path": self.path, "status": 204})
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = _record
    do_POST = _record
    do_HEAD = _record

    def log_message(self, format, *args):
        return


class PairTest(unittest.TestCase):
    def test_pair_contract(self):
        inner = test_mcp_list.TestMcpList("test_three_profiles")
        cleanup_state = {"resources": [], "pair": None, "root": None, "path": None, "write_errors": []}

        def cleanup():
            outcomes = []

            def attempt(name, action):
                try:
                    outcomes.append({"name": name, "result": action()})
                except BaseException as error:
                    outcomes.append({"name": name, "error": repr(error)})

            attempt("helper_cleanup", inner.doCleanups)
            for name, action in reversed(cleanup_state["resources"]):
                attempt(name, action)
            if cleanup_state["pair"] is not None:
                cleanup_state["pair"]["cleanup"]["outcomes"] = outcomes
                cleanup_state["pair"]["cleanup"]["evidence_write_errors"] = cleanup_state["write_errors"]
                try:
                    inner._save_evidence()
                except BaseException as error:
                    cleanup_state["write_errors"].append(repr(error))
            self.assertTrue(outcomes[0].get("result", False))
            self.assertFalse(cleanup_state["write_errors"])

        self.addCleanup(cleanup)
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        inner._configure_environment()
        inner._install_runtime()

        root_env = os.environ
        command = json.loads(root_env["ROOT_TUI_COMMAND_JSON"])
        source_status = json.loads(root_env["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        runtime = json.loads(root_env["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        cwd = inner.bootstrap
        artifacts = Path(root_env["ROOT_TUI_ARTIFACT_DIR"])
        evidence = {
            "namespace": "pair",
            "profiles": {"empty": {"cwd": str(inner.profile_roots["empty"])}},
            "runtime": {
                "bunfig_sha256": runtime["bunfig_sha256"],
                "tsconfig_sha256": runtime["tsconfig_sha256"],
                "bunfig_path": runtime["bunfig_path"],
                "tsconfig_path": runtime["tsconfig_path"],
                "node_modules_path": runtime["node_modules_path"],
                "sanitized_environment": {
                    key: "<redacted>" if any(token in key.lower() for token in ("password", "secret", "token", "authorization", "credential")) else value
                    for key, value in inner.environment.items()
                },
            },
            "preflights": {},
            "service": {},
            "calls": [],
            "witnesses": {},
            "cleanup": {},
        }
        root_evidence = inner.evidence
        root_evidence["pair"] = evidence
        evidence_path = artifacts / "pair-public-evidence.json"
        artifacts.mkdir(parents=True, exist_ok=True)
        inner.evidence_path = evidence_path
        cleanup_state["pair"] = evidence
        cleanup_state["root"] = root_evidence
        cleanup_state["path"] = evidence_path

        def persist():
            try:
                inner._save_evidence()
            except BaseException as error:
                cleanup_state["write_errors"].append(repr(error))
                raise
        persist()

        def run_cli(argv, timeout=30):
            record = inner._run(argv, cwd, timeout=timeout)
            record["argv"] = argv
            record["cwd"] = str(cwd)
            return record

        def service_command(args, timeout=90):
            record = inner._service_command(args, timeout=timeout)
            evidence["service"].setdefault("commands", []).append({"args": args, "cwd": str(cwd), "record": record})
            persist()
            return record

        def observe_http(base, method, path, timeout=10):
            record = self._http_json(base, method, path, timeout=timeout)
            evidence.setdefault("http", []).append(record)
            persist()
            return record

        evidence["preflights"]["source_status"] = run_cli(source_status)
        persist()
        evidence["preflights"]["version"] = run_cli(command + ["--version"])
        persist()

        port, port_reservation = self._reserve_port()
        cleanup_state["resources"].append(("service_port_reservation", port_reservation.close))
        service_command(["set", "hostname", "127.0.0.1"])
        service_command(["set", "port", str(port)])
        service_command(["set", "password", PASSWORD])
        port_reservation.close()
        inner.service_maybe_started = True
        evidence["service"]["start"] = service_command(["start"], timeout=90)
        evidence["service"]["ready"] = self._wait_ready(port, observe_http)
        persist()
        self.assertEqual(evidence["service"]["ready"]["response"]["status"], 200)
        health = evidence["service"]["ready"].get("health", {})
        evidence["service"]["health"] = health
        advertised = health.get("urls", [])
        url = advertised[0] if advertised else ""
        persist()
        self.assertEqual(len(advertised), 1)
        self.assertEqual(health.get("version"), "local")
        self.assertIsInstance(health.get("pid"), int)
        self.assertGreater(health.get("pid", 0), 0)
        self.assertIsInstance(health.get("paths", {}).get("tmp"), str)
        config_path = inner.bootstrap / "opencode.json"
        evidence["service"]["config_before"] = self._read_config_snapshot(config_path)
        persist()
        self.assertGreater(evidence["service"]["config_before"]["length"], 0)
        evidence["service"]["inventory_before"] = observe_http(url, "GET", "/api/session?parentID=null&order=desc&limit=20")
        evidence["service"]["active_before"] = observe_http(url, "GET", "/api/session/active")

        default = run_cli(command + ["pair"])
        evidence["calls"].append({"name": "default", "record": default})
        persist()
        evidence["service"]["health_after_default"] = observe_http(url, "GET", "/api/info")

        http_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), CountingHandler)
        cleanup_state["resources"].append(("http_counter_listener", http_server.server_close))
        http_thread = threading.Thread(target=http_server.serve_forever, daemon=True)
        cleanup_state["resources"].append(("http_counter_worker", lambda worker=http_thread: (worker.join(timeout=5) if worker.is_alive() else None, worker.is_alive())))
        cleanup_state["resources"].append(("http_counter_shutdown", lambda server=http_server, worker=http_thread: server.shutdown() if worker.is_alive() else None))
        http_thread.start()
        http_port = http_server.server_address[1]
        http_override = f"HTTP://127.0.0.1:{http_port}/owned%20directory///"
        http_call = run_cli(command + ["pair", "--url", http_override])
        evidence["calls"].append({"name": "http_override", "record": http_call})
        persist()
        evidence["witnesses"]["http_counter"] = list(CountingHandler.requests)
        persist()
        http_server.shutdown()
        http_server.server_close()
        http_thread.join(timeout=5)
        evidence["service"]["health_after_http_override"] = observe_http(url, "GET", "/api/info")

        tcp_socket = socket.socket()
        cleanup_state["resources"].append(("https_counter_socket", tcp_socket.close))
        tcp_socket.bind(("127.0.0.1", 0))
        tcp_socket.listen()
        tcp_port = tcp_socket.getsockname()[1]
        tcp_socket.settimeout(0.25)
        https_override = f"https://127.0.0.1:{tcp_port}/advertised/"
        https_call = run_cli(command + ["pair", "--url", https_override])
        evidence["calls"].append({"name": "https_override", "record": https_call})
        persist()
        try:
            connection, _ = tcp_socket.accept()
            connection.close()
            evidence["witnesses"]["https_tcp_connections"] = 1
        except TimeoutError:
            evidence["witnesses"]["https_tcp_connections"] = 0
        persist()
        tcp_socket.close()
        evidence["service"]["health_after_https_override"] = observe_http(url, "GET", "/api/info")
        evidence["service"]["inventory_after_successes"] = observe_http(url, "GET", "/api/session?parentID=null&order=desc&limit=20")
        evidence["service"]["active_after_successes"] = observe_http(url, "GET", "/api/session/active")
        evidence["service"]["config_after_successes"] = self._read_config_snapshot(config_path)
        persist()

        service_command(["stop"], timeout=90)
        evidence["service"]["stopped_before_occupied"] = inner._service_status()
        persist()
        PairResponder.requests = []
        responder = http.server.ThreadingHTTPServer(("127.0.0.1", 0), PairResponder)
        cleanup_state["resources"].append(("occupied_responder_listener", responder.server_close))
        responder_thread = threading.Thread(target=responder.serve_forever, daemon=True)
        cleanup_state["resources"].append(("occupied_responder_worker", lambda worker=responder_thread: (worker.join(timeout=5) if worker.is_alive() else None, worker.is_alive())))
        cleanup_state["resources"].append(("occupied_responder_shutdown", lambda server=responder, worker=responder_thread: server.shutdown() if worker.is_alive() else None))
        responder_thread.start()
        responder_port = responder.server_address[1]
        service_command(["set", "hostname", "127.0.0.1"])
        service_command(["set", "port", str(responder_port)])
        occupied = run_cli(command + ["pair"], timeout=150)
        evidence["calls"].append({"name": "occupied_port", "record": occupied})
        persist()
        evidence["witnesses"]["occupied_requests"] = list(PairResponder.requests)
        persist()
        evidence["witnesses"]["responder_operational"] = observe_http(f"http://127.0.0.1:{responder_port}", "GET", "/__pair_probe__")
        evidence["witnesses"]["all_responder_requests"] = list(PairResponder.requests)
        persist()

        evidence["service"]["config_after"] = self._read_config_snapshot(config_path)
        persist()

        self.assertEqual(evidence["preflights"]["source_status"]["exit"], 0)
        self.assertEqual(evidence["preflights"]["source_status"]["stdout"], "stopped\n")
        self.assertEqual(evidence["preflights"]["source_status"]["stderr"], "")
        self.assertEqual(evidence["preflights"]["version"]["exit"], 0)
        self.assertEqual(evidence["preflights"]["version"]["stdout"], "opencode vlocal\n")
        self.assertEqual(evidence["preflights"]["version"]["stderr"], "")
        preflight_records = list(evidence["preflights"].values())
        self.assertTrue(all(record["process_started"] and record["reaped"] and not record["timed_out"] and record["signal"] is None and not record.get("fallback", False) for record in preflight_records))
        self.assertTrue(all(record["elapsed_seconds"] <= 30 for record in preflight_records))
        service_records = [item["record"] for item in evidence["service"]["commands"]]
        self.assertTrue(all(record["process_started"] and record["reaped"] and not record["timed_out"] and record["signal"] is None and not record.get("fallback", False) for record in service_records))
        self.assertTrue(all(record["elapsed_seconds"] <= 90 for record in service_records))
        stopped = evidence["service"]["stopped_before_occupied"]
        self.assertTrue(stopped["process_started"] and stopped["reaped"] and not stopped["timed_out"] and stopped["signal"] is None and not stopped.get("fallback", False))
        self.assertEqual(stopped["exit"], 0)
        self.assertEqual(stopped["stdout"], "stopped\n")
        self.assertEqual(stopped["stderr"], "")
        self.assertTrue(all(record["exit"] == 0 for record in service_records))
        self.assertEqual(len(advertised), 1)
        self.assertTrue(all(record["process_started"] and record["reaped"] and not record["timed_out"] and record["signal"] is None and not record.get("fallback", False) for record in [default, http_call, https_call]))
        self.assertTrue(all(record["elapsed_seconds"] <= 30 for record in [default, http_call, https_call]))
        self._assert_success(default, url, default_advice=True)
        self._assert_success(http_call, f"http://127.0.0.1:{http_port}/owned%20directory", default_advice=False)
        self._assert_success(https_call, f"https://127.0.0.1:{tcp_port}/advertised", default_advice=False)
        self.assertEqual(evidence["witnesses"]["http_counter"], [])
        self.assertEqual(evidence["witnesses"]["https_tcp_connections"], 0)
        for call in (default, http_call, https_call):
            self.assertEqual(call["exit"], 0)
        self.assertEqual(occupied["exit"], 1)
        self.assertTrue(occupied["process_started"] and occupied["reaped"] and not occupied["timed_out"] and occupied["signal"] is None and not occupied.get("fallback", False))
        self.assertLessEqual(occupied["elapsed_seconds"], 150)
        self.assertEqual(occupied["stdout"], "")
        self.assertTrue(self._strip_ansi(occupied["stderr"]).splitlines()[0] == "Error: Timed out waiting for the background service to start", "PAIR04 logical diagnostic mismatch")
        self.assertEqual(evidence["witnesses"]["responder_operational"]["status"], 404)
        self.assertTrue(all(item["status"] == 404 and item["method"] and item["path"] for item in evidence["witnesses"]["all_responder_requests"]))
        self.assertTrue(all(record["read_error"] is None for record in evidence["http"]))
        self.assertTrue(all(record["elapsed_seconds"] <= record["timeout_seconds"] + 0.5 for record in evidence["http"]))
        for snapshot in (evidence["service"]["config_after_successes"], evidence["service"]["config_after"]):
            self.assertTrue(snapshot["bytes_base64"] == evidence["service"]["config_before"]["bytes_base64"], "bootstrap config bytes changed")
            self.assertEqual(snapshot["path"], evidence["service"]["config_before"]["path"])
            self.assertEqual(snapshot["length"], evidence["service"]["config_before"]["length"])
            self.assertEqual(snapshot["sha256"], evidence["service"]["config_before"]["sha256"])
        for key in ("inventory_before", "inventory_after_successes"):
            self.assertEqual(evidence["service"][key]["status"], 200)
            self.assertEqual(evidence["service"][key]["json"]["data"], [])
        for key in ("active_before", "active_after_successes"):
            self.assertEqual(evidence["service"][key]["status"], 200)
            self.assertEqual(evidence["service"][key]["json"], {"data": {}})
        for key in ("health_after_default", "health_after_http_override", "health_after_https_override"):
            self.assertEqual(evidence["service"][key]["status"], 200)
            self.assertEqual(evidence["service"][key]["json"]["pid"], health.get("pid"))
            self.assertEqual(evidence["service"][key]["json"]["version"], health.get("version"))
            self.assertEqual(evidence["service"][key]["json"]["urls"], health.get("urls"))

    @staticmethod
    def _reserve_port():
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        return port, listener

    @staticmethod
    def _http_json(base, method, path, timeout=10):
        token = base64.b64encode(f"{USERNAME}:{PASSWORD}".encode()).decode()
        request = urllib.request.Request(base.rstrip("/") + path, method=method, headers={"Authorization": f"Basic {token}"})
        started = time.monotonic()
        status = None
        raw = b""
        read_error = None
        request_timeout = max(0.01, min(10, timeout))
        try:
            with urllib.request.urlopen(request, timeout=request_timeout) as response:
                status = response.status
                raw = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            try:
                raw = error.read()
            except BaseException as failure:
                raw = getattr(failure, "partial", b"")
                read_error = repr(failure)
        except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException) as error:
            raw = getattr(error, "partial", b"")
            read_error = repr(error)
        body = raw.decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw) if status is not None and raw else None
            json_error = None
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            parsed = None
            json_error = repr(error)
        return {
            "method": method,
            "path": path,
            "status": status,
            "body": body,
            "body_base64": base64.b64encode(raw).decode(),
            "json": parsed,
            "json_error": json_error,
            "read_error": read_error,
            "timeout_seconds": request_timeout,
            "elapsed_seconds": time.monotonic() - started,
            "completed_monotonic": time.monotonic(),
        }

    def _wait_ready(self, port, observe_http):
        deadline = time.monotonic() + 90
        last = None
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            last = observe_http(f"http://127.0.0.1:{port}", "GET", "/api/info", timeout=remaining)
            health = last.get("json")
            typed_health = (
                isinstance(health, dict)
                and isinstance(health.get("version"), str)
                and isinstance(health.get("pid"), int)
                and health.get("pid", 0) > 0
                and isinstance(health.get("urls"), list)
                and isinstance(health.get("paths"), dict)
                and isinstance(health["paths"].get("tmp"), str)
            )
            if last["status"] == 200 and typed_health:
                return {"health": health, "response": last}
            if last["status"] != 503 or not typed_health:
                break
            time.sleep(min(0.25, max(0, deadline - time.monotonic())))
        return {"health": {}, "response": last}

    @staticmethod
    def _read_config_snapshot(config_path):
        value = config_path.read_bytes()
        return {
            "path": str(config_path),
            "length": len(value),
            "sha256": hashlib.sha256(value).hexdigest(),
            "bytes_base64": base64.b64encode(value).decode(),
        }

    def _assert_success(self, record, expected_url, default_advice):
        url = expected_url.rstrip("/")
        lines = record["stdout"].splitlines()
        self.assertGreaterEqual(len(lines), 33)
        self.assertTrue(lines[1:5] == [f"  URLs      {url}", f"  Username  {USERNAME}", f"  Password  {PASSWORD}", ""], "PAIR output fields did not match")
        self.assertEqual(lines[0], "")
        self.assertEqual(lines[5], "  Scan to pair")
        self.assertEqual(lines[6], "")
        self.assertEqual(lines[30], "")
        link = lines[31].removeprefix("  Link      ")
        parsed_link = urllib.parse.urlsplit(link)
        parsed_url = urllib.parse.urlsplit(url)
        self.assertTrue((parsed_link.scheme, parsed_link.netloc, parsed_link.path) == (parsed_url.scheme, parsed_url.netloc, "/connect"), "PAIR Link origin or path did not match")
        qr_rows = lines[7:30]
        self.assertEqual(len(qr_rows), 23)
        self.assertTrue(all(len(row) == 47 and row.startswith("  ") and set(row) <= QR_ALPHABET for row in qr_rows))
        self.assertTrue(any(character in "▀▄█" for row in qr_rows for character in row))
        self.assertEqual(lines[32], "")
        fragment = urllib.parse.urlsplit(link).fragment
        self.assertTrue(re.fullmatch(r"[A-Za-z0-9_-]+", fragment) is not None, "PAIR Link fragment was not unpadded base64url")
        decoded = base64.urlsafe_b64decode(fragment + "=" * (-len(fragment) % 4)).decode("utf-8")
        self.assertTrue(json.loads(decoded) == {"username": USERNAME, "password": PASSWORD}, "PAIR Link credentials did not match")
        expected_lines = ["", f"  URLs      {url}", f"  Username  {USERNAME}", f"  Password  {PASSWORD}", "", "  Scan to pair", "", *qr_rows, "", f"  Link      {link}", ""]
        self.assertTrue(record["stdout"] == "\n".join(expected_lines) + "\n", "PAIR stdout layout mismatch")
        self.assertTrue(record["stderr"] == ("  Run `opencode service set hostname 0.0.0.0` to access the service remotely.\n\n" if default_advice else ""), "PAIR stderr advice mismatch")

    @staticmethod
    def _strip_ansi(value):
        return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)


if __name__ == "__main__":
    unittest.main()
