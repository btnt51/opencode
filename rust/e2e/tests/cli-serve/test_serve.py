import base64
from contextlib import nullcontext
import datetime
import http.client
import hashlib
import json
import os
import selectors
import signal
import socket
import subprocess
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import test_mcp_list


class TestServe(unittest.TestCase):
    def setUp(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.addCleanup(self._clean_inner)
        self.inner.setUp()
        self.root = self.inner.root
        self.cwd = (self.root / "project").resolve()
        self.inner.profile_roots = {"empty": self.cwd}
        self.inner.bootstrap = self.cwd
        self.inner.service_maybe_started = False
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.config_path = self.cwd / "opencode.json"
        self.config_before = self.config_path.read_bytes() if self.config_path.exists() else None
        self.results = []
        self.live_processes = []
        self.serve = {
            "operations": self.results,
            "http_info": [],
            "processes": [],
            "listeners": [],
            "bootstrap_config_before_base64": base64.b64encode(self.config_before).decode() if self.config_before is not None else None,
            "bootstrap_config_before_sha256": hashlib.sha256(self.config_before).hexdigest() if self.config_before is not None else None,
        }
        self.inner.evidence.setdefault("profiles", {}).setdefault("empty", {})["cwd"] = str(self.cwd)
        self.inner.evidence["serve"] = self.serve
        self.p = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self.preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        self._record_preflights()

    def _clean_inner(self):
        self.assertTrue(self.inner.doCleanups())

    def _record_preflights(self):
        for name, argv in (("source_status", self.preflight), ("version", self.p + ["--version"])):
            result = self.inner._run(argv, cwd=self.cwd, timeout=30)
            self.results.append({"name": name, "argv": argv, "cwd": str(self.cwd), **result})
            self._save_evidence()
        self.assertEqual(self.results[0]["exit"], 0)
        self.assertTrue(self.results[0]["process_started"])
        self.assertEqual(self.results[0]["stdout"], "stopped\n")
        self.assertEqual(self.results[0]["stderr"], "")
        self.assertFalse(self.results[0]["timed_out"])
        self.assertTrue(self.results[0]["reaped"])
        self.assertEqual(self.results[1]["exit"], 0)
        self.assertTrue(self.results[1]["process_started"])
        self.assertEqual(self.results[1]["stdout"], "opencode vlocal\n")
        self.assertEqual(self.results[1]["stderr"], "")
        self.assertFalse(self.results[1]["timed_out"])
        self.assertTrue(self.results[1]["reaped"])

    def _env(self, values=None, remove=()):
        env = dict(self.inner.environment)
        for key in remove:
            env.pop(key, None)
        env.update(values or {})
        return env

    def _start(self, name, args, env, stdin=subprocess.PIPE):
        for owned_process, previous_record in self.live_processes:
            if not previous_record.get("cleanup_complete"):
                self._ensure_reaped(owned_process, previous_record)
        argv = self.p + args
        record = {
            "name": name,
            "argv": argv,
            "cwd": str(self.cwd),
            "started_at_monotonic": time.monotonic(),
            "stdin_action": "open" if stdin == subprocess.PIPE else "closed",
            "stdout_bytes": "",
            "stderr_bytes": "",
            "stdout_base64": "",
            "stderr_base64": "",
            "http": [],
            "actions": [],
            "process_started": False,
        }
        self.results.append(record)
        self._save_evidence()
        try:
            process = subprocess.Popen(
                argv,
                cwd=self.cwd,
                env=env,
                stdin=stdin,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
        except OSError as error:
            record["launch_error"] = str(error)
            self._save_evidence()
            raise
        record["process_started"] = True
        record["pid"] = process.pid
        record["launched_monotonic"] = time.monotonic()
        record["startup_deadline_monotonic"] = record["started_at_monotonic"] + 90
        record["exit"] = None
        record["timed_out"] = False
        record["reaped"] = False
        record["signal"] = None
        self.serve["processes"].append(record)
        self.live_processes.append((process, record))
        self.addCleanup(self._ensure_reaped, process, record, True)
        self._save_evidence()
        return process, record

    def _read_until(self, process, record, stream_name, marker, deadline):
        started = record["launched_monotonic"]
        stream = process.stdout if stream_name == "stdout" else process.stderr
        fd = stream.fileno()
        data = bytearray(record[stream_name + "_bytes"].encode())
        with selectors.DefaultSelector() as selector:
            selector.register(fd, selectors.EVENT_READ)
            while marker not in data and time.monotonic() < deadline:
                for _ in selector.select(max(0, min(0.1, deadline - time.monotonic()))):
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        selector.unregister(fd)
                        break
                    data.extend(chunk)
                    record[stream_name + "_bytes"] = data.decode("utf-8", "replace")
                    record[stream_name + "_base64"] = base64.b64encode(data).decode()
                    self._save_evidence()
                record[stream_name + "_bytes"] = data.decode("utf-8", "replace")
                if process.poll() is not None and not selector.get_map():
                    break
        record[stream_name + "_bytes"] = data.decode("utf-8", "replace")
        found = marker in data
        record["startup_timed_out"] = not found
        record["startup_deadline_seconds"] = deadline - started
        record["startup_completed_monotonic"] = time.monotonic()
        record["startup_elapsed_seconds"] = record["startup_completed_monotonic"] - started
        self._save_evidence()
        return found

    def _drain(self, process, record, timeout=0.2):
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
                if stream and not stream.closed:
                    selector.register(stream.fileno(), selectors.EVENT_READ, name)
            while selector.get_map() and time.monotonic() < deadline:
                for key, _ in selector.select(max(0, min(0.05, deadline - time.monotonic()))):
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        selector.unregister(key.fd)
                        continue
                    record[key.data + "_bytes"] += chunk.decode("utf-8", "replace")
                    previous = base64.b64decode(record[key.data + "_base64"])
                    record[key.data + "_base64"] = base64.b64encode(previous + chunk).decode()
                    self._save_evidence()

    def _finish(self, process, record, timeout, action=None, close_stdin=False, deadline_monotonic=None):
        if action:
            event = {"action": action, "at_monotonic": time.monotonic()}
            record["actions"].append(event)
            try:
                if action == "SIGINT":
                    process.send_signal(signal.SIGINT)
                event["result"] = "sent"
            except OSError as error:
                event["result"] = "failed"
                event["error"] = type(error).__name__
                self._save_evidence()
        if close_stdin and process.stdin and not process.stdin.closed:
            event = {"action": "stdin_eof", "at_monotonic": time.monotonic()}
            record["actions"].append(event)
            try:
                process.stdin.close()
                event["result"] = "sent"
            except OSError as error:
                event["result"] = "failed"
                event["error"] = type(error).__name__
                self._save_evidence()
        if deadline_monotonic is None:
            first_action = next((item["at_monotonic"] for item in record["actions"] if item["action"] in ("SIGINT", "stdin_eof")), record["launched_monotonic"])
            deadline_monotonic = first_action + timeout
        record["shutdown_deadline_monotonic"] = deadline_monotonic
        try:
            process.wait(timeout=max(0, deadline_monotonic - time.monotonic()))
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            record["fallback_action"] = "terminate"
            event = {"action": "terminate_fallback", "at_monotonic": time.monotonic()}
            record["actions"].append(event)
            try:
                process.terminate()
                event["result"] = "sent"
            except OSError as error:
                event["result"] = "failed"
                event["error"] = type(error).__name__
            try:
                process.wait(timeout=2)
                event["exit"] = process.returncode
            except subprocess.TimeoutExpired:
                record["fallback_action"] = "kill"
                event = {"action": "kill_fallback", "at_monotonic": time.monotonic()}
                record["actions"].append(event)
                try:
                    process.kill()
                    event["result"] = "sent"
                except OSError as error:
                    event["result"] = "failed"
                    event["error"] = type(error).__name__
                try:
                    process.wait(timeout=2)
                    event["exit"] = process.returncode
                except subprocess.TimeoutExpired:
                    event["result"] = "timed_out"
        self._drain(process, record)
        record["exit"] = process.returncode
        record["signal"] = -process.returncode if process.returncode and process.returncode < 0 else None
        record["reaped"] = process.poll() is not None
        record["completed_monotonic"] = time.monotonic()
        record["elapsed_seconds"] = record["completed_monotonic"] - record["started_at_monotonic"]
        record["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        record["deadline_breached"] = record["completed_monotonic"] > deadline_monotonic
        self._save_evidence()
        self.assertFalse(record["timed_out"], f"process required fallback after its deadline: {record['name']}")
        self.assertFalse(record["deadline_breached"], f"process completed after its deadline: {record['name']}")
        self.assertTrue(record["reaped"], f"process was not reaped: {record['name']}")

    def _ensure_reaped(self, process, record, raise_errors=False):
        errors = record.setdefault("cleanup_errors", [])
        if process.poll() is None:
            attempt = {"action": "terminate_cleanup", "at_monotonic": time.monotonic()}
            record["actions"].append(attempt)
            try:
                process.terminate()
                attempt["result"] = "sent"
            except Exception as error:
                attempt["result"] = "failed"
                attempt["error"] = type(error).__name__
                errors.append("terminate failed")
            try:
                process.wait(timeout=2)
                attempt["exit"] = process.returncode
            except subprocess.TimeoutExpired:
                attempt["result"] = "timed_out"
            except Exception as error:
                attempt["result"] = "failed"
                attempt["error"] = type(error).__name__
                errors.append("terminate wait failed")
        if process.poll() is None:
            attempt = {"action": "kill_cleanup", "at_monotonic": time.monotonic()}
            record["actions"].append(attempt)
            try:
                process.kill()
                attempt["result"] = "sent"
            except Exception as error:
                attempt["result"] = "failed"
                attempt["error"] = type(error).__name__
                errors.append("kill failed")
            try:
                process.wait(timeout=2)
                attempt["exit"] = process.returncode
            except subprocess.TimeoutExpired:
                attempt["result"] = "timed_out"
            except Exception as error:
                attempt["result"] = "failed"
                attempt["error"] = type(error).__name__
                errors.append("kill wait failed")
        try:
            self._drain(process, record)
        except Exception as error:
            errors.append(f"stream drain failed: {type(error).__name__}")
        record["exit"] = process.returncode
        record["reaped"] = process.poll() is not None
        record["signal"] = -process.returncode if process.returncode is not None and process.returncode < 0 else None
        if not record["reaped"]:
            errors.append("process remained unreaped")
        for name, stream in (("stdin", process.stdin), ("stdout", process.stdout), ("stderr", process.stderr)):
            if stream is None:
                continue
            if stream.closed:
                record.setdefault("descriptor_closes", []).append({"stream": name, "closed": True, "already_closed": True})
                continue
            try:
                stream.close()
                record.setdefault("descriptor_closes", []).append({"stream": name, "closed": True})
            except Exception as error:
                record.setdefault("descriptor_closes", []).append({"stream": name, "closed": False, "error": type(error).__name__})
                errors.append(f"{name} descriptor close failed")
        for listener in self.serve["listeners"]:
            if listener.get("pid") != process.pid or listener.get("unreachable") is True:
                continue
            try:
                connection = socket.create_connection((listener["host"], listener["port"]), timeout=1)
            except ConnectionRefusedError as error:
                listener["unreachable"] = True
                listener["unreachable_result"] = type(error).__name__
            except Exception as error:
                listener["unreachable"] = False
                listener["unreachable_result"] = type(error).__name__
                errors.append("positive listener reachability was not resolved")
            else:
                listener["unreachable"] = False
                errors.append("positive listener remained reachable")
                try:
                    connection.close()
                except Exception as error:
                    errors.append(f"listener probe close failed: {type(error).__name__}")
        record["cleanup_complete"] = record["reaped"] and not errors and all(item.get("unreachable") is True for item in self.serve["listeners"] if item.get("pid") == process.pid)
        if "completed_monotonic" not in record:
            record["completed_monotonic"] = time.monotonic()
            record["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            record["elapsed_seconds"] = record["completed_monotonic"] - record["started_at_monotonic"]
        try:
            self._save_evidence()
        except Exception as error:
            errors.append(f"evidence save failed: {type(error).__name__}")
        if raise_errors and errors:
            self.fail(f"cleanup recorded {len(errors)} error(s) for {record['name']}")

    def _save_evidence(self):
        self.inner._save_evidence()
        artifact = Path(self.inner.artifact_dir) / "serve-public-evidence.json"
        artifact.write_text(json.dumps(self.inner.evidence, sort_keys=True, indent=2) + "\n")

    def _close_occupied_listener(self, listener, record, raise_errors=False):
        try:
            listener.close()
            record["closed"] = listener.fileno() == -1
            record["closed_at_monotonic"] = time.monotonic()
        except Exception as error:
            record["closed"] = False
            record["close_error"] = type(error).__name__
            self._save_evidence()
            if raise_errors:
                raise
        self._save_evidence()
        if raise_errors:
            self.assertTrue(record["closed"], "occupied listener descriptor did not close")

    def _request(self, record, url, method="GET", password="mcp-list-test-password", origin=None, preflight=False, timeout=10):
        started = time.monotonic()
        deadline = started + timeout
        headers = {}
        if password is not None:
            headers["Authorization"] = "Basic " + base64.b64encode(f"opencode:{password}".encode()).decode()
        if origin:
            headers["Origin"] = origin
        if preflight:
            headers["Access-Control-Request-Method"] = "GET"
            headers["Access-Control-Request-Headers"] = "authorization"
            method = "OPTIONS"
        request = urllib.request.Request(url, method=method, headers=headers)
        status = None
        body = bytearray()
        response_headers = {}
        read_error = None
        read_error_class = None
        timed_out = False
        body_complete = True
        def read_response(response):
            nonlocal read_error, read_error_class, timed_out, body_complete
            while True:
                try:
                    chunk = response.read(65536)
                except http.client.IncompleteRead as error:
                    body.extend(error.partial)
                    read_error = "incomplete response body"
                    read_error_class = type(error).__name__
                    body_complete = False
                    break
                except OSError as error:
                    read_error = str(error)
                    read_error_class = type(error).__name__
                    timed_out = isinstance(error, TimeoutError)
                    body_complete = False
                    break
                if not chunk:
                    break
                body.extend(chunk)
                if time.monotonic() > deadline:
                    read_error = "HTTP deadline exceeded"
                    read_error_class = "TimeoutError"
                    timed_out = True
                    body_complete = False
                    break
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                response_headers = {key.lower(): value for key, value in response.headers.items()}
                read_response(response)
        except urllib.error.HTTPError as error:
            status = error.code
            response_headers = {key.lower(): value for key, value in error.headers.items()} if error.headers else {}
            read_response(error)
        except (OSError, TimeoutError) as error:
            read_error = str(error)
            read_error_class = type(error).__name__
            timed_out = isinstance(error, TimeoutError)
            body_complete = False
        except Exception as error:
            read_error = str(error)
            read_error_class = type(error).__name__
            body_complete = False
        if body_complete and "content-length" in response_headers:
            try:
                expected_length = int(response_headers["content-length"])
            except ValueError:
                read_error = "invalid Content-Length"
                read_error_class = "InvalidContentLength"
                body_complete = False
            else:
                if len(body) != expected_length:
                    read_error = "response body shorter than Content-Length"
                    read_error_class = "IncompleteRead"
                    body_complete = False
        completed = time.monotonic()
        item = {
            "url": url,
            "method": method,
            "origin": origin,
            "auth_mode": "missing" if password is None else "wrong" if password == "wrong-owned-password" else "good",
            "preflight_requested_method": "GET" if preflight else None,
            "preflight_requested_headers": "authorization" if preflight else None,
            "status": status,
            "body": body.decode("utf-8", "replace"),
            "body_bytes": len(body),
            "body_base64": base64.b64encode(body).decode(),
            "headers": response_headers,
            "read_error": read_error,
            "read_error_class": read_error_class,
            "timed_out": timed_out,
            "body_complete": body_complete,
            "elapsed_seconds": completed - started,
            "started_monotonic": started,
            "completed_monotonic": completed,
            "deadline_seconds": timeout,
            "deadline_breached": completed > deadline,
        }
        record["http"].append(item)
        self._save_evidence()
        self.assertIsNone(item["read_error"], "HTTP response read failed")
        self.assertFalse(item["timed_out"], "HTTP request exceeded its deadline")
        self.assertFalse(item["deadline_breached"], "HTTP request completed after its deadline")
        return item

    def _await_ready(self, process, record, url, deadline):
        record["health_timed_out"] = False
        last = None
        while time.monotonic() < deadline:
            last = self._request(record, url + "/api/info", timeout=max(0.01, min(10, deadline - time.monotonic())))
            if last["status"] == 200:
                record["health_ready_monotonic"] = time.monotonic()
                record["startup_elapsed_seconds"] = record["health_ready_monotonic"] - record["started_at_monotonic"]
                self._save_evidence()
                self.assertLessEqual(record["health_ready_monotonic"], deadline, "health readiness exceeded startup deadline")
                return last
            self.assertEqual(last["status"], 503, "unexpected readiness response status")
            try:
                health = json.loads(last["body"])
            except ValueError:
                self.fail("503 readiness response did not contain a JSON health object")
            self.assertIsInstance(health, dict)
            self.assertEqual(health.get("version"), "local")
            self.assertIs(type(health.get("pid")), int)
            self.assertEqual(health["pid"], process.pid)
            self.assertIsInstance(health.get("urls"), list)
            self.assertTrue(all(isinstance(item, str) for item in health["urls"]))
            self.assertIn(url, health["urls"])
            self.assertIsInstance(health.get("paths"), dict)
            self.assertIsInstance(health["paths"].get("tmp"), str)
            time.sleep(min(0.25, max(0, deadline - time.monotonic())))
        record["health_timed_out"] = True
        self._save_evidence()
        self.fail("server did not become ready within 90 seconds")

    def _verify_ready_http(self, process, record, url, deadline):
        info = self._await_ready(process, record, url, deadline)
        try:
            health = json.loads(info["body"])
        except ValueError:
            self.fail("/api/info returned malformed JSON")
        self.assertIsInstance(health, dict)
        self.assertIsInstance(health.get("version"), str)
        self.assertEqual(health["version"], "local")
        self.assertIs(type(health["pid"]), int)
        self.assertGreater(health["pid"], 0)
        self.assertEqual(health["pid"], process.pid)
        self.assertIsInstance(health["urls"], list)
        self.assertTrue(all(isinstance(item, str) for item in health["urls"]))
        self.assertIn(url, health["urls"])
        self.assertIsInstance(health["paths"], dict)
        self.assertIsInstance(health["paths"].get("tmp"), str)
        self.serve["http_info"].append({"pid": health["pid"], "version": health["version"], "urls": health["urls"]})
        for password in (None, "wrong-owned-password"):
            denied = self._request(record, url + "/api/info", password=password)
            self.assertEqual(denied["status"], 401)
            self.assertEqual(denied["body"], "")
            self.assertEqual(denied["headers"].get("www-authenticate"), 'Basic realm="Secure Area"')
        active = self._request(record, url + "/api/session/active")
        self.assertEqual(active["status"], 200)
        self.assertEqual(json.loads(active["body"]), {"data": {}})

    def _url(self, line):
        self.assertTrue(line.startswith("http://"), line)
        self.assertTrue(line.endswith("\n"), line)
        return line[:-1]

    def _assert_config_unchanged(self):
        current = self.config_path.read_bytes() if self.config_path.exists() else None
        self.serve["bootstrap_config_after_base64"] = base64.b64encode(current).decode() if current is not None else None
        self.serve["bootstrap_config_after_sha256"] = hashlib.sha256(current).hexdigest() if current is not None else None
        self._save_evidence()
        self.assertTrue(current == self.config_before, "owned bootstrap opencode.json changed")

    def _assert_service_stopped(self, name):
        status = self.inner._service_status()
        self.results.append({"name": name, **status})
        self._save_evidence()
        self._assert_completed(status)
        self.assertEqual(status["exit"], 0)
        self.assertEqual(status["stdout"], "stopped\n")
        self.assertEqual(status["stderr"], "")

    def _assert_completed(self, result):
        self.assertTrue(result["process_started"])
        self.assertFalse(result["timed_out"])
        self.assertTrue(result["reaped"])

    def test_serve(self):
        password = "mcp-list-test-password"

        with nullcontext():
            process, record = self._start("foreground", ["serve", "--hostname", "127.0.0.1", "--port", "0"], self._env({"OPENCODE_PASSWORD": password}))
            self.assertTrue(self._read_until(process, record, "stdout", b"\n", record["startup_deadline_monotonic"]), "missing listening announcement")
            line = record["stdout_bytes"].split("\n", 1)[0] + "\n"
            url = self._url(line.removeprefix("server listening on "))
            listener = urlsplit(url)
            self.serve["listeners"].append({"pid": process.pid, "host": listener.hostname, "port": listener.port, "url": url})
            self._save_evidence()
            self.assertEqual(line, f"server listening on {url}\n")
            self._verify_ready_http(process, record, url, record["startup_deadline_monotonic"])
            self._finish(process, record, 10, action="SIGINT")
            self._ensure_reaped(process, record)
            self.assertTrue(record["cleanup_complete"], "foreground listener/process cleanup incomplete")
            self.assertEqual(record["exit"], 130)
            self.assertIsNone(record["signal"])
            self.assertEqual(record["stdout_bytes"], f"server listening on {url}\n")
            self.assertEqual(record["stderr_bytes"], "")
            self._assert_service_stopped("service_status_after_foreground")
            self._assert_config_unchanged()

        with nullcontext():
            args = ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", "0", "--cors", "https://serve-one.invalid", "--cors", "https://serve-two.invalid"]
            process, record = self._start("stdio", args, self._env({"OPENCODE_PASSWORD": password}))
            self.assertTrue(self._read_until(process, record, "stdout", b"\n", record["startup_deadline_monotonic"]), "missing stdio URL announcement")
            line = record["stdout_bytes"].split("\n", 1)[0] + "\n"
            payload = json.loads(line)
            self.assertEqual(set(payload), {"url"})
            url = payload["url"]
            listener = urlsplit(url)
            self.serve["listeners"].append({"pid": process.pid, "host": listener.hostname, "port": listener.port, "url": url})
            self._save_evidence()
            self.assertEqual(line, json.dumps({"url": url}, separators=(",", ":")) + "\n")
            self._verify_ready_http(process, record, url, record["startup_deadline_monotonic"])
            allowed = ("https://serve-one.invalid", "https://serve-two.invalid")
            for origin in allowed:
                get = self._request(record, url + "/api/info", origin=origin)
                self.assertEqual(get["status"], 200)
                self.assertEqual(get["headers"].get("access-control-allow-origin"), origin)
                self._assert_vary(get["headers"].get("vary"), {"Origin", "Accept-Encoding"})
                preflight = self._request(record, url + "/api/info", origin=origin, preflight=True)
                self.assertEqual(preflight["status"], 204)
                self.assertEqual(preflight["body"], "")
                self.assertEqual(preflight["headers"].get("access-control-allow-origin"), origin)
                self._assert_vary(preflight["headers"].get("vary"), {"Access-Control-Request-Headers"})
                self.assertEqual(set(self._tokens(preflight["headers"].get("access-control-allow-methods"))), {"GET", "HEAD", "PUT", "PATCH", "POST", "DELETE"})
                self.assertEqual(set(self._tokens(preflight["headers"].get("access-control-allow-headers"))), {"AUTHORIZATION"})
                self.assertEqual(preflight["headers"].get("access-control-max-age"), "86400")
            blocked = "https://serve-blocked.invalid"
            blocked_get = self._request(record, url + "/api/info", origin=blocked)
            self.assertEqual(blocked_get["status"], 200)
            self.assertNotIn("access-control-allow-origin", blocked_get["headers"])
            self._assert_vary(blocked_get["headers"].get("vary"), {"Accept-Encoding"})
            blocked_options = self._request(record, url + "/api/info", origin=blocked, preflight=True)
            self.assertEqual(blocked_options["status"], 204)
            self.assertEqual(blocked_options["body"], "")
            self.assertNotIn("access-control-allow-origin", blocked_options["headers"])
            self._assert_vary(blocked_options["headers"].get("vary"), {"Access-Control-Request-Headers"})
            self._finish(process, record, 10, close_stdin=True)
            self._ensure_reaped(process, record)
            self.assertTrue(record["cleanup_complete"], "stdio listener/process cleanup incomplete")
            self.assertEqual(record["exit"], 0)
            self.assertEqual(record["stdout_bytes"], line)
            self.assertEqual(record["stderr_bytes"], "")
            self._assert_service_stopped("service_status_after_stdio")
            self._assert_config_unchanged()

        with nullcontext():
            configured = self.inner._service_command(["set", "password", password])
            self.results.append({"name": "service_set_password", **configured})
            self._save_evidence()
            self._assert_completed(configured)
            self.assertEqual(configured["exit"], 0)
            self.inner.service_maybe_started = True
            process, record = self._start("service", ["serve", "--service", "--hostname", "127.0.0.1", "--port", "0"], self._env(remove=("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD")))
            self.assertTrue(self._read_until(process, record, "stdout", b"\n", record["startup_deadline_monotonic"]), "missing service URL announcement")
            line = record["stdout_bytes"].split("\n", 1)[0] + "\n"
            url = self._url(line.removeprefix("server listening on "))
            listener = urlsplit(url)
            self.serve["listeners"].append({"pid": process.pid, "host": listener.hostname, "port": listener.port, "url": url})
            self._save_evidence()
            self.assertEqual(line, f"server listening on {url}\n")
            status = self.inner._service_status()
            self.results.append({"name": "service_status_running", **status})
            self._save_evidence()
            self._assert_completed(status)
            self.assertEqual(status["exit"], 0)
            self.assertEqual(status["stdout"], url + "\n")
            self.assertEqual(status["stderr"], "")
            self._verify_ready_http(process, record, url, record["startup_deadline_monotonic"])
            stopped = self.inner._service_command(["stop"])
            self.results.append({"name": "service_stop", **stopped})
            self._save_evidence()
            self._assert_completed(stopped)
            self.assertEqual(stopped["exit"], 0)
            self.assertEqual(stopped["stdout"], "")
            self.assertEqual(stopped["stderr"], "")
            self._finish(process, record, 10, deadline_monotonic=stopped["completed_monotonic"] + 10)
            self._ensure_reaped(process, record)
            self.assertTrue(record["cleanup_complete"], "service listener/process cleanup incomplete")
            self.assertEqual(record["exit"], 130)
            self.assertIsNone(record["signal"])
            self.assertEqual(record["stdout_bytes"], line)
            self.assertEqual(record["stderr_bytes"], "")
            final_status = self.inner._service_status()
            self.results.append({"name": "service_status_stopped", **final_status})
            self._save_evidence()
            self._assert_completed(final_status)
            self.assertEqual(final_status["exit"], 0)
            self.assertEqual(final_status["stdout"], "stopped\n")
            self.assertEqual(final_status["stderr"], "")
            self.assertLessEqual(final_status["completed_monotonic"] - stopped["completed_monotonic"], 10)
            self._assert_config_unchanged()

        with nullcontext():
            held = socket.socket()
            held.bind(("127.0.0.1", 0))
            held.listen()
            port = held.getsockname()[1]
            occupied = {"name": "occupied", "host": "127.0.0.1", "port": port, "owned": True}
            self.serve["listeners"].append(occupied)
            self.addCleanup(self._close_occupied_listener, held, occupied, True)
            process, record = self._start("occupied_port", ["serve", "--stdio", "--hostname", "127.0.0.1", "--port", str(port)], self._env({"OPENCODE_PASSWORD": password}))
            self._finish(process, record, 30)
            self._ensure_reaped(process, record)
            self.assertEqual(record["exit"], 1)
            self.assertEqual(record["stdout_bytes"], "")
            normalized = self._strip_ansi(record["stderr_bytes"])
            self.assertTrue(f"Failed to start server. Is port {port} in use?" in normalized, "missing occupied-port diagnostic")
            self.assertTrue(self._socket_alive(held))
            probe = socket.create_connection(("127.0.0.1", port), timeout=1)
            try:
                accepted, _ = held.accept()
                accepted.close()
                self.serve["listeners"][-1]["preserved"] = True
            finally:
                probe.close()
            self.assertTrue(occupied["preserved"], "occupied listener did not remain available")
            self._close_occupied_listener(held, occupied)
            self.assertTrue(record["cleanup_complete"], "occupied-port process cleanup incomplete")
            self._assert_service_stopped("service_status_after_occupied_port")
            self._assert_config_unchanged()

        with nullcontext():
            process, record = self._start("conflict", ["serve", "--service", "--stdio", "--hostname", "127.0.0.1", "--port", "0"], self._env(remove=("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD")), stdin=subprocess.DEVNULL)
            self._finish(process, record, 30)
            self._ensure_reaped(process, record)
            self.assertTrue(record["cleanup_complete"], "conflict process cleanup incomplete")
            self.assertEqual(record["exit"], 1)
            self.assertEqual(record["stdout_bytes"], "")
            self.assertTrue("Error: --service and --stdio cannot be combined" in record["stderr_bytes"].splitlines(), "missing incompatible-flags diagnostic")
            self.assertNotIn("http://", record["stdout_bytes"])
            self._assert_service_stopped("service_status_after_conflict")
            self._assert_config_unchanged()

        self._save_evidence()
        self._assert_config_unchanged()
        self.assertEqual(len(self.serve["http_info"]), 3)
        self.assertTrue(all(record["reaped"] and record["cleanup_complete"] and not record.get("cleanup_errors") for record in self.serve["processes"]), "owned process cleanup incomplete")
        self.assertTrue(all(listener.get("unreachable") is True or listener.get("closed") is True for listener in self.serve["listeners"]), "owned listener cleanup incomplete")

    def _assert_vary(self, value, expected):
        self.assertEqual({token.strip().lower() for token in (value or "").split(",") if token.strip()}, {item.lower() for item in expected})

    def _tokens(self, value):
        return [token.strip().upper() for token in (value or "").split(",") if token.strip()]

    def _strip_ansi(self, value):
        import re

        return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)

    def _socket_alive(self, sock):
        return sock.fileno() >= 0
