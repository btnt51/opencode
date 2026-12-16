"""Public Effect RPC checks for declared inner errors and re-entry."""

import hashlib
import os
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from test_rpc_cancellation import JsonlBridge


EFFECT_FIXTURE_SHA256 = "a4d8ec9d473cc7466ec8b8097aa677d6b81ec9947b10137d6752001c035fc6e1"


class RpcErrorPropagationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-rpc-error-propagation-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.jsonl = None
        self.fixture_source = Path(__file__).resolve().parent / "effect_error.ts"
        self.fixture_bytes = self.fixture_source.read_bytes()
        self.assertEqual(hashlib.sha256(self.fixture_bytes).hexdigest(), EFFECT_FIXTURE_SHA256,
                         "Effect error fixture SHA-256 mismatch")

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
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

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
        found = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in found}
            found.update(children)
            frontier = children
        return found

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
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge child processes remained after close")

    def bridge_profiles(self, tmp):
        profiles = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                profiles.append(path)
        return profiles

    def test_declared_effect_rpc_error_is_catchable_and_reentry_preserves_revision(self):
        workspace, tmp, home, xdg_config, xdg_data, xdg_cache = [
            self.root / name for name in ("workspace", "tmp", "home", "xdg-config", "xdg-data", "xdg-cache")
        ]
        for directory in (workspace, tmp, home, xdg_config, xdg_data, xdg_cache):
            directory.mkdir(parents=True, exist_ok=True)
        plugin_dir = self.root / "plugins" / "effect-error"
        plugin_dir.mkdir(parents=True)
        plugin_copy = plugin_dir / "effect_error.ts"
        plugin_copy.write_bytes(self.fixture_bytes)
        node_modules = plugin_dir / "node_modules"
        namespace = node_modules / "@opencode"
        namespace.mkdir(parents=True)
        (namespace / "plugin").symlink_to(self.required_path("OPENCODE_TEST_PLUGIN_ROOT"), target_is_directory=True)
        (node_modules / "effect").symlink_to(self.required_path("OPENCODE_TEST_EFFECT_ROOT"), target_is_directory=True)
        self.assertEqual(plugin_copy.read_bytes(), self.fixture_bytes, "Effect error fixture copy changed")

        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "TMPDIR": str(tmp),
        }
        self.process = subprocess.Popen(
            [str(binary), "bridge", "--bun", str(bun), "--host", str(host)],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.jsonl = JsonlBridge(self.process)

        opened = self.jsonl.send({
            "id": "open",
            "op": "instance.open",
            "mode": "effect",
            "directory": str(workspace),
            "plugins": [str(plugin_copy)],
        }, timeout=60)
        self.assertTrue(isinstance(opened, dict) and opened.get("id") == "open" and opened.get("ok") is True,
                        "instance.open acknowledgement mismatch")
        result = opened.get("result")
        self.assertTrue(isinstance(result, dict), "instance.open result is missing")
        instance = result.get("instance")
        self.assertTrue(isinstance(instance, str) and instance, "instance.open returned an empty instance")

        bad = self.jsonl.send({
            "id": "bad",
            "op": "rpc.call",
            "instance": instance,
            "rpcID": "fixture.rpc.error.effect",
            "method": "probe",
            "input": {"key": "", "value": True},
            "timeoutMs": 5000,
        }, timeout=6)
        self.assertTrue(self.json_types_equal(bad, {
            "id": "bad", "ok": True, "result": {"errorType": "INVALID_REQUEST"},
        }), "declared inner RPC error was not returned as the expected success value")

        after = self.jsonl.send({
            "id": "after",
            "op": "rpc.call",
            "instance": instance,
            "rpcID": "fixture.rpc.error.effect",
            "method": "probe",
            "input": {"key": "after-error", "value": {"ok": True}},
            "timeoutMs": 5000,
        }, timeout=6)
        self.assertTrue(self.json_types_equal(after, {
            "id": "after", "ok": True, "result": {"revision": 1, "value": {"ok": True}},
        }), "valid RPC after declared error did not preserve the expected revision")

        children = self.descendants(self.process.pid)
        profiles = self.bridge_profiles(tmp)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        deadline = time.monotonic() + 5
        self.jsonl.send_without_waiting({"id": "close", "op": "close"})
        closed = self.jsonl.record(max(0, deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(closed, {"id": "close", "ok": True, "result": None}),
                        "bridge close response mismatch")
        self.assertLessEqual(time.monotonic(), deadline, "close response exceeded deadline")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.children_gone(children, deadline)
        while time.monotonic() < deadline:
            if not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertTrue(not self.bridge_profiles(tmp) and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after close")
        self.assertIsNone(self.jsonl.record(max(0, deadline - time.monotonic())),
                          "unexpected stdout record after close response")
        self.process.stdin.close()
        self.jsonl.thread.join(timeout=2)
        self.assertFalse(self.jsonl.thread.is_alive(), "bridge stdout reader did not stop")
        self.process.stdout.close()
        self.assertEqual(hashlib.sha256(self.fixture_source.read_bytes()).hexdigest(), EFFECT_FIXTURE_SHA256,
                         "Effect error fixture changed during run")
        self.assertEqual(plugin_copy.read_bytes(), self.fixture_bytes, "Effect error fixture copy changed during run")


if __name__ == "__main__":
    unittest.main()
