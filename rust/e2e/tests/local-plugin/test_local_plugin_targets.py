"""Public local-plugin target checks for result 6-009."""

import hashlib
import json
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


MARKER_ROOT = Path("/sandbox/markers")
J_MARKER = MARKER_ROOT / "j.json"
REGISTRY_MARKER = MARKER_ROOT / "registry.json"
J_HASHES = {
    "package.json": "7174768a48e264f36b4843ebf4821d69394b5ca3fe3fe2438d1d3ebaa762425f",
    "server.js": "67d5956a2bcf29a081e2f75e1c9f4565f71db33f93396d5d885ad3607b03f18e",
}
OTHER_PLUGIN_HASH = "867d75d38eb39fa870486cd45961193dbd652c1d55e9a32a16df10c2cf43fbd5"
TARGETS = {
    "j_directory": "j",
    "j_direct_file": "j/server.js",
    "exports_directory": "exports",
    "fallback_directory": "fallback",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LocalPluginTargetTests(unittest.TestCase):
    def setUp(self):
        fixture_value = os.environ.get("OPENCODE_TEST_LOCAL_FIXTURE_ROOT")
        self.assertTrue(fixture_value and Path(fixture_value).is_absolute(), "absolute local fixture root is required")
        self.fixtures = Path(fixture_value)
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-local-plugin-")
        self.root = Path(self.temp.name)
        self.processes = []
        self.owned_markers = set()

    def tearDown(self):
        for process in self.processes:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
        for marker in self.owned_markers:
            marker.unlink(missing_ok=True)
        self.temp.cleanup()

    def runtime(self):
        env = os.environ.copy()
        values = [env.get("OPENCODE_RUST_BIN"), env.get("OPENCODE_BUN"), env.get("OPENCODE_BRIDGE_HOST")]
        for name, value in zip(("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"), values):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return env, values[0], values[1], values[2]

    def paths(self):
        result = {name: self.fixtures / relative for name, relative in TARGETS.items()}
        for name, target in result.items():
            self.assertTrue(target.exists(), "fixture target is missing: " + name)
        return result

    def snapshot_inputs(self):
        snapshots = {}
        for top in (self.fixtures / "j", self.fixtures / "exports", self.fixtures / "fallback"):
            self.assertTrue(top.is_dir(), "fixture package directory is missing")
            for path in top.rglob("*"):
                self.assertFalse(path.is_symlink(), "fixture package contains a symlink")
                if path.is_file():
                    snapshots[path] = sha256(path)
        return snapshots

    def assert_inputs_unchanged(self, snapshots):
        self.assertTrue(snapshots, "fixture snapshot was empty")
        for path, digest in snapshots.items():
            self.assertTrue(path.is_file() and not path.is_symlink(), "fixture input changed type: " + path.name)
            self.assertEqual(sha256(path), digest, "fixture input changed: " + path.name)

    def assert_fixture_contract(self):
        j = self.fixtures / "j"
        self.assertEqual(sha256(j / "package.json"), J_HASHES["package.json"])
        self.assertEqual(sha256(j / "server.js"), J_HASHES["server.js"])
        j_manifest = json.loads((j / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(j_manifest["name"], "fixture-javascript")
        self.assertEqual(j_manifest["version"], "1.0.0")
        self.assertEqual(j_manifest["type"], "module")
        self.assertEqual(j_manifest["exports"]["./server"], "./server.js")
        exports = self.fixtures / "exports"
        fallback = self.fixtures / "fallback"
        for package in (exports, fallback):
            manifest = json.loads((package / "package.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "fixture-javascript")
            self.assertEqual(manifest["version"], "1.0.0")
            self.assertEqual(manifest["type"], "module")
        self.assertEqual(json.loads((exports / "package.json").read_text(encoding="utf-8"))["exports"], {".": "./index.js", "./server": "./selected.js"})
        self.assertNotIn("exports", json.loads((fallback / "package.json").read_text(encoding="utf-8")))
        for path in (exports / "server.js", exports / "index.js", fallback / "index.js"):
            self.assertEqual(sha256(path), OTHER_PLUGIN_HASH)
        self.assertEqual(sha256(exports / "selected.js"), J_HASHES["server.js"])
        self.assertEqual(sha256(fallback / "server.js"), J_HASHES["server.js"])

    def environment(self, name):
        home = self.root / (name + "-home")
        tmp = self.root / (name + "-tmp")
        workspace = self.root / (name + "-workspace")
        home.mkdir()
        tmp.mkdir()
        workspace.mkdir()
        env = os.environ.copy()
        env.update({
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
            "OPENCODE_TEST_PLUGIN_MARKER": str(J_MARKER),
        })
        return env, home, tmp, workspace

    def ensure_markers_absent(self):
        self.assertFalse(J_MARKER.exists(), "j marker must be absent before launch")
        self.assertFalse(REGISTRY_MARKER.exists(), "registry marker must be absent before launch")

    def marker_written(self):
        self.owned_markers.add(J_MARKER)
        self.owned_markers.add(REGISTRY_MARKER)
        self.assertTrue(J_MARKER.is_file(), "local JavaScript fixture marker is missing")
        self.assertEqual(json.loads(J_MARKER.read_text(encoding="utf-8")), {"id": "fixture.javascript", "revision": "a", "options": {}})
        self.assertFalse(REGISTRY_MARKER.exists(), "registry marker must remain absent")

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

    def bridge_profiles(self, tmp):
        return [path for path in tmp.glob("opencode-rust-bridge-*") if path.is_dir() and not path.is_symlink()]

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

    def assert_cleanup(self, process, profiles, child_pids, deadline):
        self.assertEqual(process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        while time.monotonic() < deadline and any(path.exists() for path in profiles):
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertFalse(any(path.exists() for path in profiles), "bridge profile root remains after close")
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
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

    def run_bridge(self, target_name):
        self.assert_fixture_contract()
        snapshots = self.snapshot_inputs()
        targets = self.paths()
        target = targets[target_name]
        env, binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("bridge-" + target_name)
        env.update({key: value for key, value in os.environ.items() if key in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_TEST_LOCAL_FIXTURE_ROOT")})
        self.ensure_markers_absent()
        self.owned_markers.update((J_MARKER, REGISTRY_MARKER))
        process = subprocess.Popen(
            [binary, "bridge", "--bun", bun, "--host", host], cwd=workspace,
            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1, start_new_session=True,
        )
        self.processes.append(process)
        try:
            process.stdin.write(json.dumps({"id": 1, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [str(target)]}) + "\n")
            process.stdin.flush()
            open_deadline = time.monotonic() + 60
            self.assertEqual(self.read_jsonl(process, max(0, open_deadline - time.monotonic())), {"id": 1, "ok": True, "result": {"mode": "promise"}})
            deadline = open_deadline
            while time.monotonic() < deadline and not J_MARKER.exists():
                time.sleep(0.05)
            self.marker_written()
            self.assert_inputs_unchanged(snapshots)
            profiles = self.bridge_profiles(tmp)
            self.assertTrue(profiles, "bridge profile root was not created")
            child_pids = self.descendants(process.pid)
            close_deadline = time.monotonic() + 5
            process.stdin.write(json.dumps({"id": 2, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, max(0, close_deadline - time.monotonic())), {"id": 2, "ok": True, "result": None})
            self.assert_cleanup(process, profiles, child_pids, close_deadline)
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
            self.assert_inputs_unchanged(snapshots)

    def run_agent(self, target_name):
        self.assert_fixture_contract()
        snapshots = self.snapshot_inputs()
        targets = self.paths()
        target = targets[target_name]
        env, binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("agent-" + target_name)
        env.update({key: value for key, value in os.environ.items() if key in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST", "OPENCODE_TEST_LOCAL_FIXTURE_ROOT")})
        self.owned_markers.update((J_MARKER, REGISTRY_MARKER))
        db_file = self.root / ("agent-" + target_name + ".sqlite")
        process = subprocess.Popen(
            [binary, "agent", "--db", str(db_file), "--directory", str(workspace),
             "--base-url", "http://127.0.0.1:49376", "--model", "fixture-unused",
             "--bun", bun, "--host", host, "--plugin-mode", "promise", "--plugin", str(target)],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True,
        )
        self.processes.append(process)
        try:
            self.assertEqual(self.read_jsonl(process, 70), {"event": "ready", "protocol": "m2a/2"})
            self.assert_inputs_unchanged(snapshots)
            profiles = self.bridge_profiles(tmp)
            child_pids = self.descendants(process.pid)
            close_deadline = time.monotonic() + 5
            process.stdin.write(json.dumps({"id": 1, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, max(0, close_deadline - time.monotonic())), {"id": 1, "ok": True, "result": None})
            self.assert_cleanup(process, profiles, child_pids, close_deadline)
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
            self.assert_inputs_unchanged(snapshots)

    def test_bridge_j_directory(self):
        self.run_bridge("j_directory")

    def test_bridge_j_direct_file(self):
        self.run_bridge("j_direct_file")

    def test_bridge_exports_directory(self):
        self.run_bridge("exports_directory")

    def test_bridge_fallback_directory(self):
        self.run_bridge("fallback_directory")

    def test_agent_j_directory(self):
        self.run_agent("j_directory")

    def test_agent_j_direct_file(self):
        self.run_agent("j_direct_file")

    def test_agent_exports_directory(self):
        self.run_agent("exports_directory")

    def test_agent_fallback_directory(self):
        self.run_agent("fallback_directory")


if __name__ == "__main__":
    unittest.main()
