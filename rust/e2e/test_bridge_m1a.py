import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
BIN = Path(os.environ["OPENCODE_RUST_BIN"]).resolve()
BUN = Path(os.environ.get("OPENCODE_BUN", "/home/btnt51/.bun/bin/bun")).resolve()
HOST = Path(os.environ.get("OPENCODE_BRIDGE_HOST", ROOT.parent / "bridge-host" / "main.ts")).resolve()
FIXTURES = ROOT / "fixtures"


def run_bridge(requests, workspace=None, timeout=90):
    with tempfile.TemporaryDirectory(prefix="opencode-m1a-") as temp:
        base = Path(temp)
        if workspace is None:
            workspace = base / "workspace"
            workspace.mkdir()
        home = base / "home"
        home.mkdir()
        xdg = base / "xdg"
        xdg.mkdir()
        marker = workspace / "cleanup-marker"
        env = dict(os.environ)
        env.update({"HOME": str(home), "XDG_CONFIG_HOME": str(xdg)})
        args = [str(BIN), "bridge", "--bun", str(BUN), "--host", str(HOST)]
        requests = requests(workspace) if callable(requests) else requests
        payload = b"" if requests is None else b"".join(
            (item if isinstance(item, bytes) else json.dumps(item, ensure_ascii=False).encode("utf-8")) + b"\n"
            for item in requests
        )
        try:
            result = subprocess.run(
                args,
                cwd=workspace,
                env=env,
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise AssertionError("bridge did not exit within the bounded test timeout") from None
        lines = result.stdout.decode("utf-8", errors="strict").splitlines()
        try:
            responses = [json.loads(line) for line in lines]
        except (ValueError, UnicodeDecodeError):
            raise AssertionError("bridge stdout was not exclusively valid JSONL protocol output") from None
        return result, responses, marker.exists(), (workspace / "resource-acquired").exists()


def assert_error(test, response, request_id, code):
    test.assertEqual(response.get("id"), request_id)
    test.assertIs(response.get("ok"), False)
    error = response.get("error")
    test.assertIsInstance(error, dict)
    test.assertEqual(error.get("code"), code)
    test.assertTrue(isinstance(error.get("message"), str) and error["message"])


def assert_success(test, response, request_id, expected_result):
    test.assertEqual(response.get("id"), request_id)
    test.assertIs(response.get("ok"), True)
    test.assertEqual(response.get("result"), expected_result)


class BridgeM1aTests(unittest.TestCase):
    def test_bridge_flags_are_required_once_and_accept_either_order(self):
        for args in ((), ("--bun", str(BUN)), ("--host", str(HOST)),
                     ("--bun", str(BUN), "--bun", str(BUN), "--host", str(HOST)),
                     ("--bun", str(BUN), "--host", str(HOST), "--host", str(HOST))):
            with self.subTest(args=args):
                result = subprocess.run([str(BIN), "bridge", *args], stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, check=False, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertTrue(result.stderr)

        for args in (("--bun", str(BUN), "--host", str(HOST)),
                     ("--host", str(HOST), "--bun", str(BUN))):
            result = subprocess.run([str(BIN), "bridge", *args], input=b"", stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, check=False, timeout=65)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    def test_envelope_errors_unknown_operations_and_processing_continues(self):
        result, responses, _, _ = run_bridge([
            b"{bad json",
            {"id": "str-id", "op": "not.real", "extra": True},
            {"id": 14, "op": "agents.list"},
            b"   ",
            {"id": True, "op": "close"},
            {"id": 1.5, "op": "close"},
            {"id": 15, "op": "close"},
        ])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(responses), 6)
        assert_error(self, responses[0], None, "INVALID_REQUEST")
        assert_error(self, responses[1], "str-id", "UNKNOWN_OP")
        assert_error(self, responses[2], 14, "INVALID_STATE")
        for response in responses[3:5]:
            assert_error(self, response, None, "INVALID_REQUEST")
        self.assertEqual(responses[5], {"id": 15, "ok": True, "result": None})
        self.assertEqual(result.stderr, b"")
        result, responses, _, _ = run_bridge([{"id": "", "op": "close"}])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(responses, [{"id": "", "ok": True, "result": None}])

    def test_operation_validation_precedes_lifecycle_and_close_before_open_succeeds(self):
        result, responses, _, _ = run_bridge([
            {"id": 1, "op": "unknown", "directory": 4},
            {"id": 2, "op": "open", "mode": "promise", "directory": "relative", "plugins": []},
            {"id": 3, "op": "open", "mode": "other", "directory": str(FIXTURES), "plugins": []},
            {"id": 4, "op": "open", "mode": "promise", "directory": str(FIXTURES), "plugins": "not-an-array"},
            {"id": 5, "op": "close"},
        ])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(responses), 5)
        assert_error(self, responses[0], 1, "UNKNOWN_OP")
        for response, request_id in zip(responses[1:4], (2, 3, 4)):
            assert_error(self, response, request_id, "INVALID_REQUEST")
        assert_success(self, responses[4], 5, None)

    def test_open_rpc_close_and_async_promise_cleanup(self):
        plugin = FIXTURES / "m1a-promise.ts"
        result, responses, marker, _ = run_bridge(lambda workspace: [
            {"id": 1, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [str(plugin)]},
            {"id": 2, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": []},
            {"id": 3, "op": "rpc.call", "rpcID": "fixture.promise", "method": "echo", "input": {"text": "hi"}},
            {"id": "null-input", "op": "rpc.call", "rpcID": "fixture.promise", "method": "echo", "input": None},
            {"id": 4, "op": "close"},
        ])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(responses), 5)
        assert_success(self, responses[0], 1, {"mode": "promise"})
        assert_error(self, responses[1], 2, "INVALID_STATE")
        assert_success(self, responses[2], 3, {"text": "hi"})
        assert_success(self, responses[3], "null-input", None)
        assert_success(self, responses[4], 4, None)
        self.assertTrue(marker)
        for message in ("fixture.promise.setup", "fixture.promise.rpc", "fixture.promise.cleanup"):
            self.assertIn(message, result.stderr.decode("utf-8", errors="replace"))

    def test_effect_plugin_finalizer_is_awaited_on_eof(self):
        plugin = FIXTURES / "m1a-effect.ts"
        result, responses, marker, _ = run_bridge(lambda workspace: [
            {"id": 1, "op": "open", "mode": "effect", "directory": str(workspace), "plugins": [str(plugin)]},
            {"id": 2, "op": "rpc.call", "rpcID": "fixture.effect", "method": "echo", "input": {"text": "hi"}},
        ])
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(responses), 2)
        assert_success(self, responses[0], 1, {"mode": "effect"})
        assert_success(self, responses[1], 2, {"text": "hi"})
        self.assertTrue(marker)
        for message in ("fixture.effect.setup", "fixture.effect.rpc", "fixture.effect.cleanup"):
            self.assertIn(message, result.stderr.decode("utf-8", errors="replace"))

    def test_open_failure_cleans_up_and_exits_nonzero(self):
        missing = FIXTURES / "m1a-does-not-exist.ts"
        result, responses, _, _ = run_bridge(lambda workspace: [
            {"id": 1, "op": "open", "mode": "promise", "directory": str(FIXTURES), "plugins": [str(missing)]},
        ])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(responses), 1)
        assert_error(self, responses[0], 1, "OPEN_FAILED")

    def test_promise_activation_failure_cleans_up_prior_plugin(self):
        good = FIXTURES / "m1a-promise.ts"
        failing = FIXTURES / "m1a-promise-failure.ts"
        result, responses, cleanup_marker, acquired_marker = run_bridge(lambda workspace: [
            {"id": 1, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [str(good), str(failing)]},
        ])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(responses), 1)
        assert_error(self, responses[0], 1, "OPEN_FAILED")
        self.assertTrue(acquired_marker)
        self.assertTrue(cleanup_marker)

    def test_effect_activation_failure_cleans_up_prior_plugin(self):
        good = FIXTURES / "m1a-effect.ts"
        failing = FIXTURES / "m1a-effect-failure.ts"
        result, responses, cleanup_marker, acquired_marker = run_bridge(lambda workspace: [
            {"id": 1, "op": "open", "mode": "effect", "directory": str(workspace), "plugins": [str(good), str(failing)]},
        ])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(responses), 1)
        assert_error(self, responses[0], 1, "OPEN_FAILED")
        self.assertTrue(acquired_marker)
        self.assertTrue(cleanup_marker)

    def test_rpc_validation_state_and_missing_handler(self):
        result, responses, _, _ = run_bridge(lambda workspace: [
            {"id": 1, "op": "rpc.call", "rpcID": "fixture.promise", "method": "echo", "input": {}},
            {"id": 2, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [str(FIXTURES / "m1a-promise.ts")]},
            {"id": 3, "op": "rpc.call", "rpcID": "", "method": "echo", "input": {}},
            {"id": 4, "op": "rpc.call", "rpcID": "fixture.promise", "method": "echo"},
            {"id": 5, "op": "rpc.call", "rpcID": "fixture.promise", "method": "absent", "input": {}},
            {"id": 6, "op": "close"},
        ])
        self.assertEqual(result.returncode, 0)
        assert_error(self, responses[0], 1, "INVALID_STATE")
        self.assertEqual(responses[1]["result"], {"mode": "promise"})
        assert_error(self, responses[2], 3, "INVALID_REQUEST")
        assert_error(self, responses[3], 4, "INVALID_REQUEST")
        assert_error(self, responses[4], 5, "CALL_FAILED")

    def test_promise_transform_order_reload_disposal_and_snapshots(self):
        first = FIXTURES / "m1a-transform-first.ts"
        second = FIXTURES / "m1a-transform-second.ts"
        with tempfile.TemporaryDirectory(prefix="opencode-m1a-workspace-") as temp:
            workspace = Path(temp)
            result, responses, _, _ = run_bridge(lambda active_workspace: [
                {"id": 1, "op": "open", "mode": "promise", "directory": str(active_workspace), "plugins": [str(first), str(second)]},
                {"id": 2, "op": "agents.list"},
                {"id": 3, "op": "rpc.call", "rpcID": "fixture.transform.first", "method": "reload", "input": {}},
                {"id": 4, "op": "agents.list"},
                {"id": 5, "op": "rpc.call", "rpcID": "fixture.transform.first", "method": "dispose", "input": {}},
                {"id": 6, "op": "agents.list"},
                {"id": 7, "op": "close"},
            ], workspace=workspace)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(responses[0]["result"], {"mode": "promise"})
        initial = responses[1]["result"]
        self.assertIsInstance(initial, dict)
        self.assertIn("location", initial)
        self.assertIn("data", initial)
        self.assertIsInstance(initial["data"], list)
        initial_fixture = next((agent for agent in initial["data"] if agent.get("id") == "fixture.agent"), None)
        self.assertIsNotNone(initial_fixture, "agents.list must contain the seeded fixture agent")
        self.assertEqual(initial_fixture.get("description"), "seed|first|second")
        assert_success(self, responses[2], 3, {"ok": True})
        after_reload = responses[3]["result"]
        self.assertIn("location", after_reload)
        self.assertIn("data", after_reload)
        self.assertEqual(after_reload, initial)
        assert_success(self, responses[4], 5, {"ok": True})
        after_dispose = responses[5]["result"]
        self.assertIn("location", after_dispose)
        self.assertIn("data", after_dispose)
        after_dispose_fixture = next((agent for agent in after_dispose["data"] if agent.get("id") == "fixture.agent"), None)
        self.assertIsNotNone(after_dispose_fixture, "agents.list must contain the seeded fixture agent after disposal")
        self.assertEqual(after_dispose_fixture.get("description"), "seed|second")
        self.assertEqual(responses[6]["result"], None)
        self.assertNotEqual(initial, after_dispose)
        self.assertEqual(responses[1]["result"], initial)


if __name__ == "__main__":
    unittest.main()
