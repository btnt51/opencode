"""Public JSONL instance disposal and plugin cleanup checks."""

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
RESOURCE_HASHES = {
    "resource-fixture.js": "8edf41c574589556e3ba8f7267d5ff27656ef5de5497d6cdf35ea8838890fae3",
    "dispose-child.js": "37c3ff809a93a9aaa47f6eeeb6e6a5453518da08b6c82f9305f44a4953c3a361",
}


class PluginDisposeTests(unittest.TestCase):
    def test_dispose_is_instance_scoped_and_reopen_starts_fresh(self):
        driver, sources, runtime = self.setup_driver()
        packages = self.prepare_packages(driver, sources, runtime)
        workspaces = self.prepare_workspaces(driver, ("workspace-a", "workspace-b"))
        self.start_bridge(driver, runtime)

        handle_a = self.open_instance(driver, "open-a", "promise", workspaces[0], packages[0])
        handle_b = self.open_instance(driver, "open-b", "promise", workspaces[1], packages[1])
        self.assertNotEqual(handle_a, handle_b, "instance handles must be unique")
        self.assertEqual(self.call(driver, "a-version", handle_a, "fixture.reload", "version",
                                   {"phase": "before-dispose"}),
                         {"revision": "A", "input": {"phase": "before-dispose"}})
        self.assertEqual(self.call(driver, "b-version", handle_b, "fixture.reload", "version",
                                   {"phase": "before-dispose"}),
                         {"revision": "B", "input": {"phase": "before-dispose"}})

        state_a = self.put_state(driver, "put-a", handle_a, "owned", {"marker": "A"})
        state_b = self.put_state(driver, "put-b", handle_b, "owned", {"marker": "B"})
        self.assertEqual(self.get_state(driver, "get-a-before", handle_a, "owned"), state_a)
        self.assertEqual(self.get_state(driver, "get-b-before", handle_b, "owned"), state_b)
        self.assertEqual(self.read_log(workspaces[0] / "reload.jsonl"), [{"event": "setup", "revision": "A"}],
                         "A setup lifecycle mismatch")
        self.assertEqual(self.read_log(workspaces[1] / "reload.jsonl"), [{"event": "setup", "revision": "B"}],
                         "B setup lifecycle mismatch")

        self.assert_disposed(self.send(driver, {"id": "dispose-a", "op": "instance.dispose",
                                                "instance": handle_a}, "dispose-a", 5), "dispose-a")
        self.assertEqual(self.read_log(workspaces[0] / "reload.jsonl"), [
            {"event": "setup", "revision": "A"}, {"event": "cleanup", "revision": "A"},
        ], "A cleanup did not complete before dispose response")
        self.assertEqual(self.read_log(workspaces[1] / "reload.jsonl"),
                         [{"event": "setup", "revision": "B"}],
                         "B lifecycle journal changed after A dispose")
        self.assert_invalid(self.send(driver, {"id": "stale-rpc", "op": "rpc.call", "instance": handle_a,
                                               "rpcID": "fixture.reload", "method": "version",
                                               "input": {"phase": "stale"}, "timeoutMs": 5000},
                                      "stale-rpc", 10), "INVALID_HANDLE", "stale RPC")
        self.assert_invalid(self.send(driver, {"id": "stale-agents", "op": "agents.list",
                                               "instance": handle_a}, "stale-agents", 10),
                            "INVALID_HANDLE", "stale agents.list")
        self.assert_invalid(self.send(driver, {"id": "dispose-a-again", "op": "instance.dispose",
                                               "instance": handle_a}, "dispose-a-again", 10),
                            "INVALID_HANDLE", "repeated dispose")

        self.assertEqual(self.call(driver, "b-after-dispose", handle_b, "fixture.reload", "version",
                                   {"phase": "after-a-dispose"}),
                         {"revision": "B", "input": {"phase": "after-a-dispose"}})
        self.assertEqual(self.get_state(driver, "get-b-after-dispose", handle_b, "owned"), state_b)
        new_handle_a = self.open_instance(driver, "open-a-again", "promise", workspaces[0], packages[0])
        self.assertNotEqual(new_handle_a, handle_a, "reopened A reused disposed handle")
        self.assertNotEqual(new_handle_a, handle_b, "reopened A reused B handle")
        self.assertEqual(self.get_state(driver, "get-a-reopened", new_handle_a, "owned"),
                         {"revision": 0, "value": None})
        self.assertEqual(self.call(driver, "a-version-reopened", new_handle_a, "fixture.reload", "version",
                                   {"phase": "reopened"}),
                         {"revision": "A", "input": {"phase": "reopened"}})
        self.assertEqual(self.call(driver, "b-version-after-reopen", handle_b, "fixture.reload", "version",
                                   {"phase": "after-a-reopen"}),
                         {"revision": "B", "input": {"phase": "after-a-reopen"}})
        self.assertEqual(self.get_state(driver, "get-b-after-reopen", handle_b, "owned"), state_b)
        self.assertEqual(self.read_log(workspaces[0] / "reload.jsonl"), [
            {"event": "setup", "revision": "A"}, {"event": "cleanup", "revision": "A"},
            {"event": "setup", "revision": "A"},
        ], "reopened A lifecycle mismatch")
        self.assertEqual(self.read_log(workspaces[1] / "reload.jsonl"),
                         [{"event": "setup", "revision": "B"}],
                         "B lifecycle journal changed before common close")

        self.close_bridge(driver)
        self.assertEqual(self.read_log(workspaces[0] / "reload.jsonl"), [
            {"event": "setup", "revision": "A"}, {"event": "cleanup", "revision": "A"},
            {"event": "setup", "revision": "A"}, {"event": "cleanup", "revision": "A"},
        ], "A final cleanup mismatch")
        self.assertEqual(self.read_log(workspaces[1] / "reload.jsonl"), [
            {"event": "setup", "revision": "B"}, {"event": "cleanup", "revision": "B"},
        ], "B final cleanup mismatch")
        self.assert_sources_unchanged(sources)

    def test_dispose_waits_for_child_cleanup_and_preserves_b(self):
        driver, sources, runtime = self.setup_driver()
        plugin_source = Path(__file__).with_name("resource-fixture.js").resolve()
        child_source = Path(__file__).with_name("dispose-child.js").resolve()
        plugin_bytes = plugin_source.read_bytes()
        child_bytes = child_source.read_bytes()
        self.assertEqual(hashlib.sha256(plugin_bytes).hexdigest(), RESOURCE_HASHES[plugin_source.name],
                         "resource fixture SHA-256 mismatch")
        self.assertEqual(hashlib.sha256(child_bytes).hexdigest(), RESOURCE_HASHES[child_source.name],
                         "child fixture SHA-256 mismatch")

        resource_package = driver.root / "resource-package"
        self.prepare_package_base(resource_package, runtime)
        (resource_package / "package.json").write_text(
            json.dumps({"name": "fixture-dispose-resource", "version": "1.0.0", "type": "module"},
                       separators=(",", ":")), encoding="utf-8")
        (resource_package / "server.js").write_bytes(plugin_bytes)
        (resource_package / "dispose-child.js").write_bytes(child_bytes)
        self.assertEqual((resource_package / "server.js").read_bytes(), plugin_bytes,
                         "resource plugin working copy changed")
        self.assertEqual((resource_package / "dispose-child.js").read_bytes(), child_bytes,
                         "child working copy changed")

        standard_b = self.prepare_packages(driver, sources, runtime)[1]
        workspace_a, workspace_b = self.prepare_workspaces(driver, ("resource-workspace-a", "resource-workspace-b"))
        ready_marker = workspace_a / "resource-ready.json"
        cleanup_marker = workspace_a / "resource-cleanup.json"
        resource_log = workspace_a / "resource-lifecycle.jsonl"
        resource_data = {
            "bun": str(runtime["OPENCODE_BUN"]),
            "childScript": str(resource_package / "dispose-child.js"),
            "workspace": str(workspace_a),
            "readyMarker": str(ready_marker),
            "cleanupMarker": str(cleanup_marker),
            "lifecycleLog": str(resource_log),
            "label": "resource-dispose-a",
        }
        (resource_package / "resource-data.json").write_text(
            json.dumps(resource_data, separators=(",", ":")), encoding="utf-8")
        self.start_bridge(driver, runtime)
        handle_a = self.open_instance(driver, "resource-open-a", "promise", workspace_a, resource_package)
        handle_b = self.open_instance(driver, "resource-open-b", "promise", workspace_b, standard_b)
        self.assertNotEqual(handle_a, handle_b, "resource run handles must be unique")
        self.assertEqual(self.call(driver, "resource-a-version", handle_a, "fixture.dispose.resource", "version",
                                   {"phase": "before-dispose"}),
                         {"revision": "A", "input": {"phase": "before-dispose"}})
        self.assertEqual(self.call(driver, "resource-b-version", handle_b, "fixture.reload", "version",
                                   {"phase": "before-dispose"}),
                         {"revision": "B", "input": {"phase": "before-dispose"}})
        state_b = self.put_state(driver, "resource-put-b", handle_b, "owned", {"marker": "B-resource"})
        self.assertEqual(self.get_state(driver, "resource-get-b-before", handle_b, "owned"), state_b)

        self.assertTrue(ready_marker.is_file(), "resource child READY marker missing")
        ready = json.loads(ready_marker.read_text(encoding="utf-8"))
        self.assertEqual(ready.get("label"), "READY", "resource child READY label mismatch")
        self.assertEqual(ready.get("id"), "resource-dispose-a", "resource child READY ID mismatch")
        pid = ready.get("pid")
        self.assertIs(type(pid), int, "resource child PID type mismatch")
        self.assertEqual(ready.get("line"), "READY:resource-dispose-a:" + str(pid),
                         "resource child READY line mismatch")
        self.assert_process_alive(pid)

        started = time.monotonic()
        disposed = self.send(driver, {"id": "resource-dispose-a", "op": "instance.dispose",
                                      "instance": handle_a}, "resource-dispose-a", 5)
        self.assert_disposed(disposed, "resource-dispose-a")
        self.assertLessEqual(time.monotonic() - started, 5, "resource dispose exceeded five seconds")
        self.assertTrue(cleanup_marker.is_file(), "resource cleanup marker was not written before dispose response")
        cleanup = json.loads(cleanup_marker.read_text(encoding="utf-8"))
        self.assertEqual(cleanup, {"label": "CLEANUP", "id": "resource-dispose-a", "pid": pid,
                                   "exitCode": 0, "signal": None}, "resource cleanup marker mismatch")
        self.assert_process_exited(pid, time.monotonic() + 1)
        self.assertEqual(self.read_log(resource_log), [
            {"event": "setup", "revision": "A", "pid": pid,
             "ready": "READY:resource-dispose-a:" + str(pid)},
            {"event": "cleanup", "revision": "A", "pid": pid, "exitCode": 0, "signal": None},
        ], "resource plugin lifecycle mismatch")
        self.assertEqual(self.read_log(workspace_b / "reload.jsonl"),
                         [{"event": "setup", "revision": "B"}],
                         "resource profile B journal changed after A dispose")

        self.assertEqual(self.call(driver, "resource-b-after", handle_b, "fixture.reload", "version",
                                   {"phase": "after-a-dispose"}),
                         {"revision": "B", "input": {"phase": "after-a-dispose"}})
        self.assertEqual(self.call(driver, "resource-b-only", handle_b, "fixture.reload", "onlyB",
                                   {"phase": "after-a-dispose"}),
                         {"method": "onlyB", "input": {"phase": "after-a-dispose"}})
        self.assertEqual(self.get_state(driver, "resource-get-b-after", handle_b, "owned"), state_b)
        self.assert_invalid(self.send(driver, {"id": "resource-a-stale", "op": "rpc.call",
                                               "instance": handle_a, "rpcID": "fixture.dispose.resource",
                                               "method": "version", "input": {"phase": "stale"},
                                               "timeoutMs": 5000}, "resource-a-stale", 10),
                            "INVALID_HANDLE", "resource stale RPC")
        self.assert_sources_unchanged(sources)
        self.assertEqual(hashlib.sha256(plugin_source.read_bytes()).hexdigest(),
                         RESOURCE_HASHES[plugin_source.name], "resource fixture changed during test")
        self.assertEqual(hashlib.sha256(child_source.read_bytes()).hexdigest(),
                         RESOURCE_HASHES[child_source.name], "child fixture changed during test")
        self.assertEqual(self.read_log(workspace_b / "reload.jsonl"),
                         [{"event": "setup", "revision": "B"}],
                         "resource profile B journal changed before common close")

        self.close_bridge(driver)
        self.assertEqual(self.read_log(workspace_b / "reload.jsonl"), [
            {"event": "setup", "revision": "B"}, {"event": "cleanup", "revision": "B"},
        ], "resource profile B final cleanup mismatch")
        self.assert_process_exited(pid, time.monotonic() + 1)
        self.assert_sources_unchanged(sources)

    def setup_driver(self):
        driver_module = importlib.import_module("test_rpc_correlation")
        driver = driver_module.RpcCorrelationTests("test_promise_and_effect_rpc_responses_remain_correlated")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        runtime = {}
        for name in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST",
                     "OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT", "OPENCODE_TEST_RELOAD_ROOT"):
            value = os.environ.get(name)
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
            runtime[name] = Path(value)
        for name in ("OPENCODE_TEST_PLUGIN_ROOT", "OPENCODE_TEST_EFFECT_ROOT"):
            self.assertTrue(runtime[name].is_dir(), "public SDK dependency root is unavailable: " + name)

        source_root = runtime["OPENCODE_TEST_RELOAD_ROOT"]
        sources = {name: (source_root / name).read_bytes() for name in SOURCE_HASHES}
        for name, content in sources.items():
            self.assertEqual(hashlib.sha256(content).hexdigest(), SOURCE_HASHES[name],
                             "public plugin source SHA-256 mismatch: " + name)
        return driver, sources, runtime

    def prepare_workspaces(self, driver, names):
        result = []
        for name in names:
            workspace = driver.root / name
            workspace.mkdir()
            result.append(workspace)
        return result

    def prepare_packages(self, driver, sources, runtime):
        result = []
        for name, content in (("package-a", sources["A.js"]), ("package-b", sources["B.js"])):
            package = driver.root / name
            self.prepare_package_base(package, runtime)
            (package / "package.json").write_text(
                json.dumps({"name": "fixture-dispose-" + name[-1], "version": "1.0.0", "type": "module"},
                           separators=(",", ":")), encoding="utf-8")
            (package / "server.js").write_bytes(content)
            self.assertEqual((package / "server.js").read_bytes(), content,
                             name + " working copy differs from its public source")
            result.append(package)
        return result

    def prepare_package_base(self, package, runtime):
        package.mkdir()
        (package / "node_modules" / "@opencode").mkdir(parents=True)
        (package / "node_modules" / "@opencode" / "plugin").symlink_to(
            runtime["OPENCODE_TEST_PLUGIN_ROOT"], target_is_directory=True)
        (package / "node_modules" / "effect").symlink_to(
            runtime["OPENCODE_TEST_EFFECT_ROOT"], target_is_directory=True)

    def start_bridge(self, driver, runtime):
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(driver.home),
            "XDG_CONFIG_HOME": str(driver.home / ".config"),
            "XDG_DATA_HOME": str(driver.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(driver.home / ".cache"),
            "TMPDIR": str(driver.tmp),
        }
        driver.process = subprocess.Popen(
            [str(runtime["OPENCODE_RUST_BIN"]), "bridge", "--bun", str(runtime["OPENCODE_BUN"]),
             "--host", str(runtime["OPENCODE_BRIDGE_HOST"])],
            cwd=driver.workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        driver.begin_jsonl()

    def send(self, driver, request, request_id, timeout):
        driver.process.stdin.write((json.dumps(request, separators=(",", ":")) + "\n").encode("utf-8"))
        driver.process.stdin.flush()
        response = driver.response(request_id, timeout)
        self.assertEqual(response.get("id"), request_id, "JSONL response ID mismatch")
        return response

    def open_instance(self, driver, request_id, mode, workspace, package):
        response = self.send(driver, {"id": request_id, "op": "instance.open", "mode": mode,
                                      "directory": str(workspace), "plugins": [str(package)]}, request_id, 60)
        self.assertIs(response.get("ok"), True, "instance.open failed")
        result = response.get("result")
        self.assertTrue(isinstance(result, dict), "instance.open result shape mismatch")
        handle = result.get("instance")
        self.assertTrue(isinstance(handle, str) and handle, "instance handle missing")
        return handle

    def call(self, driver, request_id, handle, rpc_id, method, value):
        response = self.send(driver, {"id": request_id, "op": "rpc.call", "instance": handle,
                                      "rpcID": rpc_id, "method": method, "input": value,
                                      "timeoutMs": 5000}, request_id, 10)
        self.assertIs(response.get("ok"), True, "RPC call failed: " + method)
        self.assertTrue(isinstance(response.get("result"), dict), "RPC result shape mismatch: " + method)
        return response["result"]

    def put_state(self, driver, request_id, handle, key, value):
        response = self.send(driver, {"id": request_id, "op": "rpc.call", "instance": handle,
                                      "rpcID": "opencode.bridge.state", "method": "put",
                                      "input": {"key": key, "value": value}, "timeoutMs": 5000},
                             request_id, 10)
        self.assertIs(response.get("ok"), True, "state.put failed")
        expected = {"revision": 1, "value": value}
        self.assertEqual(response.get("result"), expected, "state.put result mismatch")
        return expected

    def get_state(self, driver, request_id, handle, key):
        response = self.send(driver, {"id": request_id, "op": "rpc.call", "instance": handle,
                                      "rpcID": "opencode.bridge.state", "method": "get",
                                      "input": {"key": key}, "timeoutMs": 5000}, request_id, 10)
        self.assertIs(response.get("ok"), True, "state.get failed")
        result = response.get("result")
        self.assertTrue(isinstance(result, dict), "state.get result shape mismatch")
        return result

    def assert_disposed(self, response, request_id):
        self.assertEqual(response, {"id": request_id, "ok": True, "result": None},
                         "instance.dispose response mismatch")

    def assert_invalid(self, response, code, label):
        self.assertIs(response.get("ok"), False, label + " unexpectedly succeeded")
        self.assertEqual(response.get("error", {}).get("code"), code, label + " error code mismatch")

    def close_bridge(self, driver):
        profiles = sorted(path for path in driver.tmp.glob("opencode-rust-bridge-*")
                          if path.is_dir() and not path.is_symlink())
        self.assertTrue(profiles, "no bridge profile was observed before close")
        child_pids = driver.descendants(driver.process.pid)
        deadline = time.monotonic() + 5
        response = self.send(driver, {"id": "close", "op": "close"}, "close",
                             max(0, deadline - time.monotonic()))
        self.assertEqual(response, {"id": "close", "ok": True, "result": None}, "bridge close mismatch")
        driver.wait_closed(profiles, child_pids, deadline)
        driver.drain_to_eof(deadline)
        self.assertEqual(driver.messages, [], "unexpected or duplicate JSONL responses after close")

    def read_log(self, path):
        self.assertTrue(path.is_file(), "lifecycle log is missing")
        try:
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.fail("lifecycle log was not valid JSONL")

    def assert_process_alive(self, pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            self.fail("resource child exited before dispose")
        except PermissionError:
            self.fail("resource child process identity could not be verified")

    def assert_process_exited(self, pid, deadline):
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            except PermissionError:
                self.fail("resource child process identity could not be verified")
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("resource child remained alive after cleanup")

    def assert_sources_unchanged(self, original):
        source_root = Path(os.environ["OPENCODE_TEST_RELOAD_ROOT"])
        for name, content in original.items():
            path = source_root / name
            self.assertEqual(path.read_bytes(), content, "public plugin source changed: " + name)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), SOURCE_HASHES[name],
                             "public plugin source SHA changed: " + name)


if __name__ == "__main__":
    unittest.main()
