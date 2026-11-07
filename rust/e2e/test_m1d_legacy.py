"""Black-box qualification of the documented legacy plugin bridge contract."""

import json
import os
import select
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "m1d"
BIN = os.environ.get("OPENCODE_RUST_BIN", str(ROOT / "target/release/opencode-rust"))
BUN = os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")
HOST = os.environ.get("OPENCODE_BRIDGE_HOST", str(ROOT / "bridge-host/main.ts"))


class Bridge:
    def __init__(self, directory):
        self.process = subprocess.Popen(
            [BIN, "bridge", "--bun", BUN, "--host", HOST],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self.next_id = 1
        self.directory = directory
        self.pending = {}

    def send(self, operation, **fields):
        request_id = self.next_id
        self.next_id += 1
        self.process.stdin.write(json.dumps({"id": request_id, "op": operation, **fields}) + "\n")
        self.process.stdin.flush()
        if request_id in self.pending:
            return self.pending.pop(request_id)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self.process.stdout], [], [], 0.1)
            if ready:
                line = self.process.stdout.readline()
                if not line:
                    raise AssertionError("bridge exited before the requested public reply")
                reply = json.loads(line)
                if reply.get("id") == request_id:
                    return reply
                self.pending[reply.get("id")] = reply
        raise AssertionError("timed out waiting for the public bridge reply")

    def close(self):
        if self.process.poll() is None:
            try:
                self.send("close")
            except (AssertionError, BrokenPipeError, OSError):
                pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)
        if self.process.stdin:
            self.process.stdin.close()
        if self.process.stdout:
            self.process.stdout.close()
        if self.process.stderr:
            self.process.stderr.close()


class LegacyBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m1d-legacy-")
        self.directory = Path(self.temp.name).resolve()
        self.bridge = Bridge(self.directory)

    def tearDown(self):
        self.bridge.close()
        self.temp.cleanup()

    def open(self, fixture="legacy.ts"):
        return self.bridge.send(
            "instance.open",
            mode="legacy",
            directory=str(self.directory),
            plugins=[str(FIXTURES / fixture)],
        )

    def open_plugins(self, plugins):
        return self.bridge.send(
            "instance.open",
            mode="legacy",
            directory=str(self.directory),
            plugins=[str(FIXTURES / fixture) for fixture in plugins],
        )

    def rpc(self, handle, method, payload):
        return self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="opencode.bridge.legacyTools",
            method=method,
            input=payload,
        )

    def test_list_execute_reload_and_awaited_dispose(self):
        opened = self.open()
        self.assertTrue(opened["ok"])
        handle = opened["result"]["instance"]
        listed = self.rpc(handle, "list", {})
        self.assertEqual(listed["result"], [{"name": "echo", "description": "Legacy echo"}])
        executed = self.rpc(
            handle,
            "execute",
            {
                "name": "echo",
                "args": {"text": "hello"},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "c"},
            },
        )
        self.assertTrue(executed["ok"])
        self.assertEqual(executed["result"]["metadata"], {})
        value = json.loads(executed["result"]["content"])
        self.assertEqual(value, {
            "text": "hello",
            "directory": str(self.directory),
            "worktree": str(self.directory),
            "contextDirectory": str(self.directory),
            "contextWorktree": str(self.directory),
            "sessionID": "s",
            "messageID": "m",
            "agent": "a",
            "aborted": False,
            "options": {},
        })
        reloaded = self.bridge.send("instance.reload", instance=handle)
        self.assertTrue((self.directory / "legacy-disposed").is_file())
        fresh = reloaded["result"]["instance"]
        self.assertNotEqual(fresh, handle)
        self.assertEqual(self.rpc(fresh, "list", {})["result"], [
            {"name": "echo", "description": "Legacy echo"}
        ])
        stale = self.rpc(handle, "list", {})
        self.assertFalse(stale["ok"])
        self.assertEqual(stale["error"]["code"], "INVALID_HANDLE")
        self.assertTrue((self.directory / "legacy-disposed").is_file())
        (self.directory / "legacy-disposed").unlink()
        self.assertFalse((self.directory / "legacy-disposed").exists())
        disposed = self.bridge.send("instance.dispose", instance=fresh)
        self.assertTrue(disposed["ok"])
        self.assertTrue((self.directory / "legacy-disposed").is_file())


    def test_root_import_sorted_tools_defaults_and_structured_output(self):
        opened = self.open("tools.ts")
        self.assertTrue(opened["ok"])
        handle = opened["result"]["instance"]
        listed = self.rpc(handle, "list", {})
        self.assertEqual(listed["result"], [
            {"name": "alpha", "description": "Structured tool"},
            {"name": "zebra", "description": "Zebra tool"},
        ])
        structured = self.rpc(handle, "execute", {
            "name": "alpha",
            "args": {"value": "visible"},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "c"},
        })
        self.assertEqual(structured["result"], {
            "content": "visible", "metadata": {"source": "fixture", "title": "fixture title"}
        })
        defaults = self.rpc(handle, "execute", {
            "name": "zebra",
            "args": {"unknown": "stripped"},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "d"},
        })
        self.assertEqual(json.loads(defaults["result"]["content"]), {"count": 7, "text": "default"})
        invalid_type = self.rpc(handle, "execute", {
            "name": "zebra",
            "args": {"count": "wrong"},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "e"},
        })
        self.assertFalse(invalid_type["ok"])
        self.assertEqual(invalid_type["error"]["code"], "CALL_FAILED")

    def test_unsupported_hook_fails_only_its_activation(self):
        healthy = self.open()
        self.assertTrue(healthy["ok"])
        failed = self.bridge.send(
            "instance.open",
            mode="legacy",
            directory=str(self.directory),
            plugins=[str(FIXTURES / "unsupported-hook.ts")],
        )
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "INSTANCE_FAILED")
        self.assertTrue(self.rpc(healthy["result"]["instance"], "list", {})["ok"])

    def test_metadata_updates_and_final_result_precedence(self):
        opened = self.open("hooks.ts")
        handle = opened["result"]["instance"]
        result = self.rpc(handle, "execute", {
            "name": "metadata",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "meta"},
        })
        self.assertEqual(result["result"], {
            "content": "ok",
            "metadata": {"a": 1, "b": 2, "c": 3, "shared": "final", "title": "final-title"},
        })

    def test_string_result_retains_metadata_updates(self):
        opened = self.open("hooks.ts")
        result = self.rpc(opened["result"]["instance"], "execute", {
            "name": "stringMetadata",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "string-meta"},
        })
        self.assertEqual(result["result"], {
            "content": "plain result",
            "metadata": {"retained": True, "shared": "update", "title": "string-title"},
        })

    def test_errors_are_public_and_sanitized(self):
        opened = self.open("hooks.ts")
        handle = opened["result"]["instance"]
        context = {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "error"}
        thrown = self.rpc(handle, "execute", {"name": "explode", "args": {}, "context": context})
        self.assertFalse(thrown["ok"])
        self.assertEqual(thrown["error"]["code"], "CALL_FAILED")
        self.assertTrue(thrown["error"]["message"])
        self.assertNotIn("PRIVATE_SENTINEL_M1D", thrown["error"]["message"])
        permission = self.rpc(handle, "execute", {"name": "ask", "args": {}, "context": context})
        self.assertFalse(permission["ok"])
        self.assertEqual(permission["error"]["code"], "CALL_FAILED")
        invalid = self.rpc(handle, "execute", {
            "name": "explode", "args": {},
            "context": {"sessionID": "", "messageID": "m", "agent": "a", "callID": "bad"},
        })
        self.assertFalse(invalid["ok"])
        self.assertEqual(invalid["error"]["code"], "CALL_FAILED")

    def test_timeout_aborts_cooperative_tool_without_late_reply(self):
        opened = self.open("hooks.ts")
        handle = opened["result"]["instance"]
        request_id = self.bridge.next_id
        self.bridge.next_id += 1
        self.bridge.process.stdin.write(json.dumps({
            "id": request_id,
            "op": "rpc.call",
            "instance": handle,
            "rpcID": "opencode.bridge.legacyTools",
            "method": "execute",
            "timeoutMs": 250,
            "input": {
                "name": "wait",
                "args": {"delay": 10000},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "wait"},
            },
        }) + "\n")
        self.bridge.process.stdin.flush()
        deadline = time.monotonic() + 60
        while not (self.directory / "legacy-execute-started").is_file() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.directory / "legacy-execute-started").is_file())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            ready, _, _ = select.select([self.bridge.process.stdout], [], [], 0.1)
            if ready:
                reply = json.loads(self.bridge.process.stdout.readline())
                break
        else:
            self.fail("timed out waiting for timeout reply")
        self.assertEqual(reply.get("id"), request_id)
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "TIMEOUT")
        deadline = time.monotonic() + 5
        while not (self.directory / "legacy-aborted").is_file() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.directory / "legacy-aborted").is_file())
        self.assertTrue(self.rpc(handle, "list", {})["ok"])
        self.assertNotIn(request_id, self.bridge.pending)

    def assert_dispose_counts(self):
        self.assertEqual((self.directory / "throwing-dispose-count").read_text(), "attempt\n")
        self.assertEqual((self.directory / "sibling-dispose-count").read_text(), "attempt\n")

    def test_default_open_selects_legacy_mode(self):
        opened = self.bridge.send(
            "open",
            mode="legacy",
            directory=str(self.directory),
            plugins=[str(FIXTURES / "legacy.ts")],
        )
        self.assertTrue(opened["ok"])
        self.assertEqual(opened["result"]["mode"], "legacy")

    def test_instance_open_without_mode_is_invalid_request(self):
        opened = self.bridge.send(
            "instance.open",
            directory=str(self.directory),
            plugins=[str(FIXTURES / "legacy.ts")],
        )
        self.assertFalse(opened["ok"])
        self.assertEqual(opened["error"]["code"], "INVALID_REQUEST")

    def test_failed_activation_attempts_all_disposes_once_and_sanitizes(self):
        unrelated = self.open()
        failed = self.open_plugins(["dispose-sibling.ts", "unsupported-throw-dispose.ts"])
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "INSTANCE_FAILED")
        self.assertNotIn("PRIVATE_DISPOSE_SENTINEL_M1D", failed["error"]["message"])
        self.assert_dispose_counts()
        self.assertTrue(self.rpc(unrelated["result"]["instance"], "list", {})["ok"])

    def test_rejected_reload_disposes_all_once_invalidates_old_handle(self):
        opened = self.open_plugins(["dispose-throw.ts", "dispose-sibling.ts"])
        unrelated = self.open()
        handle = opened["result"]["instance"]
        failed = self.bridge.send("instance.reload", instance=handle)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "INSTANCE_FAILED")
        self.assertNotIn("PRIVATE_DISPOSE_SENTINEL_M1D", failed["error"]["message"])
        self.assert_dispose_counts()
        stale = self.rpc(handle, "list", {})
        self.assertFalse(stale["ok"])
        self.assertEqual(stale["error"]["code"], "INVALID_HANDLE")
        self.assertTrue(self.rpc(unrelated["result"]["instance"], "list", {})["ok"])

    def test_rejected_dispose_attempts_all_once_and_preserves_other_instance(self):
        opened = self.open_plugins(["dispose-throw.ts", "dispose-sibling.ts"])
        unrelated = self.open()
        failed = self.bridge.send("instance.dispose", instance=opened["result"]["instance"])
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "INSTANCE_FAILED")
        self.assertNotIn("PRIVATE_DISPOSE_SENTINEL_M1D", failed["error"]["message"])
        self.assert_dispose_counts()
        self.assertTrue(self.rpc(unrelated["result"]["instance"], "list", {})["ok"])

    def test_close_reports_sanitized_failure_after_all_disposes(self):
        self.open_plugins(["dispose-throw.ts"])
        self.open_plugins(["dispose-sibling.ts"])
        close_id = self.bridge.next_id
        failed = self.bridge.send("close")
        self.assertEqual(failed.get("id"), close_id)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "CLOSE_FAILED")
        self.assertNotIn("PRIVATE_DISPOSE_SENTINEL_M1D", failed["error"]["message"])
        self.assertEqual((self.directory / "throwing-dispose-count").read_text(), "attempt\n")
        self.assertEqual((self.directory / "sibling-dispose-count").read_text(), "attempt\n")
        self.assertNotEqual(self.bridge.process.wait(timeout=5), 0)

    def test_close_disposes_all_live_legacy_contexts(self):
        self.open_plugins(["close-marker-a.ts"])
        self.open_plugins(["close-marker-b.ts"])
        markers = [self.directory / "close-marker-a", self.directory / "close-marker-b"]
        self.assertTrue(all(not marker.exists() for marker in markers))
        closed = self.bridge.send("close")
        self.assertTrue(closed["ok"])
        self.assertTrue(all(marker.is_file() for marker in markers))
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)

    def test_eof_disposes_all_live_legacy_contexts(self):
        self.open_plugins(["eof-marker-a.ts"])
        self.open_plugins(["eof-marker-b.ts"])
        markers = [self.directory / "eof-marker-a", self.directory / "eof-marker-b"]
        self.assertTrue(all(not marker.exists() for marker in markers))
        self.bridge.process.stdin.close()
        self.assertEqual(self.bridge.process.wait(timeout=5), 0)
        self.assertTrue(all(marker.is_file() for marker in markers))

    def test_eof_reports_sanitized_failure_after_all_disposes(self):
        self.open_plugins(["dispose-throw.ts"])
        self.open_plugins(["dispose-sibling.ts"])
        self.bridge.process.stdin.close()
        self.bridge.process.wait(timeout=5)
        reply = json.loads(self.bridge.process.stdout.readline())
        self.assertEqual(reply.get("id"), "")
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "CLOSE_FAILED")
        self.assertNotIn("PRIVATE_DISPOSE_SENTINEL_M1D", reply["error"]["message"])
        self.assertEqual((self.directory / "throwing-dispose-count").read_text(), "attempt\n")
        self.assertEqual((self.directory / "sibling-dispose-count").read_text(), "attempt\n")
        self.assertNotEqual(self.bridge.process.returncode, 0)

    def test_targeted_reload_cancels_waiting_call_before_ack_once(self):
        opened = self.open_plugins(["hooks.ts", "legacy.ts"])
        old = opened["result"]["instance"]
        request_id = self.bridge.next_id
        self.bridge.next_id += 1
        self.bridge.process.stdin.write(json.dumps({
            "id": request_id,
            "op": "rpc.call",
            "instance": old,
            "rpcID": "opencode.bridge.legacyTools",
            "method": "execute",
            "input": {
                "name": "wait",
                "args": {"delay": 10000},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "reload-wait"},
            },
        }) + "\n")
        self.bridge.process.stdin.flush()
        deadline = time.monotonic() + 10
        while not (self.directory / "legacy-execute-started").is_file() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.directory / "legacy-execute-started").is_file())
        self.assertFalse((self.directory / "legacy-disposed").exists())
        reloaded = self.bridge.send("instance.reload", instance=old)
        self.assertTrue(reloaded["ok"])
        self.assertTrue((self.directory / "legacy-aborted").is_file())
        self.assertTrue((self.directory / "legacy-disposed").is_file())
        cancelled = self.bridge.pending.pop(request_id)
        self.assertFalse(cancelled["ok"])
        self.assertEqual(cancelled["error"]["code"], "CALL_CANCELLED")
        fresh = reloaded["result"]["instance"]
        self.assertNotEqual(fresh, old)
        self.assertTrue(self.rpc(fresh, "list", {})["ok"])
        self.assertNotIn(request_id, self.bridge.pending)

    def test_targeted_dispose_cancels_waiting_call_before_ack_once(self):
        opened = self.open_plugins(["hooks.ts", "legacy.ts"])
        handle = opened["result"]["instance"]
        request_id = self.bridge.next_id
        self.bridge.next_id += 1
        self.bridge.process.stdin.write(json.dumps({
            "id": request_id,
            "op": "rpc.call",
            "instance": handle,
            "rpcID": "opencode.bridge.legacyTools",
            "method": "execute",
            "input": {
                "name": "wait",
                "args": {"delay": 10000},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "dispose-wait"},
            },
        }) + "\n")
        self.bridge.process.stdin.flush()
        deadline = time.monotonic() + 10
        while not (self.directory / "legacy-execute-started").is_file() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue((self.directory / "legacy-execute-started").is_file())
        self.assertFalse((self.directory / "legacy-disposed").exists())
        disposed = self.bridge.send("instance.dispose", instance=handle)
        self.assertTrue(disposed["ok"])
        self.assertTrue((self.directory / "legacy-aborted").is_file())
        self.assertTrue((self.directory / "legacy-disposed").is_file())
        cancelled = self.bridge.pending.pop(request_id)
        self.assertFalse(cancelled["ok"])
        self.assertEqual(cancelled["error"]["code"], "CALL_CANCELLED")
        self.assertNotIn(request_id, self.bridge.pending)

    def test_public_list_and_wait_execute_probe(self):
        opened = self.open("hooks.ts")
        handle = opened["result"]["instance"]
        listed = self.rpc(handle, "list", {})
        self.assertEqual([item["name"] for item in listed["result"]], ["ask", "metadata", "stringMetadata", "wait"])
        reply = self.bridge.send(
            "rpc.call",
            instance=handle,
            rpcID="opencode.bridge.legacyTools",
            method="execute",
            timeoutMs=1000,
            input={
                "name": "wait",
                "args": {"delay": 10000},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "probe"},
            },
        )
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["error"]["code"], "TIMEOUT", f"public error code={reply['error']['code']}")

    def test_raw_tool_names_remain_distinct_and_executable(self):
        opened = self.open("raw-names.ts")
        handle = opened["result"]["instance"]
        long_name = "x" * 65
        names = ["a.b", "a_b", long_name]
        listed = self.rpc(handle, "list", {})
        self.assertEqual([item["name"] for item in listed["result"]], names)
        for index, name in enumerate(names):
            result = self.rpc(handle, "execute", {
                "name": name,
                "args": {},
                "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": f"name-{index}"},
            })
            self.assertEqual(result["result"]["content"], name)

    def test_listed_throwing_tool_enters_executor_and_sanitizes_failure(self):
        opened = self.open("throwing-tool.ts")
        handle = opened["result"]["instance"]
        self.assertEqual(self.rpc(handle, "list", {})["result"], [
            {"name": "thrower", "description": "Listed tool that throws"}
        ])
        failed = self.rpc(handle, "execute", {
            "name": "thrower",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "throws"},
        })
        self.assertTrue((self.directory / "throwing-tool-started").is_file())
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "CALL_FAILED")
        self.assertNotIn("PRIVATE_TOOL_SENTINEL_M1D", failed["error"]["message"])

    def test_unknown_tool_name_fails_before_executor(self):
        opened = self.open("throwing-tool.ts")
        failed = self.rpc(opened["result"]["instance"], "execute", {
            "name": "missing",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "unknown"},
        })
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "CALL_FAILED")
        self.assertFalse((self.directory / "throwing-tool-started").exists())

    def test_attachment_return_is_rejected(self):
        opened = self.open("attachment.ts")
        failed = self.rpc(opened["result"]["instance"], "execute", {
            "name": "attachment",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "attachment"},
        })
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["error"]["code"], "CALL_FAILED")
        self.assertTrue(failed["error"]["message"])

    def test_unsupported_factory_input_access_fails_activation(self):
        for fixture in [
            "unsupported-client.ts",
            "unsupported-project.ts",
            "unsupported-experimental-workspace.ts",
            "unsupported-server-url.ts",
            "unsupported-dollar.ts",
        ]:
            with self.subTest(fixture=fixture):
                failed = self.open(fixture)
                self.assertFalse(failed["ok"])
                self.assertEqual(failed["error"]["code"], "INSTANCE_FAILED")

    def test_malformed_and_duplicate_tool_definitions_fail_activation(self):
        malformed = self.open("malformed-tool.ts")
        self.assertFalse(malformed["ok"])
        self.assertEqual(malformed["error"]["code"], "INSTANCE_FAILED")
        duplicate = self.open_plugins(["legacy.ts", "duplicate-echo.ts"])
        self.assertFalse(duplicate["ok"])
        self.assertEqual(duplicate["error"]["code"], "INSTANCE_FAILED")
        self.assertTrue((self.directory / "legacy-disposed").is_file())

    def test_legacy_context_has_no_v2_call_identifiers(self):
        opened = self.open("context-fields.ts")
        result = self.rpc(opened["result"]["instance"], "execute", {
            "name": "contextFields",
            "args": {},
            "context": {"sessionID": "s", "messageID": "m", "agent": "a", "callID": "context"},
        })
        self.assertEqual(json.loads(result["result"]["content"]), {"idAbsent": True, "callIDAbsent": True})
