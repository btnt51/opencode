"""Public black-box qualification for native glob/grep tools.

The coordinator runs this test with the built Rust CLI and local bridge paths
in ROOT_SEARCH_* environment variables. This module does not inspect agent DBs.
"""

from __future__ import annotations

import hashlib
import http.server
import json
import os
import queue
import shutil
import subprocess
import threading
import time
import unittest
from pathlib import Path


CORPUS = {
    "visible/a.rs": "head\nЯ needle\nNeedle\nliteral [x]\n",
    "visible/b.txt": "needle\n",
    "visible/.nested.rs": "needle\n",
    ".secret.rs": "needle\n",
    "ignored.txt": "needle\n",
    ".git/search-probe.rs": "needle\n",
    "options.txt": "--help\n",
    "long.txt": "needle" + "x" * 2050 + "\n",
}
CORPUS.update({f"many/f{i:03d}.txt": f"hit{i:03d}\n" for i in range(105)})
CORPUS["lines.txt"] = "".join(f"hit{i:03d}\n" for i in range(105))


def _grep_row(path, line, offset, text, match_text, start=0):
    return {"entry": {"path": path, "type": "file"}, "line": line, "offset": offset, "text": text, "submatches": [{"text": match_text, "start": start, "end": start + len(match_text.encode("utf-8"))}]}


def _expected(case_id):
    if case_id == "glob_visible":
        return {"rows": [{"path": "visible/a.rs", "type": "file"}], "metadata": {"count": 1, "truncated": False}}
    if case_id == "glob_hidden":
        return {"rows": [{"path": path, "type": "file"} for path in ("visible/a.rs", "visible/.nested.rs", ".secret.rs")], "metadata": {"count": 3, "truncated": False}}
    if case_id == "glob_empty":
        return {"rows": [], "content": "No files found", "metadata": {"count": 0, "truncated": False}}
    if case_id == "glob_default_limit":
        return {"eligiblePaths": [f"many/f{i:03d}.txt" for i in range(105)], "returnedCount": 100, "metadata": {"count": 100, "truncated": True}}
    if case_id == "grep_utf8":
        return {"rows": [_grep_row("visible/a.rs", 2, 5, "Я needle\n", "needle", 3), _grep_row("visible/a.rs", 3, 15, "Needle\n", "Needle")], "metadata": {"matches": 2, "truncated": False}}
    if case_id == "grep_empty":
        return {"rows": [], "content": "No matches found", "metadata": {"matches": 0, "truncated": False}}
    if case_id == "grep_literal":
        return {"rows": [_grep_row("visible/a.rs", 4, 22, "literal [x]\n", "[x]", 8)], "metadata": {"matches": 1, "truncated": False}}
    if case_id == "grep_root":
        return {"rows": [_grep_row("visible/a.rs", 2, 5, "Я needle\n", "needle", 3), _grep_row("visible/b.txt", 1, 0, "needle\n", "needle"), _grep_row("visible/.nested.rs", 1, 0, "needle\n", "needle"), _grep_row(".secret.rs", 1, 0, "needle\n", "needle"), _grep_row("long.txt", 1, 0, "needle" + "x" * 1994 + "...", "needle")], "metadata": {"matches": 5, "truncated": False}}
    if case_id == "grep_include":
        return {"rows": [_grep_row("visible/b.txt", 1, 0, "needle\n", "needle"), _grep_row("ignored.txt", 1, 0, "needle\n", "needle"), _grep_row("long.txt", 1, 0, "needle" + "x" * 1994 + "...", "needle")], "metadata": {"matches": 3, "truncated": False}}
    if case_id in ("grep_default_limit", "grep_limit_one"):
        count = 100 if case_id == "grep_default_limit" else 1
        return {"rows": [_grep_row("lines.txt", n, (n - 1) * 7, f"hit{n - 1:03d}\n", "hit") for n in range(1, count + 1)], "metadata": {"matches": count, "truncated": True}}
    if case_id == "grep_long":
        return {"rows": [_grep_row("long.txt", 1, 0, "needle" + "x" * 1994 + "...", "needle")], "metadata": {"matches": 1, "truncated": False}}
    if case_id == "grep_option_text":
        return {"rows": [_grep_row("options.txt", 1, 0, "--help\n", "--help")], "metadata": {"matches": 1, "truncated": False}}
    errors = {"glob_missing": ("NOT_FOUND", "Search path does not exist: __missing_search_root__"), "glob_not_directory": ("NOT_DIRECTORY", "Search path is not a directory: options.txt"), "grep_invalid_regex": ("INVALID_PATTERN", "Invalid regex pattern:"), "grep_invalid_limit": ("INVALID_ARGUMENTS", "Invalid search arguments")}
    if case_id in errors:
        code, message = errors[case_id]
        return {"error": {"code": code, "messagePrefix": message}}
    if case_id in ("none_glob", "none_grep"):
        return {"policy": "none", "toolAdvertised": False, "toolExecuted": False, "toolResultPersisted": False, "leak": False, "failure": {"code": "PROVIDER_PROTOCOL", "message": "nonempty sanitized"}, "recovery": {"sameSession": True, "providerRequests": 1, "assistantContent": "NEXT_DONE"}}
    raise AssertionError(f"unknown public corpus case {case_id}")


def _row_set(rows):
    return {json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows}


CASES = [
    ("glob_visible", "glob", {"pattern": "**/*.rs"}),
    ("glob_hidden", "glob", {"pattern": "**/*.rs", "hidden": True}),
    ("glob_empty", "glob", {"pattern": "no-such-*", "path": "visible"}),
    ("glob_default_limit", "glob", {"pattern": "*.txt", "path": "many"}),
    ("grep_utf8", "grep", {"pattern": "needle", "path": "visible/a.rs", "caseSensitive": False}),
    ("grep_empty", "grep", {"pattern": "__NO_MATCH__", "path": "visible/a.rs", "literal": True}),
    ("grep_literal", "grep", {"pattern": "[x]", "path": "visible/a.rs", "literal": True}),
    ("grep_root", "grep", {"pattern": "needle"}),
    ("grep_include", "grep", {"pattern": "needle", "include": "*.txt", "literal": True}),
    ("grep_default_limit", "grep", {"pattern": "hit", "path": "lines.txt"}),
    ("grep_limit_one", "grep", {"pattern": "hit", "path": "lines.txt", "limit": 1}),
    ("grep_long", "grep", {"pattern": "needle", "path": "long.txt"}),
    ("grep_option_text", "grep", {"pattern": "--help", "path": "options.txt", "literal": True}),
    ("glob_missing", "glob", {"pattern": "**/*", "path": "__missing_search_root__"}),
    ("glob_not_directory", "glob", {"pattern": "**/*", "path": "options.txt"}),
    ("grep_invalid_regex", "grep", {"pattern": "["}),
    ("grep_invalid_limit", "grep", {"pattern": "needle", "limit": 0}),
    ("none_glob", "glob", {"pattern": "**/*.rs"}),
    ("none_grep", "grep", {"pattern": "needle"}),
]


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted(path.rglob("*")):
        if item.is_file():
            digest.update(item.relative_to(path).as_posix().encode())
            digest.update(b"\0")
            digest.update(item.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def _snapshot(path: Path):
    snapshot = []
    for item in sorted([path, *path.rglob("*")]):
        relative = "." if item == path else item.relative_to(path).as_posix()
        if item.is_symlink():
            snapshot.append({"path": relative, "type": "symlink", "target": os.readlink(item)})
        elif item.is_dir():
            snapshot.append({"path": relative, "type": "directory"})
        else:
            snapshot.append({"path": relative, "type": "file", "sha256": hashlib.sha256(item.read_bytes()).hexdigest(), "size": item.stat().st_size})
    return snapshot


class _Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.requests = []
        self.lock = threading.Lock()
        self.server = self
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = request.get("messages", [])
        with self.server.lock:
            self.server.requests.append({"path": self.path, "body": request})
        user = next((m for m in reversed(messages) if m.get("role") == "user"), {})
        text = user.get("content", "")
        try:
            spec = json.loads(text)
        except (TypeError, json.JSONDecodeError):
            spec = {"text": text}
        if spec.get("kind") == "plain":
            response = {"choices": [{"index": 0, "finish_reason": "stop", "delta": {"role": "assistant", "content": "NEXT_DONE"}}]}
        elif any(m.get("role") == "tool" for m in messages):
            response = {"choices": [{"index": 0, "finish_reason": "stop", "delta": {"role": "assistant", "content": "SEARCH_DONE"}}]}
        else:
            name = spec["tool"]
            arguments = spec["arguments"]
            response = {"choices": [{"index": 0, "finish_reason": "tool_calls", "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": "call-" + spec["case"], "type": "function", "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}]}}]}
        payload = json.dumps(response, ensure_ascii=False).encode()
        stream = b"data: " + payload + b"\n\n" + b"data: [DONE]\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(stream)))
        self.end_headers()
        self.wfile.write(stream)


class _Agent:
    def __init__(self, command, artifacts, policy):
        self.command = command
        self.artifacts = artifacts
        self.process = None
        self.events = []
        self.frames = []
        self.replies = {}
        self.requests = []
        self.reader_errors = []
        self.pending = queue.Queue()
        self.counter = 0
        self.lock = threading.Lock()
        self.output = artifacts / f"{policy}-stdout.jsonl"
        self.error_output = artifacts / f"{policy}-stderr.txt"
        self.stdout_file = self.output.open("w", encoding="utf-8")
        self.stderr_file = self.error_output.open("w", encoding="utf-8")

    def start(self):
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr_file, text=True, encoding="utf-8", bufsize=1)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        frame = self._next_event(lambda item: item.get("event") == "ready", 70)
        if frame.get("protocol") != "m2a/2":
            raise AssertionError(f"unexpected JSONL protocol: {frame}")
        return self

    def _read(self):
        try:
            for line in self.process.stdout:
                received = {"at": time.time(), "frame": json.loads(line)}
                self.frames.append(received)
                self.stdout_file.write(json.dumps(received, ensure_ascii=False) + "\n")
                self.stdout_file.flush()
                frame = received["frame"]
                if "id" in frame and "ok" in frame:
                    with self.lock:
                        self.replies[frame["id"]] = received
                    self.pending.put(("reply", frame["id"]))
                else:
                    with self.lock:
                        self.events.append(received)
                    self.pending.put(("event", frame.get("event")))
        except Exception as error:
            self.reader_errors.append({"type": type(error).__name__, "message": str(error)})
            self.pending.put(("reader-error", repr(error)))

    def _next_event(self, predicate, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                kind, value = self.pending.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if kind == "reader-error":
                raise AssertionError("JSONL reader failed")
            if kind == "event":
                with self.lock:
                    match = next((entry["frame"] for entry in reversed(self.events) if predicate(entry["frame"])), None)
                if match is not None:
                    return match
        raise TimeoutError("timed out waiting for public JSONL event")

    def send(self, op, _deadline=None, **fields):
        self.counter += 1
        request_id = f"req-{self.counter}"
        request = {"id": request_id, "op": op, **fields}
        self.requests.append({"at": time.time(), "request": request})
        self.process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.process.stdin.flush()
        deadline = min(_deadline or float("inf"), time.monotonic() + 35)
        while time.monotonic() < deadline:
            try:
                kind, value = self.pending.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                break
            if kind == "reply" and value == request_id:
                with self.lock:
                    return self.replies.pop(request_id)["frame"]
        raise TimeoutError(f"timed out waiting for public reply to {op}")

    def close(self):
        began = time.monotonic()
        deadline = began + 10
        result = None
        fallback = None
        errors = []

        def attempt(label, action):
            try:
                return action()
            except BaseException as error:
                errors.append({"operation": label, "type": type(error).__name__, "message": str(error)})
                return None

        if self.process is None:
            errors.append({"operation": "launch", "type": "Unavailable", "message": "process was not created"})
        else:
            running = attempt("process status", lambda: self.process.poll() is None)
            if running:
                result = attempt("public close", lambda: self.send("close", _deadline=deadline))
                if result is None or not result.get("ok"):
                    fallback = "public close failed"
                try:
                    self.process.wait(timeout=max(0, deadline - time.monotonic()))
                except BaseException as error:
                    errors.append({"operation": "natural reap", "type": type(error).__name__, "message": str(error)})
                    fallback = "kill after close deadline"
                    attempt("kill", self.process.kill)
                    attempt("fallback reap", lambda: self.process.wait(timeout=max(0, deadline - time.monotonic())))
            elif running is None:
                fallback = "process status unavailable"
                attempt("kill after status failure", self.process.kill)
                attempt("reap after status failure", lambda: self.process.wait(timeout=max(0, deadline - time.monotonic())))
            else:
                errors.append({"operation": "public close", "type": "Unavailable", "message": "process exited before close request"})

        stdin = getattr(self.process, "stdin", None)
        stdout = getattr(self.process, "stdout", None)
        for label, pipe in (("stdin close", stdin), ("stdout close", stdout)):
            if pipe:
                is_closed = attempt(label + " status", lambda pipe=pipe: pipe.closed)
                if is_closed is not True:
                    attempt(label, pipe.close)
        if hasattr(self, "reader"):
            attempt("reader join", lambda: self.reader.join(timeout=max(0, deadline - time.monotonic())))
        reader_stopped = not hasattr(self, "reader") or attempt("reader status", lambda: not self.reader.is_alive()) is True
        for label, stream in (("stdout capture close", self.stdout_file), ("stderr capture close", self.stderr_file)):
            if not stream.closed:
                attempt(label, stream.close)
        return {"reply": result, "exit": self.process.returncode if self.process else None, "elapsed": time.monotonic() - began, "fallback": fallback, "errors": errors, "reaped": self.process is None or self.process.returncode is not None, "readerStopped": reader_stopped, "stdinClosed": stdin is None or attempt("stdin final status", lambda: stdin.closed) is True, "stdoutClosed": stdout is None or attempt("stdout final status", lambda: stdout.closed) is True}


Agent = _Agent


class NativeSearchPublicTests(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.env = os.environ.copy()
        cls.root = Path(os.environ["ROOT_SEARCH_PROJECT_DIR"])
        cls.artifacts = Path(os.environ["ROOT_SEARCH_ARTIFACT_DIR"])
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.bin = os.environ["ROOT_SEARCH_RUST_BIN"]
        cls.bun = os.environ["ROOT_SEARCH_BUN"]
        cls.host = os.environ["ROOT_SEARCH_HOST"]
        cls.rg = os.environ["ROOT_SEARCH_RG_BIN"]
        cls.fixture = cls.root
        cls.fixture.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=cls.fixture, check=True)
        for name, value in CORPUS.items():
            target = cls.fixture / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(value, encoding="utf-8", newline="")
        (cls.fixture / ".gitignore").write_bytes(b"ignored.txt\n")
        cls.fixture_before = _snapshot(cls.fixture)
        cls.fixture_hash = _sha(cls.fixture)
        cls.agents = []
        cls.manifest = {"version": "1.0.2", "fixtureRecipe": {"files": CORPUS, "gitignore": "ignored.txt\n", "gitInitialized": True}, "fixturePaths": [str(cls.fixture / name) for name in sorted(CORPUS)] + [str(cls.fixture / ".gitignore"), str(cls.fixture / ".git/search-probe.rs")], "fixtureBeforeSnapshot": cls.fixture_before, "environment": {"bin": cls.bin, "bun": cls.bun, "host": cls.host, "project": str(cls.fixture), "agentDirectory": str(cls.fixture), "rg": cls.rg}, "agents": [], "cases": [{"caseID": case_id, "tool": tool, "arguments": arguments, "expected": _expected(case_id), "observed": {"events": [], "history": {"unavailable": "case has not run"}, "providerWindows": [], "timings": {}, "cleanup": None}} for case_id, tool, arguments in CASES]}
        cls.manifest_path = cls.artifacts / "original-comparison-inputs.json"
        cls._save_manifest()
        cls.provider = _Provider()
        cls.provider_thread = threading.Thread(target=cls.provider.serve_forever, daemon=True)
        cls.addClassCleanup(cls._cleanup_resources)
        cls.provider_thread.start()

    @classmethod
    def _save_manifest(cls):
        temporary = cls.manifest_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(cls.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(cls.manifest_path)

    def _call(self, entry, agent, session, provider_start, frame_start, request_start, deadline, op, **fields):
        observed = entry["observed"]
        observed.setdefault("history", {"unavailable": "history has not been requested"})
        failure = None
        try:
            reply = agent.send(op, _deadline=deadline, **fields)
            observed.setdefault("replies", []).append({"op": op, "reply": reply})
            if op == "session.history":
                observed["history"] = reply.get("result") if reply.get("ok") else {"unavailable": reply.get("error", {}).get("message", "history request failed"), "reply": reply}
            return reply
        except BaseException as error:
            failure = {"stage": op, "type": type(error).__name__, "message": str(error)}
            if op == "session.history":
                observed["history"] = {"unavailable": failure["message"], "failure": failure}
            raise
        finally:
            capture_errors = observed.setdefault("captureErrors", [])

            def capture(label, action):
                try:
                    action()
                except BaseException as error:
                    capture_errors.append({"stage": label, "type": type(error).__name__, "message": str(error)})

            capture("events", lambda: observed.update({"events": [item["frame"] for item in agent.frames[frame_start:] if item["frame"].get("event") and (not session or item["frame"].get("sessionID") == session)]}))
            capture("frames", lambda: observed.update({"frames": [item["frame"] for item in agent.frames[frame_start:]]}))
            capture("requests", lambda: observed.update({"requests": [item["request"] for item in agent.requests[request_start:]]}))

            def capture_provider():
                with self.provider.lock:
                    observed["providerWindows"] = [item["body"].get("messages", []) for item in self.provider.requests[provider_start:]]
                    observed["providerRequests"] = [{"path": item["path"], "body": item["body"]} for item in self.provider.requests[provider_start:]]

            capture("provider windows", capture_provider)
            capture("reader errors", lambda: observed.update({"readerErrors": list(agent.reader_errors)}))

            def capture_streams():
                observed["streamArtifacts"] = {"stdout": {"path": str(agent.output), "size": agent.output.stat().st_size if agent.output.exists() else None}, "stderr": {"path": str(agent.error_output), "size": agent.error_output.stat().st_size if agent.error_output.exists() else None}}

            capture("stream artifacts", capture_streams)
            capture("timing", lambda: observed.setdefault("timings", {}).update({"lastOperationAt": time.time(), "lastOperation": op}))
            if failure:
                observed["failure"] = failure
            try:
                self._save_manifest()
            except BaseException as error:
                capture_errors.append({"stage": "save manifest", "type": type(error).__name__, "message": str(error)})

    def _launch(self, policy="search", search_binary=None):
        db = self.artifacts / f"native-search-{policy}-{len(self.agents)}.sqlite"
        db.unlink(missing_ok=True)
        command = [self.bin, "agent", "--db", str(db), "--directory", str(self.root), "--base-url", f"http://127.0.0.1:{self.provider.server_port}/v1", "--model", "fixture", "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy, "--search-binary", search_binary or self.rg, "--max-steps", "4", "--timeout-ms", "5000"]
        agent = _Agent(command, self.artifacts, policy)
        self.agents.append(agent)
        record = {"policy": policy, "command": command, "stdout": str(agent.output), "stderr": str(agent.error_output), "launch": "pending"}
        self.manifest["agents"].append(record)
        self._save_manifest()
        try:
            agent.start()
            record["launch"] = "ready"
        except BaseException as error:
            record["launch"] = {"failure": {"type": type(error).__name__, "message": str(error)}, "stdoutSize": agent.output.stat().st_size if agent.output.exists() else None, "stderrSize": agent.error_output.stat().st_size if agent.error_output.exists() else None}
            self._save_manifest()
            raise
        self._save_manifest()
        return agent

    @classmethod
    def _cleanup_resources(cls):
        cleanup = []
        failures = []

        def capture(label, action, default=None):
            try:
                return action()
            except BaseException as error:
                failures.append({"operation": label, "type": type(error).__name__, "message": str(error)})
                return default

        for agent in cls.agents:
            try:
                cleanup.append(agent.close())
            except BaseException as error:
                failures.append({"operation": "agent close", "type": type(error).__name__, "message": str(error)})
        if capture("provider thread status", cls.provider_thread.is_alive, False):
            capture("provider shutdown", cls.provider.shutdown)
        capture("provider socket close", cls.provider.server_close)
        capture("provider thread join", lambda: cls.provider_thread.join(timeout=2))
        try:
            cls.manifest["fixtureAfterHash"] = _sha(cls.fixture)
            cls.manifest["fixtureAfterSnapshot"] = _snapshot(cls.fixture)
        except BaseException as error:
            failures.append({"operation": "fixture snapshot", "type": type(error).__name__, "message": str(error)})
        cls.manifest["cleanup"] = cleanup
        cls.manifest["cleanupFailures"] = failures
        thread_stopped = capture("provider final thread status", lambda: not cls.provider_thread.is_alive(), False)
        socket_closed = capture("provider socket status", lambda: cls.provider.fileno() == -1, False)
        cls.manifest["providerCleanup"] = {"threadStopped": thread_stopped, "socketClosed": socket_closed}
        try:
            cls._save_manifest()
        except BaseException as error:
            failures.append({"operation": "save cleanup evidence", "type": type(error).__name__, "message": str(error)})
        if not thread_stopped or not socket_closed:
            failures.append({"operation": "verify provider cleanup", "type": "AssertionError", "message": "provider thread/socket remained open"})
        if cls.manifest.get("fixtureAfterSnapshot") != cls.fixture_before or cls.manifest.get("fixtureAfterHash") != cls.fixture_hash:
            failures.append({"operation": "verify fixture integrity", "type": "AssertionError", "message": "owned fixture changed during native search"})
        for result in cleanup:
            if result["elapsed"] > 10 or result["fallback"] is not None or result["errors"] or result["exit"] != 0 or not result["reply"] or not result["reply"].get("ok") or not result["reaped"] or not result["readerStopped"] or not result["stdinClosed"] or not result["stdoutClosed"]:
                failures.append({"operation": "verify agent cleanup", "type": "AssertionError", "message": str(result)})
        if failures:
            cls.manifest["cleanupFailures"] = failures
            try:
                cls._save_manifest()
            except BaseException:
                pass
            raise AssertionError(f"cleanup had failures: {failures}")

    def _case(self, agent, case_id, tool, arguments, expectation=None):
        entry = next(item for item in [*self.manifest["cases"], *self.manifest.get("targetedCases", [])] if item["caseID"] == case_id)
        started_at = time.time()
        entry.update({"tool": tool, "arguments": arguments, "expected": expectation or _expected(case_id), "observed": {"events": [], "history": None, "providerWindows": [], "timings": {}, "cleanup": None}})
        self._save_manifest()
        deadline = time.monotonic() + 40
        session = "search-" + case_id.replace("_", "-")
        item = "item-" + case_id.replace("_", "-")
        with self.provider.lock:
            provider_start = len(self.provider.requests)
        frame_start = len(agent.frames)
        request_start = len(agent.requests)
        entry["observed"]["history"] = {"unavailable": "history has not been requested"}
        self.assertTrue(self._call(entry, agent, session, provider_start, frame_start, request_start, deadline, "session.create", sessionID=session)["ok"])
        text = json.dumps({"case": case_id, "tool": tool, "arguments": arguments}, ensure_ascii=False)
        self.assertTrue(self._call(entry, agent, session, provider_start, frame_start, request_start, deadline, "session.prompt", sessionID=session, itemID=item, text=text, resume=False)["ok"])
        reply = self._call(entry, agent, session, provider_start, frame_start, request_start, deadline, "session.resume", sessionID=session)
        history_reply = self._call(entry, agent, session, provider_start, frame_start, request_start, deadline, "session.history", sessionID=session)
        requests = entry["observed"].get("providerRequests", [])
        entry["observed"]["resume"] = reply
        history = history_reply.get("result") if history_reply.get("ok") else None
        entry["observed"].setdefault("timings", {}).update({"startedAt": started_at, "observedAt": time.time()})
        self._save_manifest()
        self.assertEqual(len(requests), 2, f"expected exactly two provider requests for {case_id}")
        provider_request = requests[0]["body"]
        self.assertEqual(provider_request.get("tool_choice"), "auto")
        schemas = {x["function"]["name"]: x["function"]["parameters"] for x in provider_request.get("tools", [])}
        self.assertIn(tool, schemas)
        schema = schemas[tool]
        self.assertEqual(schema.get("type"), "object")
        self.assertEqual(schema.get("required"), ["pattern"])
        self.assertFalse(schema.get("additionalProperties"))
        self.assertEqual(schema["properties"]["pattern"]["type"], "string")
        properties = schema["properties"]
        if tool == "glob":
            self.assertEqual(set(properties), {"pattern", "path", "hidden", "limit"})
            self.assertEqual(properties["path"]["type"], "string")
            self.assertEqual(properties["hidden"]["type"], "boolean")
            self.assertEqual((properties["limit"]["type"], properties["limit"]["minimum"]), ("integer", 1))
        else:
            self.assertEqual(set(properties), {"pattern", "path", "include", "literal", "caseSensitive", "limit"})
            self.assertEqual(properties["pattern"].get("minLength"), 1)
            self.assertEqual(properties["path"]["type"], "string")
            self.assertEqual(properties["include"]["type"], "string")
            self.assertEqual(properties["literal"]["type"], "boolean")
            self.assertEqual(properties["caseSensitive"]["type"], "boolean")
            self.assertEqual((properties["limit"]["type"], properties["limit"]["minimum"]), ("integer", 1))
        self._save_manifest()
        self.assertTrue(reply["ok"], f"public resume failed for {case_id}")
        events = entry["observed"]["events"]
        completed = [x for x in events if x.get("event") == "tool.completed" and x.get("itemID") == item]
        self.assertEqual(len(completed), 1, case_id)
        result = completed[0]
        self.assertEqual(result.get("name"), tool)
        self.assertEqual(result.get("callID"), "call-" + case_id)
        self.assertTrue({"content", "output", "isError"}.issubset(result))
        expected = entry["expected"]
        if "error" in expected:
            self.assertTrue(result["isError"])
            self.assertEqual(result["output"], {"type": "error", "code": expected["error"]["code"], "message": result["content"]})
            self.assertTrue(result["content"].startswith(expected["error"]["messagePrefix"]))
        else:
            self.assertFalse(result["isError"])
            self.assertIn("metadata", result)
            self.assertEqual(result["metadata"], expected["metadata"])
            if tool == "glob":
                self.assertTrue(all(set(row) == {"path", "type"} and row["type"] == "file" for row in result["output"]))
                if "rows" in expected:
                    self.assertEqual(_row_set(result["output"]), _row_set(expected["rows"]))
                else:
                    self.assertEqual(len(result["output"]), expected["returnedCount"])
                    self.assertEqual(len({row["path"] for row in result["output"]}), expected["returnedCount"])
                    self.assertTrue(set(row["path"] for row in result["output"]).issubset(set(expected["eligiblePaths"])))
                expected_content = "\n".join(str(self.root / row["path"]) for row in result["output"]) if result["output"] else expected["content"]
                if result["metadata"]["truncated"]:
                    expected_content += f"\n\n(Results are truncated: showing first {len(result['output'])} results. Consider using a more specific path or pattern.)"
                self.assertEqual(result["content"], expected_content)
            else:
                self.assertTrue(all(set(row) == {"entry", "line", "offset", "text", "submatches"} for row in result["output"]))
                self.assertTrue(all(row["entry"].get("type") == "file" and row["line"] > 0 and row["offset"] >= 0 for row in result["output"]))
                if case_id in ("grep_root", "grep_include"):
                    self.assertEqual(_row_set(result["output"]), _row_set(expected["rows"]))
                else:
                    self.assertEqual(result["output"], expected["rows"])
                formatted = [f"Found {len(result['output'])} matches"]
                previous = None
                for row in result["output"]:
                    path = row["entry"]["path"]
                    if path != previous:
                        if previous is not None:
                            formatted.append("")
                        formatted.append(str(self.root / path) + ":")
                        previous = path
                    formatted.append(f"  Line {row['line']}: {row['text']}")
                content = "\n".join(formatted) if result["output"] else expected["content"]
                if result["metadata"]["truncated"]:
                    content += f"\n\n(Results are truncated: showing first {len(result['output'])} results. Consider using a more specific path or pattern.)"
                self.assertEqual(result["content"], content)
        self.assertEqual(len(entry["observed"]["providerWindows"]), 2)
        messages = entry["observed"]["history"]["messages"]
        tool_message = next(m for m in messages if m.get("role") == "tool" and m.get("tool_call_id") == result["callID"])
        self.assertEqual(tool_message.get("content"), result.get("content"))
        self.assertEqual(tool_message.get("name"), tool)
        self.assertTrue(any(m.get("role") == "assistant" and m.get("content") == "SEARCH_DONE" for m in messages))
        continuation = entry["observed"]["providerWindows"][1]
        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == result["callID"] and m.get("content") == result["content"] for m in continuation))
        for window in entry["observed"]["providerWindows"]:
            for message in window:
                self.assertNotIn("metadata", message)
                self.assertNotIn("output", message)
                self.assertNotIn("isError", message)
        self.assertLessEqual(time.monotonic(), deadline, f"search case exceeded 40 seconds: {case_id}")
        entry["observed"]["events"] = events
        self._save_manifest()
        return result

    def test_native_search_public_corpus(self):
        agent = self._launch("search")
        for case_id, tool, arguments in CASES[:17]:
            self._case(agent, case_id, tool, arguments)
            if "error" not in _expected(case_id):
                continue
            entry = next(c for c in self.manifest["cases"] if c["caseID"] == case_id)
            recovery_item = "item-recovery-" + case_id.replace("_", "-")
            session = "search-" + case_id.replace("_", "-")
            with self.provider.lock:
                provider_start = len(self.provider.requests)
            recovery_observed = {"history": {"unavailable": "history has not been requested"}, "events": [], "frames": [], "providerWindows": [], "requests": [], "timings": {}, "cleanup": None}
            entry["observed"]["recovery"] = recovery_observed
            frame_start = len(agent.frames)
            request_start = len(agent.requests)
            entry_proxy = {"observed": recovery_observed}
            recovery_prompt = self._call(entry_proxy, agent, session, provider_start, frame_start, request_start, None, "session.prompt", sessionID=session, itemID=recovery_item, text=json.dumps({"kind": "plain", "text": "NEXT"}), resume=False)
            self.assertTrue(recovery_prompt["ok"])
            recovery_resume = self._call(entry_proxy, agent, session, provider_start, frame_start, request_start, None, "session.resume", sessionID=session)
            self.assertTrue(recovery_resume["ok"])
            history_reply = self._call(entry_proxy, agent, session, provider_start, frame_start, request_start, None, "session.history", sessionID=session)
            self.assertTrue(history_reply["ok"], history_reply)
            history = history_reply["result"]
            recovery_observed["itemID"] = recovery_item
            self._save_manifest()
            self.assertEqual(len(recovery_observed["providerRequests"]), 1)
            self.assertTrue(any(m.get("role") == "assistant" and m.get("content") == "NEXT_DONE" for m in history["messages"]))
            self.assertTrue(any(m.get("role") == "user" and "NEXT" in str(m.get("content")) for m in recovery_observed["providerWindows"][0]))
        self.assertEqual(len(self.manifest["cases"]), 19)
        self.assertEqual(_snapshot(self.fixture), self.fixture_before)

    def test_grep_split_output_preserves_crlf_empty_and_unterminated_records(self):
        target = self.root / "split-records.txt"
        target.write_bytes(b"preamble\r\n\r\nneedle-crlf\r\nskip\nneedle-final")
        self.addCleanup(target.unlink, missing_ok=True)
        wrapper = self.artifacts / "split-rg"
        wrapper.write_text(
            "#!/usr/bin/env python3\n"
            "import json, subprocess, sys, time\n"
            f"result = subprocess.run([{self.rg!r}, *sys.argv[1:]], capture_output=True, check=False)\n"
            "records = [record for record in result.stdout.split(b'\\n') if record]\n"
            "matches = [index for index, record in enumerate(records) if json.loads(record).get('type') == 'match']\n"
            "if not matches:\n"
            "    raise SystemExit(91)\n"
            "first = matches[0]\n"
            "last = matches[-1]\n"
            "for index, record in enumerate(records[:last + 1]):\n"
            "    if index == first:\n"
            "        split = max(1, len(record) // 2)\n"
            "        sys.stdout.buffer.write(record[:split])\n"
            "        sys.stdout.buffer.flush()\n"
            "        time.sleep(0.02)\n"
            "        sys.stdout.buffer.write(record[split:] + b'\\r\\n')\n"
            "        sys.stdout.buffer.flush()\n"
            "        sys.stdout.buffer.write(b'\\r\\n')\n"
            "        sys.stdout.buffer.flush()\n"
            "    else:\n"
            "        ending = b'' if index == last else b'\\n'\n"
            "        sys.stdout.buffer.write(record + ending)\n"
            "        sys.stdout.buffer.flush()\n"
            "sys.stderr.buffer.write(result.stderr)\n"
            "raise SystemExit(result.returncode)\n",
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        agent = self._launch(search_binary=str(wrapper))
        expected = {"rows": [_grep_row("split-records.txt", 3, 12, "needle-crlf\r\n", "needle"), _grep_row("split-records.txt", 5, 30, "needle-final", "needle")], "metadata": {"matches": 2, "truncated": False}}
        self.manifest.setdefault("targetedCases", []).append({"caseID": "grep_split_crlf", "expected": expected, "observed": {}})
        self._case(agent, "grep_split_crlf", "grep", {"pattern": "needle", "path": "split-records.txt", "literal": True}, expectation=expected)

    def test_none_policy_guards(self):
        agent = self._launch("none")
        for case_id, tool, arguments in CASES[17:]:
            session = "none-" + case_id
            item = "item-" + case_id
            record = next(item for item in self.manifest["cases"] if item["caseID"] == case_id)
            failure_observed = {"events": [], "frames": [], "history": {"unavailable": "history has not been requested"}, "providerWindows": [], "requests": [], "timings": {"startedAt": time.time()}, "cleanup": None}
            record["observed"] = failure_observed
            self._save_manifest()
            with self.provider.lock:
                start = len(self.provider.requests)
            failure_frame_start = len(agent.frames)
            failure_request_start = len(agent.requests)
            failure_entry = {"observed": failure_observed}
            self.assertTrue(self._call(failure_entry, agent, session, start, failure_frame_start, failure_request_start, None, "session.create", sessionID=session)["ok"])
            text = json.dumps({"case": case_id, "tool": tool, "arguments": arguments}, ensure_ascii=False)
            self.assertTrue(self._call(failure_entry, agent, session, start, failure_frame_start, failure_request_start, None, "session.prompt", sessionID=session, itemID=item, text=text, resume=False)["ok"])
            failed = self._call(failure_entry, agent, session, start, failure_frame_start, failure_request_start, None, "session.resume", sessionID=session)
            history_reply = self._call(failure_entry, agent, session, start, failure_frame_start, failure_request_start, None, "session.history", sessionID=session)
            history = history_reply.get("result") if history_reply.get("ok") else None
            with self.provider.lock:
                first = self.provider.requests[start]["body"]
                first_windows = [x["body"].get("messages", []) for x in self.provider.requests[start:]]
            advertised = {advertised_tool["function"]["name"] for advertised_tool in first.get("tools", [])}
            failure_observed.update({"failure": failed, "providerWindows": first_windows, "advertised": sorted(advertised)})
            self._save_manifest()
            self.assertFalse(failed["ok"])
            self.assertEqual(failed["error"]["code"], "PROVIDER_PROTOCOL")
            self.assertTrue(failed["error"].get("message", "").strip())
            self.assertTrue(any(x.get("event") == "execution.failed" and x.get("code") == "PROVIDER_PROTOCOL" for x in failure_observed["events"]))
            self.assertFalse(any(x.get("event") == "tool.completed" and x.get("itemID") == item for x in failure_observed["events"]))
            self.assertIsNotNone(history, "public history unavailable after none-policy failure")
            self.assertFalse(any(m.get("role") == "tool" for m in history["messages"]))
            self.assertNotIn(tool, advertised)
            self.assertEqual(len(first_windows), 1)
            recovery = "item-next-" + case_id
            with self.provider.lock:
                started_recovery = len(self.provider.requests)
            recovery_observed = {"events": [], "frames": [], "history": {"unavailable": "history has not been requested"}, "providerWindows": [], "requests": [], "timings": {}, "cleanup": None}
            record["observed"]["recovery"] = recovery_observed
            recovery_frame_start = len(agent.frames)
            recovery_request_start = len(agent.requests)
            recovery_entry = {"observed": recovery_observed}
            recovery_prompt = self._call(recovery_entry, agent, session, started_recovery, recovery_frame_start, recovery_request_start, None, "session.prompt", sessionID=session, itemID=recovery, text=json.dumps({"kind": "plain", "text": "NEXT"}), resume=False)
            self.assertTrue(recovery_prompt["ok"])
            recovery_resume = self._call(recovery_entry, agent, session, started_recovery, recovery_frame_start, recovery_request_start, None, "session.resume", sessionID=session)
            self.assertTrue(recovery_resume["ok"])
            recovery_history_reply = self._call(recovery_entry, agent, session, started_recovery, recovery_frame_start, recovery_request_start, None, "session.history", sessionID=session)
            history = recovery_history_reply.get("result") if recovery_history_reply.get("ok") else None
            recovery_observed.update({"history": history if history is not None else recovery_observed["history"], "providerRequestCount": len(recovery_observed["providerRequests"]), "itemID": recovery})
            self._save_manifest()
            self.assertEqual(recovery_observed["providerRequestCount"], 1)
            self.assertIsNotNone(history, "public history unavailable after none-policy recovery")
            self.assertTrue(any(m.get("role") == "assistant" and m.get("content") == "NEXT_DONE" for m in history["messages"]))
            self.assertTrue(any(m.get("role") == "user" and "NEXT" in str(m.get("content")) for m in recovery_observed["providerWindows"][0]))
            self.assertFalse(any(m.get("role") == "tool" for m in recovery_observed["providerWindows"][0]))
        self.assertEqual(len(self.manifest["cases"]), 19)
        self.assertEqual(_snapshot(self.fixture), self.fixture_before)


if __name__ == "__main__":
    unittest.main()
