"""Public CLI/JSONL checks for package-plugin result 6-008."""

import hashlib
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


PACKAGE = "m0r1-remote-plugin"
TARGET = PACKAGE + "@1.0.0"
REGISTRY_JSON_SHA256 = "25594a685685eebacd3d6f53232c6bd2619c949cfc8d37bf58b0b1c949f34683"
ARCHIVE_SHA256 = "a135335d46d50a7756a812fa4608e90df0db1d5e794aa382aab1760cfef8e1d4"
INSTALLED_HASHES = {
    "package.json": "798be8b4b6623cb5e4542a86118846a164fdf06fa2f16ef5a68efdfd6df63f23",
    "server.js": "867d75d38eb39fa870486cd45961193dbd652c1d55e9a32a16df10c2cf43fbd5",
}
MARKER = Path("/sandbox/markers/registry.json")


def input_bytes(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError("required test resource is missing: " + name)
    path = Path(value)
    if not path.is_file():
        raise AssertionError("test resource path is unavailable: " + name)
    return path.read_bytes()


class RegistryHandler(http.server.BaseHTTPRequestHandler):
    registry_json = b""
    archive = b""
    observed = []

    def do_GET(self):
        type(self).observed.append(self.path)
        if self.path.rstrip("/") == "/" + PACKAGE:
            payload = type(self).registry_json
            content_type = "application/json"
        elif self.path == "/" + PACKAGE + "/-/" + PACKAGE + "-1.0.0.tgz":
            payload = type(self).archive
            content_type = "application/octet-stream"
        elif self.path == "/" + PACKAGE + "/-/" + PACKAGE + "-1.1.0.tgz":
            self.send_error(404)
            return
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        return


class PackagePluginTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-package-plugin-")
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.marker = MARKER
        self.processes = []

    def tearDown(self):
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
        self.temp.cleanup()

    def environment(self, registry_url):
        env = os.environ.copy()
        env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TMPDIR": str(self.root / "tmp"),
            "npm_config_registry": registry_url,
            "OPENCODE_TEST_PLUGIN_MARKER": str(self.marker),
        })
        Path(env["TMPDIR"]).mkdir()
        return env

    def require_runtime(self, env):
        binary = env.get("OPENCODE_RUST_BIN")
        bun = env.get("OPENCODE_BUN")
        host = env.get("OPENCODE_BRIDGE_HOST")
        self.assertTrue(binary and Path(binary).is_absolute(), "absolute OPENCODE_RUST_BIN is required")
        self.assertTrue(bun and Path(bun).is_absolute(), "absolute OPENCODE_BUN is required")
        self.assertTrue(host and Path(host).is_absolute(), "absolute OPENCODE_BRIDGE_HOST is required")
        return binary, bun, host

    def start_registry(self, registry_json, archive):
        self.assertEqual(hashlib.sha256(registry_json).hexdigest(), REGISTRY_JSON_SHA256)
        self.assertEqual(hashlib.sha256(archive).hexdigest(), ARCHIVE_SHA256)
        try:
            metadata = json.loads(registry_json)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("registry metadata input is not valid JSON")
        self.assertEqual(metadata["dist-tags"]["latest"], "1.1.0")
        self.assertIn("1.0.0", metadata["versions"])
        self.assertIn("1.1.0", metadata["versions"])
        RegistryHandler.registry_json = registry_json
        RegistryHandler.archive = archive
        RegistryHandler.observed = []
        try:
            server = socketserver.ThreadingTCPServer(("127.0.0.1", 49376), RegistryHandler)
        except OSError:
            self.fail("isolated loopback registry port is unavailable")
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return "http://127.0.0.1:49376/"

    def read_jsonl(self, process, timeout):
        import selectors

        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                line = process.stdout.readline()
                if not line:
                    break
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        finally:
            selector.close()
        self.fail("timed out waiting for public JSONL response")

    def bridge_profiles(self):
        return [path for path in (self.root / "tmp").glob("opencode-rust-bridge-*") if path.is_dir() and not path.is_symlink()]

    def assert_installed_files(self, profiles):
        self.assertTrue(profiles, "no bridge profile was created in the private TMPDIR")
        found = {name: [] for name in INSTALLED_HASHES}
        for name in found:
            for profile in profiles:
                for path in profile.rglob(name):
                    if path.is_symlink() or not path.is_file():
                        continue
                    if hashlib.sha256(path.read_bytes()).hexdigest() == INSTALLED_HASHES[name]:
                        found[name].append(path)
        for name, paths in found.items():
            self.assertTrue(paths, "expected ordinary installed file not found in bridge profile: " + name)
        package_dirs = {path.parent for path in found["package.json"]}
        server_dirs = {path.parent for path in found["server.js"]}
        self.assertTrue(package_dirs & server_dirs, "expected installed files are not in the same package")

    def wait_for_marker(self, timeout=20):
        deadline = time.monotonic() + timeout
        expected = {"id": "fixture.remote.registry", "revision": "1.0.0", "options": {}}
        while time.monotonic() < deadline:
            if self.marker.exists():
                try:
                    if json.loads(self.marker.read_text(encoding="utf-8")) == expected:
                        return
                except (OSError, json.JSONDecodeError):
                    pass
            time.sleep(0.1)
        self.fail("plugin activation marker did not appear")

    def assert_bridge_profile_removed(self, entries, deadline):
        while time.monotonic() < deadline:
            if not any(path.exists() for path in entries):
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("application did not remove its bridge profile from the private TMPDIR")

    def process_descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        descendants = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in descendants}
            descendants.update(children)
            frontier = children
        return descendants

    def assert_processes_exited(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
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

    def test_bridge_installs_and_activates_exact_registry_package(self):
        env = self.environment("http://127.0.0.1:49376/")
        binary, bun, host = self.require_runtime(env)
        registry_json = input_bytes("OPENCODE_TEST_REGISTRY_JSON")
        archive = input_bytes("OPENCODE_TEST_PLUGIN_TGZ")
        registry_url = self.start_registry(registry_json, archive)
        env["npm_config_registry"] = registry_url
        self.assertFalse(self.marker.exists(), "activation marker must be absent before open")
        process = subprocess.Popen(
            [binary, "bridge", "--bun", bun, "--host", host], cwd=self.workspace,
            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1,
        )
        self.processes.append(process)
        try:
            process.stdin.write(json.dumps({"id": 1, "op": "open", "mode": "promise", "directory": str(self.workspace), "plugins": [TARGET]}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, 60), {"id": 1, "ok": True, "result": {"mode": "promise"}})
            self.wait_for_marker()
            observed = set(RegistryHandler.observed)
            self.assertTrue(any(path.rstrip("/") == "/" + PACKAGE for path in observed), "registry metadata was not requested")
            self.assertIn("/" + PACKAGE + "/-/" + PACKAGE + "-1.0.0.tgz", observed, "requested version archive was not fetched")
            self.assertNotIn("/" + PACKAGE + "/-/" + PACKAGE + "-1.1.0.tgz", observed, "latest archive must not be fetched")
            created_profiles = self.bridge_profiles()
            self.assert_installed_files(created_profiles)
            child_pids = self.process_descendants(process.pid)
            close_deadline = time.monotonic() + 5
            process.stdin.write(json.dumps({"id": 2, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, max(0, close_deadline - time.monotonic())), {"id": 2, "ok": True, "result": None})
            self.assertEqual(process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
            self.assert_bridge_profile_removed(created_profiles, close_deadline)
            self.assert_processes_exited(child_pids, close_deadline)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
            shutil.rmtree(self.home, ignore_errors=True)

    def test_agent_accepts_exact_plugin_target_and_closes(self):
        env = self.environment("http://127.0.0.1:49376/")
        binary, bun, host = self.require_runtime(env)
        registry_json = input_bytes("OPENCODE_TEST_REGISTRY_JSON")
        archive = input_bytes("OPENCODE_TEST_PLUGIN_TGZ")
        self.start_registry(registry_json, archive)
        db_file = self.root / "agent.sqlite"
        process = subprocess.Popen(
            [binary, "agent", "--db", str(db_file), "--directory", str(self.workspace),
             "--base-url", "http://127.0.0.1:49376", "--model", "fixture-unused",
             "--bun", bun, "--host", host, "--plugin-mode", "promise", "--plugin", TARGET],
            cwd=self.workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        self.processes.append(process)
        try:
            self.assertEqual(self.read_jsonl(process, 70), {"event": "ready", "protocol": "m2a/2"})
            created_profiles = self.bridge_profiles()
            child_pids = self.process_descendants(process.pid)
            close_deadline = time.monotonic() + 5
            process.stdin.write(json.dumps({"id": 1, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, max(0, close_deadline - time.monotonic())), {"id": 1, "ok": True, "result": None})
            self.assertEqual(process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
            if created_profiles:
                self.assert_bridge_profile_removed(created_profiles, close_deadline)
            self.assert_processes_exited(child_pids, close_deadline)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
            shutil.rmtree(self.home, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
