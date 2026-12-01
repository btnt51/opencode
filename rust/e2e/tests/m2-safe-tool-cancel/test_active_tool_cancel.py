"""Public black-box tests for cancellation while the selected Effect hook is active."""

import concurrent.futures
import http.client
import http.server
import json
import os
import pathlib
import queue
import select
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse


STARTUP_TIMEOUT = 70
PLUGIN_TIMEOUT = 90
SETTLEMENT_TIMEOUT = 30
POLL_INTERVAL = 0.02


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError(f"required test environment variable is unset: {name}")
    path = pathlib.Path(value)
    if not path.is_absolute():
        raise AssertionError(f"{name} must be an absolute path")
    return path


class ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length))
        self.server.record(body)
        messages = body.get("messages", [])
        if messages and messages[-1].get("role") == "tool":
            chunk = {
                "choices": [
                    {"index": 0, "delta": {"content": "AFTER_CANCEL_OK"}, "finish_reason": "stop"}
                ]
            }
        else:
            chunk = {
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "echo-call",
                                    "type": "function",
                                    "function": {"name": "echo", "arguments": '{"text":"CANCEL_ECHO"}'},
                                }
                            ]
                        },
                        "finish_reason": "tool_calls",
                    }
                ]
            }
        payload = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format, *_args):
        return


class ProviderServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), ProviderHandler)
        self.requests = []
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)
        self._thread.start()

    def record(self, body):
        with self._lock:
            self.requests.append(body)

    def count_for(self, user_text):
        with self._lock:
            return sum(
                1
                for body in self.requests
                if next((message.get("content") for message in reversed(body.get("messages", []))
                         if message.get("role") == "user"), None) == user_text
            )

    def close(self):
        self.shutdown()
        self.server_close()
        self._thread.join(timeout=2)


class SseEvents:
    def __init__(self, base_url, token):
        self.events = queue.Queue()
        self.cache = []
        self.log = []
        self.stopped = threading.Event()
        self.ready = threading.Event()
        self.connection = None
        self.response = None
        self.error = None
        self.thread = threading.Thread(target=self._read, args=(base_url, token), daemon=True)
        self.thread.start()
        if not self.ready.wait(10):
            self.close()
            raise AssertionError("SSE subscription did not connect")
        if self.error:
            self.close()
            raise AssertionError("SSE subscription failed")
        try:
            connected = self.wait(lambda event: event.get("event") == "connected", 5)
        except Exception:
            self.close()
            raise
        if connected.get("protocol") != "m2b/2":
            self.close()
            raise AssertionError("SSE protocol version did not match the public contract")

    def _read(self, base_url, token):
        parsed = urllib.parse.urlsplit(base_url)
        self.connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)
        try:
            self.connection.request(
                "GET", "/experimental/m2/events", headers={"Authorization": f"Bearer {token}"}
            )
            self.response = self.connection.getresponse()
            if self.response.status != 200:
                self.error = "unexpected SSE response"
                self.ready.set()
                return
            self.ready.set()
            event_name = None
            data_lines = []
            while not self.stopped.is_set():
                line = self.response.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="strict").rstrip("\r\n")
                if not text:
                    if data_lines:
                        event = json.loads("\n".join(data_lines))
                        if event_name:
                            event["event"] = event_name
                        self.log.append(event)
                        self.events.put(event)
                    event_name = None
                    data_lines = []
                elif text.startswith("event:"):
                    event_name = text[6:].strip()
                elif text.startswith("data:"):
                    data_lines.append(text[5:].lstrip())
        except Exception:
            if not self.stopped.is_set():
                self.error = "SSE stream ended unexpectedly"
                self.ready.set()

    def wait(self, predicate, timeout):
        deadline = time.monotonic() + timeout
        for index, event in enumerate(self.cache):
            if predicate(event):
                return self.cache.pop(index)
        while time.monotonic() < deadline:
            try:
                event = self.events.get(timeout=min(0.1, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if predicate(event):
                return event
            self.cache.append(event)
        raise AssertionError("expected public event was not observed")

    def matching(self, predicate):
        return [event for event in self.cache if predicate(event)]

    def close(self):
        self.stopped.set()
        for resource in (self.response, self.connection):
            if resource:
                try:
                    resource.close()
                except Exception:
                    pass
        self.thread.join(timeout=3)
        if self.thread.is_alive():
            raise AssertionError("SSE reader thread did not stop after response and connection closure")


class JsonlCommands:
    def __init__(self, process):
        self.process = process
        self.events = queue.Queue()
        self.log = []
        self.waiters = {}
        self.lock = threading.Lock()
        self.write_lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.process.stdout:
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "id" in value:
                with self.lock:
                    waiter = self.waiters.get(str(value["id"]))
                if waiter:
                    waiter.put(value)
            elif "event" in value:
                self.log.append(value)
                self.events.put(value)

    def begin(self, request):
        response = queue.Queue(maxsize=1)
        request_id = str(request["id"])
        with self.lock:
            self.waiters[request_id] = response
        with self.write_lock:
            self.process.stdin.write(json.dumps(request) + "\n")
            self.process.stdin.flush()
        return request_id, response

    def finish(self, pending, timeout=SETTLEMENT_TIMEOUT):
        request_id, response = pending
        try:
            value = response.get(timeout=timeout)
        except queue.Empty as error:
            raise AssertionError("JSONL command did not complete within its public bound") from error
        finally:
            with self.lock:
                self.waiters.pop(request_id, None)
        if not value.get("ok"):
            raise AssertionError("public JSONL command returned an error")
        return value["result"]

    def command(self, request, timeout=SETTLEMENT_TIMEOUT):
        return self.finish(self.begin(request), timeout)

    def wait_event(self, predicate, timeout):
        deadline = time.monotonic() + timeout
        seen = []
        while time.monotonic() < deadline:
            try:
                event = self.events.get(timeout=min(0.1, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if predicate(event):
                for previous in seen:
                    self.events.put(previous)
                return event
            seen.append(event)
        for previous in seen:
            self.events.put(previous)
        raise AssertionError("expected public JSONL event was not observed")

    def close(self):
        self.reader.join(timeout=3)
        if self.reader.is_alive():
            try:
                self.process.stdout.close()
            except (OSError, ValueError):
                pass
            self.reader.join(timeout=3)
        if self.reader.is_alive():
            raise AssertionError("JSONL reader thread did not stop after process reap")


def make_plugin(project):
    plugin_file = project / "safe-echo-cancel.mjs"
    plugin_file.write_text(
        '''import { Plugin } from "@opencode/plugin/effect";
import { Effect } from "effect";

export default Plugin.define({
  id: "fixture.safe-echo-cancel",
  effect: (ctx) => Effect.gen(function* () {
    yield* ctx.tool.hook("execute.before", (event) => Effect.gen(function* () {
      if (event.tool !== "echo") return;
      const base = `${ctx.location.directory}/.cancel-${event.sessionID}`;
      if (yield* Effect.promise(() => Bun.file(`${base}-skip-hold`).exists())) return;
      yield* Effect.promise(() => Bun.write(`${base}-entered`, "entered"));
      yield* Effect.never.pipe(Effect.ensuring(Effect.gen(function* () {
        yield* Effect.promise(() => Bun.write(`${base}-cleanup-entered`, "cleanup"));
        while (!(yield* Effect.promise(() => Bun.file(`${base}-release`).exists()))) {
          yield* Effect.sleep("10 millis");
        }
        yield* Effect.promise(() => Bun.write(`${base}-cleanup-complete`, "complete"));
      })));
    }));
  }),
});
''',
        encoding="utf-8",
    )
    return plugin_file


class RunningAgent:
    def __init__(self, mode, accounting, root, provider):
        self.mode = mode
        self.accounting = accounting
        self.root = root
        self.project = root / "project"
        self.project.mkdir()
        self.db = root / "state.db"
        self.provider = provider
        self.plugin = make_plugin(self.project)
        self.process = None
        self.commands = None
        self.events = None
        self.base_url = None
        self.token = "safeCancellationToken_0123456789abcdef"
        bun = required_env("OPENCODE_BUN")
        host = required_env("OPENCODE_BRIDGE_HOST")
        plugin_root = required_env("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = required_env("OPENCODE_TEST_EFFECT_ROOT")
        modules = self.project / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        (modules / "@opencode" / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (modules / "effect").symlink_to(effect_root, target_is_directory=True)
        wrapper = root / "bun-wrapper"
        wrapper.write_text(
            "#!/bin/sh\nexec \"$OPENCODE_BUN\" --no-install --no-env-file \"$@\"\n",
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        binary = required_env("OPENCODE_RUST_BIN")
        if mode == "jsonl":
            command = [
                str(binary), "agent", "--db", str(self.db), "--directory", str(self.project),
                "--base-url", f"http://127.0.0.1:{provider.server_port}/v1", "--model", "fixture-model",
                "--bun", str(wrapper), "--host", str(host), "--tool-policy", "auto",
            ]
        else:
            command = [
                str(binary), "serve", "--db", str(self.db), "--directory", str(self.project),
                "--base-url", f"http://127.0.0.1:{provider.server_port}/v1", "--model", "fixture-model",
                "--bun", str(wrapper), "--host", str(host), "--tool-policy", "auto", "--port", "0",
            ]
            self.process_env = os.environ.copy()
            self.process_env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        if accounting == "logical":
            command.extend(["--step-accounting", "logical"])
        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            env=getattr(self, "process_env", os.environ.copy()),
        )
        ready_ready, _, _ = select.select([self.process.stdout], [], [], STARTUP_TIMEOUT)
        if not ready_ready:
            self.close()
            raise AssertionError("agent readiness exceeded the public startup bound")
        ready_line = self.process.stdout.readline().strip()
        try:
            ready = json.loads(ready_line)
        except json.JSONDecodeError as error:
            self.close()
            raise AssertionError("agent did not emit valid public readiness JSON") from error
        if mode == "jsonl":
            if ready != {"event": "ready", "protocol": "m2a/2"}:
                self.close()
                raise AssertionError("JSONL readiness did not match the public contract")
            self.commands = JsonlCommands(self.process)
        else:
            if ready.get("event") != "ready" or ready.get("protocol") != "m2b/2":
                self.close()
                raise AssertionError("HTTP readiness did not match the public contract")
            self.base_url = ready.get("url")
            if not isinstance(self.base_url, str):
                self.close()
                raise AssertionError("HTTP readiness omitted its public URL")
            self.events = SseEvents(self.base_url, self.token)

    def request(self, request, timeout=SETTLEMENT_TIMEOUT):
        if self.mode == "jsonl":
            return self.commands.command(request, timeout)
        body = json.dumps(request).encode()
        parsed = urllib.parse.urlsplit(self.base_url)
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
        connection.request(
            "POST", "/experimental/m2/command", body=body,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        payload = json.loads(response.read())
        connection.close()
        if response.status != 200 or not payload.get("ok"):
            raise AssertionError("public HTTP command returned an error")
        return payload["result"]

    def begin(self, request):
        if self.mode == "jsonl":
            return self.commands.begin(request)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        return executor, executor.submit(self.request, request)

    def finish(self, pending, timeout=SETTLEMENT_TIMEOUT):
        if self.mode == "jsonl":
            return self.commands.finish(pending, timeout)
        executor, future = pending
        try:
            return future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            raise AssertionError("HTTP command did not complete within its public bound")
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def event(self, predicate, timeout=SETTLEMENT_TIMEOUT):
        if self.mode == "http":
            return self.events.wait(predicate, timeout)
        return self.commands.wait_event(predicate, timeout)

    def close(self):
        if self.process and self.process.poll() is None:
            try:
                if self.mode == "http" and self.base_url:
                    self.request({"id": "close", "op": "close"}, 5)
                elif self.mode == "jsonl" and self.commands:
                    self.request({"id": "close", "op": "close"}, 5)
            except Exception:
                pass
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)
        cleanup_errors = []
        for resource in (self.events, self.commands):
            if resource:
                try:
                    resource.close()
                except Exception as error:
                    cleanup_errors.append(error)
        if self.process:
            for stream in (self.process.stdin, self.process.stdout):
                if stream:
                    try:
                        stream.close()
                    except (OSError, ValueError):
                        pass
        if cleanup_errors:
            raise cleanup_errors[0]


def marker(project, session_id, suffix):
    return project / f".cancel-{session_id}-{suffix}"


def wait_for_file(path, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return
        time.sleep(POLL_INTERVAL)
    raise AssertionError("expected public Effect hook marker was not published")


def wait_until(predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(POLL_INTERVAL)
    raise AssertionError("expected public state transition was not observed")


class ActiveToolCancelTests(unittest.TestCase):
    maxDiff = None

    def test_settling_and_nonsettling_interrupt_in_physical_and_logical_profiles(self):
        required_env("OPENCODE_RUST_BIN")
        for mode, accounting in (("jsonl", "physical"), ("http", "logical")):
            with self.subTest(mode=mode, accounting=accounting):
                self._exercise_profile(mode, accounting)

    def _exercise_profile(self, mode, accounting):
        with tempfile.TemporaryDirectory(prefix="m2-safe-tool-cancel-") as temporary:
            root = pathlib.Path(temporary)
            provider = ProviderServer()
            agent = None
            try:
                agent = RunningAgent(mode, accounting, root, provider)
                target = f"target_{mode}"
                neighbor = f"neighbor_{mode}"
                agent.request({"id": "create-target", "op": "session.create", "sessionID": target,
                               "plugins": {"mode": "effect", "paths": [str(agent.plugin)]}})
                agent.request({"id": "create-neighbor", "op": "session.create", "sessionID": neighbor,
                               "plugins": {"mode": "effect", "paths": [str(agent.plugin)]}})

                # Subscribe before admission so the live terminal cannot be missed.
                if mode == "http":
                    self.assertIsNotNone(agent.events)
                agent.request({"id": "target-prompt", "op": "session.prompt", "sessionID": target,
                               "itemID": "cancel-item", "text": "CANCEL_TARGET"})
                wait_for_file(marker(agent.project, target, "entered"), PLUGIN_TIMEOUT)
                self.assertEqual(provider.count_for("CANCEL_TARGET"), 1)

                settling = agent.begin({"id": "settling-interrupt", "op": "session.interrupt",
                                        "sessionID": target, "awaitSettlement": True, "resume": False})
                wait_for_file(marker(agent.project, target, "cleanup-entered"), PLUGIN_TIMEOUT)
                if mode == "http":
                    self.assertFalse(settling[1].done(), "settling interrupt resolved before Effect cleanup")
                else:
                    self.assertTrue(settling[1].empty(), "settling interrupt resolved before Effect cleanup")
                # Ordinary reads and an idempotent admission retry remain serviceable while cleanup is held.
                agent.request({"id": "target-history-during-cleanup", "op": "session.history", "sessionID": target})
                agent.request({"id": "neighbor-history-during-cleanup", "op": "session.history", "sessionID": neighbor})
                self.assertEqual(agent.request({"id": "target-prompt-retry", "op": "session.prompt",
                                                "sessionID": target, "itemID": "cancel-item",
                                                "text": "CANCEL_TARGET"}),
                                 {"sessionID": target, "itemID": "cancel-item"})
                marker(agent.project, neighbor, "skip-hold").write_text("skip", encoding="utf-8")
                agent.request({"id": "neighbor-prompt-during-cleanup", "op": "session.prompt",
                               "sessionID": neighbor, "itemID": "neighbor-item", "text": "NEIGHBOR_PROMPT"})
                if mode == "http":
                    self.assertFalse(settling[1].done(), "settling interrupt resolved before cleanup release")
                else:
                    self.assertTrue(settling[1].empty(), "settling interrupt resolved before cleanup release")
                marker(agent.project, target, "release").write_text("release", encoding="utf-8")
                wait_for_file(marker(agent.project, target, "cleanup-complete"), SETTLEMENT_TIMEOUT)
                self.assertEqual(agent.finish(settling), {"interrupted": True})

                terminal = agent.event(
                    lambda event: event.get("event") == "execution.interrupted"
                    and event.get("sessionID") == target and event.get("itemID") == "cancel-item",
                    PLUGIN_TIMEOUT,
                )
                self.assertEqual(terminal.get("reason"), "user")
                self.assertIsInstance(terminal.get("periodID"), str)
                self.assertTrue(terminal["periodID"])
                period = agent.event(
                    lambda event: event.get("event") == "execution.period.settled"
                    and event.get("sessionID") == target and event.get("outcome") == "interrupted",
                    SETTLEMENT_TIMEOUT,
                )
                self.assertEqual(period.get("reason"), "user")
                self.assertIsNone(period.get("code"))
                self.assertEqual(period.get("periodID"), terminal.get("periodID"))
                agent.request({"id": "target-await-idle-after-settlement", "op": "session.awaitIdle",
                               "sessionID": target})
                self.assertFalse(agent.request({"id": "target-is-active-after-settlement",
                                                "op": "session.execution.isActive", "sessionID": target}))
                self.assertNotIn(target, agent.request({"id": "active-after-target-settlement",
                                                        "op": "session.execution.active"}))

                # Public RPCs and the other Session remain usable during the target's cleanup gate.
                history = agent.request({"id": "target-history", "op": "session.history", "sessionID": target})
                self.assertEqual(history["lastExecution"]["status"], "interrupted")
                self.assertEqual(history["lastExecution"]["reason"], "user")
                self.assertFalse(any(message.get("role") == "tool" and message.get("name") == "echo"
                                     for message in history["messages"]))
                self.assertEqual(provider.count_for("CANCEL_TARGET"), 1)
                event_log = agent.events.log if mode == "http" else agent.commands.log
                canceled_terminals = [
                    event for event in event_log
                    if event.get("sessionID") == target and event.get("itemID") == "cancel-item"
                    and event.get("event") in {"execution.completed", "execution.failed", "execution.interrupted"}
                ]
                self.assertEqual(len(canceled_terminals), 1)
                self.assertEqual(canceled_terminals[0].get("event"), "execution.interrupted")
                self.assertFalse(any(
                    event.get("sessionID") == target and event.get("itemID") == "cancel-item"
                    and event.get("event") == "tool.completed" for event in event_log
                ))

                # Work admitted for a second Session while cleanup was held still completes afterward.
                agent.event(lambda event: event.get("event") == "execution.completed"
                            and event.get("sessionID") == neighbor and event.get("itemID") == "neighbor-item",
                            PLUGIN_TIMEOUT)
                wait_until(lambda: provider.count_for("NEIGHBOR_PROMPT") == 2, SETTLEMENT_TIMEOUT)

                # The same Session can execute a later prompt successfully; the selected plugin is still loaded.
                marker(agent.project, target, "skip-hold").write_text("skip", encoding="utf-8")
                agent.request({"id": "recovery-prompt", "op": "session.prompt", "sessionID": target,
                               "itemID": "recovery-item", "text": "RECOVERY_PROMPT"})
                recovered = agent.event(
                    lambda event: event.get("event") == "execution.completed"
                    and event.get("sessionID") == target and event.get("itemID") == "recovery-item",
                    PLUGIN_TIMEOUT,
                )
                self.assertIsNotNone(recovered)
                wait_until(lambda: provider.count_for("RECOVERY_PROMPT") == 2, SETTLEMENT_TIMEOUT)
                history = agent.request({"id": "recovery-history", "op": "session.history", "sessionID": target})
                self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "AFTER_CANCEL_OK"
                                    for message in history["messages"]))

                # Completion is a root event; await period/Session idleness before the idle no-op check.
                agent.request({"id": "target-await-idle", "op": "session.awaitIdle", "sessionID": target})
                idle_interrupt = agent.request({"id": "idle-interrupt", "op": "session.interrupt",
                                                "sessionID": target, "awaitSettlement": True, "resume": False})
                self.assertEqual(idle_interrupt, {"interrupted": False})

                # Preserve the non-settling form: it returns after accepting cancellation while cleanup is held.
                nonsettle = f"nonsettle_{mode}"
                agent.request({"id": "create-nonsettle", "op": "session.create", "sessionID": nonsettle,
                               "plugins": {"mode": "effect", "paths": [str(agent.plugin)]}})
                agent.request({"id": "nonsettle-prompt", "op": "session.prompt", "sessionID": nonsettle,
                               "itemID": "nonsettle-item", "text": "NONSETTLE_TARGET"})
                wait_for_file(marker(agent.project, nonsettle, "entered"), PLUGIN_TIMEOUT)
                response = agent.request({"id": "nonsettling-interrupt", "op": "session.interrupt",
                                          "sessionID": nonsettle, "resume": False}, 5)
                self.assertEqual(response, {"interrupted": True})
                wait_for_file(marker(agent.project, nonsettle, "cleanup-entered"), PLUGIN_TIMEOUT)
                self.assertFalse(marker(agent.project, nonsettle, "cleanup-complete").exists())
                marker(agent.project, nonsettle, "release").write_text("release", encoding="utf-8")
                wait_for_file(marker(agent.project, nonsettle, "cleanup-complete"), SETTLEMENT_TIMEOUT)
                agent.request({"id": "nonsettle-idle", "op": "session.awaitIdle", "sessionID": nonsettle})
                self.assertFalse(agent.request({"id": "nonsettle-is-active", "op": "session.execution.isActive",
                                                "sessionID": nonsettle}))
                self.assertNotIn(nonsettle, agent.request({"id": "active-after-nonsettle",
                                                          "op": "session.execution.active"}))
                self.assertEqual(provider.count_for("NONSETTLE_TARGET"), 1)
                for session_id in (target, neighbor, nonsettle):
                    agent.request({"id": f"final-idle-{session_id}", "op": "session.awaitIdle",
                                   "sessionID": session_id})
                self.assertEqual(agent.request({"id": "active-after-all-idle", "op": "session.execution.active"}), [])
            finally:
                if agent:
                    # Release every test gate before closing the owned process/stream.
                    for session_id in ("target_" + mode, "nonsettle_" + mode):
                        try:
                            marker(agent.project, session_id, "release").write_text("release", encoding="utf-8")
                        except OSError:
                            pass
                    agent.close()
                provider.close()


if __name__ == "__main__":
    unittest.main()
