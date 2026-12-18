"""Public plugin rollback isolation and registration checks."""

import base64
import hashlib
import http.client
import json
import os
import queue
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


PUBLIC_SHA256 = "fd5727cfbe21b03d9954365ef8d079dfc99801e519756cf2cf9ec40c8db1e9ce"
PRIVATE_MARKER = "FIXTURE_PRIVATE_ROLLBACK"


class EventCapture:
    def __init__(self, base_url, basic, root):
        self.connection = http.client.HTTPConnection("127.0.0.1", self.port(base_url), timeout=60)
        query = urllib.parse.urlencode({"location[directory]": str(root)})
        self.connection.request("GET", "/api/event?" + query,
                                headers={"Authorization": basic, "Accept": "text/event-stream"})
        self.response = self.connection.getresponse()
        if self.response.status != 200 or "text/event-stream" not in self.response.getheader("Content-Type", ""):
            self.connection.close()
            raise AssertionError("event stream did not open with the documented response")
        self.body = bytearray()
        self.error = False
        self.eof = False
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def port(self, base_url):
        parsed = urllib.parse.urlsplit(base_url)
        if parsed.hostname != "127.0.0.1" or parsed.port is None:
            raise AssertionError("ready URL must use the loopback interface")
        return parsed.port

    def read(self):
        try:
            while True:
                chunk = self.response.read1(4096)
                if not chunk:
                    with self.lock:
                        self.eof = True
                    return
                with self.lock:
                    self.body.extend(chunk)
        except Exception:
            with self.lock:
                self.error = True
        finally:
            self.connection.close()

    def finish(self, deadline):
        self.thread.join(timeout=max(0, deadline - time.monotonic()))
        if self.thread.is_alive():
            self.connection.close()
            self.thread.join(timeout=1)
            raise AssertionError("event stream did not reach EOF after product close")
        with self.lock:
            if self.error or not self.eof:
                raise AssertionError("event stream failed before EOF")
            return bytes(self.body)

    def close(self):
        self.connection.close()
        self.thread.join(timeout=1)


class PluginRollbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-plugin-rollback-")
        self.area = Path(self.temp.name).resolve()
        self.process = None
        self.product = None
        self.event_stream = None
        self.reader_threads = []
        self.stdout_queue = queue.Queue()
        self.stdout_data = bytearray()
        self.stderr_data = bytearray()
        self.ready_buffer = bytearray()
        self.closed = False
        self.profile = None
        self.package_snapshots = {}
        self.private_bytes = PRIVATE_MARKER.encode("utf-8")
        root_value = os.environ.get("OPENCODE_TEST_ROLLBACK_ROOT")
        self.assertTrue(root_value and Path(root_value).is_absolute(),
                        "absolute OPENCODE_TEST_ROLLBACK_ROOT is required")
        root = Path(root_value)
        self.input_paths = {name: root / name for name in ("public.json", "healthy.js", "broken.js")}
        raw = self.input_paths["public.json"].read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PUBLIC_SHA256,
                         "public rollback JSON SHA-256 mismatch")
        self.public_bytes = raw
        self.public = json.loads(raw)
        self.assertEqual(self.public.get("failure", {}).get("version"), "2.3.2",
                         "public rollback fixture version mismatch")
        self.input_bytes = {name: path.read_bytes() for name, path in self.input_paths.items()}
        for key in ("healthy", "broken"):
            self.assertEqual(hashlib.sha256(self.input_bytes[key + ".js"]).hexdigest(),
                             self.public["failure"]["fixtures"][key],
                             "public plugin source SHA-256 mismatch: " + key)

    def tearDown(self):
        self.cleanup_product()
        for thread in self.reader_threads:
            thread.join(timeout=2)
        if self.event_stream is not None:
            self.event_stream.close()
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.temp.cleanup()

    def test_failed_registration_rolls_back_partial_entries(self):
        self.run_profile("failure", "failure", "ordinary")

    def test_successful_registration_keeps_both_plugins(self):
        self.run_profile("control", "control", "disabled")

    def test_static_goal_command_survives_plugin_failure(self):
        self.run_profile("static-goal", "failure", "static")

    def run_profile(self, name, expected_name, goal_mode):
        self.goal_mode = goal_mode
        self.profile = self.create_profile(name, expected_name, goal_mode)
        expected_profile = self.public[expected_name]
        packages = self.make_packages()
        unused_url = self.unused_loopback_url()
        self.start_product(self.profile, packages, unused_url)
        self.event_stream = EventCapture(self.base_url, self.basic, self.profile["root"])
        self.check_private_absent(self.event_stream.response.headers.as_bytes(), "event stream headers")

        terminal_deadline = time.monotonic() + 35
        expected_ordinary, failed_ref = self.wait_terminal_profile(
            expected_profile, packages, goal_mode, terminal_deadline)
        for case_index, case in enumerate(expected_profile["cases"]):
            plugin_records = self.get_catalog("plugin")
            command_records = self.get_catalog("command")
            integration_records = self.get_catalog("integration")
            failed_ref = self.check_plugin_records(expected_profile, case, packages, plugin_records,
                                                   failed_ref, case_index)
            expected_ordinary = self.check_command_records(case, command_records, expected_ordinary, goal_mode)
            self.check_integration_records(case, integration_records)
            self.check_rpc_case(case, "healthy", case_index)
            self.check_rpc_case(case, "broken", case_index)
            self.check_markers(case["markers"])
            self.check_private_absent(self.stdout_data + self.stderr_data, "server output")

        self.check_state_rpc_unavailable()
        self.check_goal_rpc(goal_mode)
        expected_markers = expected_profile["cases"][-1]["markers"]
        self.check_markers(expected_markers)
        self.close_product()
        self.check_markers(expected_profile["final_markers"])
        stream_bytes = self.event_stream.finish(self.close_deadline)
        self.event_stream = None
        self.check_private_absent(stream_bytes, "event stream")
        self.check_private_absent(self.stdout_data + self.stderr_data, "server output")
        self.assert_sources_unchanged(packages)

    def create_profile(self, name, expected_name, goal_mode):
        profile_root = self.area / name
        root = (profile_root / "ROOT").resolve()
        control = profile_root / "control"
        profile = {
            "root": root,
            "control": control,
            "db": control / "state.sqlite",
            "home": control / "home",
            "config": control / "xdg-config",
            "data": control / "xdg-data",
            "cache": control / "xdg-cache",
            "state": control / "xdg-state",
            "tmp": control / "tmp",
            "external_config": control / "external-config.json",
        }
        for key in ("root", "control", "home", "config", "data", "cache", "state", "tmp"):
            profile[key].mkdir(parents=True, exist_ok=True)
        if expected_name == "control":
            allow = root / "allow"
            allow.write_text("yes", encoding="utf-8")
            profile["allow_expected"] = b"yes"
        else:
            allow = root / "allow"
            self.assertFalse(allow.exists(), "failure profile must not have allow input")
            profile["allow_expected"] = None
        profile["allow_path"] = allow
        external_config = {"commands": {"ordinary-check": {
            "template": "ORDINARY", "description": "ORDINARY",
        }}}
        if goal_mode == "disabled":
            external_config["plugins"] = ["-opencode.goal"]
        if goal_mode == "static":
            external_config["commands"]["goal"] = {
                "template": "STATIC_GOAL\n", "description": "STATIC_GOAL",
            }
        external_bytes = json.dumps(external_config, separators=(",", ":")).encode("utf-8")
        profile["external_config"].write_bytes(external_bytes)
        profile["external_config_bytes"] = external_bytes
        return profile

    def make_packages(self):
        values = {}
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST",
                     "OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT"):
            value = os.environ.get(name)
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
            values[name] = Path(value)
        for name in ("OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT"):
            self.assertTrue(values[name].is_dir(), "public SDK dependency root is unavailable")
        self.runtime = values
        result = {}
        for name in ("healthy", "broken"):
            package = self.profile["control"] / "packages" / name
            package.mkdir(parents=True)
            (package / "node_modules" / "@opencode").mkdir(parents=True)
            (package / "node_modules" / "@opencode" / "plugin").symlink_to(
                values["OPENCODE_TEST_PLUGIN_ROOT"], target_is_directory=True)
            (package / "node_modules" / "effect").symlink_to(
                values["OPENCODE_TEST_EFFECT_ROOT"], target_is_directory=True)
            (package / "package.json").write_text(json.dumps({
                "name": "fixture-" + name, "version": "1.0.0", "type": "module",
            }, separators=(",", ":")), encoding="utf-8")
            source = self.input_bytes[name + ".js"]
            (package / "server.js").write_bytes(source)
            self.package_snapshots[package] = {
                "package.json": (package / "package.json").read_bytes(),
                "server.js": source,
            }
            self.assertEqual((package / "server.js").read_bytes(), source,
                             "plugin package copy differs from public source: " + name)
            result[name] = package
        return result

    def unused_loopback_url(self):
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        finally:
            probe.close()
        return "http://127.0.0.1:" + str(port) + "/v1"

    def start_product(self, profile, packages, unused_url):
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["config"]),
            "XDG_DATA_HOME": str(profile["data"]),
            "XDG_CACHE_HOME": str(profile["cache"]),
            "XDG_STATE_HOME": str(profile["state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_CONFIG": str(profile["external_config"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        command = [
            str(self.runtime["OPENCODE_RUST_BIN"]), "serve", "--port", "0",
            "--db", str(profile["db"]), "--directory", str(profile["root"]),
            "--base-url", unused_url, "--model", "fixture-unused",
            "--bun", str(self.runtime["OPENCODE_BUN"]), "--host", str(self.runtime["OPENCODE_BRIDGE_HOST"]),
            "--tui-compat", "on", "--tool-policy", "none", "--max-steps", "1",
            "--plugin-mode", "effect", "--plugin", str(packages["healthy"]),
            "--plugin", str(packages["broken"]),
        ]
        self.process = subprocess.Popen(command, cwd=profile["root"], env=env,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, start_new_session=True)
        self.token = token
        self.stdout_thread = threading.Thread(target=self.read_output,
                                              args=(self.process.stdout, self.stdout_data, "stdout"), daemon=True)
        self.stderr_thread = threading.Thread(target=self.read_output,
                                              args=(self.process.stderr, self.stderr_data, "stderr"), daemon=True)
        self.reader_threads.extend((self.stdout_thread, self.stderr_thread))
        self.stdout_thread.start()
        self.stderr_thread.start()
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            newline = self.ready_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.ready_buffer[:newline])
                del self.ready_buffer[:newline + 1]
                try:
                    event = json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(event, dict) and event.get("event") == "ready":
                    ready_url = event.get("url")
                    self.assertTrue(isinstance(ready_url, str), "ready URL was missing")
                    parsed = urllib.parse.urlsplit(ready_url)
                    self.assertEqual(parsed.scheme, "http", "ready URL scheme")
                    self.assertEqual(parsed.hostname, "127.0.0.1", "ready URL host")
                    self.base_url = ready_url.rstrip("/")
                    self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
                    return
            if self.process.poll() is not None:
                self.fail("server exited before ready")
            try:
                label, chunk = self.stdout_queue.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if label == "stdout" and chunk:
                self.ready_buffer.extend(chunk)
        self.fail("server ready event exceeded 70 seconds")

    def read_output(self, stream, target, label):
        while True:
            chunk = stream.read1(4096)
            if not chunk:
                if label == "stdout":
                    self.stdout_queue.put((label, None))
                return
            target.extend(chunk)
            if label == "stdout":
                self.stdout_queue.put((label, chunk))

    def request(self, method, path, body=None, bearer=False, timeout=10):
        headers = {"Authorization": ("Bearer " + self.token) if bearer else self.basic}
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")
        if payload is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                raw = response.read()
                self.check_private_absent(raw, "HTTP response")
                return response.status, raw, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            self.check_private_absent(raw, "HTTP error response")
            return error.code, raw, json.loads(raw) if raw else None

    def location_query(self):
        return urllib.parse.urlencode({"location[directory]": str(self.profile["root"])})

    def get_catalog(self, name, timeout=10):
        path = "/api/" + name + "?" + self.location_query()
        status, _raw, response = self.request("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "GET /api/" + name + " status")
        self.assertTrue(isinstance(response, dict), "GET /api/" + name + " envelope shape")
        self.safe_compare({"directory": str(self.profile["root"])},
                          response.get("location"), "catalog", name + ".location")
        data = response.get("data")
        self.assertTrue(isinstance(data, list), "GET /api/" + name + " data is not a list")
        if name == "command" and self.goal_mode in ("ordinary", "static"):
            self.assert_negative_command_entries(data)
        return data

    def assert_negative_command_entries(self, records):
        if self.contains_text(records, "fixture-partial"):
            self.fail("negative command inventory exposed fixture-partial")
        if self.contains_text(records, "REPLACEMENT"):
            self.fail("negative command inventory exposed replacement text")

    def check_readiness_commands(self, records, is_control, goal_mode, previous_ordinary):
        ordinary = [item for item in records if isinstance(item, dict) and item.get("name") == "ordinary-check"]
        self.assertEqual(len(ordinary), 1, "readiness ordinary-check registration count mismatch")
        ordinary_record = ordinary[0]
        self.safe_compare({"name": "ordinary-check", "description": "ORDINARY"},
                          {key: ordinary_record.get(key) for key in ("name", "description")},
                          "readiness", "ordinary-check")
        if previous_ordinary is not None:
            self.safe_compare(previous_ordinary, ordinary_record, "readiness", "ordinary-check.stable")

        shared = [item for item in records if isinstance(item, dict) and item.get("name") == "fixture-shared"]
        expected_shared = "REPLACEMENT" if is_control else "HEALTHY"
        if len(shared) > 1:
            self.fail("readiness fixture-shared command was duplicated")
        shared_ready = len(shared) == 1 and shared[0].get("description") == expected_shared
        partial = [item for item in records if isinstance(item, dict) and item.get("name") == "fixture-partial"]
        expected_partial = 1 if is_control else 0
        if len(partial) > expected_partial:
            self.fail("readiness fixture-partial command was duplicated")
        partial_ready = len(partial) == expected_partial
        if is_control and partial_ready:
            partial_ready = partial[0].get("description") == "PARTIAL"
        if not is_control and self.contains_text(records, "REPLACEMENT"):
            self.fail("negative command inventory exposed replacement text")

        goals = [item for item in records if isinstance(item, dict) and item.get("name") == "goal"]
        expected_goal_count = 0 if goal_mode == "disabled" else 1
        if len(goals) > expected_goal_count:
            self.fail("readiness goal command was duplicated")
        goal_ready = len(goals) == expected_goal_count
        if goal_ready and goals:
            description = ("STATIC_GOAL" if goal_mode == "static"
                           else "keep working until an objective is met [pause|resume|clear]")
            goal_ready = goals[0].get("description") == description
        return ordinary_record, shared_ready and partial_ready and goal_ready

    def wait_terminal_profile(self, profile, packages, goal_mode, deadline):
        expected_failed_ref = None
        previous_ordinary = None
        last_statuses = {"healthy": "missing", "broken": "missing"}
        last_commands_ready = False
        last_logs_ready = False
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            command_records = self.get_catalog("command", timeout=min(10, remaining))
            previous_ordinary, last_commands_ready = self.check_readiness_commands(
                command_records, profile["control"], goal_mode, previous_ordinary)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            status, _raw, response = self.request("GET", "/api/plugin?" + self.location_query(),
                                                  timeout=min(10, remaining))
            self.assertEqual(status, 200, "plugin terminal poll status")
            if time.monotonic() > deadline:
                break
            self.safe_compare({"directory": str(self.profile["root"])},
                              response.get("location"), "terminal-poll", "location")
            records = response.get("data")
            self.assertTrue(isinstance(records, list), "plugin terminal poll data shape")
            relevant = [item for item in records if isinstance(item, dict)
                        and item.get("id") in ("fixture.healthy", "fixture.broken")]
            by_id = {item.get("id"): item for item in relevant}
            expected_statuses = {"healthy": "active", "broken": "active" if profile["control"] else "failed"}
            last_statuses = {}
            for name in ("healthy", "broken"):
                plugin = by_id.get("fixture." + name)
                state = plugin.get("state") if isinstance(plugin, dict) else None
                last_statuses[name] = state.get("status") if isinstance(state, dict) else "missing"
            plugins_ready = len(relevant) == 2 and set(by_id) == {"fixture.healthy", "fixture.broken"} \
                and all(last_statuses[name] == expected_statuses[name] for name in ("healthy", "broken"))
            for name in ("healthy", "broken"):
                actual = by_id.get("fixture." + name)
                if isinstance(actual, dict):
                    source = actual.get("source")
                    path = source.get("path") if isinstance(source, dict) else None
                    self.safe_compare(str(packages[name]), path,
                                      "readiness", "plugin." + name + ".source.path")
            if plugins_ready:
                broken_state = by_id["fixture.broken"].get("state", {})
                if expected_statuses["broken"] == "failed":
                    self.safe_compare(profile["cases"][0]["plugins"][1]["state"]["error"],
                                      broken_state.get("error"), "readiness", "broken.error")
                    ref = broken_state.get("ref")
                    if not (isinstance(ref, str) and ref and ref != "<ref>"):
                        plugins_ready = False
                    else:
                        if expected_failed_ref is not None:
                            self.safe_compare(expected_failed_ref, ref, "readiness", "broken.ref.stable")
                        expected_failed_ref = ref
                if not plugins_ready:
                    last_logs_ready = self.logs_match(profile["cases"][0]["markers"])
                    time.sleep(min(0.05, max(0, deadline - time.monotonic())))
                    continue
                expected_markers = profile["cases"][0]["markers"]
                last_logs_ready = self.logs_match(expected_markers)
                if last_commands_ready and last_logs_ready:
                    return previous_ordinary, expected_failed_ref
            else:
                last_logs_ready = self.logs_match(profile["cases"][0]["markers"])
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("inventory not ready in 35s: healthy=" + str(last_statuses["healthy"])
                  + ", broken=" + str(last_statuses["broken"])
                  + ", commands_ready=" + str(last_commands_ready)
                  + ", logs_ready=" + str(last_logs_ready))

    def logs_match(self, expected):
        for name in ("healthy", "broken"):
            path = self.profile["root"] / (name + ".log")
            if not path.is_file():
                return False
            try:
                actual = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                return False
            if actual != expected[name]:
                return False
        return True

    def contains_text(self, value, text):
        if isinstance(value, str):
            return text in value
        if isinstance(value, dict):
            return any(self.contains_text(item, text) for item in value.values())
        if isinstance(value, list):
            return any(self.contains_text(item, text) for item in value)
        return False

    def check_plugin_records(self, profile, case, packages, records, previous_ref, case_index):
        relevant = [item for item in records if isinstance(item, dict)
                    and item.get("id") in ("fixture.healthy", "fixture.broken")]
        expected_plugins = case["plugins"]
        self.assertEqual(len(relevant), len(expected_plugins), "fixture plugin inventory count mismatch")
        self.assertEqual([item.get("id") for item in relevant],
                         [item["id"] for item in expected_plugins], "fixture plugin order mismatch")
        actual_ref = previous_ref
        for expected, actual in zip(expected_plugins, relevant):
            name = "healthy" if expected["id"] == "fixture.healthy" else "broken"
            self.safe_compare(expected["id"], actual.get("id"), "probe-" + str(case_index), "plugin.id")
            self.safe_compare({"type": "local", "path": str(packages[name])},
                              {key: actual.get("source", {}).get(key) for key in ("type", "path")},
                              "probe-" + str(case_index), "plugin." + name + ".source")
            self.safe_compare(expected["features"], actual.get("features"),
                              "probe-" + str(case_index), "plugin." + name + ".features")
            expected_state = expected["state"]
            actual_state = actual.get("state")
            self.assertTrue(isinstance(actual_state, dict), "plugin state shape mismatch")
            self.safe_compare(expected_state["status"], actual_state.get("status"),
                              "probe-" + str(case_index), "plugin." + name + ".state.status")
            if expected_state["status"] == "failed":
                self.safe_compare(expected_state["error"], actual_state.get("error"),
                                  "probe-" + str(case_index), "plugin.broken.state.error")
                ref = actual_state.get("ref")
                self.assertTrue(isinstance(ref, str) and ref and ref != "<ref>",
                                "failed plugin reference was missing")
                if actual_ref is not None:
                    self.safe_compare(actual_ref, ref, "probe-" + str(case_index), "plugin.broken.state.ref")
                actual_ref = ref
        return actual_ref

    def check_command_records(self, case, records, previous_ordinary, goal_mode):
        ordinary = [item for item in records if isinstance(item, dict) and item.get("name") == "ordinary-check"]
        self.assertEqual(len(ordinary), 1, "ordinary-check registration count mismatch")
        ordinary_record = ordinary[0]
        self.safe_compare({"name": "ordinary-check", "description": "ORDINARY"},
                          {key: ordinary_record.get(key) for key in ("name", "description")},
                          "command", "ordinary-check.expected")
        if previous_ordinary is not None:
            self.safe_compare(previous_ordinary, ordinary_record, "command", "ordinary-check")
        shared_expected = next((item for item in case["commands"] if item["name"] == "fixture-shared"), None)
        shared = [item for item in records if isinstance(item, dict) and item.get("name") == "fixture-shared"]
        self.assertEqual(len(shared), 1, "fixture-shared command registration count mismatch")
        self.safe_compare(shared_expected, {key: shared[0].get(key) for key in ("name", "description")},
                          "command", "fixture-shared")
        partial_expected = next((item for item in case["commands"] if item["name"] == "fixture-partial"), None)
        partial = [item for item in records if isinstance(item, dict) and item.get("name") == "fixture-partial"]
        self.assertEqual(len(partial), 1 if partial_expected is not None else 0,
                         "fixture-partial command presence mismatch")
        if partial_expected is not None:
            self.safe_compare(partial_expected, {key: partial[0].get(key) for key in ("name", "description")},
                              "command", "fixture-partial")
        goals = [item for item in records if isinstance(item, dict) and item.get("name") == "goal"]
        if goal_mode == "disabled":
            self.assertEqual(len(goals), 0, "disabled goal command remained registered")
        else:
            self.assertEqual(len(goals), 1, "goal command registration count mismatch")
            description = ("STATIC_GOAL" if goal_mode == "static"
                           else "keep working until an objective is met [pause|resume|clear]")
            self.safe_compare({"name": "goal", "description": description},
                              {key: goals[0].get(key) for key in ("name", "description")},
                              "command", "goal")
        return ordinary_record

    def check_integration_records(self, case, records):
        expected = next((item for item in case["integrations"] if item["id"] == "fixture-partial"), None)
        actual = [item for item in records if isinstance(item, dict) and item.get("id") == "fixture-partial"]
        self.assertEqual(len(actual), 1 if expected is not None else 0,
                         "fixture-partial integration presence mismatch")
        if expected is not None:
            self.safe_compare(expected,
                              {key: actual[0].get(key) for key in ("id", "name", "methods", "connections")},
                              "integration", "fixture-partial")

    def check_rpc_case(self, case, owner, case_index):
        probe = case_index
        method = "check" if owner == "healthy" else "leaked"
        path = "/api/rpc/fixture." + owner + "/" + method + "?" + self.location_query()
        status, _raw, response = self.request("POST", path, {"input": {"probe": probe}}, timeout=10)
        expected_status, expected_body = case["rpc"][owner]
        self.assertEqual(status, expected_status, owner + " RPC status for probe " + str(probe))
        self.safe_compare(expected_body, response, "probe-" + str(probe), owner + ".rpc")

    def check_state_rpc_unavailable(self):
        path = "/api/rpc/opencode.bridge.state/get?" + self.location_query()
        status, _raw, response = self.request("POST", path, {"input": {"key": "owned"}}, timeout=10)
        self.assertEqual(status, 400, "state RPC should be unavailable")
        self.safe_compare("RpcError", response.get("_tag"), "state-rpc", "_tag")
        self.safe_compare("rpc.unavailable", response.get("type"), "state-rpc", "type")
        self.assertFalse(self.contains_key(response, "value"), "unavailable state RPC exposed a value")

    def check_goal_rpc(self, goal_mode):
        path = "/api/rpc/opencode.goal/get?" + self.location_query()
        status, _raw, response = self.request("POST", path, {"input": {}}, timeout=10)
        self.assertEqual(status, 400, "goal state RPC should be unavailable")
        expected_type = "rpc.unavailable" if goal_mode == "disabled" else "rpc.invalid_input"
        self.safe_compare("RpcError", response.get("_tag"), "goal-state-rpc", "_tag")
        self.safe_compare(expected_type, response.get("type"), "goal-state-rpc", "type")
        self.assertFalse(self.contains_key(response, "value"), "goal state RPC unexpectedly returned a value")

    def check_markers(self, expected):
        for name in ("healthy", "broken"):
            path = self.profile["root"] / (name + ".log")
            self.assertTrue(path.is_file(), "fixture lifecycle log missing: " + name)
            try:
                actual = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                self.fail("fixture lifecycle log is not UTF-8: " + name)
            self.safe_compare(expected[name], actual, "markers", name)

    def close_product(self):
        process = self.process
        self.assertIsNotNone(process, "server process missing")
        self.assertIsNone(process.poll(), "server exited before close")
        bridge_paths = {path for path in self.profile["tmp"].glob("opencode-rust-bridge-*")
                        if path.is_dir() and not path.is_symlink()}
        self.assertTrue(bridge_paths, "real bridge profile was not observed before close")
        started = time.monotonic()
        self.close_deadline = started + 10
        status, raw, response = self.request("POST", "/experimental/m2/command",
                                             {"id": "close", "op": "close"}, bearer=True, timeout=10)
        self.assertEqual(status, 200, "M2 close HTTP status")
        self.safe_compare({"id": "close", "ok": True, "result": None}, response,
                          "close", "response")
        self.check_private_absent(raw, "M2 close response")
        deadline = self.close_deadline
        try:
            code = process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            self.fail("M2 close exceeded ten seconds")
        self.assertEqual(code, 0, "server exit code")
        for thread in self.reader_threads:
            thread.join(timeout=max(0, deadline - time.monotonic()))
            self.assertFalse(thread.is_alive(), "server output did not reach EOF")
        while time.monotonic() < deadline:
            remaining = {path for path in bridge_paths if path.exists() or path.is_symlink()}
            all_paths = {path for path in self.profile["tmp"].glob("opencode-rust-bridge-*")
                         if path.exists() or path.is_symlink()}
            if not remaining and not all_paths:
                break
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.assertFalse(any(path.exists() or path.is_symlink() for path in bridge_paths),
                         "real bridge profile remained after close")
        self.assertFalse(any(self.profile["tmp"].glob("opencode-rust-bridge-*")),
                         "bridge profile remained before temp cleanup")
        self.assertLessEqual(time.monotonic() - started, 10, "close and profile cleanup exceeded ten seconds")
        self.closed = True

    def cleanup_product(self):
        if self.process is None or self.process.poll() is not None:
            return
        if hasattr(self, "base_url") and hasattr(self, "token"):
            try:
                body = json.dumps({"id": "teardown-close", "op": "close"}).encode("utf-8")
                request = urllib.request.Request(self.base_url + "/experimental/m2/command", data=body,
                                                 headers={"Authorization": "Bearer " + self.token,
                                                          "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(request, timeout=3) as response:
                    response.read()
                self.process.wait(timeout=3)
            except Exception:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=3)
        else:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)

    def check_input_files_unchanged(self):
        for name, expected in self.input_bytes.items():
            path = self.input_paths[name]
            self.assertEqual(path.read_bytes(), expected, "public rollback input changed: " + name)
        self.assertEqual(hashlib.sha256(self.input_paths["public.json"].read_bytes()).hexdigest(), PUBLIC_SHA256,
                         "public rollback JSON SHA changed")
        self.assertEqual(self.profile["external_config"].read_bytes(), self.profile["external_config_bytes"],
                         "external config changed during run")
        allow_path = self.profile["allow_path"]
        if self.profile["allow_expected"] is None:
            self.assertFalse(allow_path.exists(), "failure allow file appeared or changed")
        else:
            self.assertTrue(allow_path.is_file(), "control allow file disappeared")
            self.assertEqual(allow_path.read_bytes(), self.profile["allow_expected"],
                             "control allow file changed")

    def check_private_absent(self, value, label):
        raw = value if isinstance(value, bytes) else bytes(value)
        if self.private_bytes in raw:
            self.fail("private rollback marker appeared in " + label)

    def contains_key(self, value, key):
        if isinstance(value, dict):
            return key in value or any(self.contains_key(item, key) for item in value.values())
        if isinstance(value, list):
            return any(self.contains_key(item, key) for item in value)
        return False

    def safe_compare(self, expected, actual, label, field):
        def diff(left, right, path):
            if type(left) is not type(right):
                return path, "type"
            if isinstance(left, dict):
                if set(left) != set(right):
                    return path, "shape"
                for key in left:
                    mismatch = diff(left[key], right[key], path + "." + str(key))
                    if mismatch:
                        return mismatch
                return None
            if isinstance(left, list):
                if len(left) != len(right):
                    return path, "length"
                for index, (left_item, right_item) in enumerate(zip(left, right)):
                    mismatch = diff(left_item, right_item, path + "[" + str(index) + "]")
                    if mismatch:
                        return mismatch
                return None
            if left != right:
                return path, "value"
            return None

        mismatch = diff(expected, actual, field)
        if mismatch:
            self.fail(label + " mismatch at " + mismatch[0] + " (" + mismatch[1] + ")")

    def assert_sources_unchanged(self, packages):
        for name in ("healthy", "broken"):
            self.assertEqual((packages[name] / "server.js").read_bytes(), self.input_bytes[name + ".js"],
                             "copied plugin source changed: " + name)
            snapshot = self.package_snapshots[packages[name]]
            for file_name, original in snapshot.items():
                self.assertEqual((packages[name] / file_name).read_bytes(), original,
                                 "plugin package input changed: " + name + "/" + file_name)
        self.check_input_files_unchanged()


if __name__ == "__main__":
    unittest.main()
