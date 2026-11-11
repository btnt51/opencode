"""Public reference tests for the six documented `opencode mini` scenarios."""

from __future__ import annotations

import base64
import codecs
import copy
import datetime
import errno
import hashlib
import http.server
import http.client
import importlib
import importlib.util
import json
import os
import pty
import re
import select
import socket
import subprocess
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pyte


C = Path(__file__).resolve().parents[4]
R = C.parents[2]
TUI_HELPER = C / "rust/e2e/test_tui_mvp.py"
FIRST = {
    "new": "MINI_NEW_FIRST ",
    "continue": "MINI_CONTINUE_FIRST ",
    "fork": "MINI_FORK_FIRST ",
    "interrupt": "MINI_INTERRUPT_FIRST ",
}
LAST = {
    "new": "MINI_NEW_LAST",
    "continue": "MINI_CONTINUE_LAST",
    "fork": "MINI_FORK_LAST",
}


class LocalProvider:
    def __init__(self):
        self.requests: list[dict] = []
        self.condition = threading.Condition()
        self.interrupt_waiting = False
        self.release_interrupt = False
        self.interrupt_first_flush_monotonic = None
        self.interrupt_release_monotonic = None
        self.errors: list[dict] = []
        self.handlers: set[threading.Thread] = set()
        self.handler_events: list[dict] = []
        self.server = None
        self.thread = None
        self.evidence = None

    def start(self):
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def setup(self):
                super().setup()
                with owner.condition:
                    owner.handlers.add(threading.current_thread())
                    owner.handler_events.append({"event": "started", "thread": threading.current_thread().name, "monotonic": time.monotonic()})
                    owner.condition.notify_all()

            def finish(self):
                try:
                    super().finish()
                finally:
                    with owner.condition:
                        owner.handlers.discard(threading.current_thread())
                        owner.handler_events.append({"event": "completed", "thread": threading.current_thread().name, "monotonic": time.monotonic()})
                        owner.condition.notify_all()

            def log_message(self, *_args):
                return

            def do_POST(self):
                is_interrupt = False
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    body = json.loads(self.rfile.read(length))
                    if self.path != "/v1/chat/completions":
                        self.send_error(404)
                        return
                    with owner.condition:
                        owner.requests.append(body)
                        number = len(owner.requests)
                        is_interrupt = "MINI_INTERRUPT_INPUT" in json.dumps(body)
                        owner.condition.notify_all()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    case = ("MINI_NEW", "MINI_CONTINUE", "MINI_FORK", "MINI_INTERRUPT")[number - 1]
                    first = f"{case}_FIRST "
                    last = f"{case}_LAST"
                    self.wfile.write(_sse({"delta": {"role": "assistant", "content": first}, "finish_reason": None}, number))
                    self.wfile.flush()
                    if is_interrupt:
                        with owner.condition:
                            owner.interrupt_waiting = True
                            owner.interrupt_first_flush_monotonic = time.monotonic()
                            owner.condition.notify_all()
                            released = owner.condition.wait_for(lambda: owner.release_interrupt, timeout=30)
                            owner.raw_interrupt_release_monotonic = owner.interrupt_release_monotonic
                        if not released:
                            owner.errors.append({"expected": False, "error": "interrupt fixture release timed out"})
                        return
                    self.wfile.write(_sse({"delta": {"content": last}, "finish_reason": None}, number))
                    self.wfile.write(_sse({"delta": {}, "finish_reason": "stop"}, number, usage=True))
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                    with owner.condition:
                        owner.errors.append({"expected": is_interrupt and isinstance(exc, (BrokenPipeError, ConnectionResetError)), "error": f"{type(exc).__name__}: {exc}"})
                        owner.condition.notify_all()
                except Exception as exc:
                    with owner.condition:
                        owner.errors.append({"expected": False, "error": f"{type(exc).__name__}: {exc}"})
                        owner.condition.notify_all()

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        return self

    def release(self):
        with self.condition:
            self.release_interrupt = True
            if self.interrupt_release_monotonic is None:
                self.interrupt_release_monotonic = time.monotonic()
            self.condition.notify_all()

    def close(self):
        started = time.monotonic()
        self.release()
        listener_stopped = False
        shutdown_finished = False
        handlers_stopped = False
        close_error = None
        if self.server:
            try:
                shutdown_thread = threading.Thread(target=self.server.shutdown, daemon=True)
                shutdown_thread.start()
                shutdown_thread.join(timeout=2)
                shutdown_finished = not shutdown_thread.is_alive()
                if not shutdown_finished:
                    close_error = "listener shutdown deadline exceeded"
            except Exception as exc:
                close_error = f"listener shutdown: {type(exc).__name__}: {exc}"
            try:
                self.server.server_close()
            except Exception as exc:
                close_error = f"listener close: {type(exc).__name__}: {exc}"
        if self.thread:
            self.thread.join(timeout=2)
            listener_stopped = not self.thread.is_alive()
        with self.condition:
            handlers_stopped = self.condition.wait_for(lambda: not self.handlers, timeout=2)
        cleanup = {
            "listener_closed": self.server is None or self.server.socket.fileno() == -1,
            "shutdown_finished": shutdown_finished,
            "listener_stopped": listener_stopped,
            "listener_finished_monotonic": time.monotonic() if listener_stopped else None,
            "handlers_stopped": handlers_stopped,
            "active_handlers": len(self.handlers),
            "handler_events": list(self.handler_events),
            "interrupt_first_flush_monotonic": self.interrupt_first_flush_monotonic,
            "interrupt_release_monotonic": self.interrupt_release_monotonic,
            "interrupt_hold_release_observed_monotonic": getattr(self, "raw_interrupt_release_monotonic", None),
            "elapsed_seconds": time.monotonic() - started,
            "errors": list(self.errors),
            "cleanup_error": close_error,
        }
        if self.evidence:
            self.evidence.raw["provider_cleanup"] = cleanup
            self.evidence.save()
        unexpected = [error for error in self.errors if not error.get("expected")]
        if not cleanup["listener_closed"] or not shutdown_finished or not listener_stopped or not handlers_stopped or cleanup["elapsed_seconds"] > 7 or close_error or unexpected:
            raise RuntimeError(f"local provider cleanup incomplete: {cleanup}")


def _sse(delta, number, usage=False):
    event = {
        "id": f"mini-{number}",
        "object": "chat.completion.chunk",
        "created": 1,
        "model": "explicit" if number == 3 else "local",
        "choices": [{"index": 0, "delta": delta["delta"], "finish_reason": delta["finish_reason"]}],
    }
    if usage:
        event["usage"] = {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}
    return ("data: " + json.dumps(event) + "\n\n").encode()


class MiniEvidence:
    def __init__(self, owner, provider):
        self.owner = owner
        self.provider = provider
        self.raw: dict = {"phases": {}, "provider_requests": provider.requests, "provider_errors": provider.errors}
        self.helper = None
        self.answered: set[int | str] = set()

    def save(self):
        self.raw["profiles"] = {"empty": {"cwd": str(self.owner.bootstrap)}}
        self.owner.inner.evidence["mini"] = self.raw
        self.owner.inner.evidence["mini"]["profiles"] = self.raw["profiles"]
        self.owner.inner.evidence["mini"]["api_info"] = self.raw.get("api_info", [])
        self.owner.inner._save_evidence()
        output = Path(self.owner.inner.artifact_dir) / "mini-public-evidence.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(self.raw, indent=2, default=str) + "\n")

    def helper_input(self, master, data):
        self.helper.answer_terminal_queries(master, data, self.answered)

    def run_phase(self, name, argv, env, action, timeout=90):
        self.answered = set()
        master, slave = pty.openpty()
        import fcntl
        import termios
        import struct

        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 160, 0, 0))
        started = time.monotonic()
        record = {"argv": argv, "cwd": str(self.owner.bootstrap), "started_monotonic": started, "actions": [], "process_started": False, "exit": None, "reaped": False, "signal": None}
        self.raw["phases"][name] = record
        chunks = []
        stderr_parts = []
        proc = None
        stderr_pipe = None
        master_nonblocking = False
        process_exit_observed = None
        screen = None
        record["frames"] = []
        self.save()
        try:
            proc = subprocess.Popen(argv, cwd=self.owner.bootstrap, env=env, stdin=slave, stdout=slave, stderr=subprocess.PIPE, close_fds=True)
            record["process_started"] = True
            record["pid"] = proc.pid
            stderr_pipe = proc.stderr
            os.close(slave)
            slave = None
            screen = pyte.HistoryScreen(160, 40, history=10000)
            stream = pyte.Stream(screen)
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            os.set_blocking(master, False)
            master_nonblocking = True
            os.set_blocking(proc.stderr.fileno(), False)
            deadline = time.monotonic() + timeout
            first_input_at = None
            action_done = False
            master_eof = False
            stderr_eof = False
            while time.monotonic() < deadline:
                descriptors = ([] if master_eof else [master]) + ([] if stderr_eof else [proc.stderr])
                ready, _, _ = select.select(descriptors, [], [], 0.1)
                for fd in ready:
                    fdno = fd if isinstance(fd, int) else fd.fileno()
                    try:
                        data = os.read(fdno, 65536)
                    except BlockingIOError:
                        continue
                    except OSError as exc:
                        if fdno == master and exc.errno == errno.EIO:
                            master_eof = True
                            record["pty_eio"] = {"errno": exc.errno, "monotonic": time.monotonic()}
                            continue
                        raise
                    if fdno == master:
                        if not data:
                            master_eof = True
                            record["pty_eof"] = time.monotonic()
                            continue
                        chunks.append(data)
                        stream.feed(decoder.decode(data, final=False))
                        self.helper_input(master, data)
                    else:
                        if data:
                            stderr_parts.append(data)
                        else:
                            stderr_eof = True
                frame = "\n".join(screen.display) if screen else ""
                if not record["frames"] or record["frames"][-1] != frame:
                    record["frames"].append(frame)
                if not master_eof and action(frame, proc, master, record) and not action_done:
                    action_done = True
                    first_input_at = time.monotonic()
                if name == "interrupt" and self.provider.interrupt_first_flush_monotonic is not None:
                    record["provider_first_flush_monotonic"] = self.provider.interrupt_first_flush_monotonic
                quit_action = next((item for item in record["actions"] if item["action"] == "normal_quit"), None)
                second_escape = next((item for item in record["actions"] if item["action"] == "escape2"), None)
                code = proc.poll()
                if code is not None:
                    process_exit_observed = time.monotonic()
                    break
                if quit_action and time.monotonic() - quit_action["monotonic"] > 10:
                    record["quit_deadline_exceeded"] = True
                    break
                if second_escape and time.monotonic() - second_escape["monotonic"] > 15 and not quit_action:
                    record["interrupt_drain_deadline_exceeded"] = True
                    break
            timed_out = proc.poll() is None
            record["timed_out"] = timed_out
            record["stderr_eof"] = stderr_eof
            if timed_out:
                self._stop_process(proc, record, "deadline")
            else:
                proc.wait(timeout=2)
                if process_exit_observed is None:
                    process_exit_observed = time.monotonic()
            frames_before_exit_drain = len(record["frames"])
            exit_drain_started = time.monotonic()
            exit_pty_bytes = 0
            exit_pty_error = None
            while not master_eof:
                try:
                    data = os.read(master, 65536)
                except BlockingIOError:
                    break
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        master_eof = True
                        record["pty_eio"] = {"errno": exc.errno, "monotonic": time.monotonic(), "after_process_completion": True}
                        break
                    exit_pty_error = f"{type(exc).__name__}: {exc}"
                    break
                if not data:
                    master_eof = True
                    record["pty_eof"] = time.monotonic()
                    break
                chunks.append(data)
                exit_pty_bytes += len(data)
                stream.feed(decoder.decode(data, final=False))
                final_frame = "\n".join(screen.display)
                if not record["frames"] or record["frames"][-1] != final_frame:
                    record["frames"].append(final_frame)
            final_decoder_text = decoder.decode(b"", final=True)
            if final_decoder_text:
                stream.feed(final_decoder_text)
            final_frame = "\n".join(screen.display)
            if not record["frames"] or record["frames"][-1] != final_frame:
                record["frames"].append(final_frame)
            while True:
                try:
                    data = os.read(stderr_pipe.fileno(), 65536)
                except BlockingIOError:
                    break
                if not data:
                    stderr_eof = True
                    break
                stderr_parts.append(data)
            exit_drain_completed = time.monotonic()
            process_record_completed = time.monotonic()
            quit_action = next((item for item in record["actions"] if item["action"] == "normal_quit"), None)
            quit_elapsed = process_exit_observed - quit_action["monotonic"] if quit_action and process_exit_observed is not None else None
            if quit_elapsed is not None and quit_elapsed > 10:
                record["quit_deadline_exceeded"] = True
            record.update({
                "exit": proc.returncode,
                "signal": -proc.returncode if proc.returncode is not None and proc.returncode < 0 else None,
                "reaped": proc.poll() is not None,
                "elapsed_seconds": time.monotonic() - started,
                "completed_monotonic": process_record_completed,
                "process_exit_observed_monotonic": process_exit_observed,
                "quit_input_monotonic": quit_action["monotonic"] if quit_action else None,
                "quit_elapsed_seconds": quit_elapsed,
                "frames_before_exit_drain": frames_before_exit_drain,
                "post_exit_drain": {"started_monotonic": exit_drain_started, "completed_monotonic": exit_drain_completed, "pty_bytes": exit_pty_bytes, "pty_error": exit_pty_error, "available_only": True},
                "stdout_bytes": b"".join(chunks).decode("utf-8", errors="replace"),
                "stdout": b"".join(chunks).decode("utf-8", errors="replace"),
                "stdout_chunks_hex": [chunk.hex() for chunk in chunks],
                "stderr": b"".join(stderr_parts).decode("utf-8", errors="replace"),
                "stderr_chunks_hex": [part.hex() for part in stderr_parts],
                "actions_complete": action_done,
                "first_input_monotonic": first_input_at,
                "stderr_eof": stderr_eof,
                "completed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })
            self.save()
            if exit_pty_error:
                self.owner.fail(f"PTY post-exit drain failed: {exit_pty_error}")
            return record
        except Exception as exc:
            record["harness_error"] = f"{type(exc).__name__}: {exc}"
            if proc is not None:
                self._stop_process(proc, record, "exception_cleanup")
                record.update({"exit": proc.returncode, "reaped": proc.poll() is not None, "signal": -proc.returncode if proc.returncode is not None and proc.returncode < 0 else None})
            if master_nonblocking:
                while True:
                    try:
                        data = os.read(master, 65536)
                    except BlockingIOError:
                        break
                    except OSError as drain_error:
                        record["stdout_cleanup_drain_error"] = f"{type(drain_error).__name__}: {drain_error}"
                        break
                    if not data:
                        record["pty_eof"] = time.monotonic()
                        break
                    chunks.append(data)
            if stderr_pipe is not None and not stderr_pipe.closed:
                while True:
                    try:
                        data = os.read(stderr_pipe.fileno(), 65536)
                    except BlockingIOError:
                        break
                    except OSError as drain_error:
                        record["stderr_cleanup_drain_error"] = f"{type(drain_error).__name__}: {drain_error}"
                        break
                    if not data:
                        break
                    stderr_parts.append(data)
            record.setdefault("timed_out", False)
            record["stdout"] = b"".join(chunks).decode("utf-8", errors="replace")
            record["stdout_chunks_hex"] = [chunk.hex() for chunk in chunks]
            record["stderr"] = b"".join(stderr_parts).decode("utf-8", errors="replace")
            record["stderr_chunks_hex"] = [part.hex() for part in stderr_parts]
            record["elapsed_seconds"] = time.monotonic() - started
            record["completed_monotonic"] = time.monotonic()
            record["completed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self.save()
            raise
        finally:
            try:
                os.close(master)
            except OSError:
                pass
            if slave is not None:
                try:
                    os.close(slave)
                except OSError:
                    pass
            if stderr_pipe is not None and not stderr_pipe.closed:
                stderr_pipe.close()

    def _stop_process(self, proc, record, reason):
        attempts = record.setdefault("fallbacks", [])
        if proc.poll() is None:
            try:
                proc.terminate()
                attempts.append({"reason": reason, "action": "terminate", "attempted": True, "result": "sent"})
            except OSError as exc:
                attempts.append({"reason": reason, "action": "terminate", "attempted": True, "result": f"{type(exc).__name__}: {exc}"})
            try:
                proc.wait(timeout=2)
                attempts.append({"reason": reason, "action": "wait", "attempted": True, "result": "reaped", "exit": proc.returncode})
            except subprocess.TimeoutExpired:
                attempts.append({"reason": reason, "action": "wait", "attempted": True, "result": "timeout"})
                try:
                    proc.kill()
                    attempts.append({"reason": reason, "action": "kill", "attempted": True, "result": "sent"})
                except OSError as exc:
                    attempts.append({"reason": reason, "action": "kill", "attempted": True, "result": f"{type(exc).__name__}: {exc}"})
                try:
                    proc.wait(timeout=2)
                    attempts.append({"reason": reason, "action": "wait_after_kill", "attempted": True, "result": "reaped", "exit": proc.returncode})
                except subprocess.TimeoutExpired:
                    attempts.append({"reason": reason, "action": "wait_after_kill", "attempted": True, "result": "timeout"})
        record["reaped"] = proc.poll() is not None
        record["exit"] = proc.returncode
        record["signal"] = -proc.returncode if proc.returncode is not None and proc.returncode < 0 else None


class TestMini(unittest.TestCase):
    def setUp(self):
        self.environment_before = {key: os.environ.get(key) for key in ("OPENCODE_CONFIG_DIR", "OPENCODE_PASSWORD")}
        self.addCleanup(self._restore_environment)
        self.mcp_module = importlib.import_module("test_mcp_list")
        self.inner = self.mcp_module.TestMcpList("test_three_profiles")
        self.addCleanup(self._cleanup_inner)
        self.addCleanup(self._restore_config)
        self.inner.setUp()
        self.root = self.inner.root
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.bootstrap = self.inner.bootstrap
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.bootstrap_before = self._snapshot_bootstrap()
        source_status_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        self.source_status = self.inner._run(source_status_argv, cwd=self.bootstrap, timeout=30)
        self.source_status_record = self._persist_runtime_preflight("source-status", self.source_status)
        self.assertTrue(self.source_status["process_started"], self.source_status)
        self.assertEqual(self.source_status["exit"], 0, self.source_status)
        self.assertFalse(self.source_status["timed_out"], self.source_status)
        self.assertTrue(self.source_status["reaped"], self.source_status)
        self.assertEqual(self.source_status["stdout"], "stopped\n")
        self.assertEqual(self.source_status["stderr"], "")
        self.version_result = self.inner._run(list(self.inner.command) + ["--version"], cwd=self.bootstrap, timeout=30)
        self.version_record = self._persist_runtime_preflight("version", self.version_result)
        self.assertTrue(self.version_result["process_started"], self.version_result)
        self.assertEqual(self.version_result["exit"], 0, self.version_result)
        self.assertFalse(self.version_result["timed_out"], self.version_result)
        self.assertTrue(self.version_result["reaped"], self.version_result)
        self.assertEqual(self.version_result["stdout"], "opencode vlocal\n")
        self.assertEqual(self.version_result["stderr"], "")
        helper_spec = importlib.util.spec_from_file_location("test_tui_mvp", TUI_HELPER)
        self.tui = importlib.util.module_from_spec(helper_spec)
        helper_spec.loader.exec_module(self.tui)
        self.provider = LocalProvider().start()
        self.addCleanup(self.provider.close)
        self.child_env = dict(self.inner.environment)
        self.child_env["TERM"] = "xterm-256color"
        self.config_path = Path(self.child_env["OPENCODE_CONFIG_DIR"]) / "opencode.json"
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.global_config_before = self.config_path.read_bytes() if self.config_path.exists() else None
        self.config = {
            "model": "rooth/local",
            "default_agent": "rooth",
            "compaction": {"auto": False},
            "agents": {
                "rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1},
                "rooth-explicit": {"mode": "primary", "model": "rooth/explicit", "system": "Return plain text.", "steps": 1},
                "title": {"disabled": True},
            },
            "providers": {
                "rooth": {
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"apiKey": "synthetic-rooth-key", "baseURL": self.provider.url + "/v1", "transport": "http"},
                    "models": {
                        "local": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}},
                        "explicit": {"capabilities": {"tools": False, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}},
                    },
                }
            },
        }
        self.config_bytes = json.dumps(self.config, indent=2).encode() + b"\n"
        self.evidence = MiniEvidence(self, self.provider)
        self.evidence.helper = self.tui
        self.provider.evidence = self.evidence
        self.evidence.raw["original_config_hex"] = self.global_config_before.hex() if self.global_config_before is not None else None
        self.evidence.raw["config_bytes_hex"] = self.config_bytes.hex()
        self.evidence.raw["bootstrap_before"] = self.bootstrap_before
        self.evidence.raw["runtime_preflight"] = {"source_status": self.source_status_record, "version": self.version_record}
        self.config_path.write_bytes(self.config_bytes)
        self.child_env["OPENCODE_CONFIG_DIR"] = str(self.config_path.parent)
        os.environ["OPENCODE_CONFIG_DIR"] = str(self.config_path.parent)
        self.evidence.save()

    def _cleanup_inner(self):
        self.assertTrue(self.inner.doCleanups())

    def _restore_config(self):
        config_path = getattr(self, "config_path", None)
        if config_path is None:
            return
        if self.global_config_before is None:
            config_path.unlink(missing_ok=True)
            return
        config_path.write_bytes(self.global_config_before)

    def _snapshot_bootstrap(self):
        return {str(path.relative_to(self.bootstrap)): path.read_bytes().hex() for path in self.bootstrap.rglob("*") if path.is_file()}

    def _persist_runtime_preflight(self, name, result):
        serialized = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
        artifact = Path(self.inner.artifact_dir) / f"mini-runtime-preflight-{name}.json"
        artifact.parent.mkdir(parents=True, exist_ok=True)
        record = {"sha256": hashlib.sha256(serialized).hexdigest(), "result": result}
        artifact.write_text(json.dumps(record, indent=2) + "\n")
        return {"path": str(artifact), **record}

    def _restore_environment(self):
        for key, value in self.environment_before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _api(self, method, path, body=None, timeout=10):
        url = self.service_url + path
        data = None if body is None else json.dumps(body).encode()
        auth = base64.b64encode(b"opencode:mcp-list-test-password").decode()
        req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
        started = time.monotonic()
        status = None
        raw = b""
        read_error = None
        complete = True
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                status = response.status
                try:
                    raw = response.read()
                except http.client.IncompleteRead as exc:
                    raw = exc.partial
                    complete = False
                    read_error = f"IncompleteRead: {exc}"
                except (TimeoutError, OSError) as exc:
                    complete = False
                    read_error = f"{type(exc).__name__}: {exc}"
        except urllib.error.HTTPError as exc:
            status = exc.code
            try:
                raw = exc.read()
            except http.client.IncompleteRead as read_exc:
                raw = read_exc.partial
                complete = False
                read_error = f"IncompleteRead: {read_exc}"
            except (TimeoutError, OSError) as read_exc:
                complete = False
                read_error = f"{type(read_exc).__name__}: {read_exc}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            complete = False
            read_error = f"{type(exc).__name__}: {exc}"
        body = raw.decode("utf-8", errors="replace")
        parsed = None
        parse_error = None
        if complete and raw:
            try:
                parsed = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                parse_error = f"{type(exc).__name__}: {exc}"
        result = {
            "method": method,
            "path": path,
            "status": status,
            "elapsed_seconds": time.monotonic() - started,
            "body": body,
            "body_hex": raw.hex(),
            "body_complete": complete,
            "body_state": "complete" if complete else "partial",
            "read_error": read_error,
            "parse_error": parse_error,
        }
        self.evidence.raw.setdefault("http", []).append(result)
        self.evidence.save()
        if status is None:
            self.fail(f"HTTP request did not complete: {method} {path}: {result}")
        if not complete and not getattr(self, "allow_partial_http", False):
            self.fail(f"HTTP response body incomplete: {result}")
        return status, parsed

    def _service(self, args, timeout=90):
        result = self.inner._service_command(args, timeout=timeout)
        self.evidence.raw.setdefault("service_commands", []).append({"args": args, **result})
        self.assertEqual(result["exit"], 0, result)
        self.assertFalse(result["timed_out"], result)
        return result

    def _start_service(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        self.service_port = port
        self._service(["set", "hostname", "127.0.0.1"])
        self._service(["set", "port", str(port)])
        self._service(["set", "password", "mcp-list-test-password"])
        sock.close()
        self.inner.service_maybe_started = True
        started = self._service(["start"])
        self.evidence.raw["service_start"] = started
        self.evidence.save()
        self.service_url = f"http://127.0.0.1:{port}"
        status = self.inner._service_status()
        self.evidence.raw["service_status"] = status
        self.assertEqual(status["exit"], 0, status)
        self.assertEqual(status["stdout"].strip(), self.service_url)
        self.assertEqual(status["stderr"], "")
        self.child_env["OPENCODE_PASSWORD"] = "mcp-list-test-password"
        os.environ["OPENCODE_PASSWORD"] = "mcp-list-test-password"
        return self.service_url

    def _prefix(self):
        return list(self.inner.command)

    def _integration_preflight(self, location_query):
        path = "/api/integration?" + location_query
        for attempt in range(1, 6):
            self.allow_partial_http = True
            try:
                status, payload = self._api("GET", path, timeout=10)
            finally:
                self.allow_partial_http = False
            record = self.evidence.raw["http"][-1]
            record["attempt"] = attempt
            if status == 200 and record["body_complete"] and isinstance(payload, dict):
                self.assertEqual(payload.get("location", {}).get("directory"), str(self.bootstrap))
                self.assertIsInstance(payload.get("data"), list)
                self.evidence.raw["integration_preflight"] = {"attempts": attempt, "result": record}
                self.evidence.save()
                return payload
            retryable = (
                status == 503
                and record["body_complete"]
                and isinstance(payload, dict)
                and payload.get("code") in {"service_starting", "service_stopping"}
                and "location" not in payload
                and "data" not in payload
            )
            if not retryable or attempt == 5:
                self.fail(f"Integration preflight failed without an authorized retry: {record}")
            time.sleep(0.2)
        self.fail("Integration preflight exhausted its bounded attempts")

    def _plugin_preflight(self, location_query):
        status, payload = self._api("GET", "/api/plugin?" + location_query, timeout=10)
        self.assertEqual(status, 200)
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload.get("location", {}).get("directory"), str(self.bootstrap))
        self.assertIsInstance(payload.get("data"), list)
        self.assertFalse(any(item.get("state", {}).get("status") == "failed" for item in payload["data"]))
        for plugin_id in ("opencode.config.agent", "opencode.config.provider"):
            self.assertTrue(any(item.get("id") == plugin_id and item.get("state", {}).get("status") == "active" for item in payload["data"]))
        self.evidence.raw["plugin_preflight"] = payload
        self.evidence.save()
        return payload

    def _base_info(self, session_id, title):
        status, result = self._api("POST", "/api/session", {"title": title, "location": {"directory": str(self.bootstrap)}, "agent": "rooth", "model": {"providerID": "rooth", "id": "local"}})
        self.assertEqual(status, 200)
        source_id = result["data"]["id"]
        status, exported = self._api("GET", f"/api/experimental/session/{source_id}/export")
        self.assertEqual(status, 200)
        info = dict(exported["data"]["info"])
        info.update({"id": session_id, "title": title, "agent": "rooth", "model": {"providerID": "rooth", "id": "local"}})
        return info

    def _import_seed(self):
        info = self._base_info("ses_mini_seed", "MINI_SEED")
        created = info["time"]["created"]
        messages = [{"id": f"msg_mini_seed_{n}", "type": "user", "time": {"created": created + n}, "text": f"MINI_HISTORY_{n}", "files": [], "agents": [], "skills": []} for n in range(1, 5)]
        status, result = self._api("POST", "/api/experimental/session/import", {"info": info, "messages": messages, "location": {"directory": str(self.bootstrap)}})
        self.assertEqual(status, 200)
        self.evidence.raw["seed"] = {"info": info, "messages": messages, "result": result}
        self.evidence.save()
        return info

    def _phase_action(self, input_text=None, wait_for=(), early=(), quit_when=None, interrupt=False):
        state = {"sent": False, "quit": False, "first_escape": False, "second_escape": False, "durable": False, "fixture_released": False}

        def action(frame, proc, master, record):
            for marker in early:
                if marker in frame:
                    record.setdefault("observed_before_input", []).append(marker)
            ready = "ctrl+p menu" in frame.lower() and ("rooth · local" in frame.lower() or "rooth-explicit · explicit" in frame.lower())
            input_gate = all(marker in frame for marker in early) and not any(marker in frame for marker in ("MINI_HISTORY_1", "MINI_HISTORY_2"))
            if not state["sent"] and ready and input_gate:
                if input_text:
                    self._pty_send(master, input_text.encode() + b"\r", "input", record, text=input_text)
                    record["pre_input_frame"] = frame
                state["sent"] = True
                if not input_text:
                    record["actions"].append({"action": "ready", "monotonic": time.monotonic()})
            flush_at = self.provider.interrupt_first_flush_monotonic
            active_id = self._active_session_id() if interrupt and state["sent"] and not state["first_escape"] and flush_at is not None else None
            if interrupt and state["sent"] and not state["first_escape"] and flush_at is not None and active_id:
                record["provider_first_flush_monotonic"] = flush_at
                escape = self._pty_send(master, b"\x1b", "escape1", record)
                escape["active_session_id"] = active_id
                state["first_escape"] = True
            if interrupt and state["first_escape"] and not state["second_escape"] and "Press esc again to interrupt" in frame:
                self._pty_send(master, b"\x1b", "escape2", record)
                state["second_escape"] = True
            if interrupt and state["second_escape"] and not state["durable"] and self._interrupt_is_durable(record):
                state["durable"] = True
            if interrupt and state["durable"] and not state["fixture_released"]:
                self.provider.release()
                record["actions"].append({"action": "fixture_release", "monotonic": self.provider.interrupt_release_monotonic})
                state["fixture_released"] = True
            drained = not interrupt or state["fixture_released"]
            if not state["quit"] and state["sent"] and all(marker in frame for marker in wait_for) and drained:
                if quit_when is None or quit_when(frame):
                    self._pty_send(master, b"/exit\r", "normal_quit", record, text="/exit")
                    state["quit"] = True
            return state["sent"]

        return action

    def _pty_send(self, master, data, action, record, text=None):
        entry = {"action": action, "text": text, "monotonic": time.monotonic(), "attempted_bytes_hex": data.hex()}
        record["actions"].append(entry)
        try:
            sent = os.write(master, data)
            entry["bytes_written"] = sent
            entry["result"] = "sent" if sent == len(data) else "partial"
            if sent != len(data):
                raise OSError(f"PTY accepted {sent} of {len(data)} bytes")
        except OSError as exc:
            entry["result"] = "error"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            raise
        return entry

    def _active_session_id(self):
        status, active = self._api("GET", "/api/session/active")
        if status != 200 or not active or not active.get("data"):
            return None
        return next(iter(active["data"]))

    def _interrupt_is_durable(self, record):
        status, active = self._api("GET", "/api/session/active")
        if status != 200 or active != {"data": {}}:
            return False
        for session in self._session_list():
            messages = self._messages(session["id"])
            users = [message for message in messages if message.get("type") == "user" and message.get("text") == "MINI_INTERRUPT_INPUT"]
            assistants = [message for message in messages if message.get("type") == "assistant"]
            if len(users) == 1 and len(assistants) == 1:
                assistant_text = "".join(part.get("text", "") for part in assistants[0].get("content", []) if part.get("type") == "text")
                if assistant_text != "MINI_INTERRUPT_FIRST " or assistants[0].get("finish") != "error" or assistants[0].get("error") != {"type": "aborted", "message": "Step interrupted"}:
                    continue
                status, info = self._api("GET", f"/api/session/{session['id']}")
                if status != 200 or info.get("data", {}).get("outcome") != "interrupted":
                    continue
                status, inbox = self._api("GET", f"/api/session/{session['id']}/inbox")
                if status == 200 and inbox == {"data": []}:
                    record["actions"].append({"action": "interrupt_durable_drain", "monotonic": time.monotonic(), "session_id": session["id"], "active_empty": True, "inbox_empty": True})
                    return True
        return False

    def _run_mini(self, name, args, input_text=None, wait_for=(), early=(), interrupt=False, env=None, quit_when=None):
        argv = self._prefix() + ["mini"] + args
        child_env = dict(self.child_env)
        if env:
            child_env.update(env)
        return self.evidence.run_phase(name, argv, child_env, self._phase_action(input_text, wait_for, early, quit_when, interrupt))

    def _session(self, session_id):
        status, value = self._api("GET", f"/api/session/{session_id}")
        self.assertEqual(status, 200)
        return value["data"]

    def _export(self, session_id):
        status, value = self._api("GET", f"/api/experimental/session/{session_id}/export")
        self.assertEqual(status, 200)
        return value["data"]

    def _messages(self, session_id):
        status, value = self._api("GET", f"/api/session/{session_id}/message?order=asc&limit=20")
        self.assertEqual(status, 200)
        return value["data"]

    def _assert_quit(self, phase):
        self.assertFalse(phase["timed_out"], phase)
        self.assertTrue(phase["reaped"], phase)
        self.assertEqual(phase["exit"], 0, phase)
        self.assertEqual(phase["stderr"], "", phase)
        self.assertEqual(phase.get("fallbacks", []), [], phase)
        self.assertFalse(phase.get("quit_deadline_exceeded", False), phase)
        self.assertTrue(any(item["action"] == "normal_quit" for item in phase["actions"]), phase)
        self.assertIsNotNone(phase.get("quit_elapsed_seconds"), phase)
        self.assertLessEqual(phase["quit_elapsed_seconds"], 10, phase)

    def _assert_idle(self):
        status, active = self._api("GET", "/api/session/active")
        self.assertEqual((status, active), (200, {"data": {}}))

    def _assert_answer(self, session_id, input_text, answer, model, agent, expected_users=None):
        messages = self._messages(session_id)
        users = [message for message in messages if message.get("type") == "user"]
        assistants = [message for message in messages if message.get("type") == "assistant"]
        self.assertEqual([message.get("text") for message in users], expected_users or [input_text])
        for message in users:
            self.assertIsInstance(message.get("time", {}).get("created"), (int, float))
        self.assertEqual(len(assistants), 1)
        self.assertEqual(assistants[0].get("agent"), agent)
        self.assertEqual(assistants[0].get("model", {}).get("id"), model)
        self.assertEqual(assistants[0].get("model", {}).get("providerID"), "rooth")
        info = self._session(session_id)
        if "agent" in info:
            self.assertEqual(info.get("agent"), agent)
        if "model" in info:
            self.assertEqual(info.get("model", {}).get("providerID"), "rooth")
            self.assertEqual(info.get("model", {}).get("id"), model)
        self.assertEqual(info.get("outcome"), "succeeded")
        self.assertEqual("".join(part.get("text", "") for part in assistants[0].get("content", []) if part.get("type") == "text"), answer)
        self.assertEqual(assistants[0].get("finish"), "stop")
        self.assertIsNone(assistants[0].get("error"))
        created = assistants[0].get("time", {}).get("created")
        completed = assistants[0].get("time", {}).get("completed")
        self.assertIsInstance(created, (int, float))
        self.assertIsInstance(completed, (int, float))
        status, inbox = self._api("GET", f"/api/session/{session_id}/inbox")
        self.assertEqual((status, inbox), (200, {"data": []}))

    def test_six_public_mini_scenarios(self):
        self._start_service()
        query = urllib.parse.urlencode({"location[directory]": str(self.bootstrap)})
        self._integration_preflight(query)
        self._plugin_preflight(query)
        self.assertEqual(len(self.provider.requests), 0)
        self.evidence.raw["api_info"] = []
        initial_identity = self._capture_server_info()
        status, agents = self._api("GET", "/api/agent?" + query)
        self.assertEqual(status, 200)
        self.assertEqual(agents.get("location", {}).get("directory"), str(self.bootstrap))
        for agent_id, model_id in (("rooth", "local"), ("rooth-explicit", "explicit")):
            agent = next(item for item in agents["data"] if item.get("id") == agent_id)
            self.assertEqual(agent.get("mode"), "primary")
            self.assertEqual(agent.get("hidden"), False)
            self.assertEqual(agent.get("steps"), 1)
            self.assertEqual(agent.get("model", {}).get("providerID"), "rooth")
            self.assertEqual(agent.get("model", {}).get("id"), model_id)
        self.assertFalse(any(item.get("id") == "title" for item in agents["data"]))
        status, models = self._api("GET", "/api/model?" + query)
        self.assertEqual(status, 200)
        self.assertEqual(models.get("location", {}).get("directory"), str(self.bootstrap))
        for model in ("local", "explicit"):
            item = next(value for value in models["data"] if value.get("id") == model and value.get("providerID") == "rooth")
            self.assertEqual(item.get("modelID"), model)
            self.assertIs(item.get("enabled"), True)
            self.assertIs(item.get("capabilities", {}).get("tools"), False)
            self.assertEqual(item.get("capabilities", {}).get("input"), ["text"])
            self.assertEqual(item.get("capabilities", {}).get("output"), ["text"])
            self.assertEqual(item.get("limit", {}).get("context"), 65536)
            self.assertEqual(item.get("limit", {}).get("output"), 256)
        self.evidence.save()

        phase1 = self._run_mini("new", [], "MINI_NEW_INPUT", ("MINI_NEW_FIRST", "MINI_NEW_LAST"))
        self._assert_quit(phase1)
        status, listing = self._api("GET", "/api/session?directory=" + urllib.parse.quote(str(self.bootstrap), safe="") + "&parentID=null&order=desc&limit=20")
        self.assertEqual(status, 200)
        new_sessions = [item for item in listing["data"] if item.get("id") != "ses_mini_seed"]
        self.assertEqual(len(new_sessions), 1)
        new_id = new_sessions[0]["id"]
        self._assert_answer(new_id, "MINI_NEW_INPUT", "MINI_NEW_FIRST MINI_NEW_LAST", "local", "rooth")
        self._assert_idle()
        phase1_frame = "\n".join(phase1["frames"])
        self.assertIn("› MINI_NEW_INPUT", phase1_frame)
        self.assertIn("MINI_NEW_FIRST MINI_NEW_LAST", phase1_frame)
        self.assertIn("rooth · local", phase1_frame)

        seed_info = self._import_seed()
        latest = self._session_list()
        self.assertEqual(latest[0].get("id"), "ses_mini_seed")

        continue_args = ["--continue", "--replay-limit", "2"]
        phase2 = self._run_mini("continue", continue_args, "MINI_CONTINUE_INPUT", ("MINI_CONTINUE_FIRST", "MINI_CONTINUE_LAST"), ("MINI_HISTORY_3", "MINI_HISTORY_4"))
        self._assert_quit(phase2)
        self.assertIn("MINI_HISTORY_3", phase2["pre_input_frame"])
        self.assertIn("MINI_HISTORY_4", phase2["pre_input_frame"])
        self.assertNotIn("MINI_HISTORY_1", phase2["pre_input_frame"])
        self.assertNotIn("MINI_HISTORY_2", phase2["pre_input_frame"])
        phase2_frames = "\n".join(phase2["frames"])
        self.assertIn("MINI_HISTORY_3", phase2_frames)
        self.assertIn("MINI_HISTORY_4", phase2_frames)
        self.assertNotIn("MINI_HISTORY_1", phase2_frames)
        self.assertNotIn("MINI_HISTORY_2", phase2_frames)
        session_id = "ses_mini_seed"
        self._assert_answer(session_id, "MINI_CONTINUE_INPUT", "MINI_CONTINUE_FIRST MINI_CONTINUE_LAST", "local", "rooth", ["MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT"])
        self._assert_idle()

        before_fork_ids = {item.get("id") for item in self._session_list()}
        status, source_before_fork = self._api("GET", "/api/experimental/session/ses_mini_seed/export")
        self.assertEqual(status, 200)
        source_messages = source_before_fork["data"]["messages"]
        self.assertTrue(source_messages)
        source_message_ids = {message.get("id") for message in source_messages}
        phase3 = self._run_mini("fork", ["--server", self.service_url, "--session", "ses_mini_seed", "--fork", "--no-replay", "--model", "rooth/explicit", "--agent", "rooth-explicit", "--prompt", "MINI_FORK_INPUT"], wait_for=("MINI_FORK_FIRST", "MINI_FORK_LAST"), env={"OPENCODE_PASSWORD": "mcp-list-test-password"})
        self._assert_quit(phase3)
        phase3_frame = "\n".join(phase3["frames"])
        self.assertIn("MINI_FORK_INPUT", phase3_frame)
        self.assertIn("MINI_FORK_FIRST MINI_FORK_LAST", phase3_frame)
        for marker in ("MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4"):
            self.assertNotIn(marker, phase3_frame)
        self.assertIn("rooth-explicit · explicit", phase3_frame)
        status, source_after_fork = self._api("GET", "/api/experimental/session/ses_mini_seed/export")
        self.assertEqual(status, 200)
        self.assertEqual(source_after_fork, source_before_fork)
        fork_inventory = self._session_list()
        forked = [item for item in fork_inventory if item.get("id") not in before_fork_ids]
        self.assertEqual(len(forked), 1)
        fork_id = forked[0]["id"]
        fork_info = self._session(fork_id)
        self.assertNotIn("parentID", fork_info)
        self.assertEqual(fork_info.get("fork", {}).get("sessionID"), "ses_mini_seed")
        self.assertEqual(fork_info.get("fork", {}).get("boundary"), {"type": "through", "messageID": source_messages[-1].get("id")})
        self.assertEqual(fork_info.get("agent"), "rooth-explicit")
        self.assertEqual(fork_info.get("model", {}).get("id"), "explicit")
        self.assertEqual(fork_info.get("outcome"), "succeeded")
        status, fork_export = self._api("GET", f"/api/experimental/session/{fork_id}/export")
        self.assertEqual(status, 200)
        copied = fork_export["data"]["messages"][:len(source_messages)]
        copied_ids = [message.get("id") for message in copied]
        self.assertEqual(len(copied_ids), len(set(copied_ids)))
        self.assertFalse(source_message_ids.intersection(copied_ids))
        self.assertEqual([self._without_message_id(item) for item in copied], [self._without_message_id(item) for item in source_messages])
        appended = fork_export["data"]["messages"][len(source_messages):]
        fork_users = [message for message in appended if message.get("type") == "user" and message.get("text") == "MINI_FORK_INPUT"]
        fork_assistants = [message for message in appended if message.get("type") == "assistant"]
        self.assertEqual(len(fork_users), 1)
        self.assertEqual(len(fork_assistants), 1)
        all_fork_ids = [message.get("id") for message in fork_export["data"]["messages"]]
        self.assertEqual(len(all_fork_ids), len(set(all_fork_ids)))
        self.assertFalse(source_message_ids.intersection(all_fork_ids))
        fork_assistant = fork_assistants[0]
        self.assertEqual(fork_assistant.get("agent"), "rooth-explicit")
        self.assertEqual(fork_assistant.get("model", {}).get("providerID"), "rooth")
        self.assertEqual(fork_assistant.get("model", {}).get("id"), "explicit")
        self.assertEqual("".join(part.get("text", "") for part in fork_assistant.get("content", []) if part.get("type") == "text"), "MINI_FORK_FIRST MINI_FORK_LAST")
        self.assertEqual(fork_assistant.get("finish"), "stop")
        self.assertIsNone(fork_assistant.get("error"))
        self.assertIsInstance(fork_assistant.get("time", {}).get("created"), (int, float))
        self.assertIsInstance(fork_assistant.get("time", {}).get("completed"), (int, float))
        self.assertIsInstance(fork_users[0].get("time", {}).get("created"), (int, float))
        self._assert_idle()

        before_replay = self._snapshot_sessions()
        replay_identity_before = self._capture_server_info()
        phase4 = self._run_mini("replay", ["--session", "ses_mini_seed"], wait_for=("MINI_CONTINUE_FIRST", "MINI_CONTINUE_LAST"))
        self._assert_quit(phase4)
        replay = "\n".join(phase4["frames"])
        cursor = -1
        for marker in ("MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT", "MINI_CONTINUE_FIRST MINI_CONTINUE_LAST"):
            cursor = replay.find(marker, cursor + 1)
            self.assertGreaterEqual(cursor, 0, marker)
        self.assertEqual(len(self.provider.requests), 3)
        self._assert_idle()
        self.assertEqual(self._snapshot_sessions(), before_replay)
        replay_identity_after = self._capture_server_info()
        self.assertEqual(replay_identity_after, replay_identity_before)
        self.assertEqual(self.config_path.read_bytes(), self.config_bytes)
        self.assertEqual(self._snapshot_bootstrap(), self.bootstrap_before)

        before_demo = self._snapshot_sessions()
        demo_identity_before = self._capture_server_info()
        phase5 = self._run_mini("demo", ["--server", self.service_url, "--demo", "--prompt", "/fmt text MINI_DEMO_MARKER"], wait_for=("MINI_DEMO_MARKER",), env={"OPENCODE_PASSWORD": "mcp-list-test-password"}, quit_when=lambda frame: re.search(r"(?m)^\s*MINI_DEMO_MARKER\s*$", frame) is not None)
        self._assert_quit(phase5)
        demo_frame = "\n".join(phase5["frames"])
        self.assertIn("› /fmt text MINI_DEMO_MARKER", demo_frame)
        self.assertRegex(demo_frame, r"(?m)^\s*MINI_DEMO_MARKER\s*$")
        self.assertEqual(len(self.provider.requests), 3)
        after_demo = self._session_list()
        after_demo_ids = {item.get("id") for item in after_demo}
        self.assertLessEqual(set(before_demo), after_demo_ids)
        demo_sessions = [item for item in after_demo if item.get("id") not in before_demo]
        self.assertEqual(len(demo_sessions), 1)
        self.assertEqual(self._messages(demo_sessions[0]["id"]), [])
        status, demo_inbox = self._api("GET", f"/api/session/{demo_sessions[0]['id']}/inbox")
        self.assertEqual((status, demo_inbox), (200, {"data": []}))
        self._assert_idle()
        after_demo_snapshot = self._snapshot_sessions()
        for session_id, prior in before_demo.items():
            self.assertEqual(after_demo_snapshot[session_id], prior)
        demo_identity_after = self._capture_server_info()
        self.assertEqual(demo_identity_after, demo_identity_before)
        self.assertEqual(self.config_path.read_bytes(), self.config_bytes)
        self.assertEqual(self._snapshot_bootstrap(), self.bootstrap_before)

        before_interrupt = set(item.get("id") for item in self._session_list())
        phase6 = self._run_mini("interrupt", ["--model", "rooth/local", "--agent", "rooth", "--prompt", "MINI_INTERRUPT_INPUT"], wait_for=(), interrupt=True)
        self.assertFalse(phase6["timed_out"], phase6)
        self.assertTrue(phase6["reaped"], phase6)
        self.assertEqual(phase6["exit"], 0, phase6)
        self.assertEqual(phase6["stderr"], "", phase6)
        self.assertEqual(phase6.get("fallbacks", []), [], phase6)
        self.assertFalse(phase6.get("quit_deadline_exceeded", False), phase6)
        self.assertIsNotNone(phase6.get("quit_elapsed_seconds"), phase6)
        self.assertLessEqual(phase6["quit_elapsed_seconds"], 10, phase6)
        interrupt_frame = "\n".join(phase6["frames"])
        self.assertIn("Press esc again to interrupt", interrupt_frame)
        self.assertIn("MINI_INTERRUPT_FIRST", interrupt_frame)
        self.assertNotIn("MINI_INTERRUPT_LAST", interrupt_frame)
        self.assertTrue(any(item["action"] == "escape1" for item in phase6["actions"]))
        self.assertTrue(any(item["action"] == "escape2" for item in phase6["actions"]))
        actions = {item["action"]: item["monotonic"] for item in phase6["actions"]}
        escapes = {key: actions[key] for key in ("escape1", "escape2")}
        self.assertLessEqual(escapes["escape2"] - escapes["escape1"], 5)
        self.assertLess(phase6["provider_first_flush_monotonic"], escapes["escape1"])
        self.assertLess(escapes["escape2"], actions["interrupt_durable_drain"])
        self.assertLess(actions["interrupt_durable_drain"], actions["fixture_release"])
        self.assertLess(actions["fixture_release"], actions["normal_quit"])
        self.assertLessEqual(phase6["post_exit_drain"]["completed_monotonic"], phase6["completed_monotonic"])
        active = self._active_session_id()
        self.assertIsNone(active)
        interrupt_sessions = [item for item in self._session_list() if item.get("id") not in before_interrupt]
        self.assertEqual(len(interrupt_sessions), 1)
        interrupt_id = interrupt_sessions[0]["id"]
        interrupt_messages = self._messages(interrupt_id)
        interrupted = [message for message in interrupt_messages if message.get("type") == "assistant"]
        self.assertEqual(len(interrupted), 1)
        self.assertEqual("".join(part.get("text", "") for part in interrupted[0].get("content", []) if part.get("type") == "text"), "MINI_INTERRUPT_FIRST ")
        self.assertEqual(interrupted[0].get("finish"), "error")
        self.assertEqual(interrupted[0].get("error"), {"type": "aborted", "message": "Step interrupted"})
        self.assertEqual(self._session(interrupt_id).get("outcome"), "interrupted")
        status, inbox = self._api("GET", f"/api/session/{interrupt_id}/inbox")
        self.assertEqual((status, inbox), (200, {"data": []}))
        self.assertEqual(len(self.provider.requests), 4)
        request_models = [request.get("model") for request in self.provider.requests]
        self.assertEqual(request_models, ["local", "local", "explicit", "local"])
        request_text = [json.dumps(request.get("messages", [])) for request in self.provider.requests]
        for index, marker in enumerate(("MINI_NEW_INPUT", "MINI_CONTINUE_INPUT", "MINI_FORK_INPUT", "MINI_INTERRUPT_INPUT")):
            self.assertIn(marker, request_text[index])
            users = [message for message in self.provider.requests[index].get("messages", []) if message.get("role") == "user"]
            self.assertTrue(users)
            self.assertEqual(self._content_text(users[-1].get("content")), marker)
            if index == 1:
                cursor = -1
                for context_marker in ("MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT"):
                    cursor = request_text[index].find(context_marker, cursor + 1)
                    self.assertGreaterEqual(cursor, 0, context_marker)
            if index == 2:
                cursor = -1
                for context_marker in ("MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT", "MINI_CONTINUE_FIRST", "MINI_CONTINUE_LAST", "MINI_FORK_INPUT"):
                    cursor = request_text[index].find(context_marker, cursor + 1)
                    self.assertGreaterEqual(cursor, 0, context_marker)
            if index == 0:
                for previous_marker in ("MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT", "MINI_CONTINUE_FIRST", "MINI_CONTINUE_LAST", "MINI_FORK_INPUT", "MINI_FORK_FIRST", "MINI_FORK_LAST"):
                    self.assertNotIn(previous_marker, request_text[index])
            if index == 3:
                for previous_marker in ("MINI_NEW_INPUT", "MINI_NEW_FIRST", "MINI_NEW_LAST", "MINI_HISTORY_1", "MINI_HISTORY_2", "MINI_HISTORY_3", "MINI_HISTORY_4", "MINI_CONTINUE_INPUT", "MINI_CONTINUE_FIRST", "MINI_CONTINUE_LAST", "MINI_FORK_INPUT", "MINI_FORK_FIRST", "MINI_FORK_LAST"):
                    self.assertNotIn(previous_marker, request_text[index])

        status, active = self._api("GET", "/api/session/active")
        self.assertEqual((status, active), (200, {"data": {}}))
        self.evidence.raw["provider_requests"] = self.provider.requests
        self.evidence.raw["provider_errors"] = self.provider.errors
        self.assertFalse(any(not error["expected"] for error in self.provider.errors), self.provider.errors)
        self.assertEqual(self.config_path.read_bytes(), self.config_bytes)
        final_identity = self._capture_server_info()
        self.assertEqual(final_identity, initial_identity)
        self.assertGreaterEqual(len(self.evidence.raw["api_info"]), 2)
        self.assertEqual(len(self.provider.requests), 4)
        self.assertEqual(self._snapshot_bootstrap(), self.bootstrap_before)
        self.evidence.raw["bootstrap_after"] = self._snapshot_bootstrap()
        self.evidence.save()

    def _session_list(self):
        status, value = self._api("GET", "/api/session?directory=" + urllib.parse.quote(str(self.bootstrap), safe="") + "&parentID=null&order=desc&limit=20")
        self.assertEqual(status, 200)
        return value["data"]

    def _without_message_id(self, message):
        normalized = copy.deepcopy(message)
        normalized.pop("id", None)
        return normalized

    def _content_text(self, content):
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")
        return ""

    def _snapshot_sessions(self):
        snapshot = {}
        for session in self._session_list():
            session_id = session["id"]
            info = self._session(session_id)
            messages = copy.deepcopy(self._export(session_id)["messages"])
            snapshot[session_id] = {
                "identity": {key: info.get(key) for key in ("id", "title", "agent", "model", "parentID", "fork", "outcome") if key in info},
                "messages": messages,
            }
        return snapshot

    def _capture_server_info(self):
        status, info = self._api("GET", "/api/info")
        self.assertEqual(status, 200)
        self.assertEqual(info.get("version"), "local")
        self.assertGreater(info.get("pid", 0), 0)
        self.assertIn(self.service_url, info.get("urls", []))
        self.evidence.raw.setdefault("api_info", []).append(info)
        self.evidence.save()
        return {key: info.get(key) for key in ("version", "pid", "urls")}


