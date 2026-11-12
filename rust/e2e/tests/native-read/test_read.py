"""Public JSONL integration tests for the native read tool (M4.01.a).

The coordinator executes this file with the explicitly supplied local binaries.
It intentionally uses only the public agent process, JSONL protocol, and local
OpenAI-compatible HTTP interface.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.parse import quote


ROOT_READ_RUST_BIN = os.environ.get("ROOT_READ_RUST_BIN")
ROOT_READ_BUN = os.environ.get("ROOT_READ_BUN")
ROOT_READ_HOST = os.environ.get("ROOT_READ_HOST")
ROOT_READ_PROJECT_DIR = os.environ.get("ROOT_READ_PROJECT_DIR")
ROOT_READ_ARTIFACT_DIR = os.environ.get("ROOT_READ_ARTIFACT_DIR")


def _json_line(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


class _LocalProvider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.requests: list[dict] = []
        self.responses: list[list[dict]] = []
        self.request_lock = threading.Lock()
        self.serving = threading.Event()
        super().__init__(("127.0.0.1", 0), _ProviderHandler)

    def service_actions(self):
        self.serving.set()


class _ProviderHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        return

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        with self.server.request_lock:
            self.server.requests.append(request)
            ordinal = len(self.server.requests)

        messages = request.get("messages", [])
        tool_history = [message for message in messages if message.get("role") == "tool"]
        latest_user = next((message.get("content", "") for message in reversed(messages) if message.get("role") == "user"), "")
        if latest_user.startswith("continue after "):
            text = "NEXT_DONE"
            chunks = [
                {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        elif tool_history:
            chunks = [
                {"choices": [{"index": 0, "delta": {"content": "FILE_DONE"}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        else:
            chunks = [
                {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": "read-call-" + str(ordinal), "type": "function", "function": {"name": "read", "arguments": self.server.arguments_json}}]}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
        with self.server.request_lock:
            self.server.responses.append(chunks)
        body = "".join("data: " + json.dumps(chunk, ensure_ascii=False) + "\r\n\r\n" for chunk in chunks)
        body = (body + "data: [DONE]\r\n\r\n").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class _Agent:
    """One process and one JSONL dispatcher; replies remain correlated by id."""

    def __init__(self, tool_policy: str = "read", launch_evidence: dict | None = None):
        launch_evidence = launch_evidence if launch_evidence is not None else {}
        self.temp = tempfile.TemporaryDirectory(prefix="native-read-db-")
        self.db = str(Path(self.temp.name) / "agent.sqlite")
        self.provider = _LocalProvider()
        self.provider.arguments_json = "{}"
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.frames: queue.Queue = queue.Queue()
        self.pending: dict[str, dict] = {}
        self.events: list[dict] = []
        self.stdout_frames: list[dict] = []
        self.stderr_bytes = bytearray()
        self.reader_errors: list[str] = []
        self.lock = threading.Lock()
        self.started_at = time.monotonic()
        try:
            if not self.provider.serving.wait(timeout=2):
                raise RuntimeError("local provider did not start")
            self.proc = subprocess.Popen(
                [ROOT_READ_RUST_BIN, "agent", "--db", self.db, "--directory", ROOT_READ_PROJECT_DIR,
                 "--base-url", f"http://127.0.0.1:{self.provider.server_port}/v1", "--model", "fixture",
                 "--bun", ROOT_READ_BUN, "--host", ROOT_READ_HOST, "--step-accounting", "logical",
                 "--restart-recovery", "managed", "--tool-policy", tool_policy, "--max-steps", "4",
                 "--timeout-ms", "5000"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
            )
            launch_evidence.update({"providerStarted": True, "processLaunched": True, "processExitCode": None, "providerThreadClosed": False, "databaseTemporaryDirectoryCleaned": False})
        except BaseException as launch_error:
            cleanup_errors = []
            try:
                self.provider.shutdown()
            except BaseException as cleanup_error:
                cleanup_errors.append(type(cleanup_error).__name__)
            try:
                self.provider.server_close()
            except BaseException as cleanup_error:
                cleanup_errors.append(type(cleanup_error).__name__)
            try:
                self.provider_thread.join(timeout=5)
            except BaseException as cleanup_error:
                cleanup_errors.append(type(cleanup_error).__name__)
            try:
                self.temp.cleanup()
            except BaseException as cleanup_error:
                cleanup_errors.append(type(cleanup_error).__name__)
            launch_evidence.update({"providerStarted": self.provider.serving.is_set(), "processLaunched": False, "processExitCode": None, "providerThreadClosed": not self.provider_thread.is_alive(), "databaseTemporaryDirectoryCleaned": not Path(self.temp.name).exists(), "cleanupErrors": cleanup_errors, "originalError": {"type": type(launch_error).__name__, "message": str(launch_error)}})
            raise
        self.reader = threading.Thread(target=self._dispatch, daemon=True)
        self.reader.start()
        self.stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self.stderr_reader.start()
        self._closed = False
        launch_evidence.update({"providerStarted": self.provider.serving.is_set(), "processLaunched": True, "processExitCode": None, "providerThreadClosed": False, "databaseTemporaryDirectoryCleaned": False})

    def _read_stderr(self):
        assert self.proc.stderr is not None
        try:
            while chunk := self.proc.stderr.read(4096):
                self.stderr_bytes.extend(chunk)
        except BaseException as error:
            self.reader_errors.append(type(error).__name__)

    def _dispatch(self):
        assert self.proc.stdout is not None
        for raw in iter(self.proc.stdout.readline, b""):
            received = time.monotonic()
            try:
                frame = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError):
                malformed = {"_malformed": raw.decode("utf-8", "replace"), "_received": received}
                self.stdout_frames.append(malformed)
                self.frames.put(malformed)
                continue
            frame["_received"] = received
            self.stdout_frames.append(frame)
            if frame.get("event") == "ready":
                self.frames.put(frame)
            elif "id" in frame:
                with self.lock:
                    self.pending[str(frame["id"])] = frame
                self.frames.put({"_reply": str(frame["id"])})
            else:
                self.events.append(frame)
                self.frames.put(frame)

    def ready(self):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise AssertionError("agent exited before public READY")
            try:
                frame = self.frames.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if frame.get("event") == "ready":
                self.ready_seconds = frame["_received"] - self.started_at
                return frame
        raise AssertionError("agent did not become ready within 10 seconds")

    def call(self, op: str, _timeout: float = 12, **fields):
        request_id = "req-" + uuid.uuid4().hex
        request = {"id": request_id, "op": op, **fields}
        assert self.proc.stdin is not None
        self.proc.stdin.write(_json_line(request))
        self.proc.stdin.flush()
        deadline = time.monotonic() + _timeout
        while time.monotonic() < deadline:
            try:
                frame = self.frames.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if frame.get("_reply") == request_id:
                with self.lock:
                    return self.pending.pop(request_id)
        raise AssertionError(f"no reply for public operation {op}")

    def close(self):
        if self._closed:
            return getattr(self, "cleanup_record", {"alreadyClosed": True})
        self._closed = True
        started = time.monotonic()
        deadline = started + 10
        close_reply = None
        fallback = None
        cleanup_errors = []
        try:
            close_reply = self.call("close", _timeout=min(5, max(0.05, deadline - time.monotonic())))
        except BaseException as error:
            fallback = type(error).__name__
        try:
            self.proc.wait(timeout=max(0.05, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            fallback = "kill"
            try:
                self.proc.kill()
            except BaseException as error:
                cleanup_errors.append(type(error).__name__)
            try:
                self.proc.wait(timeout=max(0.05, deadline - time.monotonic()))
            except BaseException as error:
                cleanup_errors.append(type(error).__name__)
        if self.proc.stdin:
            try:
                self.proc.stdin.close()
            except BaseException as error:
                cleanup_errors.append(type(error).__name__)
        for reader in (self.reader, self.stderr_reader):
            try:
                reader.join(timeout=max(0, deadline - time.monotonic()))
            except BaseException as error:
                cleanup_errors.append(type(error).__name__)
        for stream in (self.proc.stdout, self.proc.stderr):
            if stream:
                try:
                    stream.close()
                except BaseException as error:
                    cleanup_errors.append(type(error).__name__)
        try:
            self.provider.shutdown()
            self.provider.server_close()
        except BaseException as error:
            cleanup_errors.append(type(error).__name__)
        try:
            self.provider_thread.join(timeout=max(0, deadline - time.monotonic()))
        except BaseException as error:
            cleanup_errors.append(type(error).__name__)
        try:
            self.temp.cleanup()
        except BaseException as error:
            cleanup_errors.append(type(error).__name__)
        self.cleanup_record = {
            "reply": close_reply,
            "exitCode": self.proc.returncode,
            "elapsedSeconds": time.monotonic() - started,
            "fallback": fallback,
            "errors": cleanup_errors,
            "providerClosed": not self.provider_thread.is_alive(),
            "stdoutReaderClosed": not self.reader.is_alive(),
            "stderrReaderClosed": not self.stderr_reader.is_alive(),
            "stdoutFrames": self.stdout_frames,
            "stderrBytesBase64": base64.b64encode(self.stderr_bytes).decode("ascii"),
            "readerErrors": self.reader_errors,
        }
        return self.cleanup_record


def _snapshot(path: Path) -> dict:
    if path.is_symlink():
        return {"type": "symlink", "target": os.readlink(path)}
    if path.is_fifo():
        return {"type": "fifo"}
    if path.is_dir():
        return {"type": "directory"}
    if not path.exists():
        return {"type": "missing"}
    data = path.read_bytes()
    return {"type": "file", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def _write_manifest(case: dict):
    artifact_dir = Path(ROOT_READ_ARTIFACT_DIR)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "original-comparison-inputs.json"
    manifest = {"version": "M4.01.a-v1.0.2", "cases": []}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["cases"] = [entry for entry in manifest["cases"] if entry.get("caseID") != case.get("caseID")]
    manifest["cases"].append(case)
    temporary = manifest_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest_path)


def _file_uri(path: Path) -> str:
    return "file://" + quote(os.path.abspath(path), safe="/:@")


class NativeReadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = [ROOT_READ_RUST_BIN, ROOT_READ_BUN, ROOT_READ_HOST, ROOT_READ_PROJECT_DIR, ROOT_READ_ARTIFACT_DIR]
        if any(not value for value in required):
            raise unittest.SkipTest("coordinator did not supply required ROOT_READ_* paths")
        cls.project = Path(ROOT_READ_PROJECT_DIR).resolve()
        cls.project.mkdir(parents=True, exist_ok=True)

    def test_public_cases(self):
        cases_dir = self.project / "cases"
        folder = cases_dir / "dir"
        link = folder / "link"
        external_root = self.project.parent / "outside" / (self.project.name + "-native-read-external")
        external_file = external_root / "external.txt"
        external_link = external_root / "external-link.txt"
        planned_paths = [cases_dir / name for name in ("unicode.txt", "empty.txt", "invalid.txt", "nul.bin", "lines.txt", "wide.txt", "long.txt", "space name.txt", "target.txt", "image.png", "owned-pipe")] + [folder, folder / "d", folder / "a.txt", folder / "b.txt", link, external_root, external_file, external_link]
        _write_manifest({"caseID": "fixture-plan", "fixturePaths": [str(path) for path in planned_paths], "fixtureRecipe": "M4.01.a corpus v1.0.1; bytes, line counts, directory entries, symlink targets, and media bytes are fixed by the public corpus", "observed": None})
        cases_dir.mkdir(parents=True, exist_ok=True)
        (cases_dir / "unicode.txt").write_bytes("alpha\r\nЯ🙂\r\n\r\nlast\n".encode())
        (cases_dir / "empty.txt").write_bytes(b"")
        (cases_dir / "invalid.txt").write_bytes(b"A\xffB\n")
        (cases_dir / "nul.bin").write_bytes(b"\x00\x01\x02")
        (cases_dir / "lines.txt").write_text("".join(f"L{i:04d}\n" for i in range(1, 2201)), encoding="utf-8")
        (cases_dir / "wide.txt").write_text("".join("x" * 300 + "\n" for _ in range(200)), encoding="utf-8")
        (cases_dir / "long.txt").write_text("q" * 2001 + "\n", encoding="utf-8")
        (cases_dir / "space name.txt").write_text("hello\n", encoding="utf-8")
        (cases_dir / "target.txt").write_text("linked text\n", encoding="utf-8")
        folder.mkdir(exist_ok=True)
        (folder / "d").mkdir(exist_ok=True)
        (folder / "a.txt").write_text("a\n", encoding="utf-8")
        (folder / "b.txt").write_text("b\n", encoding="utf-8")
        if link.exists() or link.is_symlink():
            link.unlink()
        link.symlink_to(cases_dir / "target.txt")
        media = cases_dir / "image.png"
        media.write_bytes(bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082"))
        fifo = cases_dir / "owned-pipe"
        if not fifo.exists():
            os.mkfifo(fifo)
        external_root.mkdir(parents=True, exist_ok=True)
        external_file.write_text("outside text\n", encoding="utf-8")
        if external_link.exists() or external_link.is_symlink():
            external_link.unlink()
        external_link.symlink_to(external_file)

        recipe = {
            "project": str(self.project), "externalRoot": str(external_root),
            "files": {str(path): _snapshot(path) for path in [cases_dir / "unicode.txt", cases_dir / "empty.txt", cases_dir / "invalid.txt", cases_dir / "nul.bin", cases_dir / "lines.txt", cases_dir / "wide.txt", cases_dir / "long.txt", cases_dir / "space name.txt", cases_dir / "target.txt", folder, folder / "d", folder / "a.txt", folder / "b.txt", link, media, fifo, external_file, external_link]},
            "recipe": "M4.01.a corpus v1.0.1: literal bytes/line counts documented in the public corpus",
        }
        _write_manifest({"caseID": "fixture-setup", "fixtureRecipe": recipe, "expected": None, "observed": None})

        # Expectations here are derived from the public corpus examples and
        # specified fixture arithmetic, never from Rust observations.
        cases = [
            ("unicode-page", {"path": "cases/unicode.txt", "offset": 2, "limit": 2}, {"type": "text-page", "content": "Я🙂\n", "mime": "text/plain", "offset": 2, "truncated": True, "next": 4}, "Read file cases/unicode.txt, lines 2-3\n2: Я🙂\n3: \n[Output truncated. Continue reading with offset: 4]", "text"),
            ("unicode-zero-defaults", {"path": "cases/unicode.txt", "offset": 0, "limit": 0}, None, None, "defaults"),
            ("empty", {"path": "cases/empty.txt"}, {"type": "file", "uri": _file_uri(cases_dir / "empty.txt"), "name": "empty.txt", "content": "", "encoding": "utf8", "mime": "text/plain"}, "Read file cases/empty.txt, 0 lines", "text"),
            ("invalid-utf8", {"path": "cases/invalid.txt", "offset": 1, "limit": 10}, {"type": "text-page", "content": "A�B", "mime": "text/plain", "offset": 1, "truncated": False}, "Read file cases/invalid.txt, lines 1-1\n1: A�B", "text"),
            ("nul-binary", {"path": "cases/nul.bin"}, None, None, "BINARY_FILE"),
            ("line-page-first", {"path": "cases/lines.txt", "offset": 1, "limit": 3000}, None, None, "lines-first"),
            ("line-page-second", {"path": "cases/lines.txt", "offset": 2001, "limit": 3000}, None, None, "lines-second"),
            ("byte-cap", {"path": "cases/wide.txt", "offset": 1, "limit": 2000}, None, None, "wide"),
            ("line-clip", {"path": "cases/long.txt", "offset": 1, "limit": 10}, None, None, "long"),
            ("directory-first", {"path": "cases/dir", "offset": 2, "limit": 2}, {"type": "list-page", "entries": [{"path": "a.txt", "type": "file"}, {"path": "b.txt", "type": "file"}], "truncated": True, "next": 4}, "Read directory cases/dir, entries 2-3\na.txt\nb.txt\n[Output truncated. Continue reading with offset: 4]", "directory"),
            ("directory-second", {"path": "cases/dir", "offset": 4, "limit": 2}, {"type": "list-page", "entries": [{"path": "link", "type": "symlink"}], "truncated": False}, "Read directory cases/dir, entries 4-4\nlink", "directory"),
            ("space-name", {"path": "cases/space name.txt"}, {"type": "file", "uri": _file_uri(cases_dir / "space name.txt"), "name": "space name.txt", "content": "hello\n", "encoding": "utf8", "mime": "text/plain"}, "Read file cases/space name.txt, lines 1-1\n1: hello", "text"),
            ("absolute", {"path": str((cases_dir / "space name.txt").resolve())}, None, None, "absolute"),
            ("external", {"path": str(external_file)}, None, None, "external"),
            ("external-symlink", {"path": str(external_link)}, None, None, "external-link"),
            ("missing", {"path": "cases/missing-" + uuid.uuid4().hex + ".txt"}, None, None, "NOT_FOUND"),
            ("offset-range", {"path": "cases/empty.txt", "offset": 2}, None, None, "OFFSET_OUT_OF_RANGE"),
            ("fifo", {"path": "cases/owned-pipe"}, None, None, "UNSUPPORTED_TYPE"),
            ("negative-offset", {"path": "cases/unicode.txt", "offset": -1}, None, None, "INVALID_ARGUMENTS"),
            ("unknown-argument", {"path": "cases/unicode.txt", "extra": True}, {"type": "file", "uri": _file_uri(cases_dir / "unicode.txt"), "name": "unicode.txt", "content": "alpha\r\nЯ🙂\r\n\r\nlast\n", "encoding": "utf8", "mime": "text/plain"}, "Read file cases/unicode.txt, lines 1-4\n1: alpha\r\n2: Я🙂\r\n3: \r\n4: last", "success-unknown"),
            ("unsupported-media", {"path": "cases/image.png"}, None, None, "UNSUPPORTED_MEDIA"),
        ]
        before = recipe["files"]
        cleanup_failures = []
        for case_id, arguments, expected_output, expected_content, kind in cases:
            if kind == "defaults":
                expected_output = {"type": "text-page", "content": "alpha\nЯ🙂\n\nlast", "mime": "text/plain", "offset": 1, "truncated": False}
                expected_content = "Read file cases/unicode.txt, lines 1-4\n1: alpha\n2: Я🙂\n3: \n4: last"
            if kind == "lines-first":
                expected_output = {"type": "text-page", "content": "".join(f"L{i:04d}\n" for i in range(1, 2000)) + "L2000", "mime": "text/plain", "offset": 1, "truncated": True, "next": 2001}
                expected_content = "Read file cases/lines.txt, lines 1-2000\n" + "".join(f"{i}: L{i:04d}\n" for i in range(1, 2001)).rstrip("\n") + "\n[Output truncated. Continue reading with offset: 2001]"
            if kind == "lines-second":
                expected_output = {"type": "text-page", "content": "".join(f"L{i:04d}\n" for i in range(2001, 2200)) + "L2200", "mime": "text/plain", "offset": 2001, "truncated": False}
                expected_content = "Read file cases/lines.txt, lines 2001-2200\n" + "".join(f"{i}: L{i:04d}\n" for i in range(2001, 2201)).rstrip("\n")
            if kind == "wide":
                text = ("x" * 300 + "\n") * 169 + "x" * 300
                expected_output = {"type": "text-page", "content": text, "mime": "text/plain", "offset": 1, "truncated": True, "next": 171}
                expected_content = "Read file cases/wide.txt, lines 1-170\n" + "".join(f"{i}: {'x' * 300}\n" for i in range(1, 171)).rstrip("\n") + "\n[Output truncated. Continue reading with offset: 171]"
            if kind == "long":
                clipped = "q" * 2000 + "... (line truncated to 2000 chars)"
                expected_output = {"type": "text-page", "content": clipped, "mime": "text/plain", "offset": 1, "truncated": False}
                expected_content = "Read file cases/long.txt, lines 1-1\n1: " + clipped
            if kind == "absolute":
                expected_output = {"type": "file", "uri": _file_uri(cases_dir / "space name.txt"), "name": "space name.txt", "content": "hello\n", "encoding": "utf8", "mime": "text/plain"}
                expected_content = "Read file " + str((cases_dir / "space name.txt").resolve()) + ", lines 1-1\n1: hello"
            if kind in ("external", "external-link"):
                target = external_file if kind == "external" else external_link
                expected_output = {"type": "file", "uri": _file_uri(target), "name": target.name, "content": "outside text\n", "encoding": "utf8", "mime": "text/plain"}
                expected_content = f"Read file {target}, lines 1-1\n1: outside text"
            if kind == "directory":
                pass
            if kind in ("NOT_FOUND", "BINARY_FILE", "OFFSET_OUT_OF_RANGE", "UNSUPPORTED_TYPE", "INVALID_ARGUMENTS", "UNSUPPORTED_MEDIA"):
                resource = arguments["path"]
                if kind == "NOT_FOUND": message = "File not found: " + resource
                elif kind == "BINARY_FILE": message = "Cannot read binary file: " + resource
                elif kind == "OFFSET_OUT_OF_RANGE": message = "Offset 2 is out of range for this file (0 lines)"
                elif kind == "UNSUPPORTED_TYPE": message = "Path is not a file or directory: " + resource
                elif kind == "UNSUPPORTED_MEDIA": message = "Unsupported media file: " + resource
                else: message = "Invalid read arguments"
                expected_output = {"type": "error", "code": kind, "message": message}
                expected_content = message

            snapshots_before = {name: _snapshot(Path(name)) for name in before}
            agent = None
            launch_evidence = {}
            case_observation = {"caseID": case_id, "arguments": arguments, "fixturePaths": list(before), "expected": {"output": expected_output, "content": expected_content, "isError": kind in ("NOT_FOUND", "BINARY_FILE", "OFFSET_OUT_OF_RANGE", "UNSUPPORTED_TYPE", "INVALID_ARGUMENTS", "UNSUPPORTED_MEDIA")}, "observed": {"ready": None, "stdoutFrames": [], "stderrBytesBase64": "", "processExitCode": None, "launchCleanup": launch_evidence, "error": None}, "environment": {"project": str(self.project), "externalRoot": str(external_root)}}
            _write_manifest(case_observation)
            try:
                agent = _Agent(launch_evidence=launch_evidence)
                self.addCleanup(agent.close)
                ready = agent.ready()
                case_observation["observed"].update({"ready": ready, "startupSeconds": agent.ready_seconds, "stdoutFrames": list(agent.stdout_frames)})
                _write_manifest(case_observation)
                agent.provider.arguments_json = json.dumps(arguments, ensure_ascii=False)
                session_id = "read-" + uuid.uuid4().hex[:20]
                item_id = "item-" + uuid.uuid4().hex[:20]
                case_observation["observed"]["sessionCreate"] = agent.call("session.create", sessionID=session_id)
                _write_manifest(case_observation)
                invocation_started = time.monotonic()
                prompt = agent.call("session.prompt", sessionID=session_id, itemID=item_id, text="read fixture " + case_id, resume=False)
                case_observation["observed"]["prompt"] = prompt
                _write_manifest(case_observation)
                case_observation["observed"]["resume"] = agent.call("session.resume", sessionID=session_id)
                invocation_seconds = time.monotonic() - invocation_started
                _write_manifest(case_observation)
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and not any(event.get("event") == "tool.completed" and event.get("itemID") == item_id for event in agent.events):
                    try:
                        agent.frames.get(timeout=0.05)
                    except queue.Empty:
                        pass
                matching = [event for event in agent.events if event.get("event") == "tool.completed" and event.get("itemID") == item_id]
                history = agent.call("session.history", sessionID=session_id)
                requests = list(agent.provider.requests)
                primary_requests = list(requests)
                primary_responses = list(agent.provider.responses)
                snapshots_after = {name: _snapshot(Path(name)) for name in before}
                case_observation["observed"].update({"startupSeconds": agent.ready_seconds, "invocationSeconds": invocation_seconds, "toolEvents": matching, "history": history, "providerRequests": requests, "snapshotsBefore": snapshots_before, "snapshotsAfter": snapshots_after, "events": list(agent.events)})
                _write_manifest(case_observation)

                # Prove the same process remains live after every operation,
                # including errors, using a distinct newly admitted item.
                agent.provider.arguments_json = json.dumps({"path": "cases/space name.txt"}, ensure_ascii=False)
                next_prompt = agent.call("session.prompt", sessionID=session_id, itemID="next-" + uuid.uuid4().hex[:20], text="continue after " + case_id, resume=False)
                next_id = next_prompt.get("result", {}).get("itemID")
                next_resume = agent.call("session.resume", sessionID=session_id)
                next_history = agent.call("session.history", sessionID=session_id)
                requests = list(agent.provider.requests)
                snapshots_after = {name: _snapshot(Path(name)) for name in before}
                case_observation["observed"].update({"startupSeconds": agent.ready_seconds, "primaryProviderRequests": primary_requests, "primaryProviderResponses": primary_responses, "nextPrompt": next_prompt, "nextResume": next_resume, "toolEvents": matching, "history": history, "continuationHistory": next_history, "providerRequests": requests, "providerResponses": list(agent.provider.responses), "snapshotsBefore": snapshots_before, "snapshotsAfter": snapshots_after, "events": list(agent.events)})
                _write_manifest(case_observation)

                self.assertEqual(len(matching), 1, case_id)
                self.assertLessEqual(case_observation["observed"]["startupSeconds"], 10, case_id)
                self.assertLessEqual(invocation_seconds, 10, case_id)
                event = matching[0]
                is_error = expected_output.get("type") == "error"
                self.assertEqual(event.get("name"), "read", case_id)
                self.assertEqual(event.get("isError"), is_error, case_id)
                self.assertEqual(event.get("output"), expected_output, case_id)
                self.assertEqual(event.get("content"), expected_content, case_id)
                self.assertEqual(len(primary_requests), 2, case_id)
                self.assertEqual(len(requests), 3, case_id)
                schema = requests[0]["tools"][0]["function"]["parameters"]
                self.assertEqual({key: schema.get(key) for key in ("type", "required", "additionalProperties")}, {"type": "object", "required": ["path"], "additionalProperties": False}, case_id)
                self.assertEqual(schema.get("properties", {}).get("path", {}).get("type"), "string", case_id)
                for key in ("offset", "limit"):
                    self.assertEqual(schema.get("properties", {}).get(key, {}).get("type"), "integer", case_id)
                    self.assertEqual(schema.get("properties", {}).get(key, {}).get("minimum"), 0, case_id)
                messages = history["result"]["messages"]
                tool_messages = [message for message in messages if message.get("role") == "tool"]
                self.assertEqual(len(tool_messages), 1, case_id)
                self.assertEqual(tool_messages[0].get("content"), expected_content, case_id)
                self.assertEqual(tool_messages[0].get("tool_call_id"), event.get("callID"), case_id)
                self.assertEqual(snapshots_before, snapshots_after, case_id)
                self.assertEqual(next_id, next_prompt.get("result", {}).get("itemID"), case_id)
                self.assertTrue(next_resume.get("ok"), case_id)
                self.assertEqual(requests[1]["messages"][-1].get("content"), expected_content, case_id)
                self.assertEqual(requests[1]["messages"][-1].get("tool_call_id"), event.get("callID"), case_id)
                self.assertEqual(history["result"]["messages"][-1].get("content"), "FILE_DONE", case_id)
                self.assertEqual(requests[2]["messages"][-1].get("content"), "continue after " + case_id, case_id)
                self.assertEqual(next_history["result"]["messages"][-1].get("content"), "NEXT_DONE", case_id)
                self.assertTrue(all("output" not in message and "isError" not in message for request in requests for message in request["messages"]), case_id)
            except BaseException as error:
                case_observation["observed"]["error"] = {"type": type(error).__name__, "message": str(error)}
                case_observation["observed"]["launchCleanup"] = launch_evidence
                if agent:
                    case_observation["observed"].update({"stdoutFrames": list(agent.stdout_frames), "stderrBytesBase64": base64.b64encode(agent.stderr_bytes).decode("ascii"), "processExitCode": agent.proc.poll(), "providerRequests": list(agent.provider.requests), "providerResponses": list(agent.provider.responses), "events": list(agent.events)})
                try:
                    _write_manifest(case_observation)
                except BaseException:
                    pass
                raise
            finally:
                if agent:
                    cleanup = agent.close()
                    case_observation["observed"].update({"cleanup": cleanup, "launchCleanup": launch_evidence, "stdoutFrames": cleanup["stdoutFrames"], "stderrBytesBase64": cleanup["stderrBytesBase64"], "processExitCode": cleanup["exitCode"], "providerRequests": list(agent.provider.requests), "providerResponses": list(agent.provider.responses), "events": list(agent.events)})
                    if cleanup["fallback"] or cleanup["errors"] or cleanup["exitCode"] != 0 or cleanup["elapsedSeconds"] > 10 or not cleanup["providerClosed"] or not cleanup["stdoutReaderClosed"] or not cleanup["stderrReaderClosed"]:
                        cleanup_failures.append({"caseID": case_id, "cleanup": cleanup})
                    active_failure = sys.exc_info()[0] is not None
                    try:
                        _write_manifest(case_observation)
                    except BaseException:
                        if not active_failure:
                            raise

        self.assertFalse(cleanup_failures, cleanup_failures)

        agent = None
        launch_evidence = {}
        denied = {
            "caseID": "none-policy",
            "arguments": {"path": "cases/space name.txt"},
            "fixturePaths": list(before),
            "expected": {"failureCode": "PROVIDER_PROTOCOL", "failedRootRequests": 1, "totalRequests": 2, "nextText": "NEXT_DONE", "contentLeak": False},
            "observed": {"ready": None, "stdoutFrames": [], "stderrBytesBase64": "", "processExitCode": None, "launchCleanup": launch_evidence, "error": None},
            "environment": {"project": str(self.project)},
        }
        _write_manifest(denied)
        try:
            agent = _Agent(tool_policy="none", launch_evidence=launch_evidence)
            self.addCleanup(agent.close)
            ready = agent.ready()
            denied["observed"].update({"ready": ready, "startupSeconds": agent.ready_seconds, "stdoutFrames": list(agent.stdout_frames)})
            _write_manifest(denied)
            agent.provider.arguments_json = json.dumps(denied["arguments"])
            session_id = "none-" + uuid.uuid4().hex[:20]
            first_item = "item-" + uuid.uuid4().hex[:20]
            created = agent.call("session.create", sessionID=session_id)
            denied["observed"]["create"] = created
            _write_manifest(denied)
            failed_started = time.monotonic()
            prompt = agent.call("session.prompt", sessionID=session_id, itemID=first_item, text="denial fixture", resume=False)
            denied["observed"]["prompt"] = prompt
            _write_manifest(denied)
            failed_resume = agent.call("session.resume", sessionID=session_id)
            failed_seconds = time.monotonic() - failed_started
            denied["observed"].update({"failedResume": failed_resume, "failedSeconds": failed_seconds})
            _write_manifest(denied)
            failed_history = agent.call("session.history", sessionID=session_id)
            first_requests = list(agent.provider.requests)
            first_responses = list(agent.provider.responses)
            first_events = list(agent.events)
            denied["observed"].update({"failedHistory": failed_history, "firstRequests": first_requests, "firstResponses": first_responses, "firstEvents": first_events})
            _write_manifest(denied)
            next_item = "next-" + uuid.uuid4().hex[:20]
            next_prompt = agent.call("session.prompt", sessionID=session_id, itemID=next_item, text="continue after none-policy", resume=False)
            denied["observed"]["nextPrompt"] = next_prompt
            _write_manifest(denied)
            next_resume = agent.call("session.resume", sessionID=session_id)
            denied["observed"]["nextResume"] = next_resume
            final_history = agent.call("session.history", sessionID=session_id)
            requests = list(agent.provider.requests)
            denied["observed"].update({"history": final_history, "providerRequests": requests, "providerResponses": list(agent.provider.responses), "events": list(agent.events)})
            _write_manifest(denied)

            failed_messages = failed_history["result"]["messages"]
            final_messages = final_history["result"]["messages"]
            self.assertEqual(ready.get("protocol"), "m2a/2")
            self.assertLessEqual(denied["observed"]["startupSeconds"], 10)
            self.assertLessEqual(failed_seconds, 10)
            self.assertTrue(created.get("ok"))
            self.assertTrue(prompt.get("ok"))
            self.assertEqual(len(first_requests), 1)
            self.assertFalse(any(tool.get("function", {}).get("name") == "read" for tool in first_requests[0].get("tools", [])))
            self.assertFalse(failed_resume.get("ok"))
            self.assertEqual(failed_resume.get("error", {}).get("code"), "PROVIDER_PROTOCOL")
            self.assertTrue(failed_resume.get("error", {}).get("message"))
            self.assertTrue(any(event.get("event") == "execution.failed" and event.get("code") == "PROVIDER_PROTOCOL" and event.get("itemID") == first_item for event in first_events))
            self.assertFalse(any(event.get("event", "").startswith("tool.") and event.get("itemID") == first_item for event in first_events))
            self.assertFalse(any(message.get("role") == "tool" for message in failed_messages))
            self.assertFalse(any("space name.txt" in str(message) or "hello" in str(message) for message in failed_messages))
            self.assertFalse(any("space name.txt" in str(event) or "hello" in str(event) for event in first_events))
            self.assertEqual(len(requests), 2)
            self.assertTrue(next_prompt.get("ok"))
            self.assertTrue(next_resume.get("ok"))
            self.assertEqual(final_messages[-1].get("content"), "NEXT_DONE")
        except BaseException as error:
            denied["observed"]["error"] = {"type": type(error).__name__, "message": str(error)}
            denied["observed"]["launchCleanup"] = launch_evidence
            if agent:
                denied["observed"].update({"stdoutFrames": list(agent.stdout_frames), "stderrBytesBase64": base64.b64encode(agent.stderr_bytes).decode("ascii"), "processExitCode": agent.proc.poll(), "providerRequests": list(agent.provider.requests), "providerResponses": list(agent.provider.responses), "events": list(agent.events)})
            try:
                _write_manifest(denied)
            except BaseException:
                pass
            raise
        finally:
            if agent:
                cleanup = agent.close()
                denied["observed"].update({"cleanup": cleanup, "launchCleanup": launch_evidence, "stdoutFrames": cleanup["stdoutFrames"], "stderrBytesBase64": cleanup["stderrBytesBase64"], "processExitCode": cleanup["exitCode"], "providerRequests": list(agent.provider.requests), "providerResponses": list(agent.provider.responses), "events": list(agent.events)})
                if cleanup["fallback"] or cleanup["errors"] or cleanup["exitCode"] != 0 or cleanup["elapsedSeconds"] > 10 or not cleanup["providerClosed"] or not cleanup["stdoutReaderClosed"] or not cleanup["stderrReaderClosed"]:
                    cleanup_failures.append({"caseID": "none-policy", "cleanup": cleanup})
                active_failure = sys.exc_info()[0] is not None
                try:
                    _write_manifest(denied)
                except BaseException:
                    if not active_failure:
                        raise
        self.assertFalse(cleanup_failures, cleanup_failures)
