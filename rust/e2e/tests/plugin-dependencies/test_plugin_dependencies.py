"""Public bridge checks for cold npm dependency installation."""

import copy
import hashlib
import http.server
import json
import os
import re
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from collections import Counter
from pathlib import Path


INPUTS_SHA256 = "3c04ed851333be269ff2e6fb3743fcfe0df81f2e38304a197eeb1731245a33bf"
PUBLIC_SHA256 = "7b7d16f0f193bfe4fec9f65229d8da3c0f5174776a127ae60995dcf56382ae26"
MARKER_PATH = Path("/sandbox/markers/dependencies.json")
STAGING_NAME = re.compile(
    r"^\.staging-[0-9]+-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


class RegistryState:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []


def registry_handler(files, state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def send_result(self, status, payload=b""):
            self.send_response(status)
            if status == 200:
                self.send_header("Content-Type", "application/gzip" if self.path.endswith(".tgz") else "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if payload:
                self.wfile.write(payload)

        def do_GET(self):
            if self.path in files:
                status, payload = 200, files[self.path].read_bytes()
            else:
                status, payload = 404, b""
            with state.lock:
                state.requests.append((self.command, self.path, status, self.headers.get("Authorization") is not None))
            self.send_result(status, payload)

        def reject(self):
            with state.lock:
                state.requests.append((self.command, self.path, 405, self.headers.get("Authorization") is not None))
            self.send_result(405)

        do_HEAD = reject
        do_POST = reject
        do_PUT = reject
        do_DELETE = reject
        do_OPTIONS = reject

        def log_message(self, format, *args):
            return

    return Handler


class PluginDependencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-plugin-dependencies-")
        self.profile = Path(self.temp.name).resolve()
        registry_dir = os.environ.get("OPENCODE_TEST_DEPENDENCY_REGISTRY")
        output_path = os.environ.get("OPENCODE_TEST_DEPENDENCY_OUTPUT")
        self.assertTrue(registry_dir and Path(registry_dir).is_absolute(), "absolute dependency registry path is required")
        self.assertTrue(output_path and Path(output_path).is_absolute(), "absolute public output path is required")
        self.registry_dir = Path(registry_dir)
        self.inputs_path = self.registry_dir / "inputs.json"
        self.public_path = Path(output_path)
        self.inputs_bytes = self.inputs_path.read_bytes()
        self.public_bytes = self.public_path.read_bytes()
        self.assertEqual(hashlib.sha256(self.inputs_bytes).hexdigest(), INPUTS_SHA256, "dependency input manifest hash mismatch")
        self.assertEqual(hashlib.sha256(self.public_bytes).hexdigest(), PUBLIC_SHA256, "public output hash mismatch")
        self.inputs = json.loads(self.inputs_bytes.decode("utf-8"))
        self.public = json.loads(self.public_bytes.decode("utf-8"))
        self.assertEqual(self.inputs["origin"], "http://127.0.0.1:49376")
        self.assertEqual(self.inputs["target"], "fixture-dependency-plugin@1.0.0")
        self.assertEqual(self.public["inputs_sha256"], INPUTS_SHA256)
        self.source_bytes = {self.inputs_path: self.inputs_bytes, self.public_path: self.public_bytes}
        self.files = {}
        for route, record in self.inputs["inputs"].items():
            file_path = self.registry_dir / record["file"]
            self.assertEqual(file_path.parent, self.registry_dir)
            self.assertFalse(file_path.is_symlink(), "registry input must be an ordinary file")
            payload = file_path.read_bytes()
            self.assertEqual(len(payload), record["bytes"], "registry input size mismatch: " + record["file"])
            self.assertEqual(hashlib.sha256(payload).hexdigest(), record["sha256"],
                             "registry input digest mismatch: " + record["file"])
            self.files[route] = file_path
            self.source_bytes[file_path] = payload
        self.assertTrue(MARKER_PATH.parent.is_dir(), "coordinator marker directory is unavailable")
        self.assertFalse(MARKER_PATH.exists(), "dependency marker must be absent before launch")
        self.registry_state = RegistryState()
        self.registry = http.server.ThreadingHTTPServer(("127.0.0.1", 49376), registry_handler(self.files, self.registry_state))
        self.registry.daemon_threads = True
        self.registry_thread = threading.Thread(target=self.registry.serve_forever, daemon=True)
        self.registry_thread.start()
        self.process = None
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
        if self.selector is not None:
            self.selector.close()
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout):
                if stream is not None:
                    stream.close()
        self.registry.shutdown()
        self.registry.server_close()
        self.registry_thread.join(timeout=3)
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(self.json_types_equal(expected[key], actual[key]) for key in expected)
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(self.json_types_equal(left, right) for left, right in zip(expected, actual))
        return expected == actual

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

    def assert_children_gone(self, child_pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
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
        self.fail("bridge child process remained after close")

    def wait_stdout_json(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            newline = self.stdout_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.stdout_buffer[:newline])
                del self.stdout_buffer[:newline + 1]
                try:
                    return json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("bridge emitted a non-JSONL response")
            if self.process.poll() is not None:
                self.fail("bridge exited before expected JSONL response")
            if not self.selector.select(min(0.1, max(0, deadline - time.monotonic()))):
                continue
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                self.fail("bridge stdout closed before the expected JSONL response")
            self.stdout_buffer.extend(chunk)
        self.fail("bridge response deadline elapsed")

    def send(self, command, timeout):
        self.process.stdin.write(json.dumps(command, separators=(",", ":")).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        return self.wait_stdout_json(timeout)

    def profile_paths(self):
        prefix = "opencode-rust-bridge-"
        paths = []
        for path in self.tmp.iterdir():
            if path.name.startswith(prefix):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                paths.append(path)
        return paths

    def start_bridge(self):
        self.home = self.profile / "home"
        self.xdg_config = self.profile / "xdg-config"
        self.xdg_data = self.profile / "xdg-data"
        self.xdg_cache = self.profile / "xdg-cache"
        self.tmp = self.profile / "tmp"
        self.workspace = self.profile / "workspace"
        self.db = self.profile / "state.sqlite"
        for path in (self.home, self.xdg_config, self.xdg_data, self.xdg_cache, self.tmp, self.workspace):
            path.mkdir(parents=True, exist_ok=True)
        self.assertEqual(list(self.profile.rglob("node_modules")), [], "cold profile already contains node_modules")
        self.assertFalse(any(path.is_symlink() for path in self.profile.rglob("*")), "cold profile contains symlinks")
        self.assertEqual(list(self.tmp.iterdir()), [], "TMPDIR must initially be empty")
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.xdg_config),
            "XDG_DATA_HOME": str(self.xdg_data),
            "XDG_CACHE_HOME": str(self.xdg_cache),
            "TMPDIR": str(self.tmp),
            "npm_config_registry": "http://127.0.0.1:49376/",
        }
        self.process = subprocess.Popen(
            [binary, "bridge", "--bun", bun, "--host", host], cwd=self.workspace, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def find_install_root(self):
        roots = []
        for package_file in self.profile.rglob("package.json"):
            if package_file.is_symlink() or not package_file.is_file():
                continue
            try:
                package = json.loads(package_file.read_text(encoding="utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            if self.json_types_equal(package, self.public["root_package"]):
                lock_file = package_file.parent / "package-lock.json"
                if lock_file.is_file() and not lock_file.is_symlink():
                    roots.append(package_file.parent)
        self.assertEqual(len(roots), 1, "could not identify exactly one installed plugin root")
        return roots[0]

    def assert_installation(self):
        root = self.find_install_root()
        package_file = root / "package.json"
        package = json.loads(package_file.read_text(encoding="utf-8"))
        if not self.json_types_equal(self.public["root_package"], package):
            self.fail("installed root package.json differs from public root_package")

        lock_file = root / "package-lock.json"
        actual_lock = json.loads(lock_file.read_text(encoding="utf-8"))
        actual_name = actual_lock.get("name")
        self.assertIsInstance(actual_name, str)
        self.assertIsNotNone(STAGING_NAME.fullmatch(actual_name), "staging lock name has an unexpected form")
        expected_lock = copy.deepcopy(self.public["lock"])
        expected_lock["name"] = actual_name
        if not self.json_types_equal(expected_lock, actual_lock):
            self.fail("installed package-lock.json differs outside the permitted top-level name")

        node_modules = root / "node_modules"
        self.assertTrue(node_modules.is_dir() and not node_modules.is_symlink(), "installed node_modules root is not an ordinary directory")
        actual_files = set()
        for path in node_modules.rglob("*"):
            relative = path.relative_to(node_modules).as_posix()
            if path.is_symlink():
                self.fail("installed node_modules contains a symlink: " + relative)
            if relative == ".package-lock.json":
                self.assertTrue(path.is_file(), "node_modules/.package-lock.json is not a regular file")
                continue
            if path.is_file():
                actual_files.add(relative)
            elif not path.is_dir():
                self.fail("installed node_modules contains a non-file entry: " + relative)
        published_files = self.public["installed"]
        self.assertEqual(len(published_files), 8, "public installed file map must contain eight paths")
        self.assertTrue(all(path.startswith("node_modules/") for path in published_files),
                        "public installed paths must be relative to installation root")
        expected_files = {path.removeprefix("node_modules/"): record for path, record in published_files.items()}
        self.assertEqual(actual_files, set(expected_files), "installed node_modules file set mismatch")
        for relative, expected in expected_files.items():
            path = node_modules / relative
            self.assertTrue(path.is_file() and not path.is_symlink(), "installed file is not ordinary: " + relative)
            payload = path.read_bytes()
            if len(payload) != expected["bytes"] or hashlib.sha256(payload).hexdigest() != expected["sha256"]:
                self.fail("installed file size/digest mismatch: " + relative)
        self.assertTrue((node_modules / "fixture-dependency-helper" / "node_modules" /
                         "fixture-dependency-leaf" / "package.json").is_file(), "nested leaf 2.0.0 is missing")
        self.assertTrue((node_modules / "fixture-dependency-leaf" / "package.json").is_file(), "direct leaf 1.0.0 is missing")

    def wait_marker(self, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if MARKER_PATH.is_file():
                try:
                    marker = json.loads(MARKER_PATH.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    time.sleep(min(0.05, max(0, deadline - time.monotonic())))
                    continue
                self.assertTrue(self.json_types_equal(marker, self.public["marker"]), "dependency marker differs from public expectation")
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("dependency marker did not appear within five seconds")

    def assert_registry_requests(self):
        expected = Counter(self.public["received"])
        self.assertEqual(len(self.public["received"]), 7, "public request set must contain seven routes")
        with self.registry_state.lock:
            requests = list(self.registry_state.requests)
        self.assertEqual(len(requests), 7, "registry observed an unexpected request count")
        observed_paths = []
        for method, path, status, authorized in requests:
            self.assertEqual(method, "GET", "registry received a non-GET request")
            self.assertFalse(authorized, "registry request carried Authorization")
            self.assertEqual(status, 200, "registry received an unexpected path")
            observed_paths.append(path)
        self.assertEqual(Counter(observed_paths), expected, "registry request set differs from public.received")
        self.assertNotIn("/fixture-dependency-helper/-/fixture-dependency-helper-2.0.0.tgz", observed_paths)

    def assert_source_unchanged(self):
        for path, before in self.source_bytes.items():
            if path.read_bytes() != before:
                self.fail("public registry input changed: " + path.name)

    def close_bridge(self, bridge_paths):
        self.assertTrue(bridge_paths, "no bridge profile was observed before close")
        child_pids = self.descendants(self.process.pid)
        deadline = time.monotonic() + 5
        response = self.send({"id": 2, "op": "close"}, max(0.1, deadline - time.monotonic()))
        self.assertLessEqual(time.monotonic(), deadline, "close response arrived after deadline")
        self.assertTrue(self.json_types_equal(response, {"id": 2, "ok": True, "result": None}),
                        "bridge close acknowledgement mismatch")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.assert_children_gone(child_pids, deadline)
        while time.monotonic() < deadline:
            remaining = self.profile_paths()
            if not remaining and all(not path.exists() for path in bridge_paths):
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge profiles remained after close")

    def test_cold_bridge_installs_pinned_dependency_graph(self):
        self.start_bridge()
        open_request = {
            "id": 1,
            "op": "open",
            "mode": "promise",
            "directory": str(self.workspace),
            "plugins": ["fixture-dependency-plugin@1.0.0"],
        }
        self.process.stdin.write(json.dumps(open_request, separators=(",", ":")).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        response = self.wait_stdout_json(60)
        self.assertTrue(self.json_types_equal(response, {"id": 1, "ok": True, "result": {"mode": "promise"}}),
                        "bridge open acknowledgement mismatch")
        self.wait_marker()
        self.assert_installation()
        self.assert_registry_requests()
        self.assert_source_unchanged()
        bridge_paths = self.profile_paths()
        self.assertTrue(bridge_paths, "expected bridge profile before close")
        self.close_bridge(bridge_paths)
        self.assert_registry_requests()
        self.assert_source_unchanged()


if __name__ == "__main__":
    unittest.main()
