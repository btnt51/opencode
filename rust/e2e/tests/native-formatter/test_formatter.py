"""Public black-box integration coverage for native registered formatters.

The coordinator runs this module with the configured Rust executable. This test
uses only the documented JSONL Agent transport and public session operations.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HERE = pathlib.Path(__file__).resolve().parent
AGENT_MODULE = HERE.parent / "native-search" / "test_search.py"
sys.dont_write_bytecode = True
AGENT_SPEC = importlib.util.spec_from_file_location("approved_agent_transport", AGENT_MODULE)
AGENT_IMPORT = importlib.util.module_from_spec(AGENT_SPEC)
sys.modules[AGENT_SPEC.name] = AGENT_IMPORT
AGENT_SPEC.loader.exec_module(AGENT_IMPORT)
Agent = AGENT_IMPORT.Agent


def formatter_script() -> str:
    return """import json, os, pathlib, sys
mode, filename = sys.argv[1], pathlib.Path(sys.argv[2])
with open(os.environ['FMT_LOG'], 'a', encoding='utf-8') as log:
    log.write(json.dumps({'mode': mode, 'target': str(filename.resolve()), 'cwd': str(pathlib.Path.cwd()), 'value': os.environ.get('FMT_VALUE')}, ensure_ascii=False) + '\\n')
if mode == 'upper':
    text = filename.read_text(encoding='utf-8').lstrip('\\ufeff').replace('\\r\\n', '\\n')
    filename.write_text(text.upper(), encoding='utf-8')
elif mode == 'first':
    filename.write_text('FIRST\\n', encoding='utf-8')
elif mode == 'second':
    filename.write_text('SECOND\\n', encoding='utf-8')
elif mode == 'reject':
    sys.exit(23)
elif mode == 'partial':
    filename.write_text('PARTIAL\\n', encoding='utf-8')
    sys.exit(23)
"""


def formatter_config(python: str, script: pathlib.Path, log: pathlib.Path) -> dict:
    def command(mode: str) -> list[str]:
        return [python, str(script), mode, "$FILE"]

    def entry(mode: str, extensions: list[str], *, environment: dict | None = None, disabled: bool = False) -> dict:
        return {
            "command": command(mode),
            "extensions": extensions,
            "environment": {"FMT_LOG": str(log), **(environment or {})},
            "disabled": disabled,
        }

    return {
        ".fmt": entry("upper", [".fmt"], environment={"FMT_VALUE": "FORMATTER_ENV"}),
        ".off": entry("upper", [".off"], disabled=True),
        ".order": entry("first", [".order"]),
        ".order-second": entry("second", [".order"]),
        ".fallback-reject": entry("reject", [".fallback"]),
        ".fallback-upper": entry("upper", [".fallback"], environment={"FMT_VALUE": "FORMATTER_ENV"}),
        ".partial": entry("partial", [".partial"]),
    }


def make_cases(project: pathlib.Path) -> list[dict]:
    return [
        {"id": "01-write-create", "tool": "write", "path": "create.fmt", "arguments": {"path": "create.fmt", "content": "before\n"}, "before": None, "after": "BEFORE\n", "mode": ["upper"], "existed": False, "content": "Created file successfully: create.fmt"},
        {"id": "02-write-bom-crlf", "tool": "write", "path": "bom.fmt", "arguments": {"path": "bom.fmt", "content": "before\r\n"}, "before": "\ufeffold\r\n", "after": "\ufeffBEFORE\n", "mode": ["upper"], "existed": True, "content": "Wrote file successfully: bom.fmt"},
        {"id": "03-edit-two-lines", "tool": "edit", "path": "edit.fmt", "arguments": {"path": "edit.fmt", "oldString": "before", "newString": "changed"}, "before": "before\nrest\n", "after": "CHANGED\nREST\n", "mode": ["upper"], "replacements": 1, "additions": 2, "deletions": 2},
        {"id": "04-edit-bom-crlf", "tool": "edit", "path": "edit-bom.fmt", "arguments": {"path": "edit-bom.fmt", "oldString": "one", "newString": "changed"}, "before": "\ufeffone\r\ntwo\r\n", "after": "\ufeffCHANGED\nTWO\n", "mode": ["upper"], "replacements": 1, "additions": 2, "deletions": 2},
        {"id": "05-disabled", "tool": "write", "path": "disabled.off", "arguments": {"path": "disabled.off", "content": "raw\n"}, "before": None, "after": "raw\n", "mode": [], "existed": False, "content": "Created file successfully: disabled.off"},
        {"id": "06-no-match-extension", "tool": "write", "path": "unmatched.plain", "arguments": {"path": "unmatched.plain", "content": "raw\n"}, "before": None, "after": "raw\n", "mode": [], "existed": False, "content": "Created file successfully: unmatched.plain"},
        {"id": "07-first-zero-exit", "tool": "write", "path": "ordered.order", "arguments": {"path": "ordered.order", "content": "raw\n"}, "before": None, "after": "FIRST\n", "mode": ["first"], "existed": False, "content": "Created file successfully: ordered.order"},
        {"id": "08-reject-then-upper", "tool": "edit", "path": "fallback.fallback", "arguments": {"path": "fallback.fallback", "oldString": "before", "newString": "changed"}, "before": "before\n", "after": "CHANGED\n", "mode": ["reject", "upper"], "replacements": 1, "additions": 1, "deletions": 1},
        {"id": "09-partial-no-repair", "tool": "write", "path": "partial.partial", "arguments": {"path": "partial.partial", "content": "raw\n"}, "before": "\ufeffold\n", "after": "PARTIAL\n", "mode": ["partial"], "existed": True, "content": "Wrote file successfully: partial.partial"},
        {"id": "10-no-match-then-next", "tool": "edit", "path": "invalid.fmt", "arguments": {"path": "invalid.fmt", "oldString": "absent", "newString": "changed"}, "before": "keep\n", "after": "keep\n", "mode": [], "error": {"type": "error", "code": "NO_MATCH", "message": "Could not find oldString in invalid.fmt. It must match exactly, including whitespace and indentation."}, "replacements": 0},
    ]


class ProviderState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.requests: list[dict] = []
        self.case_index = 0
        self.next_text = False
        self.case_request_count = 0


class TransportFailure(Exception):
    pass


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = body.get("messages", [])
        with self.server.state.lock:
            self.server.state.requests.append(body)
            index = self.server.state.case_index
            request_number = self.server.state.case_request_count
            self.server.state.case_request_count += 1
        if request_number > 0:
            answer = "NEXT_DONE" if self.server.cases[index]["id"] == "10-no-match-then-next" and request_number > 1 else "FMT_DONE"
            chunks = [self._chunk({"choices": [{"index": 0, "delta": {"content": answer}, "finish_reason": "stop"}]}), "data: [DONE]\n\n"]
        else:
            case = self.server.cases[index]
            call_id = f"call-{case['id']}"
            arguments = json.dumps(case["arguments"], ensure_ascii=False, separators=(",", ":"))
            chunks = [self._chunk({"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": call_id, "type": "function", "function": {"name": case["tool"], "arguments": arguments}}]}, "finish_reason": "tool_calls"}]}), "data: [DONE]\n\n"]
        payload = "".join(chunks).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    @staticmethod
    def _chunk(value: dict) -> str:
        return "data: " + json.dumps(value, ensure_ascii=False) + "\n\n"

    def log_message(self, format: str, *args) -> None:
        return


class NativeFormatterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.provider = None
        cls.provider_thread = None
        cls.db_dir = None
        cls.original_formatter_environment = None
        cls.cleanup_results = []
        cls.cleanup_failures = []
        cls.manifest = None
        cls.manifest_path = None
        cls.addClassCleanup(cls._cleanup_resources)
        cls.rust = os.environ["ROOT_FORMATTER_RUST_BIN"]
        cls.bun = os.environ["ROOT_FORMATTER_BUN"]
        cls.host = os.environ["ROOT_FORMATTER_HOST"]
        cls.project = pathlib.Path(os.environ["ROOT_FORMATTER_PROJECT_DIR"]).resolve()
        cls.artifacts = pathlib.Path(os.environ["ROOT_FORMATTER_ARTIFACT_DIR"]).resolve()
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.python = sys.executable
        cls.script = cls.artifacts / "registered-formatter.py"
        cls.config_path = cls.artifacts / "formatter-config.json"
        cls.log = cls.artifacts / "formatter-invocations.jsonl"
        cls.script.write_text(formatter_script(), encoding="utf-8")
        cls.config = {"formatter": formatter_config(cls.python, cls.script, cls.log)}
        cls.config_path.write_text(json.dumps(cls.config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        cls.original_formatter_environment = {key: os.environ.get(key) for key in ("FMT_LOG", "FMT_VALUE")}
        os.environ["FMT_LOG"] = str(cls.log)
        os.environ["FMT_VALUE"] = "INHERITED"
        cls.cases = make_cases(cls.project)
        cls.provider_state = ProviderState()
        cls.provider_state.case_index = 0
        cls.provider = ThreadingHTTPServer(("127.0.0.1", 0), ProviderHandler)
        cls.provider.state = cls.provider_state
        cls.provider.cases = cls.cases
        cls.provider_thread = threading.Thread(target=cls.provider.serve_forever, daemon=True)
        cls.provider_thread.start()
        cls.provider_url = f"http://127.0.0.1:{cls.provider.server_address[1]}/v1"
        cls.db_dir = pathlib.Path(tempfile.mkdtemp(prefix="native-formatter-db-"))
        cls.manifest_path = cls.artifacts / "original-comparison-inputs.json"
        cls.manifest = {
            "version": "M4.03.b-v1.0.1",
            "cases": [],
            "resources": {
                "project": str(cls.project),
                "artifactDirectory": str(cls.artifacts),
                "python": cls.python,
                "script": str(cls.script),
                "scriptSha256": hashlib.sha256(cls.script.read_bytes()).hexdigest(),
                "config": str(cls.config_path),
                "configSha256": hashlib.sha256(cls.config_path.read_bytes()).hexdigest(),
                "log": str(cls.log),
                "inheritedEnvironment": {"FMT_LOG": str(cls.log), "FMT_VALUE": "INHERITED"},
                "previousEnvironment": cls.original_formatter_environment,
                "configMap": cls.config,
            },
        }

    @classmethod
    def _cleanup_resources(cls) -> None:
        if cls.provider is not None:
            try:
                cls.provider.shutdown()
                cls.cleanup_results.append({"providerShutdown": "completed"})
            except Exception as error:
                cls.cleanup_results.append({"providerShutdownError": repr(error)})
                cls.cleanup_failures.append("provider shutdown failed")
            try:
                cls.provider.server_close()
                cls.cleanup_results.append({"providerClose": "completed"})
            except Exception as error:
                cls.cleanup_results.append({"providerCloseError": repr(error)})
                cls.cleanup_failures.append("provider close failed")
        if cls.provider_thread is not None:
            try:
                cls.provider_thread.join(timeout=10)
                stopped = not cls.provider_thread.is_alive()
                cls.cleanup_results.append({"providerThreadStopped": stopped})
                if not stopped:
                    cls.cleanup_failures.append("provider thread did not stop within 10 seconds")
            except Exception as error:
                cls.cleanup_results.append({"providerJoinError": repr(error)})
                cls.cleanup_failures.append("provider thread join failed")
        if cls.original_formatter_environment is not None:
            try:
                for key, value in cls.original_formatter_environment.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
                cls.cleanup_results.append({"formatterEnvironmentRestored": True})
            except Exception as error:
                cls.cleanup_results.append({"environmentRestoreError": repr(error)})
                cls.cleanup_failures.append("formatter environment restore failed")
        if cls.db_dir is not None:
            try:
                import shutil

                shutil.rmtree(cls.db_dir)
                cls.cleanup_results.append({"databaseTemporaryDirectoryRemoved": True})
            except FileNotFoundError:
                cls.cleanup_results.append({"databaseTemporaryDirectoryRemoved": True})
            except Exception as error:
                cls.cleanup_results.append({"databaseCleanupError": repr(error)})
                cls.cleanup_failures.append("database cleanup failed")
        if cls.manifest is not None:
            cls.manifest["cleanup"] = cls.cleanup_results
        if cls.manifest_path is not None and cls.manifest is not None:
            try:
                cls._save_manifest()
            except Exception as error:
                cls.cleanup_results.append({"manifestPersistError": repr(error)})
                cls.cleanup_failures.append("manifest persistence failed")
        if cls.cleanup_failures:
            raise AssertionError("; ".join(cls.cleanup_failures))

    def test_registered_formatter_corpus(self) -> None:
        self.agent = None
        agent = self._start_agent()
        failures = []
        for index, case in enumerate(self.cases):
            try:
                self._run_case(agent, index, case)
            except AssertionError as error:
                failures.append(f"{case['id']}: {error!r}")
                continue
            except TransportFailure as error:
                failures.append(f"{case['id']}: transport/unsettled: {error!r}")
                break
        if failures:
            self.fail("; ".join(failures))

    def _start_agent(self):
        if self.agent is not None:
            return self.agent
        command = [
            self.rust, "agent", "--db", str(self.db_dir / "agent.sqlite"),
            "--directory", str(self.project), "--base-url", self.provider_url,
            "--model", "fixture", "--bun", self.bun, "--host", self.host,
            "--step-accounting", "logical", "--restart-recovery", "managed",
            "--tool-policy", "write", "--formatter-config", str(self.config_path),
            "--max-steps", "4", "--timeout-ms", "5000",
        ]
        self.agent = Agent(command, self.artifacts, "native-formatter-comparison")
        self.addCleanup(self._close_agent)
        self.agent.start()
        return self.agent

    def _run_case(self, agent, index: int, case: dict) -> None:
        path = self.project / case["path"]
        self._reset_case(case, path)
        self.log.write_bytes(b"")
        self.provider_state.case_index = index
        self.provider_state.next_text = False
        self.provider_state.case_request_count = 0
        request_start = len(self.provider_state.requests)
        frame_start = len(agent.frames)
        event_start = len(agent.events)
        before_scope = self._snapshot_scope(self.project)
        session_id = f"formatter-{index:02d}"
        item_id = f"item-{index:02d}"
        observation = {
            "caseID": case["id"],
            "tool": case["tool"],
            "arguments": case["arguments"],
            "config": self.config,
            "resetRecipe": {"path": str(path), "initialText": case["before"], "logReset": str(self.log), "scopeRoot": str(self.project)},
            "expected": {
                "bytes": case["after"].encode("utf-8").hex(),
                "logModes": case["mode"],
                "modelContent": case.get("content", case.get("error", {}).get("message")),
                "tool": case["tool"],
                "existed": case.get("existed"),
                "replacements": case.get("replacements"),
                "additions": case.get("additions"),
                "deletions": case.get("deletions"),
                "error": case.get("error"),
            },
            "beforeBytes": case["before"].encode("utf-8").hex() if case["before"] is not None else None,
            "beforeScope": before_scope,
            "sessionID": session_id,
            "itemID": item_id,
        }
        self.manifest["cases"].append(observation)
        self._save_manifest()
        observation["actual"] = {
            "history": {"unavailable": "not fetched yet"},
            "providerRequests": [],
            "frames": [],
            "events": [],
            "toolResult": None,
        }
        create_reply = admission_reply = first_resume = next_admission = next_resume = None
        history = failed_history = None
        operation_error = None
        try:
            create_reply = agent.send("session.create", sessionID=session_id)
            observation["createReply"] = create_reply
            if not create_reply.get("ok"):
                raise TransportFailure(f"session.create failed: {create_reply}")
            admission_reply = agent.send("session.prompt", sessionID=session_id, itemID=item_id, text=f"Run {case['tool']} on {case['path']}", resume=False)
            observation["admissionReply"] = admission_reply
            if not admission_reply.get("ok"):
                raise TransportFailure(f"prompt admission failed: {admission_reply}")
            first_resume = agent.send("session.resume", sessionID=session_id, _deadline=time.monotonic() + 15)
            observation["firstResumeReply"] = first_resume
            if case["id"] == "10-no-match-then-next":
                failed_history_reply = agent.send("session.history", sessionID=session_id)
                observation["failedHistoryReply"] = failed_history_reply
                if failed_history_reply.get("ok"):
                    failed_history = failed_history_reply["result"]
                    observation["failedHistory"] = failed_history
                next_item = item_id + "-next"
                next_admission = agent.send("session.prompt", sessionID=session_id, itemID=next_item, text="Continue with a fresh request", resume=False)
                observation["nextAdmissionReply"] = next_admission
                if not next_admission.get("ok"):
                    raise TransportFailure(f"follow-up admission failed: {next_admission}")
                next_resume = agent.send("session.resume", sessionID=session_id, _deadline=time.monotonic() + 15)
                observation["nextResumeReply"] = next_resume
            history_reply = agent.send("session.history", sessionID=session_id)
            if history_reply.get("ok"):
                history = history_reply["result"]
                observation["actual"]["history"] = history
            else:
                observation["actual"]["history"] = {"unavailable": history_reply}
        except TimeoutError as error:
            operation_error = repr(error)
            raise TransportFailure(operation_error) from error
        except TransportFailure as error:
            operation_error = repr(error)
            raise
        except Exception as error:
            operation_error = repr(error)
            raise TransportFailure(operation_error) from error
        finally:
            actual = observation["actual"]
            actual["providerRequests"] = self.provider_state.requests[request_start:]
            actual["frames"] = agent.frames[frame_start:]
            actual["events"] = agent.events[event_start:]
            actual["pendingReplies"] = dict(agent.replies)
            actual["toolResult"] = self._find_tool_event(agent.events[event_start:], item_id)
            actual["operationError"] = operation_error
            for key, capture in (
                ("projectScope", lambda: self._snapshot_scope(self.project)),
                ("targetBytes", lambda: path.read_bytes().hex() if path.exists() else None),
                ("logBytes", lambda: self.log.read_bytes().hex() if self.log.exists() else None),
                ("scriptSha256", lambda: hashlib.sha256(self.script.read_bytes()).hexdigest()),
                ("configSha256", lambda: hashlib.sha256(self.config_path.read_bytes()).hexdigest()),
            ):
                try:
                    actual[key] = capture()
                except Exception as error:
                    actual[key] = {"unavailable": repr(error)}
            try:
                actual["logRows"] = [json.loads(row) for row in bytes.fromhex(actual["logBytes"]).decode("utf-8").splitlines()] if actual["logBytes"] is not None else {"unavailable": "log missing"}
            except Exception as error:
                actual["logRows"] = {"unavailable": repr(error)}
            try:
                self._save_manifest()
            except Exception as error:
                actual["manifestPersistError"] = repr(error)

        actual = observation["actual"]
        actual_bytes = bytes.fromhex(actual["targetBytes"]) if isinstance(actual.get("targetBytes"), str) else None
        actual_log_rows = actual.get("logRows", [])
        if isinstance(actual_log_rows, dict):
            actual_log_rows = []
        actual_history = actual.get("history")
        self.assertTrue(create_reply and create_reply.get("ok"), f"{case['id']}: session.create failed")
        self.assertTrue(admission_reply and admission_reply.get("ok"), f"{case['id']}: prompt admission failed")
        self.assertTrue(first_resume and first_resume.get("ok"), f"{case['id']}: first root did not complete")
        self.assertIsInstance(actual_history, dict, f"{case['id']}: history unavailable")
        self.assertEqual(actual_bytes, case["after"].encode("utf-8"), f"{case['id']}: final target bytes")
        self.assertEqual(set(actual["projectScope"]), {case["path"]}, f"{case['id']}: unexpected project files or directories")
        self.assertEqual(actual["scriptSha256"], self.manifest["resources"]["scriptSha256"], f"{case['id']}: formatter fixture changed")
        self.assertEqual(actual["configSha256"], self.manifest["resources"]["configSha256"], f"{case['id']}: formatter config changed")
        self.assertEqual([row["mode"] for row in actual_log_rows], case["mode"], f"{case['id']}: formatter invocation order")
        if actual_log_rows:
            self.assertTrue(all(row["cwd"] == str(self.project) for row in actual_log_rows))
            self.assertTrue(all(row["target"] == str(path.resolve()) for row in actual_log_rows))
            self.assertEqual([row["value"] for row in actual_log_rows], ["FORMATTER_ENV" if mode == "upper" else "INHERITED" for mode in case["mode"]])
        self.assertEqual(len(actual["providerRequests"]), 3 if case["id"] == "10-no-match-then-next" else 2)
        self.assertEqual(actual_history["sessionID"], session_id)
        self.assertEqual(actual_history["lastExecution"]["status"], "completed")
        if case["id"] == "10-no-match-then-next":
            self.assertTrue(next_resume and next_resume.get("ok"), "case 10 fresh root did not complete")
            self.assertTrue(failed_history and failed_history["lastExecution"]["status"] == "completed", "case 10 error tool result did not complete its root")
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "FMT_DONE" for message in failed_history["messages"]))
            self.assertTrue(any(message.get("role") == "user" and message.get("itemID") == item_id + "-next" for message in actual_history["messages"]))
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in actual_history["messages"]))
        else:
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "FMT_DONE" for message in actual_history["messages"]))
        self._assert_tool_result(case, actual["toolResult"])
        self._assert_history_tool_linkage(actual_history, actual["toolResult"])
        self._assert_provider_continuation(case, actual["providerRequests"], actual["toolResult"])

    def _reset_case(self, case: dict, path: pathlib.Path) -> None:
        for child in self.project.iterdir():
            if child.is_dir() and not child.is_symlink():
                import shutil

                shutil.rmtree(child)
            else:
                child.unlink()
        path.parent.mkdir(parents=True, exist_ok=True)
        if case["before"] is not None:
            path.write_bytes(case["before"].encode("utf-8"))

    @staticmethod
    def _snapshot_scope(root: pathlib.Path) -> dict:
        result = {}
        for path in sorted(root.rglob("*")):
            if path.is_file():
                content = path.read_bytes()
                result[str(path.relative_to(root))] = {"type": "file", "length": len(content), "bytes": content.hex(), "sha256": hashlib.sha256(content).hexdigest()}
            elif path.is_dir():
                result[str(path.relative_to(root)) + "/"] = {"type": "directory"}
        return result

    @staticmethod
    def _find_tool_event(events: list[dict], item_id: str):
        for item in events:
            frame = item.get("frame", {})
            if frame.get("event") == "tool.completed" and frame.get("itemID") == item_id:
                return frame
        return None

    def _assert_tool_result(self, case: dict, result) -> None:
        self.assertIsNotNone(result, f"{case['id']}: expected tool event")
        if "error" in case:
            self.assertTrue(result["isError"])
            self.assertEqual(result["output"], case["error"])
            self.assertEqual(result["content"], case["error"]["message"])
            return
        self.assertFalse(result["isError"])
        if case["tool"] == "write":
            self.assertEqual(result["output"]["operation"], "write")
            self.assertEqual(result["output"]["target"], str((self.project / case["path"]).resolve()))
            self.assertEqual(result["output"]["resource"], case["path"])
            self.assertEqual(result["output"]["existed"], case["existed"])
            self.assertEqual(result["content"], case["content"])
        else:
            self.assertEqual(result["output"]["replacements"], case["replacements"])
            self.assertEqual(result["output"]["files"], result["metadata"]["files"])
            file_result = result["output"]["files"][0]
            self.assertEqual(file_result["file"], case["path"])
            self.assertEqual(file_result["status"], "modified")
            self.assertEqual(file_result["additions"], case["additions"])
            self.assertEqual(file_result["deletions"], case["deletions"])
            self.assertTrue(file_result["patch"].endswith("\n"))
            if case["id"] == "03-edit-two-lines":
                self.assertIn("-rest", file_result["patch"])
                self.assertIn("+REST", file_result["patch"])
            if case["id"] == "04-edit-bom-crlf":
                self.assertIn("-two", file_result["patch"])
                self.assertIn("+TWO", file_result["patch"])
            self.assertEqual(result["content"], f"Edited {case['path']} ({case['replacements']} replacement{'s' if case['replacements'] != 1 else ''})")

    def _assert_history_tool_linkage(self, history: dict, result: dict) -> None:
        tool_message = next(message for message in history["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == result["callID"])
        self.assertEqual(tool_message["content"], result["content"])

    def _assert_provider_continuation(self, case: dict, requests: list[dict], tool_result: dict) -> None:
        self.assertEqual(len(requests), 3 if case["id"] == "10-no-match-then-next" else 2)
        self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == f"call-{case['id']}" for message in requests[1]["messages"]))
        self.assertTrue(all("output" not in message and "isError" not in message and "metadata" not in message for request in requests for message in request["messages"]))
        if case["id"] == "10-no-match-then-next":
            self.assertTrue(any(message.get("content") == "Continue with a fresh request" for message in requests[2]["messages"]))
        tool_message = next(message for message in requests[1]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == f"call-{case['id']}")
        self.assertEqual(tool_message["content"], tool_result["content"])

    @classmethod
    def _save_manifest(cls) -> None:
        cls.manifest_path.write_text(json.dumps(cls.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _close_agent(self) -> None:
        try:
            result = self.agent.close()
            natural = (
                result.get("reply", {}).get("ok") is True
                and result.get("exit") == 0
                and result.get("elapsed", float("inf")) <= 10
                and result.get("fallback") is None
                and not result.get("errors")
                and all(result.get(key) is True for key in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"))
            )
            self.cleanup_results.append({"agentClose": result, "naturalSuccess": natural})
            if not natural:
                self.cleanup_failures.append("agent did not close naturally within the public cleanup contract")
        except Exception as error:
            self.cleanup_results.append({"agentCloseError": repr(error)})
            self.cleanup_failures.append("agent close failed")
        self.agent = None


if __name__ == "__main__":
    unittest.main()
