"""Public plugin source failure and traffic checks."""

import base64
import collections
import copy
import hashlib
import http.server
import json
import os
import queue
import re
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


INPUTS_SHA256 = "c702d6ec098143e2a2f8947cdb3dfad8d3f7f4f91226a5d92e3fc5d4ca44c596"
OUTPUT_SHA256 = "27f33764b5b76b8aa77182ae609583e6648731b40cfc89e3bd13e5fe2984c546"
DEPENDENCY_INPUTS_SHA256 = "3c04ed851333be269ff2e6fb3743fcfe0df81f2e38304a197eeb1731245a33bf"


class FixtureListener(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port, kind, registry_root=None, registry_inputs=None):
        self.lock = threading.Lock()
        self.kind = kind
        self.registry_root = registry_root
        self.registry_inputs = registry_inputs
        self.profile = None
        self.missing_target = None
        self.leaf_path = None
        self.tcp_count = 0
        self.http_count = 0
        self.active = 0
        self.records = []
        super().__init__(("127.0.0.1", port), FixtureHandler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(1)
        with self.lock:
            self.tcp_count += 1
        return sock, address


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def do_PUT(self):
        self.respond()

    def do_DELETE(self):
        self.respond()

    def do_PATCH(self):
        self.respond()

    def do_OPTIONS(self):
        self.respond()

    def do_HEAD(self):
        self.respond()

    def do_TRACE(self):
        self.respond()

    def respond(self):
        with self.server.lock:
            self.server.http_count += 1
            self.server.active += 1
        try:
            path = urllib.parse.urlsplit(self.path).path
            authorization = bool(self.headers.get_all("Authorization"))
            status, body = self.route(path)
            record = {
                "method": self.command,
                "port": self.server.server_address[1],
                "path": path,
                "status": status,
                "authorization": authorization,
            }
            with self.server.lock:
                self.server.records.append(record)
            self.send_response(status)
            if status != 200:
                content_type = "application/json"
            elif self.server.kind == "git" and path.endswith("/info/refs"):
                content_type = "text/plain"
            elif self.server.kind == "git" and "/objects/" in path:
                content_type = "application/x-git-loose-object"
            elif (self.server.kind == "registry"
                  and isinstance(self.server.registry_inputs["inputs"].get(path), dict)
                  and self.server.registry_inputs["inputs"][path]["file"].endswith(".json")):
                content_type = "application/json"
            else:
                content_type = "application/octet-stream"
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
                self.wfile.flush()
        finally:
            with self.server.lock:
                self.server.active -= 1

    def route(self, path):
        if self.server.kind == "model":
            return 404, b"{}"
        if self.server.kind == "git":
            return self.git_route(path)
        return self.registry_route(path)

    def registry_route(self, path):
        if self.server.profile == "registry":
            target = self.server.missing_target.split("@", 1)[0]
            if path == "/" + target:
                return 404, b"{}"
            return 404, b"{}"
        entries = self.server.registry_inputs["inputs"]
        if (self.server.profile == "dependency"
                and path == self.server.leaf_path):
            return 404, b"{}"
        entry = entries.get(path)
        if not isinstance(entry, dict):
            return 404, b"{}"
        file_path = self.server.registry_root / entry["file"]
        if not file_path.is_file():
            return 404, b"{}"
        return 200, file_path.read_bytes()

    def git_route(self, path):
        prefix = "/plugin.git/"
        if not path.startswith(prefix):
            return 404, b"{}"
        relative = path[len(prefix):]
        relative_path = Path(relative)
        if relative_path.is_absolute() or ".." in relative_path.parts or relative.startswith("/"):
            return 404, b"{}"
        key = "git/plugin.git/" + relative
        if key not in self.server.git_files:
            return 404, b"{}"
        target = Path("/sandbox") / key
        if not target.is_file():
            return 404, b"{}"
        return 200, target.read_bytes()


class PluginSourceFailureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-plugin-source-failure-")
        self.area = Path(self.temp.name).resolve()
        self.product = None
        self.listeners = []
        self.listener_threads = []
        self.output_queue = queue.Queue()
        self.output_lines = []
        self.output_lock = threading.Lock()
        self.reader_threads = []
        self.marker_dir = Path("/sandbox/markers")
        self.marker_was_empty = False

    def tearDown(self):
        if self.product is not None:
            process = self.product["process"]
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        for thread in self.reader_threads:
            thread.join(timeout=2)
        self.stop_listeners()
        if self.marker_was_empty:
            for path in self.marker_dir.iterdir():
                if path.is_file() or path.is_symlink():
                    path.unlink()
        self.temp.cleanup()

    def input_file(self, env_name, expected_hash):
        value = os.environ.get(env_name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + env_name + " is required")
        path = Path(value)
        self.assertTrue(path.is_file(), env_name + " must be a file")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected_hash,
                         env_name + " SHA-256 mismatch")
        return path

    def dependency_registry(self):
        value = os.environ.get("OPENCODE_TEST_DEPENDENCY_REGISTRY")
        self.assertTrue(value and Path(value).is_absolute(),
                        "absolute OPENCODE_TEST_DEPENDENCY_REGISTRY is required")
        location = Path(value)
        manifest_path = location / "inputs.json" if location.is_dir() else location
        self.assertTrue(manifest_path.is_file(), "dependency registry inputs are missing")
        manifest_raw = manifest_path.read_bytes()
        self.assertEqual(hashlib.sha256(manifest_raw).hexdigest(), DEPENDENCY_INPUTS_SHA256,
                         "dependency registry inputs SHA-256 mismatch")
        manifest = json.loads(manifest_raw)
        registry_root = manifest_path.parent
        for entry in manifest["inputs"].values():
            source = registry_root / entry["file"]
            self.assertTrue(source.is_file(), "dependency registry source file missing")
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), entry["sha256"],
                             "dependency registry source hash mismatch")
            self.assertEqual(source.stat().st_size, entry["bytes"], "dependency registry source size mismatch")
        return registry_root, manifest, manifest_path

    def fixture(self):
        input_path = self.input_file("OPENCODE_TEST_SOURCE_INPUTS", INPUTS_SHA256)
        output_path = self.input_file("OPENCODE_TEST_SOURCE_OUTPUT", OUTPUT_SHA256)
        inputs = json.loads(input_path.read_bytes())
        output = json.loads(output_path.read_bytes())
        self.assertEqual(set(output), {"version", "profiles"}, "public output shape")
        self.assertTrue(isinstance(output["version"], str) and output["version"],
                        "public output version")
        self.assertTrue(isinstance(output["profiles"], dict), "public output profiles shape")
        self.assertEqual(set(inputs["targets"]), set(output["profiles"]),
                         "public profile target mapping")
        for relative, expected in inputs["files"].items():
            source = Path("/sandbox") / relative
            self.assertTrue(source.is_file(), "public /sandbox input file missing")
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected,
                             "public /sandbox input SHA-256 mismatch")
        registry_root, registry, registry_manifest = self.dependency_registry()
        return inputs, output, input_path, output_path, registry_root, registry, registry_manifest

    def input_snapshot(self, inputs, registry_root, registry, registry_manifest):
        source_files = {relative: hashlib.sha256((Path("/sandbox") / relative).read_bytes()).hexdigest()
                        for relative in inputs["files"]}
        registry_files = {registry_manifest.name: hashlib.sha256(registry_manifest.read_bytes()).hexdigest()}
        for entry in registry["inputs"].values():
            path = registry_root / entry["file"]
            registry_files[entry["file"]] = hashlib.sha256(path.read_bytes()).hexdigest()
        return source_files, registry_files

    def profile_dirs(self, name):
        root = (self.area / name / "ROOT").resolve()
        ctl = self.area / name / "control"
        profile = {"root": root, "ctl": ctl, "db": ctl / "sessions.sqlite",
                   "home": ctl / "home", "tmp": ctl / "tmp",
                   "config": ctl / "xdg-config", "data": ctl / "xdg-data",
                   "cache": ctl / "xdg-cache", "state": ctl / "xdg-state",
                   "empty": ctl / "EMPTY_DIR", "config_file": ctl / "external-config.json"}
        for key, path in profile.items():
            if key not in ("db", "config_file"):
                path.mkdir(parents=True, exist_ok=True)
        return profile

    def start_listeners(self, profile_name, registry_root, registry, inputs):
        for port, kind in ((49376, "registry"), (49377, "git"), (49378, "model")):
            listener = FixtureListener(port, kind, registry_root, registry)
            listener.profile = profile_name
            listener.missing_target = inputs["targets"]["registry"]
            listener.leaf_path = inputs["leaf"]
            listener.git_files = {relative: digest for relative, digest in inputs["files"].items()
                                  if relative.startswith("git/plugin.git/")}
            thread = threading.Thread(target=listener.serve_forever, daemon=True)
            thread.start()
            self.listeners.append(listener)
            self.listener_threads.append(thread)

    def stop_listeners(self):
        listeners, threads = self.listeners, self.listener_threads
        self.listeners = []
        self.listener_threads = []
        for listener in listeners:
            listener.shutdown()
            listener.server_close()
        for thread in threads:
            thread.join(timeout=3)

    def listener(self, kind):
        return next(server for server in self.listeners if server.kind == kind)

    def traffic_snapshot(self):
        result = []
        for listener in self.listeners:
            with listener.lock:
                result.extend(listener.records)
        return result

    def read_output(self, stream, label, destination):
        for line in stream:
            with self.output_lock:
                self.output_lines.append(line)
                self.product["output"].append(line)
            destination.put((label, line))
        destination.put((label, None))

    def start_product(self, profile, name, target):
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for value, label in ((binary, "OPENCODE_RUST_BIN"), (bun, "OPENCODE_BUN"),
                             (host, "OPENCODE_BRIDGE_HOST")):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + label + " is required")
            self.assertTrue(Path(value).is_file(), label + " must be a file")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["config"]),
            "XDG_DATA_HOME": str(profile["data"]),
            "XDG_CACHE_HOME": str(profile["cache"]),
            "XDG_STATE_HOME": str(profile["state"]),
            "TMPDIR": str(profile["tmp"]),
            "OPENCODE_RUST_HTTP_TOKEN": token,
            "OPENCODE_CONFIG": str(profile["config_file"]),
            "npm_config_registry": "http://127.0.0.1:49376/",
        }
        command = [
            binary, "serve", "--db", str(profile["db"]), "--directory", str(profile["root"]),
            "--base-url", "http://127.0.0.1:49378/v1", "--model", "fixture-unused",
            "--bun", bun, "--host", host, "--port", "0", "--tool-policy", "none",
            "--timeout-ms", "15000", "--max-steps", "1", "--tui-compat", "on",
            "--plugin-mode", "promise", "--plugin", "/sandbox/fixtures/j", "--plugin", target,
        ]
        process = subprocess.Popen(command, cwd=profile["root"], env=environment,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, bufsize=1)
        self.product = {"process": process, "token": token, "profile": profile, "output": []}
        self.stdout_queue = queue.Queue()
        for label, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            thread = threading.Thread(target=self.read_output,
                                      args=(stream, label, self.stdout_queue), daemon=True)
            thread.start()
            self.reader_threads.append(thread)
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            try:
                _label, line = self.stdout_queue.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("ready exceeded 70 seconds") from error
            if line is None:
                if self.product["process"].poll() is not None:
                    self.fail("server exited before ready")
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "ready":
                url = event.get("url")
                self.assertTrue(isinstance(url, str), "ready URL missing")
                parsed = urllib.parse.urlsplit(url)
                self.assertEqual(parsed.scheme, "http", "ready URL scheme")
                self.assertEqual(parsed.hostname, "127.0.0.1", "ready URL host")
                self.base_url = url.rstrip("/")
                self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode()).decode()
                return
        self.fail("ready exceeded 70 seconds")

    def http(self, method, path, body=None, bearer=False, timeout=10):
        authorization = "Bearer " + self.product["token"] if bearer else self.basic
        headers = {"Authorization": authorization}
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                self.no_runtime_token(raw, "HTTP response")
                return response.status, raw, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            self.no_runtime_token(raw, "HTTP error response")
            return error.code, raw, json.loads(raw) if raw else None

    def no_runtime_token(self, value, category):
        raw = value if isinstance(value, bytes) else str(value).encode("utf-8", errors="replace")
        self.assertFalse(self.product["token"].encode() in raw, category + " exposed the HTTP token")

    def api_data(self, path, timeout=10):
        status, _raw, response = self.http("GET", path, timeout=timeout)
        self.assertEqual(status, 200, "public API GET failed")
        return response.get("data", response) if isinstance(response, dict) else response

    def safe_compare(self, expected, actual, label, field):
        def diff(left, right, path):
            if type(left) is not type(right):
                return path, "type"
            if isinstance(left, dict):
                if set(left) != set(right):
                    return path, "shape"
                for key in left:
                    found = diff(left[key], right[key], path + "." + str(key))
                    if found:
                        return found
                return None
            if isinstance(left, list):
                if len(left) != len(right):
                    return path, "length"
                for index, (a, b) in enumerate(zip(left, right)):
                    found = diff(a, b, path + "[" + str(index) + "]")
                    if found:
                        return found
                return None
            return None if left == right else (path, "value")
        found = diff(expected, actual, field)
        if found:
            self.fail(label + " mismatch at " + found[0] + " (" + found[1] + ")")

    def assert_marker_empty(self):
        self.assertTrue(self.marker_dir.is_dir(), "marker directory must be provided")
        self.assertEqual(list(self.marker_dir.iterdir()), [], "marker directory must start empty")
        self.marker_was_empty = True

    def compare_plugins(self, profile, records, name):
        expected = profile["plugins"]
        self.assertTrue(isinstance(records, list), name + " plugin inventory shape")
        expected_sources = [item["source"] for item in expected]
        actual_entries = [item for item in records
                          if isinstance(item, dict) and item.get("source") in expected_sources]
        if len(actual_entries) != len(expected):
            return False
        for expected_plugin, actual in zip(expected, actual_entries):
            expected_source = expected_plugin["source"]
            if actual.get("source") != expected_source:
                self.fail(name + " plugin inventory order mismatch")
            state = actual.get("state") if isinstance(actual.get("state"), dict) else {}
            expected_status = expected_plugin["state"]["status"]
            if state.get("status") != expected_status:
                return False
            expected_item = copy.deepcopy(expected_plugin)
            if expected_status == "failed":
                ref = state.get("ref")
                if not isinstance(ref, str) or re.fullmatch(r"err_[0-9a-f]{8}", ref) is None:
                    return False
                expected_item["state"]["ref"] = ref
            self.safe_compare(expected_item, actual, name, "plugins." + str(expected_source.get("type")))
        return actual_entries

    def wait_plugins_terminal(self, profile, name):
        deadline = time.monotonic() + 60
        self.plugin_deadline = deadline
        path = "/api/plugin"
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            status, _raw, response = self.http("GET", path, timeout=min(10, remaining))
            self.assertEqual(status, 200, name + " plugin inventory HTTP status")
            if time.monotonic() > deadline:
                self.fail(name + " plugin inventory exceeded shared deadline")
            records = response.get("data", response) if isinstance(response, dict) else response
            terminal_entries = self.compare_plugins(profile, records, name)
            if terminal_entries:
                return terminal_entries
            time.sleep(min(0.05, max(0, deadline-time.monotonic())))
        self.fail(name + " plugins did not reach terminal states in 60 seconds")

    def verify_marker(self, profile, name):
        paths = list(self.marker_dir.iterdir())
        self.assertEqual([path.name for path in paths], ["j.json"], name + " marker file set")
        marker_path = self.marker_dir / "j.json"
        self.assertTrue(marker_path.is_file() and not marker_path.is_symlink(),
                        name + " marker file type")
        raw = marker_path.read_bytes()
        marker = json.loads(raw)
        expected = profile["markers"]["j.json"]
        self.safe_compare(expected, marker, name, "marker.j.json")

    def assert_traffic(self, profile, name):
        self.wait_listeners_idle(name)
        expected = collections.Counter(
            (entry["method"], entry["port"], entry["path"], entry["status"], entry["authorization"])
            for entry in profile["traffic"]
        )
        actual = collections.Counter(
            (entry["method"], entry["port"], entry["path"], entry["status"], entry["authorization"])
            for entry in self.traffic_snapshot()
        )
        if actual != expected:
            self.fail(name + " traffic multiset mismatch (expected " + str(sum(expected.values()))
                      + ", actual " + str(sum(actual.values())) + ")")
        model = self.listener("model")
        with model.lock:
            self.assertEqual((model.tcp_count, model.http_count), (0, 0), name + " model listener traffic")

    def wait_listeners_idle(self, label):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            active = []
            for listener in self.listeners:
                with listener.lock:
                    active.append(listener.active)
            if not any(active):
                return
            time.sleep(0.01)
        self.fail(label + " listener handlers did not finish")

    def registry_snapshot(self, root, manifest, manifest_path):
        snapshot = {manifest_path.name: hashlib.sha256(manifest_path.read_bytes()).hexdigest()}
        for entry in manifest["inputs"].values():
            path = root / entry["file"]
            snapshot[entry["file"]] = hashlib.sha256(path.read_bytes()).hexdigest()
        return snapshot

    def assert_inputs_unchanged(self, inputs, input_path, output_path, source_snapshot,
                                registry_root, registry, registry_path, registry_snapshot, name):
        self.assertEqual(hashlib.sha256(input_path.read_bytes()).hexdigest(), INPUTS_SHA256,
                         name + " inputs file changed")
        self.assertEqual(hashlib.sha256(output_path.read_bytes()).hexdigest(), OUTPUT_SHA256,
                         name + " output reference changed")
        current_sources = {relative: hashlib.sha256((Path("/sandbox") / relative).read_bytes()).hexdigest()
                           for relative in inputs["files"]}
        self.safe_compare(source_snapshot, current_sources, name, "sandbox input files")
        self.safe_compare(registry_snapshot,
                          self.registry_snapshot(registry_root, registry, registry_path),
                          name, "dependency registry inputs")

    def run_profile(self, name):
        self.assert_marker_empty()
        inputs, output, input_path, output_path, registry_root, registry, registry_path = self.fixture()
        source_snapshot, registry_before = self.input_snapshot(
            inputs, registry_root, registry, registry_path)
        profile = output["profiles"][name]
        self.safe_compare({"plugins": [{"package": inputs["good"]},
                                       {"package": inputs["targets"][name]}]},
                          profile["config"], name, "config")
        paths = self.profile_dirs(name)
        paths["config_file"].write_text(json.dumps(profile["config"], ensure_ascii=False), encoding="utf-8")
        self.start_listeners(name, registry_root, registry, inputs)
        self.start_product(paths, name, inputs["targets"][name])
        first_plugins = self.wait_plugins_terminal(profile, name)
        self.assertIsNone(self.product["process"].poll(), name + " server exited before close")
        remaining = self.plugin_deadline - time.monotonic()
        self.assertGreater(remaining, 0, name + " plugin verification exceeded shared deadline")
        final_inventory = self.api_data("/api/plugin", timeout=min(10, remaining))
        self.assertLessEqual(time.monotonic(), self.plugin_deadline,
                             name + " plugin verification exceeded shared deadline")
        final_plugins = self.compare_plugins(profile, final_inventory, name)
        self.assertTrue(final_plugins, name + " final plugin inventory is incomplete")
        self.safe_compare(first_plugins, final_plugins, name, "stable plugin entries and ref")
        self.verify_marker(profile, name)
        self.assert_traffic(profile, name)
        self.close_product(paths)
        self.verify_marker(profile, name)
        self.assert_traffic(profile, name)
        self.assert_inputs_unchanged(inputs, input_path, output_path, source_snapshot,
                                     registry_root, registry, registry_path, registry_before, name)
        self.stop_listeners()

    def bridge_paths(self, profile):
        return set(profile["tmp"].glob("opencode-rust-bridge-*"))

    def close_product(self, profile):
        process = self.product["process"]
        self.assertIsNone(process.poll(), "server exited before close")
        before = self.bridge_paths(profile)
        self.assertTrue(before, "bridge profile not observed before close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in before),
                        "bridge profiles must be ordinary directories")
        started = time.monotonic()
        status, _raw, response = self.http("POST", "/experimental/m2/command",
                                           {"id": "close", "op": "close"}, bearer=True, timeout=10)
        self.assertEqual(status, 200, "M2 close HTTP status")
        self.assertTrue(isinstance(response, dict), "M2 close response shape")
        self.assertEqual(response.get("id"), "close", "M2 close response ID")
        self.assertIs(response.get("ok"), True, "M2 close failed")
        self.assertIn("result", response, "M2 close result field")
        self.assertIsNone(response["result"], "M2 close result")
        deadline = started + 10
        try:
            code = process.wait(timeout=max(0, deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            self.fail("M2 close exceeded ten seconds")
        self.assertEqual(code, 0, "server exit code")
        for thread in self.reader_threads:
            thread.join(timeout=max(0, deadline-time.monotonic()))
            self.assertFalse(thread.is_alive(), "stdout/stderr did not reach EOF")
        while any(path.exists() or path.is_symlink() for path in before) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(any(path.exists() or path.is_symlink() for path in before),
                         "bridge profile path or symlink remained")
        self.assertFalse(self.bridge_paths(profile), "new bridge profile path remained")
        self.assertLessEqual(time.monotonic()-started, 10, "close and cleanup exceeded ten seconds")
        for line in self.product["output"]:
            self.assertFalse(self.product["token"] in line, "HTTP token appeared in server output")
        for stream in (process.stdin, process.stdout, process.stderr):
            if stream is not None and not stream.closed:
                stream.close()

    def test_registry_missing_source(self):
        self.run_profile("registry")

    def test_dependency_leaf_missing_source(self):
        self.run_profile("dependency")

    def test_broken_local_source(self):
        self.run_profile("local")

    def test_missing_git_source(self):
        self.run_profile("git")


if __name__ == "__main__":
    unittest.main()
