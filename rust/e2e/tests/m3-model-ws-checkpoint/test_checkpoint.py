"""Public acceptance tests for logical Responses WebSocket checkpoints."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


BIN = os.environ.get("OPENCODE_RUST_BIN")
BUN = os.environ.get("OPENCODE_BUN")
BRIDGE = os.environ.get("OPENCODE_BRIDGE_HOST")
TOKEN = "m3-ws-checkpoint-test-token-12345678901234567890"


class WebSocketProvider:
    def __init__(self, mode):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-ws-provider-")
        self.log = Path(self.temp.name) / "wire.jsonl"
        self.log.touch()
        self.env = os.environ.copy()
        self.env.update({"OPENCODE_WS_LOG": str(self.log), "OPENCODE_WS_MODE": mode})
        fixture = Path(__file__).parent / "fixtures" / "provider.ts"
        self.process = subprocess.Popen(
            [BUN, "run", str(fixture)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, env=self.env,
        )
        try:
            line = self.process.stdout.readline()
            ready = json.loads(line)
            self.url = ready["url"] + "/v1/responses"
        except BaseException:
            try:
                self.close()
            except Exception:
                pass
            raise

    def rows(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def wait_for(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rows = self.rows()
            if predicate(rows):
                return rows
            time.sleep(0.02)
        raise AssertionError("timed out waiting for a public local provider observation")

    def close(self):
        try:
            if getattr(self, "process", None) and self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        finally:
            try:
                if getattr(self, "process", None) and self.process.stdout:
                    self.process.stdout.close()
            finally:
                self.temp.cleanup()


class Serve:
    def __init__(self, provider, extra=()):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-ws-profile-")
        self.root = Path(self.temp.name)
        self.profile = self.root / "profile"
        self.project = self.root / "project"
        self.profile.mkdir()
        self.project.mkdir()
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.root / "home"),
            "OPENCODE_RUST_HTTP_TOKEN": TOKEN,
            "OPENCODE_BUN": BUN,
            "OPENCODE_BRIDGE_HOST": BRIDGE,
        }
        Path(self.env["HOME"]).mkdir()
        command = [BIN, "serve", "--db", str(self.profile / "state.sqlite"), "--directory", str(self.project),
                   "--base-url", provider.url, "--model", "fixture", "--model-transport", "openai-responses-ws",
                   "--step-accounting", "logical", "--max-steps", "1", "--tool-policy", "none",
                   "--bun", BUN, "--host", BRIDGE, "--port", "0", *extra]
        try:
            self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=self.env)
            ready = json.loads(self.process.stdout.readline())
            self.base = ready["url"]
        except BaseException:
            try:
                self.close()
            except Exception:
                pass
            try:
                provider.close()
            except Exception:
                pass
            raise

    def call(self, operation, **fields):
        payload = json.dumps({"id": operation, "op": operation, **fields}).encode()
        request = Request(self.base + "/experimental/m2/command", payload,
                          {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read())
        if not result.get("ok"):
            raise AssertionError(f"public command {operation} failed: {result.get('error')}")
        return result.get("result")

    def create(self, session):
        self.call("session.create", sessionID=session)

    def prompt(self, session, item, text):
        self.call("session.prompt", sessionID=session, itemID=item, text=text)

    def idle(self, session):
        self.call("session.awaitIdle", sessionID=session)

    def history(self, session):
        return self.call("session.history", sessionID=session)

    def close(self):
        try:
            if hasattr(self, "process") and self.process.poll() is None:
                try:
                    self.call("close")
                except Exception:
                    self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        finally:
            try:
                if getattr(self, "process", None) and self.process.stdout:
                    self.process.stdout.close()
            finally:
                self.temp.cleanup()


def sent(rows):
    return [row for row in rows if row["kind"] == "request"]


def user_texts(request):
    result = []
    for part in request["input"]:
        if part.get("role") != "user":
            continue
        content = part.get("content")
        if isinstance(content, str):
            result.append(content)
            continue
        result.extend(block["text"] for block in content if block.get("type") == "input_text")
    return result


def assistant_texts(request):
    result = []
    for part in request["input"]:
        if part.get("role") != "assistant":
            continue
        content = part.get("content")
        if isinstance(content, str):
            result.append(content)
            continue
        result.extend(block["text"] for block in content if block.get("type") == "output_text")
    return result


class CheckpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (BIN and BUN and BRIDGE):
            raise RuntimeError("coordinator must supply OPENCODE_RUST_BIN, OPENCODE_BUN and OPENCODE_BRIDGE_HOST")

    def test_checkpoint_is_session_scoped(self):
        provider = WebSocketProvider("success")
        server = Serve(provider, extra=("--max-active-sessions", "2"))
        try:
            server.create("A")
            server.prompt("A", "a1", "A first")
            provider.wait_for(lambda rows: len(sent(rows)) == 1)
            server.create("B")
            server.prompt("B", "b1", "B first")
            server.idle("B")
            rows = provider.wait_for(lambda rows: any(
                row["kind"] == "frame" and row["frame"]["type"] == "response.completed" and row["frame"]["response"]["id"] == "resp_B1"
                for row in rows
            ))
            self.assertFalse(any(
                row["kind"] == "frame" and row["frame"]["type"] == "response.completed" and row["frame"]["response"]["id"] == "resp_A1"
                for row in rows
            ))
            server.idle("A")
            server.prompt("A", "a2", "A second")
            server.idle("A")

            requests = sent(provider.wait_for(lambda rows: len(sent(rows)) == 3))
            first, other, second = (row["request"] for row in requests)
            self.assertTrue(all(request["type"] == "response.create" for request in (first, other, second)))
            self.assertTrue(all(request["model"] == "fixture" for request in (first, other, second)))
            self.assertIsNone(first.get("previous_response_id"))
            self.assertEqual("resp_A1", second.get("previous_response_id"))
            self.assertEqual(["A second"], user_texts(second))
            self.assertIsNone(other.get("previous_response_id"))
            self.assertEqual(["B first"], user_texts(other))
            self.assertEqual(requests[0]["socket"], requests[2]["socket"])
            self.assertNotEqual(requests[0]["socket"], requests[1]["socket"])
            self.assertEqual("Fixture answer", server.history("A")["messages"][-1]["content"])
            self.assertEqual("Fixture answer", server.history("B")["messages"][-1]["content"])
            history_a = server.history("A")
            history_b = server.history("B")
            self.assertEqual("a2", history_a["lastExecution"]["itemID"])
            self.assertEqual("b1", history_b["lastExecution"]["itemID"])
            self.assertEqual("completed", history_a["lastExecution"]["status"])
            self.assertEqual("completed", history_b["lastExecution"]["status"])
            completed = [row["frame"]["response"]["id"] for row in provider.rows()
                         if row["kind"] == "frame" and row["frame"]["type"] == "response.completed"]
            self.assertEqual(["resp_B1", "resp_A1", "resp_A2"], completed)
        finally:
            failed = sys.exc_info()[0] is not None
            try:
                try:
                    server.close()
                except Exception:
                    if not failed:
                        raise
                if not failed:
                    provider.wait_for(lambda rows: {row["socket"] for row in rows if row["kind"] == "open"}
                                      <= {row["socket"] for row in rows if row["kind"] == "close"})
            finally:
                if failed:
                    try:
                        provider.close()
                    except Exception:
                        pass
                else:
                    provider.close()

    def test_checkpoint_rejection_retries_full_once(self):
        for mode, code, rotate, twice in (
            ("stale-once", "previous_response_not_found", False, False),
            ("rotate-once", "websocket_connection_limit_reached", True, False),
            ("stale-twice", "previous_response_not_found", False, True),
            ("rotate-twice", "websocket_connection_limit_reached", True, True),
        ):
            with self.subTest(mode=mode):
                provider = WebSocketProvider(mode)
                server = Serve(provider)
                try:
                    server.create("retry")
                    server.prompt("retry", "seed", "Seed prompt")
                    server.idle("retry")
                    server.prompt("retry", "next", "Retry prompt")
                    server.idle("retry")
                    requests = sent(provider.wait_for(lambda rows: len(sent(rows)) >= 3))
                    retry = requests[1:]
                    initial, rejected = retry[0], retry[1]
                    self.assertTrue(initial["request"].get("previous_response_id"))
                    errors = [row for row in provider.rows() if row["kind"] == "error"]
                    self.assertEqual(code, errors[0]["code"])
                    if rotate:
                        self.assertNotEqual(initial["socket"], rejected["socket"])
                        provider.wait_for(lambda rows: any(row["kind"] == "close" and row["socket"] == initial["socket"] for row in rows))
                    else:
                        self.assertEqual(initial["socket"], rejected["socket"])
                    self.assertIsNone(rejected["request"].get("previous_response_id"))
                    self.assertEqual(["Seed prompt", "Retry prompt"], user_texts(rejected["request"])[-2:])
                    self.assertIn("Seed answer", assistant_texts(rejected["request"]))
                    history = server.history("retry")
                    self.assertEqual(1, history["lastExecution"]["steps"])
                    self.assertEqual(2, history["lastExecution"]["physicalAttempts"])
                    if twice:
                        self.assertEqual(3, len(requests))
                        self.assertEqual(2, sum(row["code"] == code for row in errors))
                        self.assertEqual(["Seed prompt", "Retry prompt"], user_texts(requests[2]["request"])[-2:])
                        self.assertEqual("failed", history["lastExecution"]["status"])
                    else:
                        self.assertEqual("completed", history["lastExecution"]["status"])
                        self.assertEqual(3, len(requests))
                        self.assertEqual("Fixture answer", history["messages"][-1]["content"])
                        completed = [row["frame"]["response"]["id"] for row in provider.rows()
                                     if row["kind"] == "frame" and row["frame"]["type"] == "response.completed"]
                        self.assertEqual(2, len(completed))
                        server.prompt("retry", "after", "After retry")
                        server.idle("retry")
                        next_request = sent(provider.wait_for(lambda rows: len(sent(rows)) == 4))[3]["request"]
                        self.assertEqual("resp_recovered", next_request.get("previous_response_id"))
                        self.assertEqual(["After retry"], user_texts(next_request))
                finally:
                    failed = sys.exc_info()[0] is not None
                    try:
                        try:
                            server.close()
                        except Exception:
                            if not failed:
                                raise
                        if not failed:
                            provider.wait_for(lambda rows: {row["socket"] for row in rows if row["kind"] == "open"}
                                              <= {row["socket"] for row in rows if row["kind"] == "close"})
                    finally:
                        if failed:
                            try:
                                provider.close()
                            except Exception:
                                pass
                        else:
                            provider.close()

    def test_nonrecoverable_errors_and_cancellation(self):
        for mode in ("unauthorized", "policy", "partial-reject", "partial-stale", "partial-rotate"):
            with self.subTest(mode=mode):
                provider = WebSocketProvider(mode)
                server = Serve(provider)
                try:
                    server.create("error")
                    server.prompt("error", "root", "Fail once")
                    server.idle("error")
                    requests = sent(provider.wait_for(lambda rows: bool(sent(rows))))
                    history = server.history("error")
                    self.assertEqual(1, len(requests))
                    expected_code = {"unauthorized": "invalid_api_key", "policy": "content_policy_violation",
                                     "partial-reject": "content_policy_violation", "partial-stale": "previous_response_not_found",
                                     "partial-rotate": "websocket_connection_limit_reached"}[mode]
                    self.assertEqual(expected_code, next(row["code"] for row in provider.rows() if row["kind"] == "error"))
                    self.assertEqual("failed", history["lastExecution"]["status"])
                    self.assertEqual(1, history["lastExecution"]["physicalAttempts"])
                    self.assertEqual("root", history["lastExecution"]["itemID"])
                    errors = [row["frame"]["error"] for row in provider.rows()
                              if row["kind"] == "frame" and row["frame"]["type"] == "error"]
                    if mode == "unauthorized":
                        self.assertEqual(401, errors[0]["status"])
                        self.assertTrue(errors[0]["type"])
                    if mode in ("policy", "partial-reject"):
                        self.assertEqual(400, errors[0]["status"])
                        self.assertTrue(errors[0]["type"])
                    if mode == "partial-reject":
                        self.assertEqual("Partial answer", history["messages"][-1]["content"])
                        frames = [row["frame"]["type"] for row in provider.rows() if row["kind"] == "frame"]
                        self.assertLess(frames.index("response.output_text.delta"), frames.index("error"))
                    if mode in ("partial-stale", "partial-rotate"):
                        self.assertEqual(1, len(requests), "a rejection after visible output must not replay")
                        self.assertEqual("Partial answer", history["messages"][-1]["content"])
                        frames = [row["frame"]["type"] for row in provider.rows() if row["kind"] == "frame"]
                        self.assertLess(frames.index("response.output_text.delta"), frames.index("error"))
                        server.prompt("error", "after", "After failed output")
                        server.idle("error")
                        next_request = sent(provider.wait_for(lambda rows: len(sent(rows)) == 2))[1]["request"]
                        self.assertIsNone(next_request.get("previous_response_id"))
                        self.assertIn("Fail once", user_texts(next_request))
                finally:
                    failed = sys.exc_info()[0] is not None
                    try:
                        try:
                            server.close()
                        except Exception:
                            if not failed:
                                raise
                        if not failed:
                            provider.wait_for(lambda rows: {row["socket"] for row in rows if row["kind"] == "open"}
                                              <= {row["socket"] for row in rows if row["kind"] == "close"})
                    finally:
                        if failed:
                            try:
                                provider.close()
                            except Exception:
                                pass
                        else:
                            provider.close()

        provider = WebSocketProvider("hold")
        server = Serve(provider)
        try:
            server.create("held")
            server.prompt("held", "root", "Hold response")
            provider.wait_for(lambda rows: bool(sent(rows)))
            server.call("session.interrupt", sessionID="held")
            server.idle("held")
            self.assertEqual("interrupted", server.history("held")["lastExecution"]["status"])
        finally:
            try:
                server.close()
            finally:
                provider.close()

        provider = WebSocketProvider("success")
        try:
            with tempfile.TemporaryDirectory(prefix="m3-ws-invalid-") as temp:
                root = Path(temp)
                profile = root / "profile"
                project = root / "project"
                profile.mkdir()
                project.mkdir()
                env = os.environ.copy()
                home = root / "home"
                home.mkdir()
                env.update({"HOME": str(home), "OPENCODE_RUST_HTTP_TOKEN": TOKEN, "OPENCODE_BUN": BUN,
                            "OPENCODE_BRIDGE_HOST": BRIDGE})
                for overrides in (("--step-accounting", "physical", "--tool-policy", "none"),
                                  ("--step-accounting", "logical", "--tool-policy", "auto")):
                    result = subprocess.run(
                        [BIN, "serve", "--db", str(profile / "state.sqlite"), "--directory", str(project),
                         "--base-url", provider.url, "--model", "fixture", "--model-transport", "openai-responses-ws",
                         *overrides, "--bun", BUN, "--host", BRIDGE, "--port", "0"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, timeout=10,
                    )
                    self.assertNotEqual(0, result.returncode)
                    self.assertIn("INVALID_ARGUMENTS", result.stdout)
        finally:
            provider.close()

        provider = WebSocketProvider("hold")
        server = Serve(provider)
        try:
            server.create("close-held")
            server.prompt("close-held", "root", "Close while waiting")
            provider.wait_for(lambda rows: bool(sent(rows)))
            server.call("close")
            server.process.wait(timeout=10)
            provider.wait_for(lambda rows: any(row["kind"] == "close" for row in rows))
        finally:
            try:
                server.close()
            finally:
                provider.close()


if __name__ == "__main__":
    unittest.main()
