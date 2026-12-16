"""Public CLI and HTTP checks for local plugin option normalization."""

import base64
import hashlib
import http.client
import json
import os
import queue
import re
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path


MARKER = Path("/sandbox/markers/j.json")
WARNING_FIELDS = {
    "level": "WARN",
    "path": "$.plugins.0",
    "kind": "invalid",
    "action": "skipped malformed recognized value",
}


class PluginOptionsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-plugin-options-")
        self.root = Path(self.temp.name).resolve()
        self.fixture_root = Path(os.environ.get("OPENCODE_TEST_LOCAL_FIXTURE_ROOT", ""))
        self.public_path = Path(os.environ.get("OPENCODE_TEST_PLUGIN_OPTIONS_OUTPUT", ""))
        self.assertTrue(self.fixture_root.is_absolute(), "absolute local fixture root is required")
        self.assertTrue(self.public_path.is_absolute(), "absolute public options fixture is required")
        self.assertTrue(MARKER.parent.is_dir(), "coordinator marker directory is unavailable")
        self.public_bytes = self.public_path.read_bytes()
        self.public = json.loads(self.public_bytes.decode("utf-8"))
        self.fixture_bytes = {}
        for name, digest in self.public["fixture"].items():
            path = self.fixture_root / "j" / name
            self.assertFalse(path.is_symlink(), "plugin fixture file must be ordinary")
            data = path.read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, "plugin fixture digest mismatch")
            self.fixture_bytes[path] = data
        self.assertTrue(MARKER.parent.is_dir(), "coordinator marker directory is unavailable")
        self.assertFalse(MARKER.exists(), "plugin marker must be absent before tests")
        self.process = None
        self.stdout_queue = queue.Queue()
        self.stdout_bytes = bytearray()
        self.stderr_bytes = bytearray()
        self.reader_threads = []
        self.selector = None
        self.stdout_buffer = bytearray()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        for thread in self.reader_threads:
            thread.join(timeout=3)
        if self.selector is not None:
            self.selector.close()
        if self.process is not None:
            for stream in (self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(self.json_types_equal(expected[key], actual[key]) for key in expected)
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(self.json_types_equal(left, right) for left, right in zip(expected, actual))
        return expected == actual

    def auth(self, token):
        encoded = base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
        return "Basic " + encoded

    def api_get(self, server, path, deadline):
        timeout = deadline - time.monotonic()
        self.assertGreater(timeout, 0, "API poll window elapsed before GET")
        connection = http.client.HTTPConnection(server["host"], server["port"], timeout=timeout)
        try:
            connection.request("GET", path, headers={"Authorization": self.auth(server["token"])})
            response = connection.getresponse()
            payload = response.read()
            status = response.status
        finally:
            connection.close()
        self.assertLessEqual(time.monotonic(), deadline, "API poll response arrived after deadline")
        return status, json.loads(payload)

    def output_reader(self, stream, target, queue_target=None):
        while True:
            chunk = stream.read1(4096)
            if not chunk:
                return
            target.extend(chunk)
            if queue_target is not None:
                queue_target.put(chunk)

    def stdout_json(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            newline = self.stdout_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.stdout_buffer[:newline])
                del self.stdout_buffer[:newline + 1]
                try:
                    value = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if isinstance(value, dict) and value.get("event") == "ready":
                    return value
                continue
            if self.process.poll() is not None:
                self.fail("serve exited before ready")
            try:
                chunk = self.stdout_queue.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            self.stdout_buffer.extend(chunk)
        self.fail("serve ready event not received within 70 seconds")

    def start_profile(self, name, input_value, cli_plugin=True):
        profile = self.root / name
        workspace = profile / "workspace"
        home, xdg_config, xdg_data, xdg_cache, tmp = [profile / value for value in
                                                       ("home", "xdg-config", "xdg-data", "xdg-cache", "tmp")]
        config_directory = profile / "external-config"
        for path in (workspace, home, xdg_config, xdg_data, xdg_cache, tmp, config_directory):
            path.mkdir(parents=True, exist_ok=True)
        config_file = profile / "explicit-options.json"
        config_bytes = json.dumps(input_value, ensure_ascii=False).encode("utf-8")
        config_file.write_bytes(config_bytes)
        self.assertNotEqual(config_file.parent, workspace)
        self.assertFalse(MARKER.exists(), "plugin marker must be absent before each profile")
        token = uuid.uuid4().hex
        self.assertTrue(32 <= len(token) <= 128)
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for env_name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun),
                                ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "TMPDIR": str(tmp),
            "OPENCODE_CONFIG": str(config_file),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        argv = [binary, "serve", "--db", str(profile / "state.sqlite"), "--directory", str(workspace),
                "--base-url", "http://127.0.0.1:49377/v1", "--model", "fixture-unused", "--bun", bun,
                "--host", host, "--port", "0", "--tool-policy", "none", "--timeout-ms", "15000",
                "--max-steps", "1", "--tui-compat", "on"]
        if cli_plugin:
            argv.extend(["--plugin-mode", "promise", "--plugin", str(self.fixture_root / "j")])
        self.process = subprocess.Popen(argv, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        stdout_thread = threading.Thread(target=self.output_reader, args=(self.process.stdout, self.stdout_bytes, self.stdout_queue), daemon=True)
        stderr_thread = threading.Thread(target=self.output_reader, args=(self.process.stderr, self.stderr_bytes), daemon=True)
        self.reader_threads.extend((stdout_thread, stderr_thread))
        stdout_thread.start()
        stderr_thread.start()
        ready = self.stdout_json(70)
        ready_deadline = time.monotonic() + 10
        self.assertTrue(ready.get("url"))
        host_and_port = ready["url"].removeprefix("http://").split("/", 1)[0]
        host_name, port_value = host_and_port.rsplit(":", 1)
        self.assertIn(host_name, {"127.0.0.1", "localhost", "[::1]"})
        return {
            "url": ready["url"].rstrip("/"), "host": host_name.strip("[]"), "port": int(port_value),
            "token": token, "workspace": workspace, "tmp": tmp, "config_file": config_file,
            "config_bytes": config_bytes, "registration_deadline": ready_deadline,
            "input": input_value, "cli_plugin": cli_plugin,
        }

    def read_warning(self):
        text = bytes(self.stderr_bytes).decode("utf-8", errors="replace")
        required = WARNING_FIELDS

        def find_fields(value):
            if isinstance(value, dict):
                if all(value.get(key) == expected for key, expected in required.items()):
                    return True
                return any(find_fields(item) for item in value.values())
            if isinstance(value, list):
                return any(find_fields(item) for item in value)
            return False

        for line in text.splitlines():
            stripped = line.strip()
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                left, right = stripped.find("{"), stripped.rfind("}")
                parsed = None
                if left >= 0 and right > left:
                    try:
                        parsed = json.loads(stripped[left:right + 1])
                    except json.JSONDecodeError:
                        pass
            if parsed is not None and find_fields(parsed):
                return True
            patterns = (
                r"(?:^|[\s,{])['\"]?level['\"]?\s*[:=]\s*['\"]?WARN(?:['\"]|[\s,}]|$)",
                r"(?:^|[\s,{])['\"]?path['\"]?\s*[:=]\s*['\"]?\$\.plugins\.0(?:['\"]|[\s,}]|$)",
                r"(?:^|[\s,{])['\"]?kind['\"]?\s*[:=]\s*['\"]?invalid(?:['\"]|[\s,}]|$)",
                r"(?:^|[\s,{])['\"]?action['\"]?\s*[:=]\s*['\"]?skipped malformed recognized value['\"]?(?:\s|[,}]|$)",
            )
            if all(re.search(pattern, line) for pattern in patterns):
                return True
        return False

    def matches_snapshot(self, server, profile_name, expected_document, expected_plugins, expected_marker, warning_required=False):
        deadline = server["registration_deadline"]
        latest_match = False
        keep_window = profile_name == "valid-no-cli-options"
        while time.monotonic() < deadline:
            config_status, config_response = self.api_get(server, "/api/config", deadline)
            plugin_status, plugin_response = self.api_get(server, "/api/plugin", deadline)
            self.assertEqual(config_status, 200)
            self.assertEqual(plugin_status, 200)
            documents = [item for item in config_response if item.get("type") == "document"
                         and item.get("path") == str(server["config_file"])]
            if len(documents) > 1:
                self.fail("duplicate explicit configuration document")
            config_match = len(documents) == 1 and self.json_types_equal(documents[0].get("info"), expected_document)
            self.assertEqual(plugin_response.get("location", {}).get("directory"), str(server["workspace"]))
            data = plugin_response.get("data")
            self.assertIsInstance(data, list)
            relevant = [item for item in data if item.get("id") == "fixture.javascript"
                        or item.get("source", {}).get("path") == "/sandbox/fixtures/j"]
            plugin_match = self.json_types_equal(relevant, expected_plugins)
            marker_exists = MARKER.exists()
            if expected_marker is None:
                self.assertFalse(marker_exists, "inactive or invalid profile produced the plugin marker")
                marker_match = True
            elif marker_exists and not MARKER.is_symlink() and MARKER.is_file():
                try:
                    marker_value = json.loads(MARKER.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    marker_value = None
                marker_match = marker_value is not None and self.json_types_equal(marker_value, expected_marker)
            else:
                marker_match = False
            warning_match = not warning_required or self.read_warning()
            latest_match = config_match and plugin_match and marker_match and warning_match
            self.assertIsNone(self.process.poll(), "server exited before public state was observed")
            if latest_match and not keep_window:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertTrue(latest_match, "public configuration/plugin snapshot did not converge within 10 seconds")

    def bridge_profiles(self, server):
        paths = []
        for path in server["tmp"].iterdir():
            if not path.name.startswith("opencode-rust-bridge-"):
                continue
            self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
            self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
            paths.append(path)
        return paths

    def descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        result = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in result}
            result.update(children)
            frontier = children
        return result

    def children_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
                except (OSError, ValueError, IndexError):
                    try:
                        os.kill(pid, 0)
                        active.add(pid)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        active.add(pid)
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("application child process remained after close")

    def send_close(self, server, active):
        self.assertIsNone(self.process.poll(), "server exited before close")
        bridge_paths = self.bridge_profiles(server) if active else []
        if active:
            self.assertTrue(bridge_paths, "active plugin did not create an observed bridge profile")
        child_pids = self.descendants(self.process.pid)
        deadline = time.monotonic() + 10
        body = json.dumps({"id": "close", "op": "close"}).encode("utf-8")
        request = http.client.HTTPConnection(server["host"], server["port"], timeout=max(0.1, deadline - time.monotonic()))
        try:
            request.request("POST", "/experimental/m2/command", body=body,
                            headers={"Authorization": "Bearer " + server["token"], "Content-Type": "application/json"})
            response = request.getresponse()
            payload = response.read()
            status = response.status
        finally:
            request.close()
        self.assertLessEqual(time.monotonic(), deadline, "close response arrived after deadline")
        self.assertEqual(status, 200)
        self.assertTrue(self.json_types_equal(json.loads(payload), {"id": "close", "ok": True, "result": None}),
                        "close acknowledgement mismatch")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.children_gone(child_pids, deadline)
        if active:
            while time.monotonic() < deadline:
                if not self.bridge_profiles(server) and all(not path.exists() for path in bridge_paths):
                    break
                time.sleep(min(0.05, max(0, deadline - time.monotonic())))
            self.assertTrue(not self.bridge_profiles(server) and all(not path.exists() for path in bridge_paths),
                            "active bridge profiles remained after close")

    def clear_owned_marker(self, expected):
        if not MARKER.exists():
            return
        if MARKER.is_symlink() or not MARKER.is_file():
            self.fail("plugin marker is not an ordinary file")
        try:
            actual = json.loads(MARKER.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("plugin marker is not valid JSON")
        if expected is None or not self.json_types_equal(actual, expected):
            self.fail("refusing to remove a marker not produced by this profile")
        MARKER.unlink()

    def run_profile(self, name, input_value, document, plugins, marker, *, cli_plugin=True, warning_required=False):
        server = self.start_profile(name, input_value, cli_plugin=cli_plugin)
        closed = False
        try:
            self.matches_snapshot(server, name, document, plugins, marker, warning_required)
            if server["config_file"].read_bytes() != server["config_bytes"]:
                self.fail("explicit CONFIG_FILE bytes changed while server was running")
            self.assertIsNone(self.process.poll(), "server did not continue after configuration handling")
            self.send_close(server, active=bool(plugins))
            closed = True
            if server["config_file"].read_bytes() != server["config_bytes"]:
                self.fail("explicit CONFIG_FILE bytes changed during close")
            if marker is None:
                self.assertFalse(MARKER.exists(), "invalid/inactive profile left a marker after close")
            else:
                self.clear_owned_marker(marker)
        finally:
            if not closed and self.process is not None and self.process.poll() is None:
                try:
                    self.send_close(server, active=bool(plugins))
                except Exception:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                        self.process.wait(timeout=2)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        try:
                            os.killpg(self.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        self.process.wait(timeout=3)
            for thread in self.reader_threads:
                thread.join(timeout=2)
            self.reader_threads = []
            if self.selector is not None:
                self.selector.close()
                self.selector = None
            if self.process is not None:
                for stream in (self.process.stdout, self.process.stderr):
                    if stream is not None:
                        stream.close()
            self.process = None
            if marker is not None and MARKER.exists():
                self.clear_owned_marker(marker)
            self.stdout_queue = queue.Queue()
            self.stdout_bytes = bytearray()
            self.stderr_bytes = bytearray()
            self.stdout_buffer = bytearray()

    def test_explicit_config_plugin_options_are_typed_and_scoped(self):
        self.assertEqual(set(self.public["profiles"]), {"omitted", "empty", "valid", "null", "array", "boolean", "number", "string"})
        for name, profile in self.public["profiles"].items():
            with self.subTest(profile=name):
                invalid = name in {"null", "array", "boolean", "number", "string"}
                self.run_profile(name, profile["input"], profile["document"], profile["plugins"], profile["marker"],
                                 warning_required=invalid)

        valid = self.public["profiles"]["valid"]
        with self.subTest(profile="valid-no-cli-options"):
            self.run_profile("valid-no-cli-options", valid["input"], valid["document"], [], None,
                             cli_plugin=False)

        commands_only = {"commands": {"preserved": {"template": "KEEP"}}}
        omitted = self.public["profiles"]["omitted"]
        with self.subTest(profile="commands-only-default-options"):
            self.run_profile("commands-only-default-options", commands_only, commands_only,
                             omitted["plugins"], omitted["marker"])

        for path, before in self.fixture_bytes.items():
            if path.read_bytes() != before:
                self.fail("local plugin fixture changed: " + path.name)
        self.assertFalse(MARKER.exists(), "plugin marker was not cleaned after profiles")


if __name__ == "__main__":
    unittest.main()
