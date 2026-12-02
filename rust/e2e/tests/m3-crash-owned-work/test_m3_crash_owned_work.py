"""Public CLI recovery coverage for a process killed during an owned echo callback."""

import http.server
import json
import os
import pathlib
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest


STARTUP_TIMEOUT = 70
EVENT_TIMEOUT = 20
COMMAND_TIMEOUT = 30
GATE_TIMEOUT_MS = 60_000
TOKEN = "m3_crash_owned_work_token_0123456789"
MODEL = "m3-crash-owned-work"
ECHO_TEXT = "M3_CW_FIXED_ECHO_TEXT"
EXECUTE_TEXT = "JS:" + ECHO_TEXT
ROOT_TEXT = "run the fixed echo fixture call"
RECOVERY_NOTICE = "The server restarted while you were working. Continue from where you left off without repeating completed work."


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise AssertionError(f"required test environment variable is unset: {name}")
    path = pathlib.Path(value)
    if not path.is_absolute():
        raise AssertionError(f"{name} must be an absolute path")
    return path


def owned_process_tree(root_pid):
    parents = {}
    for stat_path in pathlib.Path("/proc").glob("[0-9]*/stat"):
        try:
            raw = stat_path.read_text(encoding="utf-8", errors="replace")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        pid_text, rest = raw.split(" (", 1)
        pid = int(pid_text)
        fields = rest.rsplit(")", 1)[1].split()
        parents[pid] = {"ppid": int(fields[1]), "pgid": int(fields[2]), "state": fields[0],
                        "start_time": fields[19]}
    descendants = {root_pid}
    while True:
        children = {pid for pid, row in parents.items() if row["ppid"] in descendants}
        updated = descendants | children
        if updated == descendants:
            break
        descendants = updated
    return {pid: parents[pid] for pid in descendants if pid in parents}


def process_rows(pids):
    rows = {}
    for pid in pids:
        stat_path = pathlib.Path(f"/proc/{pid}/stat")
        try:
            raw = stat_path.read_text(encoding="utf-8", errors="replace")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        fields = raw.rsplit(")", 1)[1].split()
        rows[pid] = {"state": fields[0], "ppid": int(fields[1]), "pgid": int(fields[2]),
                     "start_time": fields[19]}
    return rows


def observe_callback_exit(pid, start_time, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        row = process_rows([pid]).get(pid)
        if row is None:
            return {"state": "exited", "pid_reused": False}
        if row["start_time"] != start_time:
            return {"state": "pid-reused", "pid_reused": True}
        if row["state"] in {"Z", "X"}:
            return {"state": row["state"], "pid_reused": False}
        time.sleep(0.02)
    return {"state": "live", "pid_reused": False}


def cleanup_confirmed_callback(pid, start_time):
    row = process_rows([pid]).get(pid)
    if row is None:
        return {"state": "exited", "signal_sent": False}
    if row["start_time"] != start_time:
        return {"state": "pid-reused", "signal_sent": False}
    if row["state"] in {"Z", "X"}:
        return {"state": row["state"], "signal_sent": False}
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        raise AssertionError("safe targeted cleanup requires PID file descriptors")
    pidfd = os.pidfd_open(pid)
    signal_sent = False
    try:
        row = process_rows([pid]).get(pid)
        if row and row["start_time"] == start_time and row["state"] not in {"Z", "X"}:
            signal.pidfd_send_signal(pidfd, signal.SIGKILL)
            signal_sent = True
    finally:
        os.close(pidfd)
    result = observe_callback_exit(pid, start_time, 5)
    return {**result, "signal_sent": signal_sent}


def stop_owned_agent(agent, release, entry_path, confirmed_callback=None):
    release.write_text("release", encoding="utf-8")
    callback = confirmed_callback
    if callback is None and entry_path.exists():
        try:
            pid = int(entry_path.read_text(encoding="utf-8").split(":", 1)[0])
            if pid in owned_process_tree(agent.process.pid):
                row = process_rows([pid]).get(pid)
                if row:
                    callback = (pid, row["start_time"])
        except (OSError, ValueError):
            callback = None
    if callback:
        observe_callback_exit(callback[0], callback[1], 0.5)
    agent.kill_owner_without_callback()
    if callback:
        return cleanup_confirmed_callback(callback[0], callback[1])
    return None


def close_owned_pipes(process):
    for pipe in (process.stdin, process.stdout):
        if pipe and not pipe.closed:
            pipe.close()


class ControlledProvider:
    """Loopback provider that emits one fixed echo call, then a fixed final answer."""

    def __init__(self):
        self.requests = queue.Queue()
        self.lock = threading.Lock()
        self.count = 0
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length))
                with owner.lock:
                    owner.count += 1
                    number = owner.count
                owner.requests.put({"number": number, "body": body})
                if number == 1:
                    delta = {"tool_calls": [{"index": 0, "id": "cw-original-call", "type": "function",
                                               "function": {"name": "echo", "arguments": json.dumps({"text": ECHO_TEXT})}}]}
                    finish = "tool_calls"
                else:
                    delta = {"content": "M3_CW_RECOVERED"}
                    finish = "stop"
                chunk = {"id": "cw-fixture", "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
                payload = ("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                try:
                    self.wfile.write(payload)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *_args):
                return

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def next_request(self, timeout=EVENT_TIMEOUT):
        return self.requests.get(timeout=timeout)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        if self.thread.is_alive():
            raise AssertionError("loopback provider did not stop")


class NativeAgent:
    def __init__(self, root, provider, plugin, binary, bun, bridge, accounting):
        self.root = root
        self.project = root / "project"
        self.project.mkdir(exist_ok=True)
        self.db = root / "state.sqlite"
        self.replies = {}
        self.events = queue.Queue()
        self.event_log = []
        self.lock = threading.Lock()
        self.command_id = 0
        self.ready_queue = queue.Queue(maxsize=1)
        env = os.environ.copy()
        env["OPENCODE_RUST_HTTP_TOKEN"] = TOKEN
        wrapper = root / "bun-wrapper"
        wrapper.write_text(
            "#!/bin/sh\nexec \"$OPENCODE_BUN\" --no-install --no-env-file \"$@\"\n",
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        env["OPENCODE_BUN"] = str(bun)
        args = [str(binary), "agent", "--db", str(self.db), "--directory", str(self.project),
                "--base-url", provider.url, "--model", MODEL, "--bun", str(wrapper), "--host", str(bridge),
                "--tool-policy", "auto", "--restart-recovery", "managed"]
        if accounting == "logical":
            args.extend(["--step-accounting", "logical"])
        self.process = subprocess.Popen(
            args,
            cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1, env=env, start_new_session=True,
        )
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            ready = self.ready_queue.get(timeout=STARTUP_TIMEOUT)
        except queue.Empty:
            self.kill_owner_without_callback()
            raise AssertionError("native CLI startup exceeded its public bound")
        if ready != {"event": "ready", "protocol": "m2a/2"}:
            self.kill_owner_without_callback()
            raise AssertionError("native CLI readiness did not match the public protocol")
        self.plugin = plugin

    def _read(self):
        for line in self.process.stdout:
            try:
                frame = json.loads(line)
            except json.JSONDecodeError:
                continue
            if frame.get("event") == "ready":
                self.ready_queue.put(frame)
            elif "id" in frame:
                with self.lock:
                    waiter = self.replies.get(str(frame["id"]))
                if waiter:
                    waiter.put(frame)
            elif "event" in frame:
                self.event_log.append(frame)
                self.events.put(frame)

    def begin(self, request):
        waiter = queue.Queue(maxsize=1)
        request_id = str(request["id"])
        with self.lock:
            self.replies[request_id] = waiter
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        return request_id, waiter

    def command(self, operation, **fields):
        with self.lock:
            self.command_id += 1
            request_id = f"cw-{self.command_id}"
        pending = self.begin({"id": request_id, "op": operation, **fields})
        try:
            reply = pending[1].get(timeout=COMMAND_TIMEOUT)
        except queue.Empty as error:
            raise AssertionError("public CLI command exceeded its bounded wait") from error
        finally:
            with self.lock:
                self.replies.pop(pending[0], None)
        if not reply.get("ok"):
            raise AssertionError("public CLI command returned an error")
        return reply["result"]

    def wait_event(self, predicate, timeout=EVENT_TIMEOUT):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                event = self.events.get(timeout=min(0.1, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if predicate(event):
                return event
        raise AssertionError("expected public CLI event was not observed within its bound")

    def kill_owner(self, callback_pid, callback_start_time):
        tree = owned_process_tree(self.process.pid)
        if callback_pid not in tree:
            raise AssertionError("callback process was not a descendant of the native CLI owner")
        if self.process.poll() is None:
            self.process.kill()
        code = self.process.wait(timeout=10)
        self.reader.join(timeout=3)
        reader_alive = self.reader.is_alive()
        close_owned_pipes(self.process)
        if reader_alive:
            raise AssertionError("native CLI reader did not stop after owner kill")
        if code != -signal.SIGKILL:
            raise AssertionError("native CLI owner did not exit from SIGKILL")
        return {"exit": code, "tree": tree,
                "callback_exit": observe_callback_exit(callback_pid, callback_start_time, 5)}

    def kill_owner_without_callback(self):
        if self.process.poll() is None:
            self.process.kill()
        code = self.process.wait(timeout=10)
        self.reader.join(timeout=3)
        reader_alive = self.reader.is_alive()
        close_owned_pipes(self.process)
        if reader_alive:
            raise AssertionError("native CLI reader did not stop after owner kill")
        return code

    def close(self):
        self.command("close")
        code = self.process.wait(timeout=10)
        self.reader.join(timeout=3)
        reader_alive = self.reader.is_alive()
        close_owned_pipes(self.process)
        if code != 0 or reader_alive:
            raise AssertionError("native CLI did not close cleanly")
        return code


def wait_for_marker(path, timeout=COMMAND_TIMEOUT):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return path.read_text(encoding="utf-8")
        time.sleep(0.02)
    raise AssertionError("expected callback marker was not published within its bound")


def make_plugin(project):
    plugin = project / "crash-owned-work.mjs"
    plugin.write_text(
        f'''import {{ randomUUID }} from "node:crypto";

const echoText = "{EXECUTE_TEXT}";
const gateTimeout = {GATE_TIMEOUT_MS};

export default {{
  id: "fixture.m3-crash-owned-work",
  async setup(ctx) {{
    await ctx.tool.transform((editor) => editor.update("echo", (tool) => {{
      tool.execute = async (input, _context) => {{
        if (input.text !== echoText) throw new Error("unexpected fixture input");
        const base = `${{ctx.location.directory}}/.m3-crash-owned-work`;
        const invocation = `${{process.pid}}:${{randomUUID()}}`;
        await Bun.write(`${{base}}-entry`, invocation);
        const deadline = Date.now() + gateTimeout;
        while (Date.now() < deadline) {{
          if (await Bun.file(`${{base}}-release`).exists()) return {{ content: input.text }};
          await Bun.write(`${{base}}-heartbeat`, `${{invocation}}:${{Date.now()}}`);
          await new Promise((resolve) => setTimeout(resolve, 50));
        }}
        throw new Error("owned fixture gate exceeded its bound");
      }};
    }}));
  }},
}};
''',
        encoding="utf-8",
    )
    return plugin


def primary_after_system(messages):
    index = 0
    while index < len(messages) and messages[index].get("role") == "system":
        index += 1
    return messages[:index], messages[index:]


class CrashOwnedWorkTests(unittest.TestCase):
    def test_recovery_after_sigkill_inside_echo_callback_physical(self):
        self._exercise("physical")

    def test_recovery_after_sigkill_inside_echo_callback_logical(self):
        self._exercise("logical")

    def _exercise(self, accounting):
        binary = required_env("OPENCODE_RUST_BIN")
        bun = required_env("OPENCODE_BUN")
        bridge = required_env("OPENCODE_BRIDGE_HOST")
        plugin_root = required_env("OPENCODE_TEST_PLUGIN_ROOT")
        receipt_path = required_env("OPENCODE_M3_CRASH_OWNED_RECEIPT")
        receipt = {"requirement_ids": ["CW-R01", "CW-R02", "CW-R03", "CW-R05"],
                   "accounting": accounting}
        with tempfile.TemporaryDirectory(prefix="m3-crash-owned-work-") as temporary:
            root = pathlib.Path(temporary)
            project = root / "project"
            project.mkdir()
            modules = project / "node_modules"
            (modules / "@opencode").mkdir(parents=True)
            (modules / "@opencode" / "plugin").symlink_to(plugin_root, target_is_directory=True)
            plugin = make_plugin(project)
            provider = ControlledProvider()
            owner = None
            recovered = None
            terminal = None
            terminal_again = None
            release = project / ".m3-crash-owned-work-release"
            entry_path = project / ".m3-crash-owned-work-entry"
            heartbeat_path = project / ".m3-crash-owned-work-heartbeat"
            callback_identity = None
            try:
                owner = NativeAgent(root, provider, plugin, binary, bun, bridge, accounting)
                owner.command("session.create", sessionID="crash-session",
                              plugins={"mode": "promise", "paths": [str(plugin)]})
                owner.command("session.prompt", sessionID="crash-session", itemID="root-item", text=ROOT_TEXT)
                initial = provider.next_request()
                self.assertEqual(initial["number"], 1)
                initial_user_messages = [message for message in initial["body"].get("messages", [])
                                         if message.get("role") == "user"]
                self.assertEqual(len(initial_user_messages), 1)
                wait_for_marker(entry_path)
                first_heartbeat = wait_for_marker(heartbeat_path)
                deadline = time.monotonic() + COMMAND_TIMEOUT
                while time.monotonic() < deadline and wait_for_marker(heartbeat_path) == first_heartbeat:
                    time.sleep(0.02)
                second_heartbeat = wait_for_marker(heartbeat_path)
                self.assertNotEqual(second_heartbeat, first_heartbeat)
                self.assertFalse(release.exists())
                history = owner.command("session.history", sessionID="crash-session")
                original_messages = history.get("messages", [])
                self.assertEqual(sum(message.get("role") == "user" for message in original_messages), 1)
                original_assistant = [message for message in original_messages
                                      if message.get("role") == "assistant" and message.get("tool_calls")]
                self.assertEqual(len(original_assistant), 1)
                original_call = original_assistant[0]["tool_calls"][0]
                self.assertEqual(original_call["function"]["name"], "echo")
                self.assertEqual(json.loads(original_call["function"]["arguments"]), {"text": ECHO_TEXT})
                entry_pid, entry_uuid = wait_for_marker(entry_path).split(":", 1)
                entry_pid = int(entry_pid)
                self.assertTrue(entry_uuid)
                heartbeat_pid, heartbeat_uuid, _ = second_heartbeat.split(":", 2)
                self.assertEqual((int(heartbeat_pid), heartbeat_uuid), (entry_pid, entry_uuid))
                self.assertEqual(original_call.get("id"), "cw-original-call")
                self.assertFalse(any(message.get("role") == "tool" for message in original_messages))
                prekill_tree = owned_process_tree(owner.process.pid)
                self.assertIn(entry_pid, prekill_tree)
                callback_row = process_rows([entry_pid])[entry_pid]
                callback_identity = (entry_pid, callback_row["start_time"])
                self.assertEqual(prekill_tree[entry_pid]["start_time"], callback_row["start_time"])
                receipt.update({"owner_pid": owner.process.pid,
                               "owner_pgid": prekill_tree[owner.process.pid]["pgid"],
                               "entry_pid": entry_pid, "entry_uuid": entry_uuid,
                               "callback_start_time": callback_row["start_time"],
                               "callback_pgid": callback_row["pgid"],
                               "heartbeat_observed_first": first_heartbeat,
                               "heartbeat_observed_second": second_heartbeat,
                               "release_absent_before_kill": not release.exists()})
                heartbeat = heartbeat_path.read_text(encoding="utf-8")
                receipt["heartbeat_before_kill"] = heartbeat
                heartbeat_pid, heartbeat_uuid, _ = heartbeat.split(":", 2)
                self.assertEqual((int(heartbeat_pid), heartbeat_uuid), (entry_pid, entry_uuid))

                owner_receipt = owner.kill_owner(entry_pid, callback_row["start_time"])
                receipt["owner_exit"] = owner_receipt["exit"]
                receipt["prekill_process_tree"] = {
                    str(pid): row for pid, row in owner_receipt["tree"].items()
                }
                receipt["callback_exit"] = owner_receipt["callback_exit"]
                self.assertNotEqual(owner_receipt["callback_exit"]["state"], "live")
                receipt["callback_death_observed_before_cleanup"] = True
                receipt["callback_cleanup_signal_sent"] = False
                stable_heartbeat = heartbeat_path.read_text(encoding="utf-8")
                time.sleep(0.15)
                receipt["heartbeat_after_kill"] = heartbeat_path.read_text(encoding="utf-8")
                self.assertEqual(stable_heartbeat, receipt["heartbeat_after_kill"])
                self.assertEqual(receipt["heartbeat_before_kill"].split(":", 2)[:2],
                                 receipt["heartbeat_after_kill"].split(":", 2)[:2])
                owner = None
                entry_path.unlink()
                heartbeat_path.unlink()

                recovered = NativeAgent(root, provider, plugin, binary, bun, bridge, accounting)
                recovery = provider.next_request()
                self.assertEqual(recovery["number"], 2)
                recovery_messages = recovery["body"].get("messages", [])
                system_messages, primary = primary_after_system(recovery_messages)
                self.assertEqual(len(primary), 4)
                original_user, assistant, tool_result, notice = primary
                self.assertEqual(original_user.get("role"), "user")
                self.assertEqual(original_user.get("content"), ROOT_TEXT)
                self.assertEqual(assistant.get("role"), "assistant")
                self.assertIsNone(assistant.get("content"))
                calls = assistant.get("tool_calls", [])
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0].get("id"), original_call.get("id"))
                self.assertEqual(calls[0].get("function", {}).get("name"), "echo")
                self.assertEqual(json.loads(calls[0]["function"]["arguments"]), {"text": ECHO_TEXT})
                self.assertEqual(tool_result.get("role"), "tool")
                self.assertEqual(tool_result.get("tool_call_id"), original_call.get("id"))
                self.assertEqual(json.loads(tool_result.get("content", "null")), {
                    "error": {"type": "aborted", "message": "Tool execution interrupted: echo"},
                    "content": [],
                })
                self.assertEqual(notice.get("role"), "user")
                self.assertEqual(notice.get("content"), RECOVERY_NOTICE)
                receipt["first_recovery_primary_schema"] = {
                    "system_count": len(system_messages),
                    "roles": [message.get("role") for message in primary],
                    "assistant_tool_call_id": calls[0].get("id"),
                    "tool_call_id": tool_result.get("tool_call_id"),
                    "tool_error": json.loads(tool_result["content"]),
                    "recovery_notice": notice.get("content"),
                }
                recovered.wait_event(lambda event: event.get("event") == "execution.completed"
                                     and event.get("sessionID") == "crash-session"
                                     and event.get("itemID") == "root-item")
                recovered.command("session.awaitIdle", sessionID="crash-session")
                completed = recovered.command("session.history", sessionID="crash-session")
                completed_messages = completed.get("messages", [])
                self.assertEqual(sum(message.get("role") == "user" and message.get("itemID") == "root-item"
                                     for message in completed_messages), 1)
                self.assertEqual(sum(bool(message.get("role") == "assistant" and message.get("tool_calls"))
                                     for message in completed_messages), 1)
                final_tools = [message for message in completed_messages if message.get("role") == "tool"]
                self.assertEqual(len(final_tools), 1)
                self.assertEqual(final_tools[0].get("tool_call_id"), original_call.get("id"))
                self.assertTrue(any(message.get("role") == "assistant"
                                    and message.get("content") == "M3_CW_RECOVERED"
                                    for message in completed_messages))
                self.assertEqual(completed.get("lastExecution", {}).get("status"), "completed")
                receipt["recovered_completion_count"] = sum(
                    event.get("event") == "execution.completed" and event.get("sessionID") == "crash-session"
                    and event.get("itemID") == "root-item" for event in recovered.event_log
                )
                self.assertEqual(receipt["recovered_completion_count"], 1)
                self.assertFalse(entry_path.exists())
                recovered.close()
                recovered = None

                terminal = NativeAgent(root, provider, plugin, binary, bun, bridge, accounting)
                terminal_history = terminal.command("session.history", sessionID="crash-session")
                terminal.command("session.awaitIdle", sessionID="crash-session")
                with self.assertRaises(queue.Empty):
                    provider.requests.get(timeout=0.5)
                self.assertEqual(provider.count, 2)
                self.assertFalse(entry_path.exists())
                terminal.close()
                terminal = None
                terminal_again = NativeAgent(root, provider, plugin, binary, bun, bridge, accounting)
                terminal_again_history = terminal_again.command("session.history", sessionID="crash-session")
                terminal_again.command("session.awaitIdle", sessionID="crash-session")
                with self.assertRaises(queue.Empty):
                    provider.requests.get(timeout=0.5)
                self.assertEqual(provider.count, 2)
                self.assertFalse(entry_path.exists())
                terminal_again.close()
                terminal_again = None
                receipt["terminal_reopen_count"] = 2
                receipt["terminal_reopen_statuses"] = [
                    terminal_history.get("lastExecution", {}).get("status"),
                    terminal_again_history.get("lastExecution", {}).get("status"),
                ]
                self.assertEqual(receipt["terminal_reopen_statuses"], ["completed", "completed"])
            finally:
                if owner:
                    receipt["callback_cleanup"] = stop_owned_agent(
                        owner, release, entry_path, callback_identity
                    )
                if recovered:
                    stop_owned_agent(recovered, release, entry_path)
                if terminal:
                    stop_owned_agent(terminal, release, entry_path)
                if terminal_again:
                    stop_owned_agent(terminal_again, release, entry_path)
                provider.close()
                profile_receipt = receipt_path.with_name(
                    f"{receipt_path.stem}-{accounting}{receipt_path.suffix or '.json'}"
                )
                profile_receipt.parent.mkdir(parents=True, exist_ok=True)
                profile_receipt.write_text(json.dumps(receipt, sort_keys=True, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
