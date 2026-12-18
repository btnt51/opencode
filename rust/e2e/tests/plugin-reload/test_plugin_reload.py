"""Public JSONL plugin reload and lifecycle checks."""

import hashlib
import importlib
import json
import os
import subprocess
import time
import unittest
from pathlib import Path


SOURCE_HASHES = {
    "A.js": "839eadaa6eb4fc7534b9f3352ddb32be83e84cb80c5eb25f71b191062b0962bc",
    "B.js": "f24a330de7025ead78a23d20cdd48fccb9bdfa2f50c015eb414073b2bb713ac6",
}


class PluginReloadTests(unittest.TestCase):
    def test_reload_replaces_plugin_and_retains_lifecycle_order(self):
        driver_module = importlib.import_module("test_rpc_correlation")
        driver = driver_module.RpcCorrelationTests("test_promise_and_effect_rpc_responses_remain_correlated")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        source_root = Path(os.environ["OPENCODE_TEST_RELOAD_ROOT"])
        self.assertTrue(source_root.is_absolute(), "absolute reload fixture root is required")
        source_a = source_root / "A.js"
        source_b = source_root / "B.js"
        source_bytes = {source_a: source_a.read_bytes(), source_b: source_b.read_bytes()}
        for path, digest in zip((source_a, source_b), SOURCE_HASHES.values()):
            self.assertEqual(hashlib.sha256(source_bytes[path]).hexdigest(), digest,
                             "public reload fixture SHA-256 mismatch: " + path.name)

        values = {}
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST",
                     "OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT"):
            value = os.environ.get(name)
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
            values[name] = Path(value)
        for name in ("OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT"):
            self.assertTrue(values[name].is_dir(), "public SDK dependency root is unavailable: " + name)

        package = driver.root / "reload-package"
        package.mkdir()
        (package / "node_modules" / "@opencode").mkdir(parents=True)
        (package / "node_modules" / "@opencode" / "plugin").symlink_to(
            values["OPENCODE_TEST_PLUGIN_ROOT"], target_is_directory=True)
        (package / "node_modules" / "effect").symlink_to(
            values["OPENCODE_TEST_EFFECT_ROOT"], target_is_directory=True)
        manifest_path = package / "package.json"
        manifest_a = {"name": "fixture-reload", "version": "1.0.0", "type": "module"}
        manifest_path.write_text(json.dumps(manifest_a, separators=(",", ":")), encoding="utf-8")
        server_path = package / "server.js"
        server_path.write_bytes(source_bytes[source_a])
        self.assertEqual(server_path.read_bytes(), source_bytes[source_a],
                         "A working copy differs from its public source")
        workspace_log = driver.workspace / "reload.jsonl"

        child_env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(driver.home),
            "XDG_CONFIG_HOME": str(driver.home / ".config"),
            "XDG_DATA_HOME": str(driver.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(driver.home / ".cache"),
            "TMPDIR": str(driver.tmp),
        }
        driver.process = subprocess.Popen(
            [str(values["OPENCODE_RUST_BIN"]), "bridge", "--bun", str(values["OPENCODE_BUN"]),
             "--host", str(values["OPENCODE_BRIDGE_HOST"])],
            cwd=driver.workspace, env=child_env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        driver.begin_jsonl()

        def send(request, expected_id, timeout):
            driver.process.stdin.write((json.dumps(request, separators=(",", ":")) + "\n").encode("utf-8"))
            driver.process.stdin.flush()
            response = driver.response(expected_id, timeout)
            self.assertEqual(response.get("id"), expected_id, "JSONL response ID mismatch")
            return response

        opened = send({"id": "open", "op": "instance.open", "mode": "promise",
                       "directory": str(driver.workspace), "plugins": [str(package)]}, "open", 60)
        self.assertEqual(set(opened), {"id", "ok", "result"})
        self.assertIs(opened["ok"], True)
        self.assertIsInstance(opened["result"]["instance"], str)
        handle_a = opened["result"]["instance"]

        version_a = send({"id": "a-version", "op": "rpc.call", "instance": handle_a,
                          "rpcID": "fixture.reload", "method": "version",
                          "input": {"phase": "initial"}, "timeoutMs": 5000}, "a-version", 10)
        self.assertEqual(version_a, {"id": "a-version", "ok": True,
                                     "result": {"revision": "A", "input": {"phase": "initial"}}})
        only_a = send({"id": "a-only", "op": "rpc.call", "instance": handle_a,
                       "rpcID": "fixture.reload", "method": "onlyA",
                       "input": {"phase": "initial"}, "timeoutMs": 5000}, "a-only", 10)
        self.assertEqual(only_a, {"id": "a-only", "ok": True,
                                  "result": {"method": "onlyA", "input": {"phase": "initial"}}})
        only_b_on_a = send({"id": "a-onlyB", "op": "rpc.call", "instance": handle_a,
                            "rpcID": "fixture.reload", "method": "onlyB",
                            "input": {"phase": "initial"}, "timeoutMs": 5000}, "a-onlyB", 10)
        self.assertIs(only_b_on_a.get("ok"), False, "A unexpectedly exposes onlyB")
        self.assertEqual(only_b_on_a.get("error", {}).get("code"), "CALL_FAILED",
                         "A onlyB error code mismatch")
        self.assertEqual(self.read_log(workspace_log), [{"event": "setup", "revision": "A"}],
                         "A lifecycle log mismatch")

        manifest_b = {"name": "fixture-reload", "version": "2.0.0", "type": "module"}
        manifest_path.write_text(json.dumps(manifest_b, separators=(",", ":")), encoding="utf-8")
        server_path.write_bytes(source_bytes[source_b])
        self.assertEqual(server_path.read_bytes(), source_bytes[source_b],
                         "B working copy differs from its public source")
        reloaded = send({"id": "reload", "op": "instance.reload", "instance": handle_a}, "reload", 60)
        self.assertIs(reloaded.get("ok"), True, "reload was not successful")
        handle_b = reloaded.get("result", {}).get("instance")
        self.assertTrue(isinstance(handle_b, str) and handle_b, "B handle was missing")
        self.assertNotEqual(handle_a, handle_b, "reload reused the old instance handle")
        self.assertEqual(self.read_log(workspace_log), [
            {"event": "setup", "revision": "A"},
            {"event": "cleanup", "revision": "A"},
            {"event": "setup", "revision": "B"},
        ], "reload lifecycle log mismatch")

        version_b = send({"id": "b-version", "op": "rpc.call", "instance": handle_b,
                          "rpcID": "fixture.reload", "method": "version",
                          "input": {"phase": "after-reload"}, "timeoutMs": 5000}, "b-version", 10)
        self.assertEqual(version_b, {"id": "b-version", "ok": True,
                                     "result": {"revision": "B", "input": {"phase": "after-reload"}}})
        only_b = send({"id": "b-only", "op": "rpc.call", "instance": handle_b,
                       "rpcID": "fixture.reload", "method": "onlyB",
                       "input": {"phase": "after-reload"}, "timeoutMs": 5000}, "b-only", 10)
        self.assertEqual(only_b, {"id": "b-only", "ok": True,
                                  "result": {"method": "onlyB", "input": {"phase": "after-reload"}}})
        only_a_on_b = send({"id": "b-onlyA", "op": "rpc.call", "instance": handle_b,
                            "rpcID": "fixture.reload", "method": "onlyA",
                            "input": {"phase": "after-reload"}, "timeoutMs": 5000}, "b-onlyA", 10)
        self.assertIs(only_a_on_b.get("ok"), False, "B unexpectedly exposes onlyA")
        self.assertEqual(only_a_on_b.get("error", {}).get("code"), "CALL_FAILED",
                         "B onlyA error code mismatch")
        stale = send({"id": "stale-agents", "op": "agents.list", "instance": handle_a},
                     "stale-agents", 10)
        self.assertIs(stale.get("ok"), False, "old handle remained valid")
        self.assertEqual(stale.get("error", {}).get("code"), "INVALID_HANDLE",
                         "old handle error code mismatch")

        self.assertEqual(driver.consumed_ids,
                         ["open", "a-version", "a-only", "a-onlyB", "reload", "b-version",
                          "b-only", "b-onlyA", "stale-agents"])
        driver.verify_plugin_hashes({"A": (source_a, SOURCE_HASHES["A.js"]),
                                     "B": (source_b, SOURCE_HASHES["B.js"])})
        profiles = sorted(path for path in driver.tmp.glob("opencode-rust-bridge-*")
                          if path.is_dir() and not path.is_symlink())
        self.assertTrue(profiles, "no bridge profile was observed before close")
        child_pids = driver.descendants(driver.process.pid)
        close_deadline = time.monotonic() + 5
        closed = send({"id": "close", "op": "close"}, "close",
                      max(0, close_deadline - time.monotonic()))
        self.assertEqual(closed, {"id": "close", "ok": True, "result": None})
        driver.wait_closed(profiles, child_pids, close_deadline)
        driver.drain_to_eof(close_deadline)
        self.assertEqual(driver.consumed_ids,
                         ["open", "a-version", "a-only", "a-onlyB", "reload", "b-version",
                          "b-only", "b-onlyA", "stale-agents", "close"])
        self.assertEqual(self.read_log(workspace_log), [
            {"event": "setup", "revision": "A"},
            {"event": "cleanup", "revision": "A"},
            {"event": "setup", "revision": "B"},
            {"event": "cleanup", "revision": "B"},
        ], "final lifecycle log mismatch")
        for request_id in driver.consumed_ids:
            self.assertFalse(any(isinstance(value, dict) and value.get("id") == request_id
                                 for value in driver.messages),
                             "duplicate or unconsumed response remains after close")
        self.assertEqual(driver.messages, [], "unexpected JSONL responses remained after close")
        for path, original in source_bytes.items():
            self.assertEqual(path.read_bytes(), original, "public reload source changed: " + path.name)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), SOURCE_HASHES[path.name],
                             "public reload source SHA changed after test: " + path.name)

    def read_log(self, path):
        self.assertTrue(path.is_file(), "plugin lifecycle log is missing")
        try:
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("plugin lifecycle log was not valid JSONL")


if __name__ == "__main__":
    unittest.main()
