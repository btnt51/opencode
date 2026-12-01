"""Public M3C execution-period and wake-coalescing tests."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import unittest
from pathlib import Path

from test_m3b_retry import BIN, BRIDGE, BUN, Client, Provider, RUST, sse_text


class JsonlCapture:
    def __init__(self, root, name, fixture, provider, model, accounting, recovery_attempts):
        root = Path(root)
        self.db = root / f"{name}.sqlite"
        shutil.copyfile(fixture, self.db)
        self.stdout_path = root / f"{name}.stdout.jsonl"
        self.stderr_path = root / f"{name}.stderr.log"
        self.stdout_file = self.stdout_path.open("wb")
        self.stderr_file = self.stderr_path.open("wb")
        self.process = subprocess.Popen(
            [
                str(BIN), "agent", "--db", str(self.db), "--directory", "/tmp",
                "--base-url", f"http://127.0.0.1:{provider.port}/v1", "--model", model,
                "--bun", str(BUN), "--host", str(BRIDGE), "--timeout-ms", "60000",
                "--max-steps", "4", "--tool-policy", "none", "--restart-recovery", "managed",
                "--recovery-max-attempts", str(recovery_attempts), "--max-active-sessions", "1",
                "--step-accounting", accounting,
            ],
            stdin=subprocess.PIPE,
            stdout=self.stdout_file,
            stderr=self.stderr_file,
            env=dict(os.environ),
        )
        self.offset = 0
        self.partial = b""
        self.events = []
        self.replies = {}
        try:
            ready = self.wait_event("ready", timeout=70)
            if ready != {"event": "ready", "protocol": "m2a/2"}:
                raise AssertionError("agent did not emit m2a/2 JSONL readiness")
        except Exception:
            self.stop()
            raise

    def refresh(self):
        with self.stdout_path.open("rb") as output:
            output.seek(self.offset)
            chunk = output.read()
        self.offset += len(chunk)
        lines = (self.partial + chunk).split(b"\n")
        self.partial = lines.pop()
        for line in lines:
            if not line:
                continue
            record = json.loads(line)
            if "event" in record:
                self.events.append(record)
            if "id" in record:
                self.replies[record["id"]] = record

    def wait_event(self, name, predicate=lambda _: True, timeout=20):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.refresh()
            for record in self.events:
                if record.get("event") == name and predicate(record):
                    return record
            if self.process.poll() is not None:
                raise AssertionError("agent exited before the expected public JSONL event")
            time.sleep(0.01)
        raise AssertionError("timed out waiting for the expected public JSONL event")

    def wait_reply(self, ident, timeout=20):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.refresh()
            if ident in self.replies:
                return self.replies[ident]
            if self.process.poll() is not None:
                raise AssertionError("agent exited before the correlated public JSONL reply")
            time.sleep(0.01)
        raise AssertionError("timed out waiting for the correlated public JSONL reply")

    def command(self, op, **fields):
        ident = f"m3c-jsonl-{time.monotonic_ns()}"
        payload = json.dumps({"id": ident, "op": op, **fields}, separators=(",", ":"))
        self.process.stdin.write((payload + "\n").encode())
        self.process.stdin.flush()
        return self.wait_reply(ident)

    def history(self, session):
        reply = self.command("session.history", sessionID=session)
        if reply.get("ok") is not True:
            raise AssertionError("public JSONL history command failed")
        return reply["result"]

    def close(self):
        if self.process.poll() is None:
            reply = self.command("close")
            if reply.get("ok") is not True or reply.get("result") is not None:
                raise AssertionError("public JSONL close command failed")
            self.process.wait(timeout=10)
        self.cleanup()

    def stop(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=10)
        self.cleanup()

    def cleanup(self):
        if self.process.stdin and not self.process.stdin.closed:
            self.process.stdin.close()
        if not self.stdout_file.closed:
            self.stdout_file.close()
        if not self.stderr_file.closed:
            self.stderr_file.close()


class M3CExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3c-execution-")
        self.client = Client(self.temp.name, tool_policy="none", recovery="off")

    def tearDown(self):
        if self.client.proc and self.client.proc.poll() is None:
            self.client.stop(graceful=False)
        self.temp.cleanup()

    def verify_jsonl_held_root_profile(self, mode, port, steps, physical_attempts):
        session = f"m3c_legacy_{mode}"
        fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-{mode}.sqlite"
        provider = Provider(port)
        gate = provider.gate()
        profile = None
        try:
            profile = JsonlCapture(
                self.temp.name, f"held-{mode}", fixture, provider,
                f"m3c-legacy-{mode}", mode, 10,
            )
            request, held = provider.received.get(timeout=15)
            self.assertIs(held, gate)
            self.assertEqual(request["model"], f"m3c-legacy-{mode}")
            period = profile.wait_event("execution.period.started", lambda event: event.get("sessionID") == session)
            root = profile.wait_event("execution.started", lambda event: event.get("sessionID") == session)
            self.assertEqual(root["itemID"], "root")
            self.assertEqual(root["periodID"], period["periodID"])
            self.assertTrue(period["periodID"])

            history = profile.history(session)
            self.assertEqual(history["lastExecution"]["status"], "running")
            self.assertEqual(history["lastExecution"]["steps"], steps)
            if mode == "logical":
                self.assertEqual(history["lastExecution"]["physicalAttempts"], physical_attempts)
            self.assertEqual(sum(message.get("role") == "user" for message in history["messages"]), 1)
            self.assertEqual(len(provider.requests), 1)

            provider.add(body=sse_text(f"{mode} JSONL recovered"))
            gate.release()
            terminal = profile.wait_event(
                "execution.completed",
                lambda event: event.get("sessionID") == session and event.get("itemID") == "root",
            )
            settled = profile.wait_event(
                "execution.period.settled",
                lambda event: event.get("sessionID") == session and event.get("periodID") == period["periodID"],
            )
            self.assertEqual(terminal["periodID"], period["periodID"])
            self.assertEqual((settled["outcome"], settled["code"], settled["reason"]), ("succeeded", None, None))
            final = profile.history(session)
            self.assertEqual(final["lastExecution"]["status"], "completed")
            self.assertEqual([message["itemID"] for message in final["messages"] if message["role"] == "user"], ["root"])
            self.assertEqual(len(provider.requests), 1)
            profile.close()
        finally:
            if profile is not None:
                profile.stop()
            provider.close()

    def verify_jsonl_frontier_continuation(self, mode):
        fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-frontier-{mode}.sqlite"
        provider = Provider(18085)
        gate = provider.gate()
        profile = None
        expected_drain_id = "D" * 131072
        expected_hash = hashlib.sha256(expected_drain_id.encode()).hexdigest()
        try:
            profile = JsonlCapture(
                self.temp.name, f"frontier-continuation-{mode}", fixture, provider,
                "m3c-old-frontier", mode, 10,
            )
            request, held = provider.received.get(timeout=15)
            self.assertIs(held, gate)
            self.assertEqual(request["model"], "m3c-old-frontier")
            messages = request["messages"]
            self.assertEqual(sum(message.get("role") == "user" and message.get("content") == "frontier a"
                                 for message in messages), 1)
            self.assertEqual(sum(message.get("role") == "assistant" and message.get("content") == "x" * 4011
                                 for message in messages), 1)

            recovery = profile.wait_event("recovery.started", lambda event: event.get("sessionID") == "m3c_frontier")
            self.assertEqual(recovery["attempt"], 2)
            period = profile.wait_event("execution.period.started", lambda event: event.get("sessionID") == "m3c_frontier")
            root = profile.wait_event("execution.started", lambda event: event.get("sessionID") == "m3c_frontier")
            self.assertEqual(root["itemID"], "b")
            self.assertEqual(root["periodID"], period["periodID"])
            self.assertTrue(period["periodID"])
            history = profile.history("m3c_frontier")
            self.assertEqual((history["lastExecution"]["itemID"], history["lastExecution"]["status"]), ("b", "running"))

            provider.add(body=sse_text("frontier b JSONL complete"))
            gate.release()
            terminal = profile.wait_event(
                "execution.completed",
                lambda event: event.get("sessionID") == "m3c_frontier" and event.get("itemID") == "b",
            )
            stopped = profile.wait_event("drain.stopped", lambda event: event.get("sessionID") == "m3c_frontier")
            settled = profile.wait_event(
                "execution.period.settled",
                lambda event: event.get("sessionID") == "m3c_frontier" and event.get("periodID") == period["periodID"],
            )
            self.assertEqual(terminal["periodID"], period["periodID"])
            self.assertEqual((stopped["drainID"], stopped["delivered"], stopped["reason"]), (expected_drain_id, 2, "limit"))
            self.assertEqual(hashlib.sha256(stopped["drainID"].encode()).hexdigest(), expected_hash)
            self.assertEqual((settled["outcome"], settled["code"], settled["reason"]), ("succeeded", None, None))
            history = profile.history("m3c_frontier")
            self.assertEqual(history["lastExecution"]["status"], "completed")
            self.assertEqual([message["itemID"] for message in history["messages"] if message["role"] == "user"], ["a", "b"])
            self.assertEqual([item["itemID"] for item in history["inbox"]], ["c"])
            self.assertEqual(len(provider.requests), 1)
            profile.close()
        finally:
            if profile is not None:
                profile.stop()
            provider.close()

    def verify_jsonl_frontier_exhaustion(self, mode):
        fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-frontier-{mode}.sqlite"
        provider = Provider(18085)
        profile = None
        expected_drain_id = "D" * 131072
        expected_hash = hashlib.sha256(expected_drain_id.encode()).hexdigest()
        try:
            profile = JsonlCapture(
                self.temp.name, f"frontier-exhaustion-{mode}", fixture, provider,
                "m3c-old-frontier", mode, 1,
            )
            failed = profile.wait_event("recovery.failed", lambda event: event.get("sessionID") == "m3c_frontier")
            self.assertEqual((failed["attempt"], failed["code"]), (2, "RECOVERY_EXHAUSTED"))
            stopped = profile.wait_event("drain.stopped", lambda event: event.get("sessionID") == "m3c_frontier")
            self.assertEqual(stopped["drainID"], expected_drain_id)
            self.assertEqual(hashlib.sha256(stopped["drainID"].encode()).hexdigest(), expected_hash)
            self.assertEqual((stopped["delivered"], stopped["reason"], stopped["code"]),
                             (1, "failed", "RECOVERY_EXHAUSTED"))
            history = profile.history("m3c_frontier")
            execution = history["lastExecution"]
            self.assertEqual((execution["itemID"], execution["status"], execution["steps"]), ("a", "completed", 1))
            if mode == "logical":
                self.assertEqual(execution["physicalAttempts"], 1)
            self.assertEqual([item["itemID"] for item in history["inbox"]], ["b", "c"])
            self.assertEqual(sum(message.get("role") == "assistant" and message.get("content") == "x" * 4011
                                 for message in history["messages"]), 1)
            self.assertTrue(provider.received.empty())
            self.assertEqual(len(provider.requests), 0)
            profile.close()
        finally:
            if profile is not None:
                profile.stop()
            provider.close()

    def test_qualified_held_root_profiles_recover_with_fresh_periods(self):
        self.client.stop(graceful=False)
        for mode, port, steps, physical_attempts in (
            ("physical", 18082, 2, 2),
            ("logical", 18083, 1, 2),
        ):
            self.verify_jsonl_held_root_profile(mode, port, steps, physical_attempts)
            fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-{mode}.sqlite"
            client = Client(
                self.temp.name,
                tool_policy="none",
                accounting=mode,
                recovery="managed",
                recovery_attempts=10,
                fixture=fixture,
                provider_port=port,
                model=f"m3c-legacy-{mode}",
                directory="/tmp",
                timeout_ms=60000,
                max_active_sessions=1,
                initial_gate=True,
            )
            self.client = client
            try:
                request, held = client.provider.received.get(timeout=15)
                self.assertIs(held, client.initial_gate)
                self.assertEqual(request["model"], f"m3c-legacy-{mode}")
                self.assertTrue(client.connected.is_set())

                history = client.history(f"m3c_legacy_{mode}")
                self.assertEqual(history["lastExecution"]["status"], "running")
                self.assertEqual(history["lastExecution"]["steps"], steps)
                if mode == "logical":
                    self.assertEqual(history["lastExecution"]["physicalAttempts"], physical_attempts)
                self.assertEqual(sum(message.get("role") == "user" for message in history["messages"]), 1)
                self.assertEqual(len(client.provider.requests), 1)

                client.provider.add(body=sse_text(f"{mode} recovered"))
                client.initial_gate.release()
                client.terminal(f"m3c_legacy_{mode}", "root")
                settled = client.event("execution.period.settled", lambda event: event["sessionID"] == f"m3c_legacy_{mode}")
                self.assertTrue(settled["periodID"])
                self.assertEqual(settled["outcome"], "succeeded")
                final = client.history(f"m3c_legacy_{mode}")
                self.assertEqual(final["lastExecution"]["status"], "completed")
                self.assertEqual([message["itemID"] for message in final["messages"] if message["role"] == "user"], ["root"])
                self.assertEqual(len(client.provider.requests), 1)
            finally:
                client.stop(graceful=False)

    def test_qualified_frontier_exhaustion_profiles_remain_bounded(self):
        if self.client.proc and self.client.proc.poll() is None:
            self.client.stop(graceful=False)
        for mode, port in (("physical", 18085), ("logical", 18085)):
            self.verify_jsonl_frontier_exhaustion(mode)
            fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-frontier-{mode}.sqlite"
            client = Client(
                self.temp.name,
                tool_policy="none",
                accounting=mode,
                recovery="managed",
                recovery_attempts=1,
                fixture=fixture,
                provider_port=port,
                model="m3c-old-frontier",
                directory="/tmp",
                timeout_ms=60000,
                max_active_sessions=1,
            )
            self.client = client
            try:
                history = client.history("m3c_frontier")
                execution = history["lastExecution"]
                self.assertEqual((execution["itemID"], execution["status"], execution["steps"]),
                                 ("a", "completed", 1))
                if mode == "logical":
                    self.assertEqual(execution["physicalAttempts"], 1)
                self.assertEqual([item["itemID"] for item in history["inbox"]], ["b", "c"])
                self.assertEqual(sum(message.get("role") == "assistant" and message.get("content") == "x" * 4011
                                     for message in history["messages"]), 1)
                self.assertTrue(client.provider.received.empty())
                self.assertEqual(len(client.provider.requests), 0)

                client.close_for_reopen()
                client.restart_profile(mode, "managed")
                time.sleep(0.2)
                self.assertEqual(len(client.provider.requests), 0)
            finally:
                if client.proc and client.proc.poll() is None:
                    client.stop(graceful=False)

    def test_qualified_frontier_continuation_profiles_preserve_limit(self):
        if self.client.proc and self.client.proc.poll() is None:
            self.client.stop(graceful=False)
        drain_id_hash = hashlib.sha256(("D" * 131072).encode()).hexdigest()
        for mode, port in (("physical", 18085), ("logical", 18085)):
            self.verify_jsonl_frontier_continuation(mode)
            fixture = RUST / "e2e" / "fixtures" / f"m3c-m3b-frontier-{mode}.sqlite"
            client = Client(
                self.temp.name,
                tool_policy="none",
                accounting=mode,
                recovery="managed",
                recovery_attempts=10,
                fixture=fixture,
                provider_port=port,
                model="m3c-old-frontier",
                directory="/tmp",
                timeout_ms=60000,
                max_active_sessions=1,
                initial_gate=True,
            )
            self.client = client
            try:
                request, held = client.provider.received.get(timeout=15)
                self.assertIs(held, client.initial_gate)
                self.assertEqual(request["model"], "m3c-old-frontier")
                self.assertTrue(client.connected.is_set())
                messages = request["messages"]
                self.assertEqual(sum(message.get("role") == "user" and message.get("content") == "frontier a"
                                     for message in messages), 1)
                self.assertEqual(sum(message.get("role") == "assistant" and message.get("content") == "x" * 4011
                                     for message in messages), 1)

                history = client.history("m3c_frontier")
                self.assertEqual((history["lastExecution"]["itemID"], history["lastExecution"]["status"]), ("b", "running"))

                client.provider.add(body=sse_text("frontier b complete"))
                client.initial_gate.release()
                terminal = client.event(
                    "execution.completed",
                    lambda event: event["sessionID"] == "m3c_frontier" and event["itemID"] == "b",
                )
                stopped = client.event("drain.stopped", lambda event: event["sessionID"] == "m3c_frontier")
                self.assertTrue(terminal["periodID"])
                self.assertEqual(len(stopped["drainID"]), 131072)
                self.assertEqual(hashlib.sha256(stopped["drainID"].encode()).hexdigest(), drain_id_hash)
                self.assertEqual((stopped["delivered"], stopped["reason"]), (2, "limit"))
                settled = client.event("execution.period.settled", lambda event: event["sessionID"] == "m3c_frontier")
                self.assertEqual(settled["periodID"], terminal["periodID"])
                self.assertEqual(settled["outcome"], "succeeded")
                history = client.history("m3c_frontier")
                self.assertEqual(history["lastExecution"]["status"], "completed")
                self.assertEqual([message["itemID"] for message in history["messages"] if message["role"] == "user"], ["a", "b"])
                self.assertEqual([item["itemID"] for item in history["inbox"]], ["c"])
                self.assertEqual(len(client.provider.requests), 1)

                client.close_for_reopen()
                client.restart_profile(mode, "managed")
                time.sleep(0.2)
                self.assertEqual(len(client.provider.requests), 1)
            finally:
                if client.proc and client.proc.poll() is None:
                    client.stop(graceful=False)

    def test_resume_joins_selected_period_and_returns_after_settlement(self):
        client = self.client
        client.create("joined")
        client.create("idle-probe")
        gate = client.provider.gate()
        client.prompt("joined", "first", "first prompt")

        _, held = client.provider.received.get(timeout=10)
        self.assertIs(held, gate)
        started = client.event("execution.period.started", lambda event: event["sessionID"] == "joined")
        root = client.event("execution.started", lambda event: event["sessionID"] == "joined")
        self.assertEqual(root["periodID"], started["periodID"])
        self.assertEqual(client.history("joined")["lastExecution"]["status"], "running")

        start = threading.Event()
        started_waiters = queue.Queue()

        def wait_command(op, ident, session="joined"):
            payload = json.dumps({"id": ident, "op": op, "sessionID": session}, separators=(",", ":")).encode()
            request = urllib.request.Request(
                client.url + "/experimental/m2/command",
                data=payload,
                headers={"Authorization": f"Bearer {client.token}", "Content-Type": "application/json"},
                method="POST",
            )
            started_waiters.put(ident)
            start.wait()
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        with ThreadPoolExecutor(max_workers=8) as pool:
            waiters = [("joined-resume", pool.submit(wait_command, "session.resume", "joined-resume"))]
            waiters.extend(
                (ident, pool.submit(wait_command, "session.awaitIdle", ident))
                for ident in (f"joined-idle-{index}" for index in range(7))
            )
            for _ in range(8):
                started_waiters.get(timeout=5)
            start.set()

            deadline = time.monotonic() + 5
            probe_id = 0
            while time.monotonic() < deadline:
                probe_id += 1
                status, reply = wait_command("session.awaitIdle", f"idle-probe-{probe_id}", "idle-probe")
                if status == 409:
                    self.assertEqual(reply["error"]["code"], "BUSY")
                    break
                self.assertEqual((status, reply.get("result")), (200, None))
            else:
                self.fail("public wait-slot probe did not observe BUSY while the joined period remained held")

            self.assertEqual(client.history("joined")["lastExecution"]["status"], "running")
            client.provider.add(body=sse_text("finished"))
            gate.release()
            for ident, waiter in waiters:
                status, reply = waiter.result(timeout=30)
                self.assertEqual((status, reply.get("ok"), reply.get("result")), (200, True, None))
                self.assertEqual(reply.get("id"), ident)

        terminal = client.event("execution.completed", lambda event: event["sessionID"] == "joined")
        settled = client.event("execution.period.settled", lambda event: event["sessionID"] == "joined")
        self.assertEqual(terminal["periodID"], started["periodID"])
        self.assertEqual(settled["periodID"], started["periodID"])
        self.assertEqual(settled["outcome"], "succeeded")
        self.assertIsNone(settled["code"])
        self.assertIsNone(settled["reason"])
        self.assertEqual(len(client.provider.requests), 1)
        history = client.history("joined")
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(
            [message["itemID"] for message in history["messages"] if message["role"] == "user"],
            ["first"],
        )
        self.assertEqual(history["inbox"], [])

    def test_input_wake_subsumes_steer_and_delivers_queued_input(self):
        client = self.client
        client.create("coalesced")
        gate = client.provider.gate()
        client.prompt("coalesced", "first", "first prompt")
        _, held = client.provider.received.get(timeout=10)
        self.assertIs(held, gate)

        client.assert_ok(*client.call("session.enqueue", "coalesced", "queued", itemID="queued", text="queued input"))
        client.assert_ok(*client.call("session.wake", "coalesced", "steer-wake", scope="steer"))
        client.assert_ok(*client.call("session.wake", "coalesced", "input-wake", scope="input"))

        client.provider.add(body=sse_text("first complete"))
        client.provider.add(body=sse_text("queued complete"))
        gate.release()
        queued_request, queued_response = client.provider.received.get(timeout=15)
        self.assertEqual(queued_response[0], 200)
        self.assertEqual(queued_request["model"], "m3b-public-test")
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "queued input"
                            for message in queued_request["messages"]))
        self.assertEqual(len(client.provider.requests), 2)
        client.terminal("coalesced", "queued")

    def test_idle_steer_wake_leaves_queued_input_parked_until_input_wake(self):
        client = self.client
        client.create("wake-scope")
        client.assert_ok(*client.call("session.enqueue", "wake-scope", itemID="queued", text="parked input"))

        client.assert_ok(*client.call("session.wake", "wake-scope", scope="steer"))
        client.assert_ok(*client.call("session.awaitIdle", "wake-scope"))
        self.assertTrue(client.provider.received.empty())
        self.assertEqual([item["itemID"] for item in client.history("wake-scope")["inbox"]], ["queued"])

        client.provider.add(body=sse_text("input delivered"))
        client.assert_ok(*client.call("session.wake", "wake-scope", scope="input"))
        request, response = client.provider.received.get(timeout=15)
        self.assertEqual(response[0], 200)
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "parked input"
                            for message in request["messages"]))
        self.assertEqual(len(client.provider.requests), 1)
        client.terminal("wake-scope", "queued")

    def test_interrupt_with_resume_runs_retained_steer_and_keeps_queue_parked(self):
        client = self.client
        client.create("interrupt-resume")
        gate = client.provider.gate()
        client.prompt("interrupt-resume", "root", "original root")
        client.provider.received.get(timeout=10)
        first_period = client.event("execution.period.started", lambda event: event["sessionID"] == "interrupt-resume")
        first_root = client.event("execution.started", lambda event: event["sessionID"] == "interrupt-resume")
        self.assertEqual(first_root["periodID"], first_period["periodID"])

        client.assert_ok(*client.call("session.steer", "interrupt-resume", itemID="steer", text="retained steer"))
        client.assert_ok(*client.call("session.enqueue", "interrupt-resume", itemID="queued", text="parked input"))
        client.provider.add(body=sse_text("interrupted response"))
        client.provider.add(body=sse_text("steer complete"))
        status, interrupted = client.call("session.interrupt", "interrupt-resume", resume=True)
        self.assertEqual((status, interrupted["result"]), (200, {"interrupted": True}))
        gate.release()
        interrupted_root = client.event(
            "execution.interrupted",
            lambda event: event["sessionID"] == "interrupt-resume" and event["itemID"] == "root",
        )
        self.assertEqual((interrupted_root["reason"], interrupted_root["periodID"]), ("user", first_period["periodID"]))
        first_settled = client.event(
            "execution.period.settled",
            lambda event: event["sessionID"] == "interrupt-resume" and event["periodID"] == first_period["periodID"],
        )
        self.assertEqual((first_settled["outcome"], first_settled["reason"]), ("interrupted", "user"))

        next_period = client.event(
            "execution.period.started",
            lambda event: event["sessionID"] == "interrupt-resume" and event["periodID"] != first_period["periodID"],
        )
        next_root = client.event(
            "execution.started",
            lambda event: event["sessionID"] == "interrupt-resume" and event["itemID"] == "steer",
        )
        self.assertEqual(next_root["periodID"], next_period["periodID"])
        request, response = client.provider.received.get(timeout=10)
        self.assertEqual(response[0], 200)
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "retained steer"
                            for message in request["messages"]))
        self.assertFalse(any(message.get("role") == "user" and message.get("content") == "parked input"
                             for message in request["messages"]))

        client.terminal("interrupt-resume", "steer")
        settled = client.event(
            "execution.period.settled",
            lambda event: event["sessionID"] == "interrupt-resume" and event["periodID"] == next_period["periodID"],
        )
        self.assertEqual(settled["outcome"], "succeeded")
        client.assert_ok(*client.call("session.awaitIdle", "interrupt-resume"))
        self.assertEqual([item["itemID"] for item in client.history("interrupt-resume")["inbox"]], ["queued"])
        self.assertEqual(len(client.provider.requests), 2)

    def test_wake_schema_unknown_sessions_and_forced_empty_history(self):
        client = self.client
        client.create("empty-history")

        status, invalid = client.call("session.wake", "empty-history", scope="invalid")
        self.assertEqual(status, 400)
        self.assertEqual(invalid["error"]["code"], "INVALID_REQUEST")
        for op, options in (
            ("session.wake", {"scope": 1}),
            ("session.interrupt", {"resume": "yes"}),
            ("session.interrupt", {"awaitSettlement": 1}),
        ):
            status, invalid = client.call(op, "empty-history", **options)
            self.assertEqual(status, 400)
            self.assertEqual(invalid["error"]["code"], "INVALID_REQUEST")
        status, missing = client.call("session.awaitIdle", "unknown-session")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")
        status, missing = client.call("session.wake", "unknown-session", scope="input")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")
        status, missing = client.call("session.execution.isActive", sessionID="unknown-session")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")
        status, missing = client.call("session.interrupt", "unknown-session")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["code"], "NOT_FOUND")
        self.assertEqual(client.call("session.interrupt", "empty-history")[1]["result"], {"interrupted": False})

        status, active = client.call("session.execution.active")
        self.assertEqual((status, active["result"]), (200, []))
        status, active = client.call("session.execution.isActive", sessionID="empty-history")
        self.assertEqual((status, active["result"]), (200, False))

        client.provider.add(body=sse_text("empty-history response"))
        client.assert_ok(*client.call("session.resume", "empty-history", "empty-history-resume"))
        request, response = client.provider.received.get(timeout=10)
        self.assertEqual(response[0], 200)
        self.assertFalse(any(message.get("role") == "user" for message in request["messages"]))
        history = client.history("empty-history")
        self.assertEqual(history["lastExecution"]["itemID"], None)
        self.assertEqual(history["lastExecution"]["status"], "completed")
        self.assertEqual(history["lastExecution"]["steps"], 1)
        self.assertFalse(any(message["role"] == "user" for message in history["messages"]))
        self.assertEqual(len(client.provider.requests), 1)

    def test_wait_slots_release_on_disconnect_and_correlate_repeated_ids(self):
        self.client.stop(graceful=False)
        client_root = tempfile.mkdtemp(prefix="m3c-qwait-", dir=self.temp.name)
        client = Client(client_root, tool_policy="none", recovery="off", timeout_ms=60000)
        self.client = client
        client.create("wait-a")
        client.create("wait-b")
        client.create("idle-probe")
        client.create("intent-session")
        status, queued_intent = client.call(
            "session.prompt", "intent-session", "intent-queued", itemID="intent-item", text="intent pending", resume=False
        )
        self.assertEqual((status, queued_intent["result"]),
                         (200, {"sessionID": "intent-session", "itemID": "intent-item"}))
        intent_before = client.history("intent-session")
        gate_a = None
        gate_b = None
        intent_gate = None
        released = {"wait-a": False, "wait-b": False, "intent": False}
        started_at = time.monotonic()

        def wait_command(op, session, ident):
            payload = json.dumps({"id": ident, "op": op, "sessionID": session}, separators=(",", ":")).encode()
            request = urllib.request.Request(
                client.url + "/experimental/m2/command",
                data=payload,
                headers={"Authorization": f"Bearer {client.token}", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        waits = []
        detached = None
        quota_witnesses = []

        def snapshot(stage, quota_witness=None):
            value = {"stage": stage, "elapsed_seconds": time.monotonic() - started_at,
                     "controlled_gate_releases": dict(released), "quota_witness": quota_witness,
                     "prior_busy_witnesses": list(quota_witnesses)}
            for label, operation in (
                ("active", lambda: client.call("session.execution.active")),
                ("wait_a_history", lambda: client.history("wait-a")),
                ("wait_b_history", lambda: client.history("wait-b")),
            ):
                try:
                    value[label] = operation()
                except BaseException as error:
                    value[label + "_error"] = type(error).__name__
            try:
                value["provider_arrivals"] = [
                    {"index": index, "model": request.get("model"),
                     "message_count": len(request.get("messages", []))}
                    for index, request in enumerate(client.provider.requests)
                ]
                value["provider_count"] = len(client.provider.requests)
            except BaseException as error:
                value["provider_arrivals_error"] = type(error).__name__
            records = [(f"request-{index:02d}", session, operation, ident, future)
                       for index, (session, operation, ident, future) in enumerate(waits, start=1)]
            records.append(("request-detached", "wait-a", "session.awaitIdle", "detached", None))
            value["waiters"] = []
            for label, session, operation, ident, future in records:
                record = {"label": label, "session": session, "operation": operation, "requested_id": ident,
                          "pending": future is None and detached is not None or
                                     future is not None and not future.done(),
                          "result": None, "error": None, "returned_id": None}
                if future is not None and future.done():
                    try:
                        record["result"] = future.result()
                        if isinstance(record["result"], tuple) and len(record["result"]) == 2:
                            record["returned_id"] = record["result"][1].get("id")
                    except BaseException as error:
                        record["error"] = type(error).__name__
                value["waiters"].append(record)
            artifacts = os.environ.get("OPENCODE_QWAIT_ARTIFACTS")
            if artifacts:
                try:
                    path = Path(artifacts) / "qwait-public-witnesses.jsonl"
                    with path.open("a", encoding="utf-8") as output:
                        output.write(json.dumps(value, sort_keys=True) + "\n")
                except BaseException:
                    pass
            return value

        def wait_for_full_quota(label):
            deadline = time.monotonic() + 5
            index = 0
            while time.monotonic() < deadline:
                index += 1
                status, reply = client.call("session.awaitIdle", "idle-probe", f"{label}-{index}")
                if status == 409:
                    self.assertEqual(reply["error"]["code"], "BUSY")
                    quota_witnesses.append(label)
                    snapshot(label, "observed BUSY")
                    return
                self.assertEqual((status, reply.get("result")), (200, None))
            evidence = snapshot(label, "missing BUSY")
            roots_running = all(
                evidence.get(key, {}).get("lastExecution", {}).get("status") == "running"
                for key in ("wait_a_history", "wait_b_history")
            )
            retained = [record for record in evidence.get("waiters", [])
                        if record["label"] != "request-detached"]
            pending = sum(record["pending"] for record in retained)
            settled = [record["label"] for record in retained if not record["pending"]]
            classification = "preconditions-invalidated" if not roots_running or settled else "admission-unverified"
            if roots_running and len(retained) == 8 and pending == 8:
                classification = "healthy-roots-and-eight-pending; slot admission remains unverified"
            self.fail(f"public wait-quota probe missed BUSY ({label}); classification={classification}, "
                      f"roots_running={roots_running}, pending_requests={pending}, settled_waiters={settled}, "
                      f"prior_BUSY_witnesses={quota_witnesses}; pending requests do not prove admitted slots")

        def wait_for_released_slot(label):
            deadline = time.monotonic() + 5
            index = 0
            while time.monotonic() < deadline:
                index += 1
                status, reply = client.call("session.awaitIdle", "idle-probe", f"{label}-{index}")
                if status == 200:
                    self.assertIsNone(reply.get("result"))
                    snapshot(label, "released slot observed")
                    return
                self.assertEqual((status, reply["error"]["code"]), (409, "BUSY"))
            self.fail(f"public wait-quota probe did not observe a released slot: {label}")

        phase = "root-setup"
        try:
            gate_a = client.provider.gate()
            client.prompt("wait-a", "root-a", "wait a")
            client.provider.received.get(timeout=10)
            gate_b = client.provider.gate()
            client.prompt("wait-b", "root-b", "wait b")
            client.provider.received.get(timeout=10)
            phase = "quota-sequence"
            pool = ThreadPoolExecutor(max_workers=9)
            released_a = False
            released_b = False
            failure = None
            try:
                waits.extend([
                    ("wait-a", "session.awaitIdle", ident,
                     pool.submit(wait_command, "session.awaitIdle", "wait-a", ident))
                    for ident in (0, "repeated", 0, "repeated")
                ])
                waits.extend(
                    ("wait-b", "session.resume", ident,
                     pool.submit(wait_command, "session.resume", "wait-b", ident))
                    for ident in ("0", "repeated", "0")
                )

                detached = http.client.HTTPConnection("127.0.0.1", urlsplit(client.url).port, timeout=5)
                detached.request(
                    "POST",
                    "/experimental/m2/command",
                    body=json.dumps({"id": "detached", "op": "session.awaitIdle", "sessionID": "wait-a"}),
                    headers={"Authorization": f"Bearer {client.token}", "Content-Type": "application/json"},
                )
                roots = snapshot("roots-running-before-quota", "pre-quota")
                self.assertEqual(roots["wait_a_history"]["lastExecution"]["status"], "running")
                self.assertEqual(roots["wait_b_history"]["lastExecution"]["status"], "running")
                self.assertEqual(roots["provider_count"], 2)
                wait_for_full_quota("before-disconnect")
                snapshot("eight-waiters-admitted")
                detached.close()
                detached = None
                wait_for_released_slot("after-disconnect")
                snapshot("detached-slot-released")
                waits.append(("wait-b", "session.resume", "repeated",
                              pool.submit(wait_command, "session.resume", "wait-b", "repeated")))
                wait_for_full_quota("after-replacement")
                replacement = snapshot("replacement-joined-and-quota-full", "observed BUSY")
                self.assertEqual(replacement["wait_a_history"]["lastExecution"]["status"], "running")
                self.assertEqual(replacement["wait_b_history"]["lastExecution"]["status"], "running")
                self.assertTrue(all(record["pending"] for record in replacement["waiters"]
                                    if record["label"] != "request-detached"))
                status, busy = client.call("session.awaitIdle", "wait-a", "ninth-wait")
                self.assertEqual(status, 409)
                self.assertEqual(busy["error"]["code"], "BUSY")
                self.assertEqual(client.history("wait-a")["lastExecution"]["status"], "running")
                status, intent_busy = client.call("session.resume", "intent-session", "ninth-intent-resume")
                self.assertEqual(status, 409)
                self.assertEqual(intent_busy["error"]["code"], "BUSY")
                self.assertEqual(client.history("intent-session"), intent_before)
                snapshot("ninth-waits-rejected")

                client.create("admission-only")
                status, admitted = client.call(
                    "session.prompt", "admission-only", "prompt-while-full", itemID="pending", text="pending", resume=False
                )
                self.assertEqual((status, admitted["result"]), (200, {"sessionID": "admission-only", "itemID": "pending"}))

                client.provider.add(body=sse_text("a complete"))
                gate_a.release()
                released_a = True
                released["wait-a"] = True
                for expected_session, expected_op, expected_id, future in waits[:4]:
                    status, reply = future.result(timeout=60)
                    self.assertEqual((status, reply["id"], reply["ok"], reply["result"]),
                                     (200, expected_id, True, None))
                self.assertTrue(all(not future.done() for _, _, _, future in waits[4:]))
                snapshot("a-settled-b-still-pending")

                client.provider.add(body=sse_text("b complete"))
                gate_b.release()
                released_b = True
                released["wait-b"] = True
                for expected_session, expected_op, expected_id, future in waits[4:]:
                    status, reply = future.result(timeout=60)
                    self.assertEqual((status, reply["id"], reply["ok"], reply["result"]),
                                     (200, expected_id, True, None))
                snapshot("b-settled")
                self.assertEqual([client.history("admission-only")["inbox"][0]["itemID"]], ["pending"])
                self.assertEqual(client.history("intent-session"), intent_before)
                status, active = client.call("session.execution.active")
                self.assertEqual(status, 200)
                self.assertNotIn("intent-session", active["result"])
                self.assertEqual(len(client.provider.requests), 2)
            except BaseException as error:
                failure = error
                try:
                    witness = snapshot("failure-diagnostics")
                    requests = [
                        {"session": session, "operation": op, "requested_id": ident,
                         "pending": not future.done(), "result": None, "error": None, "returned_id": None}
                        for session, op, ident, future in waits
                    ]
                    for record, (_, _, _, future) in zip(requests, waits):
                        if future.done():
                            try:
                                result = future.result()
                                record["result"] = result
                                record["returned_id"] = result[1].get("id")
                            except BaseException as diagnostic_error:
                                record["error"] = type(diagnostic_error).__name__
                    artifacts = os.environ.get("OPENCODE_QWAIT_ARTIFACTS")
                    if artifacts:
                        with (Path(artifacts) / "qwait-public-witnesses.jsonl").open("a", encoding="utf-8") as output:
                            output.write(json.dumps({"stage": "waiter-diagnostics", "snapshot": witness,
                                                     "requests": requests}, sort_keys=True) + "\n")
                except BaseException:
                    pass
                raise
            finally:
                if detached is not None:
                    detached.close()
                if not released_a:
                    gate_a.release()
                    released["wait-a"] = True
                if not released_b:
                    gate_b.release()
                    released["wait-b"] = True
                for _, _, _, future in waits:
                    if not future.done():
                        try:
                            future.result(timeout=60)
                        except BaseException:
                            if failure is None:
                                raise
                pool.shutdown(wait=True)

            phase = "explicit-intent"
            intent_gate = client.provider.gate()
            with ThreadPoolExecutor(max_workers=1) as intent_pool:
                resume = intent_pool.submit(
                    client.call, "session.resume", "intent-session", "accepted-intent-resume"
                )
                try:
                    request, held = client.provider.received.get(timeout=10)
                    self.assertIs(held, intent_gate)
                    self.assertTrue(any(message.get("role") == "user" and message.get("content") == "intent pending"
                                        for message in request["messages"]))
                    client.provider.add(body=sse_text("intent session completed"))
                    intent_gate.release()
                    released["intent"] = True
                    status, reply = resume.result(timeout=30)
                    self.assertEqual((status, reply["ok"], reply["result"]), (200, True, None))
                finally:
                    if not released["intent"]:
                        intent_gate.release()
                        released["intent"] = True
            self.assertEqual(client.history("intent-session")["lastExecution"]["status"], "completed")
            self.assertEqual(len(client.provider.requests), 3)
        except BaseException:
            try:
                snapshot(f"{phase}-failure-diagnostics")
            except BaseException:
                pass
            raise
        finally:
            if detached is not None:
                detached.close()
            for name, gate in (("wait-a", gate_a), ("wait-b", gate_b), ("intent", intent_gate)):
                if gate is not None and not released[name]:
                    gate.release()
                    released[name] = True


if __name__ == "__main__":
    unittest.main()
