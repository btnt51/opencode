import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "m1c"
RUST_BIN = Path(os.environ.get("OPENCODE_RUST_BIN", ROOT / "target" / "release" / "opencode-rust"))
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun"))
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT / "bridge-host" / "main.ts"))


class Bridge:
    def __init__(self):
        self.process = subprocess.Popen(
            [str(RUST_BIN), "bridge", "--bun", str(BUN), "--host", str(HOST)],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.next_id = 1

    def call(self, op, **fields):
        request_id = self.send(op, **fields)
        return self.read(request_id)

    def send(self, op, **fields):
        request_id = self.next_id
        self.next_id += 1
        request = {"id": request_id, "op": op, **fields}
        self.process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        self.process.stdin.flush()
        return request_id

    def read(self, request_id):
        response = self.read_any()
        self.assert_envelope(request_id, response)
        return response

    def read_any(self):
        line = self.process.stdout.readline()
        if not line:
            raise AssertionError("bridge closed stdout before replying")
        try:
            response = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AssertionError("bridge stdout contained a non-JSON line") from exc
        return response

    @staticmethod
    def assert_envelope(request_id, response):
        if response.get("id") != request_id:
            raise AssertionError("bridge reply id did not match request")
        if response.get("ok") is True:
            if "result" not in response:
                raise AssertionError("successful bridge reply omitted result")
            return
        error = response.get("error")
        if not isinstance(error, dict) or not isinstance(error.get("code"), str):
            raise AssertionError("failed bridge reply omitted public error code")

    def close(self):
        if self.process.poll() is None:
            if not self.process.stdin.closed:
                self.process.stdin.close()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
                raise AssertionError("bridge did not exit within the cleanup limit")
        if not self.process.stdin.closed:
            self.process.stdin.close()
        if not self.process.stdout.closed:
            self.process.stdout.close()
        if not self.process.stderr.closed:
            self.process.stderr.close()


class BridgeM1CTest(unittest.TestCase):
    def setUp(self):
        self.bridge = Bridge()
        self.temp = tempfile.TemporaryDirectory(prefix="m1c-bridge-")
        self.workspace = str(Path(self.temp.name).resolve())
        self.handles = []

    def tearDown(self):
        try:
            self.bridge.close()
        finally:
            self.temp.cleanup()

    def open_instance(self, mode, plugin, directory=None):
        result = self.success(
            "instance.open",
            mode=mode,
            directory=directory or self.workspace,
            plugins=[str((FIXTURES / plugin).resolve())],
        )
        handle = result.get("instance")
        self.assertIsInstance(handle, str)
        self.handles.append(handle)
        return handle

    def success(self, op, **fields):
        response = self.bridge.call(op, **fields)
        self.assertTrue(response.get("ok"), "public bridge operation failed")
        return response["result"]

    def failure(self, code, op, **fields):
        response = self.bridge.call(op, **fields)
        self.assertFalse(response.get("ok"), "public bridge operation unexpectedly succeeded")
        self.assertEqual(response["error"].get("code"), code)
        return response["error"]

    def rpc(self, handle, rpc_id, method, input_value, timeout_ms=5000):
        return self.success(
            "rpc.call",
            instance=handle,
            rpcID=rpc_id,
            method=method,
            input=input_value,
            timeoutMs=timeout_ms,
        )

    def state(self, handle, method, input_value):
        return self.rpc(handle, "opencode.bridge.state", method, input_value)

    def test_promise_and_effect_reentry_is_instance_scoped_and_reload_retains_state(self):
        promise = self.open_instance("promise", "promise.ts")
        effect = self.open_instance("effect", "effect.ts")

        first = self.rpc(promise, "fixture.m1c", "roundtrip", {"key": "a", "value": {"text": "hi"}})
        self.assertEqual(first, {"revision": 1, "value": {"text": "hi"}})
        second = self.rpc(effect, "fixture.m1c.effect", "roundtrip", {"key": "a", "value": {"text": "effect"}})
        self.assertEqual(second, {"revision": 1, "value": {"text": "effect"}})
        again = self.rpc(promise, "fixture.m1c", "roundtrip", {"key": "a", "value": {"text": "again"}})
        self.assertEqual(again, {"revision": 2, "value": {"text": "again"}})

        reloaded = self.success("instance.reload", instance=promise)
        fresh = reloaded.get("instance")
        self.assertIsInstance(fresh, str)
        self.handles.append(fresh)
        self.failure("INVALID_HANDLE", "agents.list", instance=promise)
        after_reload = self.rpc(fresh, "fixture.m1c", "roundtrip", {"key": "a", "value": {"text": "kept"}})
        self.assertEqual(after_reload, {"revision": 3, "value": {"text": "kept"}})

        self.success("instance.dispose", instance=fresh)
        self.handles.remove(fresh)
        self.failure("INVALID_HANDLE", "agents.list", instance=fresh)

    def test_state_revisions_values_and_capacity_limits(self):
        handle = self.open_instance("promise", "promise.ts")
        self.assertEqual(self.state(handle, "get", {"key": "missing"}), {"revision": 0, "value": None})
        self.assertEqual(self.state(handle, "put", {"key": "null", "value": None}), {"revision": 1, "value": None})
        self.assertEqual(self.state(handle, "put", {"key": "other", "value": {"ok": True}}), {"revision": 2, "value": {"ok": True}})
        self.assertEqual(self.state(handle, "get", {"key": "null"}), {"revision": 1, "value": None})
        self.assertEqual(self.state(handle, "put", {"key": "null", "value": {"updated": 1}}), {"revision": 3, "value": {"updated": 1}})

        payload = {"data": "x" * 16400}
        for index in range(62):
            result = self.state(handle, "put", {"key": f"payload-{index}", "value": payload})
            self.assertEqual(result["revision"], index + 4)
        self.assertEqual(self.state(handle, "put", {"key": "null", "value": payload})["revision"], 66)
        self.failure("CALL_FAILED", "rpc.call", instance=handle, rpcID="opencode.bridge.state", method="put", input={"key": "other", "value": payload}, timeoutMs=5000)
        self.assertEqual(self.state(handle, "get", {"key": "other"}), {"revision": 2, "value": {"ok": True}})

        self.assertEqual(self.state(handle, "put", {"key": "payload-0", "value": "small"}), {"revision": 67, "value": "small"})
        self.assertEqual(self.state(handle, "put", {"key": "other", "value": payload}), {"revision": 68, "value": payload})

    def test_state_key_capacity_and_utf8_key_boundary(self):
        handle = self.open_instance("promise", "promise.ts")
        self.assertEqual(self.state(handle, "put", {"key": "🙂" * 32, "value": "at-limit"}), {"revision": 1, "value": "at-limit"})
        self.failure("CALL_FAILED", "rpc.call", instance=handle, rpcID="opencode.bridge.state", method="get", input={"key": "🙂" * 33}, timeoutMs=5000)
        for index in range(63):
            result = self.state(handle, "put", {"key": f"key-{index}", "value": index})
            self.assertEqual(result["revision"], index + 2)
        self.failure("CALL_FAILED", "rpc.call", instance=handle, rpcID="opencode.bridge.state", method="put", input={"key": "sixty-fifth", "value": 65}, timeoutMs=5000)
        self.assertEqual(self.state(handle, "get", {"key": "sixty-fifth"}), {"revision": 0, "value": None})

    def test_reserved_builtin_rpc_id_cannot_be_registered_by_a_plugin(self):
        self.failure(
            "INSTANCE_FAILED",
            "instance.open",
            mode="promise",
            directory=self.workspace,
            plugins=[str((FIXTURES / "collision.ts").resolve())],
        )
        self.failure(
            "INSTANCE_FAILED",
            "instance.open",
            mode="promise",
            directory=self.workspace,
            plugins=[str((FIXTURES / "plugin-id-collision.ts").resolve())],
        )
        self.failure(
            "INSTANCE_FAILED",
            "instance.open",
            mode="effect",
            directory=self.workspace,
            plugins=[str((FIXTURES / "effect-rpc-collision.ts").resolve())],
        )

    def test_declared_builtin_method_errors_are_catchable_by_public_type(self):
        handle = self.open_instance("promise", "errors.ts")
        result = self.rpc(handle, "fixture.m1c.errors", "probe", {"key": "", "value": True})
        self.assertEqual(result, {"errorType": "INVALID_REQUEST"})

    def test_instance_limit_and_explicit_handle_error_precedence(self):
        handles = [self.open_instance("promise", "promise.ts") for _ in range(4)]
        self.failure(
            "LIMIT_EXCEEDED",
            "instance.open",
            mode="promise",
            directory=self.workspace,
            plugins=[str((FIXTURES / "promise.ts").resolve())],
        )
        self.failure("INVALID_HANDLE", "agents.list", instance="unknown-handle")
        self.failure("INVALID_STATE", "agents.list")
        self.failure("INVALID_REQUEST", "stream.cancel", stream="unknown", instance=handles[0])

    def test_reload_waits_for_promise_cleanup_and_effect_finalizers(self):
        promise_dir = Path(self.temp.name) / "promise-cleanup"
        effect_dir = Path(self.temp.name) / "effect-cleanup"
        promise_dir.mkdir()
        effect_dir.mkdir()
        promise = self.open_instance("promise", "cleanup-promise.ts", str(promise_dir))
        effect = self.open_instance("effect", "cleanup-effect.ts", str(effect_dir))

        promise_result = self.success("instance.reload", instance=promise)
        promise_fresh = promise_result.get("instance")
        self.assertIsInstance(promise_fresh, str)
        self.handles.append(promise_fresh)
        self.assertEqual((promise_dir / "cleanup-marker").read_text(), "done")
        self.assertEqual(self.state(promise_fresh, "get", {"key": "cleanup"}), {"revision": 1, "value": True})

        effect_result = self.success("instance.reload", instance=effect)
        effect_fresh = effect_result.get("instance")
        self.assertIsInstance(effect_fresh, str)
        self.handles.append(effect_fresh)
        self.assertEqual((effect_dir / "cleanup-marker").read_text(), "done")
        self.assertEqual(self.state(effect_fresh, "get", {"key": "cleanup"}), {"revision": 1, "value": True})

    def test_pipelined_promise_default_open_rpc_and_close_are_fifo(self):
        directory = Path(self.temp.name) / "legacy-promise"
        directory.mkdir()
        open_id = self.bridge.send(
            "open",
            mode="promise",
            directory=str(directory),
            plugins=[str((FIXTURES / "legacy-promise.ts").resolve())],
        )
        rpc_id = self.bridge.send("rpc.call", rpcID="fixture.m1c.legacy", method="echo", input={"text": "hi"})
        close_id = self.bridge.send("close")

        opened = self.bridge.read(open_id)
        echoed = self.bridge.read(rpc_id)
        closed = self.bridge.read(close_id)
        self.assertEqual(opened.get("ok"), True)
        self.assertEqual(opened["result"], {"mode": "promise"})
        self.assertEqual(echoed.get("ok"), True)
        self.assertEqual(echoed["result"], {"text": "hi"})
        self.assertEqual(closed.get("ok"), True)
        self.assertIsNone(closed["result"])
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)
        self.assertEqual((directory / "cleanup-marker").read_text(), "done")

    def test_effect_default_open_rpc_and_eof_drain_before_exit(self):
        directory = Path(self.temp.name) / "legacy-effect"
        directory.mkdir()
        open_id = self.bridge.send(
            "open",
            mode="effect",
            directory=str(directory),
            plugins=[str((FIXTURES / "legacy-effect.ts").resolve())],
        )
        rpc_id = self.bridge.send("rpc.call", rpcID="fixture.m1c.legacy", method="echo", input={"text": "effect"})

        self.bridge.process.stdin.close()
        opened = self.bridge.read(open_id)
        echoed = self.bridge.read(rpc_id)
        self.assertEqual(opened.get("ok"), True)
        self.assertEqual(opened["result"], {"mode": "effect"})
        self.assertEqual(echoed.get("ok"), True)
        self.assertEqual(echoed["result"], {"text": "effect"})
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)
        self.assertEqual((directory / "cleanup-marker").read_text(), "done")

    def test_reload_cancels_inflight_rpc_before_control_ack_without_late_reply(self):
        handle = self.open_instance("promise", "slow.ts")
        call_id = self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="fixture.m1c.slow",
            method="pause",
            input={},
            timeoutMs=5000,
        )
        started = Path(self.workspace) / "started-marker"
        deadline = time.monotonic() + 3
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(started.exists(), "slow public RPC did not begin")
        reload_id = self.bridge.send("instance.reload", instance=handle)

        replies = [self.bridge.read(call_id), self.bridge.read(reload_id)]
        self.assertEqual([reply["id"] for reply in replies], [call_id, reload_id])
        self.assertEqual(replies[0].get("ok"), False)
        self.assertEqual(replies[0]["error"].get("code"), "CALL_CANCELLED")
        self.assertTrue(replies[1].get("ok"))
        fresh = replies[1]["result"].get("instance")
        self.assertIsInstance(fresh, str)
        self.handles.append(fresh)

        ready, _, _ = select.select([self.bridge.process.stdout], [], [], 0.7)
        self.assertFalse(ready, "cancelled public RPC produced a late reply")

    def test_rpc_deadline_returns_timeout_without_late_reply(self):
        handle = self.open_instance("promise", "slow.ts")
        call_id = self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="fixture.m1c.slow",
            method="pause",
            input={},
            timeoutMs=50,
        )
        reply = self.bridge.read(call_id)
        self.assertFalse(reply.get("ok"))
        self.assertEqual(reply["error"].get("code"), "TIMEOUT")
        ready, _, _ = select.select([self.bridge.process.stdout], [], [], 0.7)
        self.assertFalse(ready, "timed out public RPC produced a late reply")

    def test_unknown_operation_precedes_field_validation(self):
        self.failure("UNKNOWN_OP", "unknown.m1c.operation", instance="unknown-handle", timeoutMs="invalid")

    def test_legacy_queue_overflow_is_fatal_with_null_id(self):
        handle_dir = Path(self.temp.name) / "legacy-overflow"
        handle_dir.mkdir()
        self.success(
            "open",
            mode="promise",
            directory=str(handle_dir),
            plugins=[str((FIXTURES / "legacy-promise.ts").resolve())],
        )
        self.bridge.send("rpc.call", rpcID="fixture.m1c.legacy", method="hold", input={"wait": True})
        started = handle_dir / "started-marker"
        deadline = time.monotonic() + 3
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(started.exists(), "holding public RPC did not begin")

        for _ in range(33):
            self.bridge.send("agents.list")
        overflow = self.bridge.read_any()
        self.assertIsNone(overflow.get("id"))
        self.assertFalse(overflow.get("ok"))
        self.assertEqual(overflow["error"].get("code"), "LIMIT_EXCEEDED")
        self.assertIsInstance(overflow["error"].get("message"), str)
        self.assertTrue(overflow["error"]["message"])
        self.assertNotEqual(self.bridge.process.wait(timeout=5), 0)

    def test_legacy_queue_overflow_counts_while_explicit_rpc_executes(self):
        directory = Path(self.temp.name) / "explicit-occupies-slot"
        directory.mkdir()
        handle = self.open_instance("promise", "legacy-promise.ts", str(directory))
        self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="fixture.m1c.legacy",
            method="hold",
            input={"wait": True},
            timeoutMs=5000,
        )
        started = directory / "started-marker"
        deadline = time.monotonic() + 3
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(started.exists(), "explicit public RPC did not begin")

        for _ in range(33):
            self.bridge.send("agents.list")
        overflow = self.bridge.read_any()
        self.assertIsNone(overflow.get("id"))
        self.assertFalse(overflow.get("ok"))
        self.assertEqual(overflow["error"].get("code"), "LIMIT_EXCEEDED")
        self.assertIsInstance(overflow["error"].get("message"), str)
        self.assertTrue(overflow["error"]["message"])
        self.assertNotEqual(self.bridge.process.wait(timeout=5), 0)

    def test_uncooperative_rpc_is_cancelled_and_host_exits_within_cleanup_deadline(self):
        self.assert_uncooperative_shutdown("uncooperative-rpc.ts", "fixture.m1c.uncooperative.rpc")

    def test_uncooperative_cleanup_is_bounded_after_rpc_cancellation(self):
        self.assert_uncooperative_shutdown("uncooperative-cleanup.ts", "fixture.m1c.uncooperative.cleanup")

    def test_busy_handle_validation_precedence(self):
        handle = self.open_instance("promise", "slow.ts")
        call_id = self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="fixture.m1c.slow",
            method="pause",
            input={},
            timeoutMs=5000,
        )
        started = Path(self.workspace) / "started-marker"
        deadline = time.monotonic() + 3
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(started.exists(), "slow public RPC did not begin")

        busy_id = self.bridge.send("agents.list", instance=handle)
        malformed_id = self.bridge.send("rpc.call", instance=handle, rpcID="", method="pause", input={})
        unknown_id = self.bridge.send("agents.list", instance="unknown-handle")
        expected = {busy_id: "RESOURCE_BUSY", malformed_id: "INVALID_REQUEST", unknown_id: "INVALID_HANDLE"}
        observed = {}
        while len(observed) < len(expected):
            response = self.bridge.read_any()
            observed[response.get("id")] = response.get("error", {}).get("code")
        self.assertEqual(observed, expected)
        completed = self.bridge.read(call_id)
        self.assertTrue(completed.get("ok"))
        self.assertEqual(completed["result"], {"done": True})

    def test_failed_reload_invalidates_only_its_instance(self):
        failed_dir = Path(self.temp.name) / "reload-fails"
        live_dir = Path(self.temp.name) / "reload-survives"
        failed_dir.mkdir()
        live_dir.mkdir()
        failed = self.open_instance("promise", "reload-fails.ts", str(failed_dir))
        live = self.open_instance("promise", "reload-fails.ts", str(live_dir))
        (failed_dir / "fail-next-setup").write_text("fail")

        self.failure("INSTANCE_FAILED", "instance.reload", instance=failed)
        self.failure("INVALID_HANDLE", "agents.list", instance=failed)
        self.assertEqual(
            self.rpc(live, "fixture.m1c.reload.fail", "echo", {"still": "available"}),
            {"still": "available"},
        )

    def test_dispose_and_reload_cleanup_finish_before_close(self):
        promise_dir = Path(self.temp.name) / "dispose-before-close"
        effect_dir = Path(self.temp.name) / "reload-before-close"
        promise_dir.mkdir()
        effect_dir.mkdir()
        promise = self.open_instance("promise", "cleanup-promise.ts", str(promise_dir))
        effect = self.open_instance("effect", "cleanup-effect.ts", str(effect_dir))

        dispose_id = self.bridge.send("instance.dispose", instance=promise)
        reload_id = self.bridge.send("instance.reload", instance=effect)
        close_id = self.bridge.send("close")
        expected = {dispose_id, reload_id, close_id}
        responses = {}
        while len(responses) < len(expected):
            response = self.bridge.read_any()
            self.assertIn(response.get("id"), expected)
            responses[response["id"]] = response
        self.assertTrue(responses[dispose_id].get("ok"))
        self.assertTrue(responses[reload_id].get("ok"))
        self.assertTrue(responses[close_id].get("ok"))
        self.assertEqual((promise_dir / "cleanup-marker").read_text(), "done")
        self.assertEqual((effect_dir / "cleanup-marker").read_text(), "done")
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)

    def test_reload_cleanup_finishes_before_eof_exit(self):
        directory = Path(self.temp.name) / "reload-before-eof"
        directory.mkdir()
        handle = self.open_instance("effect", "cleanup-effect.ts", str(directory))
        reload_id = self.bridge.send("instance.reload", instance=handle)
        self.bridge.process.stdin.close()
        response = self.bridge.read(reload_id)
        self.assertTrue(response.get("ok"))
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)
        self.assertEqual((directory / "cleanup-marker").read_text(), "done")

    def test_effect_construction_deadline_runs_cleanup_and_prevents_late_activation(self):
        healthy = self.open_instance("promise", "promise.ts")
        slow_dir = Path(self.temp.name) / "slow-construction"
        slow_dir.mkdir()
        started_at = time.monotonic()
        self.failure(
            "INSTANCE_FAILED",
            "instance.open",
            mode="effect",
            directory=str(slow_dir),
            plugins=[str((FIXTURES / "slow-construction.ts").resolve())],
        )
        elapsed = time.monotonic() - started_at
        self.assertGreaterEqual(elapsed, 55)
        self.assertLessEqual(elapsed, 70)
        self.assertEqual((slow_dir / "constructor-cleanup").read_text(), "done")

        self.assertEqual(
            self.rpc(healthy, "fixture.m1c", "roundtrip", {"key": "healthy", "value": True}),
            {"revision": 1, "value": True},
        )
        for _ in range(3):
            self.open_instance("promise", "promise.ts")
        self.failure(
            "LIMIT_EXCEEDED",
            "instance.open",
            mode="promise",
            directory=self.workspace,
            plugins=[str((FIXTURES / "promise.ts").resolve())],
        )

        remaining = max(0, 72 - elapsed)
        time.sleep(remaining)
        self.assertFalse((slow_dir / "late-activation").exists())

    def assert_uncooperative_shutdown(self, plugin, rpc_id):
        directory = Path(self.temp.name) / plugin.removesuffix(".ts")
        directory.mkdir()
        handle = self.open_instance("promise", plugin, str(directory))
        call_id = self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID=rpc_id,
            method="pause",
            input={},
            timeoutMs=5000,
        )
        rpc_started = directory / "rpc-started"
        deadline = time.monotonic() + 3
        while not rpc_started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(rpc_started.exists(), "public RPC did not begin")

        self.bridge.send("instance.dispose", instance=handle)
        cancelled = self.bridge.read(call_id)
        self.assertFalse(cancelled.get("ok"))
        self.assertEqual(cancelled["error"].get("code"), "CALL_CANCELLED")

        cleanup_started = directory / "cleanup-started"
        deadline = time.monotonic() + 3
        while not cleanup_started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(cleanup_started.exists(), "public cleanup did not begin")
        started_at = time.monotonic()
        exit_code = self.bridge.process.wait(timeout=5)
        elapsed = time.monotonic() - started_at
        self.assertLessEqual(elapsed, 5)
        self.assertNotEqual(exit_code, 0)
        extra = self.bridge.process.stdout.read()
        for line in extra.splitlines():
            response = json.loads(line)
            self.assertNotEqual(response.get("id"), call_id, "cancelled RPC received a duplicate reply")

