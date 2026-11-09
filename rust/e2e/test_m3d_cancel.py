"""Black-box JSONL qualification for M3D cancellation semantics."""

import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "m3d"
BIN = os.environ.get("OPENCODE_RUST_BIN")
BUN = os.environ.get("OPENCODE_BUN")
HOST = os.environ.get("OPENCODE_BRIDGE_HOST")
WAIT = 8.0


class Bridge:
    def __init__(self, directory, fixture=None):
        self.directory = Path(directory)
        self.fixture_directories = {self.directory}
        self.process = subprocess.Popen(
            [BIN, "bridge", "--bun", BUN, "--host", HOST],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self.replies = queue.Queue()
        self.raw = []
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.next_id = 1
        self.instance = None
        if fixture:
            try:
                plugin = self._fixture(fixture)
                request_id = self.request("instance.open", mode="effect", directory=str(self.directory), plugins=[str(plugin)])
                reply = self.receive(timeout=75)
                if reply.get("id") != request_id or not reply.get("ok"):
                    raise AssertionError("instance.open did not succeed")
                self.instance = reply["result"]["instance"]
            except Exception:
                self.close()
                raise

    def _fixture(self, name, directory=None):
        directory = Path(directory or self.directory)
        self.fixture_directories.add(directory)
        source = (FIXTURES / name / "plugin.ts").read_text()
        source = source.replace("__CANCEL_FIXTURE_DIRECTORY__", str(directory))
        path = directory / "plugin.ts"
        path.write_text(source)
        modules = directory / "node_modules"
        modules.mkdir(exist_ok=True)
        plugin_target = ROOT / "packages" / "plugin"
        effect_target = ROOT / "packages" / "plugin" / "node_modules" / "effect"
        if not plugin_target.is_dir() or not effect_target.is_dir():
            raise AssertionError("public plugin/effect package targets are unavailable")
        scoped = modules / "@opencode"
        scoped.mkdir(exist_ok=True)
        (scoped / "plugin").symlink_to(plugin_target, target_is_directory=True)
        (modules / "effect").symlink_to(effect_target, target_is_directory=True)
        return path

    def _read(self):
        for line in self.process.stdout:
            self.raw.append(line.rstrip("\n"))
            try:
                self.replies.put(json.loads(line))
            except json.JSONDecodeError:
                self.replies.put({"_malformed": True})

    def send(self, message):
        self.process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
        self.process.stdin.flush()

    def request(self, op, **fields):
        request_id = self.next_id
        self.next_id += 1
        self.send({"id": request_id, "op": op, **fields})
        return request_id

    def receive(self, timeout=WAIT):
        return self.replies.get(timeout=timeout)

    def markers(self):
        path = self.directory / "markers.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def wait_marker(self, kind, timeout=WAIT, count=1):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if sum(item.get("kind") == kind for item in self.markers()) >= count:
                return
            time.sleep(0.01)
        self.fail(f"marker not observed: {kind}")

    @staticmethod
    def fail(message):
        raise AssertionError(message)

    def close(self):
        for directory in self.fixture_directories:
            for gate in ("work-release", "cleanup-release", "ordinary-release"):
                (directory / gate).touch(exist_ok=True)
        if self.process.poll() is None:
            try:
                self.process.stdin.close()
                self.process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                self.process.kill()
                self.process.wait(timeout=5)
        self.reader.join(timeout=5)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream and not stream.closed:
                stream.close()


class CancellationQualification(unittest.TestCase):
    def setUp(self):
        if not BIN or not BUN or not HOST:
            self.skipTest("coordinator runtime paths are not configured")
        self.temp = tempfile.TemporaryDirectory(prefix="m3d-cancel-")
        self.directory = Path(self.temp.name)
        self.bridge = None

    def tearDown(self):
        if self.bridge:
            self.bridge.close()
        self.temp.cleanup()

    def open_effect(self):
        self.bridge = Bridge(self.directory, "cancel-effect")
        return self.bridge

    def retry(self, bridge):
        return bridge.request(
            "session.retry",
            instance=bridge.instance,
            event={
                "sessionID": "cancel-session",
                "agent": "m2a",
                "model": {"id": "cancel-model", "providerID": "native"},
                "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"},
                "attempt": 2,
                "decision": {"retry": False},
            },
        )

    def test_cancel01_invalid_controls_do_not_cancel_held_retry(self):
        b = self.open_effect()
        malformed = ["{", "null", "[]", '{"op":"session.retry.cancel","requestID":null}']
        for frame in malformed:
            b.process.stdin.write(frame + "\n")
            b.process.stdin.flush()
            reply = b.receive()
            self.assertIsNone(reply.get("id"))
            self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        b.send({"id": "missing-request", "op": "session.retry.cancel"})
        missing = b.receive()
        self.assertEqual(missing["id"], "missing-request")
        self.assertEqual(missing["error"]["code"], "INVALID_REQUEST")
        for index, value in enumerate((None, True, 1.5, 2**60, {})):
            b.send({"id": value, "op": "session.retry.cancel", "requestID": "absent"})
            malformed_id = b.receive()
            self.assertIsNone(malformed_id.get("id"))
            self.assertEqual(malformed_id["error"]["code"], "INVALID_REQUEST")
        target = 17
        b.send({"id": target, "op": "session.retry", "instance": b.instance, "event": {"sessionID": "cancel-session", "agent": "m2a", "model": {"id": "cancel-model", "providerID": "native"}, "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"}, "attempt": 2, "decision": {"retry": False}}})
        b.wait_marker("work-entered")
        invalid = [True, 1.5, 2**60, {}, None]
        for index, value in enumerate(invalid):
            b.send({"id": f"bad-control-{index}", "op": "session.retry.cancel", "requestID": value})
            reply = b.receive()
            self.assertEqual(reply.get("id"), f"bad-control-{index}")
            self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        b.send({"id": target, "op": "session.retry.cancel", "requestID": target})
        self.assertEqual(b.receive()["error"]["code"], "INVALID_REQUEST")
        b.send({"id": 9007199254740991, "op": "session.retry.cancel", "requestID": "missing"})
        self.assertEqual(b.receive(), {"id": 9007199254740991, "ok": True, "result": {"cancelled": False}})
        b.send({"id": "string-target", "op": "session.retry.cancel", "requestID": str(target)})
        self.assertEqual(b.receive(), {"id": "string-target", "ok": True, "result": {"cancelled": False}})
        b.send({"id": "", "op": "session.retry.cancel", "requestID": "different"})
        self.assertEqual(b.receive(), {"id": "", "ok": True, "result": {"cancelled": False}})
        b.send({"id": 42, "op": "session.retry.cancel", "requestID": 43, "extra": True})
        self.assertEqual(b.receive(), {"id": 42, "ok": True, "result": {"cancelled": False}})
        (self.directory / "work-release").touch()
        (self.directory / "cleanup-release").touch()
        self.assertEqual(b.receive()["result"]["decision"], {"retry": False})
        (self.directory / "work-release").unlink(missing_ok=True)
        (self.directory / "cleanup-release").unlink(missing_ok=True)
        b.send({"id": "", "op": "session.retry", "instance": b.instance, "event": {"sessionID": "empty-id", "agent": "m2a", "model": {"id": "cancel-model", "providerID": "native"}, "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"}, "attempt": 2, "decision": {"retry": False}}})
        b.wait_marker("work-entered", count=2)
        b.send({"id": "", "op": "session.retry.cancel", "requestID": ""})
        equal_empty = b.receive()
        self.assertEqual(equal_empty["id"], "")
        self.assertEqual(equal_empty["error"]["code"], "INVALID_REQUEST")
        (self.directory / "work-release").touch()
        (self.directory / "cleanup-release").touch()
        self.assertEqual(b.receive(), {"id": "", "ok": True, "result": {"decision": {"retry": False}}})

    def test_cancel02_unknown_completed_and_nonretry_targets(self):
        b = Bridge(self.directory)
        self.bridge = b
        for target in ("absent", 8001):
            request = b.request("session.retry.cancel", requestID=target)
            self.assertEqual(b.receive(), {"id": request, "ok": True, "result": {"cancelled": False}})
        plugin = b._fixture("cancel-effect")
        opened_id = b.request("instance.open", mode="effect", directory=str(self.directory), plugins=[str(plugin)])
        opened = b.receive(timeout=75)
        self.assertEqual(opened["id"], opened_id)
        self.assertTrue(opened["ok"])
        b.instance = opened["result"]["instance"]
        completed_retry = self.retry(b)
        b.wait_marker("work-entered")
        (self.directory / "work-release").touch()
        (self.directory / "cleanup-release").touch()
        retry_reply = b.receive()
        self.assertEqual(retry_reply["id"], completed_retry)
        for control_id in ("after-retry", "after-retry-again"):
            b.send({"id": control_id, "op": "session.retry.cancel", "requestID": completed_retry})
            self.assertEqual(b.receive(), {"id": control_id, "ok": True, "result": {"cancelled": False}})
        self.assertEqual(len([raw for raw in b.raw if f'"id":{completed_retry}' in raw]), 1)
        b.send({"id": 8002, "op": "agents.list", "instance": b.instance})
        completed = b.receive()
        b.send({"id": 8003, "op": "session.retry.cancel", "requestID": 8002})
        self.assertEqual(b.receive()["result"], {"cancelled": False})
        self.assertEqual(completed["id"], 8002)
        self.assertEqual(len([raw for raw in b.raw if '"id":8002' in raw]), 1)
        held = b.request("rpc.call", instance=b.instance, rpcID="fixture.m3d.cancel.effect", method="hold", input={})
        b.wait_marker("ordinary-entered", timeout=75)
        b.send({"id": "cancel-nonretry", "op": "session.retry.cancel", "requestID": held})
        self.assertEqual(b.receive(), {"id": "cancel-nonretry", "ok": True, "result": {"cancelled": False}})
        (self.directory / "ordinary-release").touch()
        self.assertEqual(b.receive(), {"id": held, "ok": True, "result": {"done": True}})

    def test_cancel03_effect_cleanup_precedes_original_and_ack(self):
        b = self.open_effect()
        target = self.retry(b)
        b.wait_marker("work-entered")
        b.send({"id": "cancel-1", "op": "session.retry.cancel", "requestID": target})
        b.wait_marker("finalizer-entered")
        with self.assertRaises(queue.Empty):
            b.replies.get(timeout=0.15)
        (self.directory / "cleanup-release").touch()
        self.assertEqual(b.receive(), {"id": target, "ok": False, "error": {"code": "CALL_FAILED", "message": "RPC call failed"}})
        self.assertEqual(b.receive(), {"id": "cancel-1", "ok": True, "result": {"cancelled": True}})
        self.assertTrue(any(item["kind"] == "cleanup-complete" for item in b.markers()))

    def test_cancel04_multiple_controls_are_ordered_and_idempotent(self):
        b = self.open_effect()
        target = self.retry(b)
        b.wait_marker("work-entered")
        b.send({"id": "cancel-a", "op": "session.retry.cancel", "requestID": target})
        b.wait_marker("finalizer-entered")
        b.send({"id": "cancel-b", "op": "session.retry.cancel", "requestID": target})
        b.send({"id": "cancel-c", "op": "session.retry.cancel", "requestID": target})
        with self.assertRaises(queue.Empty):
            b.replies.get(timeout=0.15)
        (self.directory / "cleanup-release").touch()
        received = [b.receive() for _ in range(4)]
        self.assertEqual([item["id"] for item in received], [target, "cancel-a", "cancel-b", "cancel-c"])
        self.assertEqual([item["result"]["cancelled"] for item in received[1:]], [True, False, False])
        b.send({"id": "cancel-after-terminal", "op": "session.retry.cancel", "requestID": target})
        self.assertEqual(b.receive(), {"id": "cancel-after-terminal", "ok": True, "result": {"cancelled": False}})
        with self.assertRaises(queue.Empty):
            b.replies.get(timeout=0.15)
        self.assertEqual(sum(f'"id":"cancel-a"' in raw for raw in b.raw), 1)

    def test_cancel05_controls_responsive_while_ordinary_operation_is_busy(self):
        b = self.open_effect()
        ordinary = b.request("rpc.call", instance=b.instance, rpcID="fixture.m3d.cancel.effect", method="hold", input={})
        b.wait_marker("ordinary-entered")
        b.send({"id": "unmatched-during-ordinary", "op": "session.retry.cancel", "requestID": "no-such-request"})
        self.assertEqual(b.receive(), {"id": "unmatched-during-ordinary", "ok": True, "result": {"cancelled": False}})
        b.send({"id": "invalid-during-ordinary", "op": "session.retry.cancel", "requestID": False})
        invalid = b.receive()
        self.assertEqual(invalid["id"], "invalid-during-ordinary")
        self.assertEqual(invalid["error"]["code"], "INVALID_REQUEST")
        self.assertFalse(any(item.get("kind") == "ordinary-complete" for item in b.markers()))
        (self.directory / "ordinary-release").touch()
        self.assertEqual(b.receive()["id"], ordinary)
        retry = self.retry(b)
        b.wait_marker("work-entered")
        b.send({"id": "cancel-busy", "op": "session.retry.cancel", "requestID": retry})
        b.wait_marker("finalizer-entered")
        b.send({"id": 9001, "op": "agents.list", "instance": b.instance})
        busy = b.receive()
        self.assertEqual(busy["id"], 9001)
        self.assertEqual(busy["error"]["code"], "RESOURCE_BUSY")
        (self.directory / "cleanup-release").touch()
        self.assertEqual(b.receive()["id"], retry)
        self.assertEqual(b.receive()["id"], "cancel-busy")
        available = b.request("agents.list", instance=b.instance)
        self.assertEqual(b.receive()["id"], available)

    def test_cancel06_instance_remains_usable_after_cancellation(self):
        b = self.open_effect()
        target = self.retry(b)
        b.wait_marker("work-entered")
        b.send({"id": "cancel-use", "op": "session.retry.cancel", "requestID": target})
        b.wait_marker("finalizer-entered")
        (self.directory / "cleanup-release").touch()
        b.receive()
        b.receive()
        (self.directory / "work-release").touch()
        reused = b.request("session.retry", instance=b.instance, event={"sessionID": "cancel-session-reuse", "agent": "m2a", "model": {"id": "cancel-model", "providerID": "native"}, "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"}, "attempt": 2, "decision": {"retry": False}})
        self.assertEqual(b.receive(), {"id": reused, "ok": True, "result": {"decision": {"retry": False}}})
        self.assertTrue(any(item.get("sessionID") == "cancel-session-reuse" for item in b.markers()))
        unrelated = b.request("agents.list", instance=b.instance)
        self.assertEqual(b.receive()["id"], unrelated)
        second_dir = self.directory / "second"
        second_dir.mkdir()
        second_plugin = b._fixture("cancel-effect", second_dir)
        open_second = b.request("instance.open", mode="effect", directory=str(second_dir), plugins=[str(second_plugin)])
        second_open = b.receive(timeout=75)
        self.assertEqual(second_open["id"], open_second)
        self.assertTrue(second_open["ok"])
        second = second_open["result"]["instance"]
        second_rpc = b.request("rpc.call", instance=second, rpcID="fixture.m3d.cancel.effect", method="hold", input={})
        deadline = time.monotonic() + WAIT
        while time.monotonic() < deadline and (not (second_dir / "markers.jsonl").exists() or "ordinary-entered" not in (second_dir / "markers.jsonl").read_text()):
            time.sleep(0.01)
        self.assertTrue((second_dir / "markers.jsonl").exists())
        busy_id = b.request("rpc.call", instance=second, rpcID="fixture.m3d.cancel.effect", method="hold", input={})
        busy = b.receive()
        self.assertEqual(busy["id"], busy_id)
        self.assertEqual(busy["error"]["code"], "RESOURCE_BUSY")
        b.send({"id": "cancel-unmatched-other", "op": "session.retry.cancel", "requestID": "unknown-other"})
        self.assertEqual(b.receive(), {"id": "cancel-unmatched-other", "ok": True, "result": {"cancelled": False}})
        b.send({"id": "cancel-invalid-other", "op": "session.retry.cancel", "requestID": False})
        invalid = b.receive()
        self.assertEqual(invalid["id"], "cancel-invalid-other")
        self.assertEqual(invalid["error"]["code"], "INVALID_REQUEST")
        self.assertFalse(any(item.get("kind") == "ordinary-complete" for item in [json.loads(line) for line in (second_dir / "markers.jsonl").read_text().splitlines()]))
        (second_dir / "ordinary-release").touch()
        self.assertEqual(b.receive(), {"id": second_rpc, "ok": True, "result": {"done": True}})
        same_rpc = b.request("rpc.call", instance=b.instance, rpcID="fixture.m3d.cancel.effect", method="hold", input={})
        b.wait_marker("ordinary-entered")
        (self.directory / "ordinary-release").touch()
        self.assertEqual(b.receive(), {"id": same_rpc, "ok": True, "result": {"done": True}})

    def test_cancel06_legacy_fifo_and_promise_cooperative_cleanup(self):
        b = Bridge(self.directory)
        self.bridge = b
        effect_plugin = b._fixture("cancel-effect")
        b.send({"id": 1, "op": "open", "mode": "effect", "directory": str(self.directory), "plugins": [str(effect_plugin)]})
        b.send({"id": 2, "op": "rpc.call", "rpcID": "fixture.m3d.cancel.effect", "method": "hold", "input": {}})
        b.send({"id": 3, "op": "close"})
        b.wait_marker("ordinary-entered", timeout=75)
        (self.directory / "ordinary-release").touch()
        fifo = [b.receive() for _ in range(3)]
        self.assertEqual([item["id"] for item in fifo], [1, 2, 3])
        self.assertTrue(fifo[0]["ok"])
        self.assertTrue(fifo[1]["ok"])
        self.assertEqual(fifo[1]["result"], {"done": True})
        self.assertEqual(fifo[2], {"id": 3, "ok": True, "result": None})
        self.assertEqual(b.process.wait(timeout=5), 0)

    def test_cancel06_promise_cancellation_waits_for_cooperative_cleanup(self):
        b = Bridge(self.directory)
        self.bridge = b
        promise_dir = self.directory / "promise"
        promise_dir.mkdir()
        promise_plugin = b._fixture("cancel-promise", promise_dir)
        opener = b.request("instance.open", mode="promise", directory=str(promise_dir), plugins=[str(promise_plugin)])
        opened = b.receive(timeout=75)
        self.assertEqual(opened["id"], opener)
        instance = opened["result"]["instance"]
        target = b.request("session.retry", instance=instance, event={"sessionID": "promise-session", "agent": "m2a", "model": {"id": "cancel-model", "providerID": "native"}, "error": {"type": "provider.invalid-output", "message": "PROVIDER_PROTOCOL"}, "attempt": 2, "decision": {"retry": False}})
        deadline = time.monotonic() + WAIT
        entered = False
        while time.monotonic() < deadline:
            marker = promise_dir / "markers.jsonl"
            if marker.exists() and "work-entered" in marker.read_text():
                entered = True
                break
            time.sleep(0.01)
        self.assertTrue(entered)
        b.send({"id": "cancel-promise", "op": "session.retry.cancel", "requestID": target})
        with self.assertRaises(queue.Empty):
            b.replies.get(timeout=0.15)
        (promise_dir / "work-release").touch()
        deadline = time.monotonic() + WAIT
        cleanup_entered = False
        while time.monotonic() < deadline:
            marker = promise_dir / "markers.jsonl"
            if marker.exists() and "cleanup-entered" in marker.read_text():
                cleanup_entered = True
                break
            time.sleep(0.01)
        self.assertTrue(cleanup_entered)
        with self.assertRaises(queue.Empty):
            b.replies.get(timeout=0.15)
        (promise_dir / "cleanup-release").touch()
        self.assertEqual(b.receive(), {"id": target, "ok": False, "error": {"code": "CALL_FAILED", "message": "RPC call failed"}})
        self.assertEqual(b.receive(), {"id": "cancel-promise", "ok": True, "result": {"cancelled": True}})
        self.assertTrue(any(item.get("kind") == "cleanup-complete" for item in [json.loads(line) for line in (promise_dir / "markers.jsonl").read_text().splitlines()]))
        ping = b.request("rpc.call", instance=instance, rpcID="fixture.m3d.cancel.promise", method="ping", input={})
        self.assertEqual(b.receive(), {"id": ping, "ok": True, "result": {"ok": True}})

    def test_cancel07_teardown_releases_every_fixture_gate(self):
        b = self.open_effect()
        self.retry(b)
        b.wait_marker("work-entered")
        self.assertFalse((self.directory / "work-release").exists())


if __name__ == "__main__":
    unittest.main()
