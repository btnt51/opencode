"""Black-box native write/edit integration corpus (M4.03.a)."""

import base64
import hashlib
import http.server
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import uuid


AGENT_PATH = pathlib.Path("/home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-search/test_search.py")
spec = importlib.util.spec_from_file_location("approved_agent_transport", AGENT_PATH)
transport = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = transport
spec.loader.exec_module(transport)
Agent = transport.Agent


PROJECT = pathlib.Path(os.environ["ROOT_WRITE_PROJECT_DIR"]).resolve()
ARTIFACTS = pathlib.Path(os.environ["ROOT_WRITE_ARTIFACT_DIR"]).resolve()
RUST = pathlib.Path(os.environ["ROOT_WRITE_RUST_BIN"]).resolve()
BUN = pathlib.Path(os.environ["ROOT_WRITE_BUN"]).resolve()
HOST = pathlib.Path(os.environ["ROOT_WRITE_HOST"]).resolve()
ARTIFACTS.mkdir(parents=True, exist_ok=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def resolve_input(value):
    path = pathlib.Path(value)
    return path.resolve() if path.is_absolute() else (PROJECT / path).resolve()


def b64(data):
    return base64.b64encode(data).decode("ascii")


def artifact_snapshot(agent):
    result = {}
    for label, path in (("stdout", agent.output), ("stderr", agent.error_output)):
        path = pathlib.Path(path)
        if path.is_file():
            data = path.read_bytes()
            result[label] = {"path": str(path.resolve()), "length": len(data), "sha256": sha(data), "bytesBase64": b64(data)}
        else:
            result[label] = {"path": str(path.resolve()), "missing": True}
    return result


def tool_args(case):
    return json.dumps(case["arguments"], ensure_ascii=False, separators=(",", ":"))


def api(agent, operation, **fields):
    return agent.send(operation, _deadline=time.monotonic() + 10, **fields)


def apply_patch_bytes(source_bytes, patch, restore_bom=False):
    bom = source_bytes.startswith(b"\xef\xbb\xbf")
    source = (source_bytes[3:] if bom else source_bytes).decode("utf-8").split("\n")
    if source and source[-1] == "":
        source.pop()
        source_final_lf = True
    else:
        source_final_lf = False
    source_lines = [(line, index < len(source) - 1 or source_final_lf) for index, line in enumerate(source)]
    output = []
    old = []
    new = []
    previous = None

    def apply_hunk():
        nonlocal source_lines
        if not old:
            return
        start = next((index for index in range(len(source_lines) - len(old) + 1) if source_lines[index : index + len(old)] == old), None)
        if start is None:
            raise AssertionError("unified patch old lines do not match source bytes")
        source_lines = source_lines[:start] + new + source_lines[start + len(old) :]

    for line in patch.split("\n"):
        if line.startswith("@@ "):
            apply_hunk()
            old, new = [], []
            previous = None
            continue
        if not line or line.startswith(("Index:", "===", "--- ", "+++ ")):
            continue
        if line == "\\ No newline at end of file":
            if previous == "-" and old:
                old[-1] = (old[-1][0], False)
            if previous == "+" and new:
                new[-1] = (new[-1][0], False)
            continue
        marker = line[0]
        if marker not in " +-":
            continue
        entry = (line[1:], True)
        if marker in " -":
            old.append(entry)
        if marker in " +":
            new.append(entry)
        previous = marker
    apply_hunk()
    result = "\n".join(line for line, _ in source_lines)
    if source_lines and source_lines[-1][1]:
        result += "\n"
    encoded = result.encode("utf-8")
    return (b"\xef\xbb\xbf" + encoded) if (bom and restore_bom) else encoded


def event_stream(body):
    pieces = [
        {"choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": body["id"], "type": "function", "function": {"name": body["name"], "arguments": body["arguments"]}}]}, "finish_reason": "tool_calls"}]},
    ]
    if body.get("text"):
        pieces = [{"choices": [{"index": 0, "delta": {"content": body["text"]}, "finish_reason": None}]}] + pieces
    return "".join("data: " + json.dumps(piece, separators=(",", ":")) + "\n\n" for piece in pieces) + "data: [DONE]\n\n"


class Provider(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, cases):
        self.cases = cases
        self.requests = []
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                request = json.loads(raw)
                owner.requests.append({"path": self.path, "body": request})
                last = request["messages"][-1]
                if last.get("role") == "tool":
                    answer = {"text": "WRITE_DONE"}
                    response = {"choices": [{"index": 0, "delta": {"content": answer["text"]}, "finish_reason": "stop"}]}
                    wire = "data: " + json.dumps(response) + "\n\n" + "data: [DONE]\n\n"
                else:
                    prompt = last.get("content", "")
                    key = prompt.split(" ", 1)[0]
                    if key == "NEXT_DONE":
                        response = {"choices": [{"index": 0, "delta": {"content": "NEXT_DONE"}, "finish_reason": "stop"}]}
                        wire = "data: " + json.dumps(response) + "\n\n" + "data: [DONE]\n\n"
                    elif key in ("none_write", "none_edit"):
                        call = {"id": "call-" + key, "name": "write" if key == "none_write" else "edit", "arguments": json.dumps({"path": str(PROJECT / "cases" / f"{key}.txt"), "content": "blocked"} if key == "none_write" else {"path": str(PROJECT / "cases" / f"{key}.txt"), "oldString": "old", "newString": "new"}, separators=(",", ":"))}
                        wire = event_stream(call)
                    else:
                        case = owner.cases[key]
                        call = {"id": "call-" + key.lower(), "name": case["tool"], "arguments": tool_args(case)}
                        wire = event_stream(call)
                encoded = wire.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        super().__init__(("127.0.0.1", 0), Handler)


def initial_state(case):
    return case["resetRecipe"]["files"]


def reset_case(case):
    for name in case["resetRecipe"]["remove"]:
        path = (PROJECT / name).resolve()
        if path.is_dir():
            for child in sorted(path.rglob("*"), reverse=True):
                if child.is_file() or child.is_symlink():
                    child.unlink()
                elif child.is_dir():
                    child.rmdir()
            path.rmdir()
        elif path.exists() or path.is_symlink():
            path.unlink()
    for name in case["resetRecipe"]["directories"]:
        (PROJECT / name).mkdir(parents=True, exist_ok=True)
    for name, encoded in case["resetRecipe"]["files"].items():
        path = PROJECT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(encoded))
    for name, encoded in case["resetRecipe"].get("externalFiles", {}).items():
        path = pathlib.Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(encoded))


def observe_paths(case):
    out = {}
    candidates = set(case["resetRecipe"]["remove"]) | set(case["resetRecipe"]["files"])
    candidates.update(case["resetRecipe"].get("externalFiles", {}))
    if case.get("arguments", {}).get("path"):
        candidates.add(case["arguments"]["path"])
    for name in ("cases", "new", "empty.txt", "bom.txt", "parent"):
        root = PROJECT / name
        if root.is_dir():
            candidates.update(str(child.relative_to(PROJECT)) for child in root.rglob("*"))
    external_root = PROJECT.parent / "outside"
    if external_root.is_dir():
        candidates.update(str(child.resolve()) for child in external_root.rglob("*"))
    expanded = set(candidates)
    for name in list(candidates):
        path = pathlib.Path(name) if pathlib.Path(name).is_absolute() else PROJECT / name
        while path != PROJECT and path.parent != path:
            path = path.parent
            if path == PROJECT or PROJECT in path.parents:
                expanded.add(str(path.relative_to(PROJECT)))
            elif path.is_relative_to(PROJECT.parent):
                expanded.add(str(path))
    candidates = expanded
    for name in sorted(candidates):
        path = pathlib.Path(name) if pathlib.Path(name).is_absolute() else PROJECT / name
        if path.is_file():
            data = path.read_bytes()
            out[str(path.resolve())] = {"kind": "file", "bytesBase64": b64(data), "sha256": sha(data), "length": len(data)}
        elif path.is_dir():
            out[str(path.resolve())] = {"kind": "directory"}
        else:
            out[str(path.resolve())] = {"kind": "absent"}
    return out


def build_corpus():
    external = PROJECT.parent / "outside" / "target.txt"
    recipes = [
        ("write_new", "write", {"path": "new/deep/hello.txt", "content": "Я🙂\n"}, {}, {"new/deep/hello.txt": "Я🙂\n"}),
        ("write_empty", "write", {"path": "empty.txt", "content": ""}, {"empty.txt": b"old\n"}, {"empty.txt": b""}),
        ("write_bom", "write", {"path": "bom.txt", "content": "\ufeff\ufeffnew\n"}, {"bom.txt": b"\xef\xbb\xbf" + b"old\n"}, {"bom.txt": b"\xef\xbb\xbfnew\n"}),
        ("write_parent_file", "write", {"path": "parent/child.txt", "content": "new"}, {"parent": b"sentinel"}, {"parent": b"sentinel"}),
        ("write_external", "write", {"path": str(external), "content": "outside\n"}, {}, {str(external): b"outside\n"}),
        ("write_directory", "write", {"path": "cases/directory", "content": "new"}, {}, {}),
        ("edit_unicode", "edit", {"path": "cases/target.txt", "oldString": "old", "newString": "new"}, {"cases/target.txt": "Я🙂 old\n".encode()}, {"cases/target.txt": "Я🙂 new\n".encode()}),
        ("edit_replace_all", "edit", {"path": "cases/target.txt", "oldString": "aa", "newString": "b", "replaceAll": True}, {"cases/target.txt": b"aaaa\n"}, {"cases/target.txt": b"bb\n"}),
        ("edit_multiple", "edit", {"path": "cases/target.txt", "oldString": "same", "newString": "new"}, {"cases/target.txt": b"same\nsame\n"}, {"cases/target.txt": b"same\nsame\n"}),
        ("edit_no_match", "edit", {"path": "cases/target.txt", "oldString": "absent", "newString": "new"}, {"cases/target.txt": b"keep\n"}, {"cases/target.txt": b"keep\n"}),
        ("edit_missing", "edit", {"path": "cases/missing.txt", "oldString": "old", "newString": "new"}, {}, {}),
        ("edit_no_changes", "edit", {"path": "cases/target.txt", "oldString": "keep", "newString": "keep"}, {"cases/target.txt": b"keep\n"}, {"cases/target.txt": b"keep\n"}),
        ("edit_empty_old", "edit", {"path": "cases/target.txt", "oldString": "", "newString": "new"}, {"cases/target.txt": b"keep\n"}, {"cases/target.txt": b"keep\n"}),
        ("edit_crlf_bom", "edit", {"path": "cases/target.txt", "oldString": "one\ntwo", "newString": "Я\nend"}, {"cases/target.txt": b"\xef\xbb\xbfone\r\ntwo\r\n"}, {"cases/target.txt": b"\xef\xbb\xbf" + "Я\r\nend\r\n".encode()}),
        ("edit_typography", "edit", {"path": "cases/target.txt", "oldString": "curly \"quotes\"\nminus - one\nspace here", "newString": "normalized"}, {"cases/target.txt": "curly “quotes”\nminus − one\nspace\u00a0here\n".encode()}, {"cases/target.txt": b"normalized\n"}),
        ("edit_exact_first", "edit", {"path": "cases/target.txt", "oldString": "exact - match", "newString": "selected"}, {"cases/target.txt": "exact - match\nexact − match\n".encode()}, {"cases/target.txt": "selected\nexact − match\n".encode()}),
        ("edit_trailing_space", "edit", {"path": "cases/target.txt", "oldString": "a\na", "newString": "x", "replaceAll": True}, {"cases/target.txt": b"a  \na  \na  \n"}, {"cases/target.txt": b"x\na  \n"}),
        ("edit_two_hunks", "edit", {"path": "cases/target.txt", "oldString": "old", "newString": "new", "replaceAll": True}, {"cases/target.txt": b"old\n" + b"".join((f"keep{n:02}\n").encode() for n in range(1, 11)) + b"old"}, {"cases/target.txt": b"new\n" + b"".join((f"keep{n:02}\n").encode() for n in range(1, 11)) + b"new"}),
    ]
    corpus = {}
    for index, (name, tool, args, files, after) in enumerate(recipes, 1):
        files = {key: value.encode("utf-8") if isinstance(value, str) else value for key, value in files.items()}
        after = {key: value.encode("utf-8") if isinstance(value, str) else value for key, value in after.items()}
        if name == "write_directory":
            directories = ["cases", "cases/directory"]
        elif name == "write_parent_file":
            directories = []
        elif name.startswith("edit_"):
            directories = ["cases"]
        else:
            directories = []
        remove = set(files) | set(after)
        remove.update(("cases", "new", "empty.txt", "bom.txt", "parent"))
        remove.add(str(external.parent))
        expected = {"after": {str((PROJECT / key).resolve()) if not pathlib.Path(key).is_absolute() else str(pathlib.Path(key).resolve()): {"kind": "file", "bytesBase64": b64(value), "sha256": sha(value), "length": len(value)} for key, value in after.items()}}
        resource = str(args["path"])
        if name in {"write_parent_file", "write_directory"}:
            expected["toolContent"] = f"Unable to write {args['path']}"
            expected["toolOutput"] = {"type": "error", "code": "IO_ERROR", "message": expected["toolContent"]}
        elif tool == "write":
            existed = any(str((PROJECT / key).resolve()) == str(resolve_input(args["path"])) for key in files) or str(resolve_input(args["path"])) in files
            expected["toolContent"] = f"{'Wrote' if existed else 'Created'} file successfully: {resource}"
            expected["toolOutput"] = {"operation": "write", "target": str(resolve_input(args["path"])), "resource": resource, "existed": existed}
        elif name in {"edit_multiple", "edit_no_match", "edit_missing", "edit_no_changes", "edit_empty_old"}:
            details = {
                "edit_multiple": ("MULTIPLE_MATCHES", "Found 2 matches for oldString, but expected exactly one. Add more surrounding context to make oldString unique, or set replaceAll to true to replace every occurrence."),
                "edit_no_match": ("NO_MATCH", f"Could not find oldString in {args['path']}. It must match exactly, including whitespace and indentation."),
                "edit_missing": ("NOT_FOUND", f"File not found: {args['path']}"),
                "edit_no_changes": ("NO_CHANGES", "No changes to apply: oldString and newString are identical."),
                "edit_empty_old": ("EMPTY_OLD_STRING", "oldString must not be empty. Use write to create or overwrite a file."),
            }
            code, message = details[name]
            expected["toolContent"] = message
            expected["toolOutput"] = {"type": "error", "code": code, "message": message}
        else:
            replacements = 2 if name in {"edit_replace_all", "edit_two_hunks"} else 1
            expected["toolContent"] = f"Edited {resource} ({replacements} replacement{'s' if replacements != 1 else ''})"
            expected["toolOutput"] = {"files": [{"file": resource, "status": "modified"}], "replacements": replacements}
        corpus[f"CASE{index:02}"] = {"id": name, "tool": tool, "arguments": args, "expected": expected, "resetRecipe": {"remove": sorted(remove), "directories": directories, "files": {key: b64(value) for key, value in files.items() if not pathlib.Path(key).is_absolute()}, "externalFiles": {key: b64(value) for key, value in files.items() if pathlib.Path(key).is_absolute()}}}
    return corpus


class NativeWriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = build_corpus()
        cls.agents = []
        cls.manifest = {"version": "M4.03.a-v1.0.1", "cases": []}
        cls.setup_failed = False
        cls.addClassCleanup(cls.cleanup_resources)
        cls.provider = Provider(cls.cases)
        cls.thread = threading.Thread(target=cls.provider.serve_forever, daemon=True)
        cls.thread.start()
        try:
            cls.agent = cls.launch("write", "write", 4)
            cls.none_agent = cls.launch("none", "none", 4)
        except Exception:
            cls.setup_failed = True
            raise

    @classmethod
    def launch(cls, label, policy, limit):
        db = (ARTIFACTS / f"native-write-{label}-{uuid.uuid4().hex}.db").resolve()
        command = [str(RUST), "agent", "--db", str(db), "--directory", str(PROJECT), "--base-url", f"http://127.0.0.1:{cls.provider.server_port}/v1", "--model", "fixture", "--bun", str(BUN), "--host", str(HOST), "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy, "--max-steps", str(limit), "--timeout-ms", "5000"]
        agent = Agent(command, ARTIFACTS, f"native-write-{label}")
        cls.agents.append(agent)
        agent.start()
        return agent

    def test_corpus(self):
        try:
            for key, case in self.cases.items():
                reset_case(case)
                before = observe_paths(case)
                provider_start = len(self.provider.requests)
                session_id = "nw-" + uuid.uuid4().hex[:20]
                item_id = "ni-" + uuid.uuid4().hex[:20]
                start_frame = len(self.agent.frames)
                recovery_needed = case["id"] in {"write_parent_file", "write_directory", "edit_multiple", "edit_no_match", "edit_missing", "edit_no_changes", "edit_empty_old"}
                recovery_id = None
                recovery_reply = None
                recovery_history = None
                created = admitted = resumed = history_reply = None
                started_at = time.monotonic()
                result = {"caseID": case["id"], "tool": case["tool"], "arguments": case["arguments"], "expected": case["expected"], "resetRecipe": case["resetRecipe"], "resolvedPaths": sorted(before), "before": before, "after": "unavailable", "sessionID": session_id, "itemID": item_id, "recoveryItemID": None, "recoveryReply": None, "recoveryHistory": "unavailable", "replies": {}, "history": "unavailable", "frames": [], "events": [], "providerRequests": [], "providerRequestCount": 0, "providerEndIndex": None, "agentArtifacts": artifact_snapshot(self.agent), "stage": "prepared", "failure": None, "startedAtMonotonic": started_at}
                self.manifest["cases"].append(result)
                self.persist()
                stage = "session.create"
                try:
                    created = api(self.agent, "session.create", sessionID=session_id)
                    result["replies"]["create"] = created
                    result["stage"] = stage = "session.prompt"
                    admitted = api(self.agent, "session.prompt", sessionID=session_id, itemID=item_id, text=key, **{"resume": False})
                    result["replies"]["prompt"] = admitted
                    result["stage"] = stage = "session.resume"
                    resumed = api(self.agent, "session.resume", sessionID=session_id)
                    result["replies"]["resume"] = resumed
                    result["stage"] = stage = "session.history"
                    history_reply = api(self.agent, "session.history", sessionID=session_id)
                    result["replies"]["history"] = history_reply
                    result["history"] = history_reply
                    if recovery_needed:
                        recovery_id = "ni-" + uuid.uuid4().hex[:20]
                        result["recoveryItemID"] = recovery_id
                        result["stage"] = stage = "recovery.prompt"
                        result["replies"]["recoveryPrompt"] = api(self.agent, "session.prompt", sessionID=session_id, itemID=recovery_id, text="NEXT_DONE", **{"resume": False})
                        result["stage"] = stage = "recovery.resume"
                        recovery_reply = api(self.agent, "session.resume", sessionID=session_id)
                        result["recoveryReply"] = recovery_reply
                        result["stage"] = stage = "recovery.history"
                        recovery_history = api(self.agent, "session.history", sessionID=session_id)
                        result["recoveryHistory"] = recovery_history
                    result["stage"] = "observed"
                except BaseException as error:
                    result["failure"] = {"stage": stage, "type": type(error).__name__, "message": str(error), "elapsedSeconds": time.monotonic() - started_at}
                    raise
                finally:
                    try:
                        result["frames"] = list(self.agent.frames[start_frame:])
                        result["events"] = [record["frame"] for record in list(self.agent.events) if record["frame"].get("sessionID") == session_id]
                        result["providerRequests"] = list(self.provider.requests[provider_start:])
                        result["providerRequestCount"] = len(result["providerRequests"])
                        result["providerEndIndex"] = len(self.provider.requests)
                        result["after"] = observe_paths(case)
                        result["agentArtifacts"] = artifact_snapshot(self.agent)
                        result["elapsedSeconds"] = time.monotonic() - started_at
                    except BaseException as evidence_error:
                        result.setdefault("evidenceErrors", []).append({"type": type(evidence_error).__name__, "message": str(evidence_error)})
                    try:
                        self.persist()
                    except BaseException as persist_error:
                        result.setdefault("evidenceErrors", []).append({"stage": "manifest-persist", "type": type(persist_error).__name__, "message": str(persist_error)})
                frames = list(self.agent.frames[start_frame:])
                events = [record["frame"] for record in list(self.agent.events) if record["frame"].get("sessionID") == session_id]
                requests_before = len(self.provider.requests)
                native_calls = list(self.provider.requests[provider_start:])
                after = observe_paths(case)
                result.update({"after": after, "recoveryItemID": recovery_id, "recoveryReply": recovery_reply, "recoveryHistory": recovery_history, "frames": frames, "events": events, "providerRequests": native_calls, "providerRequestCount": len(native_calls), "providerEndIndex": requests_before, "agentArtifacts": artifact_snapshot(self.agent)})
                self.persist()
                with self.subTest(case=case["id"]):
                    self.assertTrue(created["ok"])
                    self.assertTrue(admitted["ok"])
                    self.assertTrue(resumed["ok"])
                    self.assertEqual(len(native_calls), 3 if recovery_id else 2)
                    self.assertEqual(native_calls[0]["body"]["messages"][-1]["content"], key)
                    expected_state = case["expected"]["after"] | {k: v for k, v in before.items() if k not in case["expected"]["after"]}
                    for path_text, value in case["expected"]["after"].items():
                        if value["kind"] != "file":
                            continue
                        path = pathlib.Path(path_text).parent
                        while path != PROJECT and path.parent != path:
                            if path.is_relative_to(PROJECT):
                                expected_state[str(path.resolve())] = {"kind": "directory"}
                            elif path.is_relative_to(PROJECT.parent):
                                expected_state[str(path.resolve())] = {"kind": "directory"}
                            path = path.parent
                    self.assertEqual(after, expected_state)
                    history = history_reply.get("result", {})
                    item = next((frame for frame in events if frame.get("event") == "tool.completed" and frame.get("itemID") == item_id), None)
                    self.assertIsNotNone(item)
                    if case["id"] in {"write_parent_file", "write_directory"}:
                        self.assertTrue(item["isError"])
                        self.assertEqual(item["output"]["type"], "error")
                        self.assertEqual(item["output"]["code"], "IO_ERROR")
                        self.assertEqual(item["output"]["message"], f"Unable to write {case['arguments']['path']}")
                        self.assertEqual(item["content"], case["expected"]["toolContent"])
                    elif case["id"] in {"edit_multiple", "edit_no_match", "edit_missing", "edit_no_changes", "edit_empty_old"}:
                        self.assertTrue(item["isError"])
                        messages = {
                            "edit_multiple": ("MULTIPLE_MATCHES", "Found 2 matches for oldString, but expected exactly one. Add more surrounding context to make oldString unique, or set replaceAll to true to replace every occurrence."),
                            "edit_no_match": ("NO_MATCH", f"Could not find oldString in {case['arguments']['path']}. It must match exactly, including whitespace and indentation."),
                            "edit_missing": ("NOT_FOUND", f"File not found: {case['arguments']['path']}"),
                            "edit_no_changes": ("NO_CHANGES", "No changes to apply: oldString and newString are identical."),
                            "edit_empty_old": ("EMPTY_OLD_STRING", "oldString must not be empty. Use write to create or overwrite a file."),
                        }
                        self.assertEqual((item["output"]["code"], item["output"]["message"]), messages[case["id"]])
                        self.assertEqual(item["output"]["type"], "error")
                        self.assertEqual(item["content"], case["expected"]["toolContent"])
                    else:
                        self.assertFalse(item["isError"])
                        if case["tool"] == "write":
                            resource = pathlib.Path(case["arguments"]["path"])
                            relative = str(resource.relative_to(PROJECT)).replace("\\", "/") if resource.is_relative_to(PROJECT) else str(resource)
                            expected_text = f"Created file successfully: {relative}" if before[str(resolve_input(case["arguments"]["path"]))]["kind"] != "file" else f"Wrote file successfully: {relative}"
                            self.assertEqual(item["content"], expected_text)
                            self.assertEqual(item["content"], case["expected"]["toolContent"])
                            self.assertEqual(item["output"], case["expected"]["toolOutput"])
                        else:
                            self.assertEqual(item["output"]["files"][0]["status"], "modified")
                            self.assertEqual(item.get("metadata", {}).get("files"), item["output"]["files"])
                            self.assertEqual(item["output"]["files"][0]["file"], "cases/target.txt")
                            self.assertEqual(item["output"]["replacements"], 2 if case["id"] in {"edit_replace_all", "edit_two_hunks"} else 1)
                            self.assertEqual(item["content"], f"Edited cases/target.txt ({item['output']['replacements']} replacement{'s' if item['output']['replacements'] != 1 else ''})")
                            self.assertEqual(item["content"], case["expected"]["toolContent"])
                            self.assertEqual({"files": [{"file": item["output"]["files"][0]["file"], "status": item["output"]["files"][0]["status"]}], "replacements": item["output"]["replacements"]}, case["expected"]["toolOutput"])
                            target = PROJECT / "cases/target.txt"
                            source_bytes = base64.b64decode(case["resetRecipe"]["files"]["cases/target.txt"])
                            applied = apply_patch_bytes(source_bytes, item["output"]["files"][0]["patch"], restore_bom=case["id"] == "edit_crlf_bom")
                            self.assertEqual(applied, target.read_bytes())
                    self.assertTrue(any(message.get("role") == "tool" and message.get("tool_call_id") == item["callID"] for message in history.get("messages", [])))
                    self.assertEqual(native_calls[1]["body"]["messages"][-1]["role"], "tool")
                    self.assertEqual(native_calls[1]["body"]["messages"][-1]["tool_call_id"], item["callID"])
                    self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "WRITE_DONE" for message in history.get("messages", [])))
                    if recovery_id:
                        self.assertTrue(recovery_reply["ok"])
                        self.assertEqual(native_calls[2]["body"]["messages"][-1]["content"], "NEXT_DONE")
                        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in recovery_history["result"]["messages"]))
        except BaseException:
            try:
                self.persist()
            except BaseException as persist_error:
                self.manifest.setdefault("evidenceErrors", []).append({"stage": "outer-manifest-persist", "type": type(persist_error).__name__, "message": str(persist_error)})
            raise
        self.persist()

    def test_none_guards(self):
        for name, tool, args in (("none_write", "write", {"path": str(PROJECT / "cases" / "none_write.txt"), "content": "blocked"}), ("none_edit", "edit", {"path": str(PROJECT / "cases" / "none_edit.txt"), "oldString": "old", "newString": "new"})):
            relative = pathlib.Path(args["path"]).relative_to(PROJECT).as_posix()
            recipe = {"remove": ["cases", str((PROJECT.parent / "outside").resolve())], "directories": ["cases"], "files": {relative: b64(b"old\n")} if tool == "edit" else {}, "externalFiles": {}}
            case = {"arguments": args, "resetRecipe": recipe}
            reset_case(case)
            before = observe_paths(case)
            provider_start = len(self.provider.requests)
            session_id = "nn-" + uuid.uuid4().hex[:20]
            item_id = "ni-" + uuid.uuid4().hex[:20]
            start = len(self.none_agent.frames)
            started_at = time.monotonic()
            next_item = "ni-" + uuid.uuid4().hex[:20]
            record = {"caseID": name, "tool": tool, "arguments": args, "expected": {"code": "PROVIDER_PROTOCOL", "after": before, "nextText": "NEXT_DONE", "afterTarget": before[str(resolve_input(args["path"]))]}, "resetRecipe": recipe, "resolvedPaths": sorted(before), "before": before, "after": "unavailable", "sessionID": session_id, "itemID": item_id, "recoveryItemID": next_item, "replies": {}, "history": "unavailable", "frames": [], "events": [], "providerRequests": [], "providerRequestCount": 0, "agentArtifacts": artifact_snapshot(self.none_agent), "stage": "prepared", "failure": None, "startedAtMonotonic": started_at}
            self.manifest["cases"].append(record)
            self.persist()
            created = admitted = failed = history = next_admitted = completed = None
            stage = "session.create"
            try:
                created = api(self.none_agent, "session.create", sessionID=session_id)
                record["replies"]["create"] = created
                record["stage"] = stage = "session.prompt"
                admitted = api(self.none_agent, "session.prompt", sessionID=session_id, itemID=item_id, text=name, **{"resume": False})
                record["replies"]["prompt"] = admitted
                record["stage"] = stage = "session.resume"
                failed = api(self.none_agent, "session.resume", sessionID=session_id)
                record["replies"]["failedResume"] = failed
                record["stage"] = stage = "session.history"
                history = api(self.none_agent, "session.history", sessionID=session_id)
                record["replies"]["history"] = history
                record["history"] = history
                record["stage"] = stage = "recovery.prompt"
                next_admitted = api(self.none_agent, "session.prompt", sessionID=session_id, itemID=next_item, text="NEXT_DONE", **{"resume": False})
                record["replies"]["nextPrompt"] = next_admitted
                record["stage"] = stage = "recovery.resume"
                completed = api(self.none_agent, "session.resume", sessionID=session_id)
                record["replies"]["nextResume"] = completed
                record["stage"] = "observed"
            except BaseException as error:
                record["failure"] = {"stage": stage, "type": type(error).__name__, "message": str(error), "elapsedSeconds": time.monotonic() - started_at}
                raise
            finally:
                try:
                    record["frames"] = list(self.none_agent.frames[start:])
                    record["events"] = [entry["frame"] for entry in list(self.none_agent.events) if entry["frame"].get("sessionID") == session_id]
                    record["providerRequests"] = list(self.provider.requests[provider_start:])
                    record["providerRequestCount"] = len(record["providerRequests"])
                    record["after"] = observe_paths(case)
                    record["agentArtifacts"] = artifact_snapshot(self.none_agent)
                    record["elapsedSeconds"] = time.monotonic() - started_at
                except BaseException as evidence_error:
                    record.setdefault("evidenceErrors", []).append({"type": type(evidence_error).__name__, "message": str(evidence_error)})
                try:
                    self.persist()
                except BaseException as persist_error:
                    record.setdefault("evidenceErrors", []).append({"stage": "manifest-persist", "type": type(persist_error).__name__, "message": str(persist_error)})
            after_error = record["after"]
            frames = record["frames"]
            events = record["events"]
            self.persist()
            with self.subTest(case=name):
                self.assertTrue(created["ok"])
                self.assertTrue(admitted["ok"])
                self.assertFalse(failed["ok"])
                self.assertEqual(failed["error"]["code"], "PROVIDER_PROTOCOL")
                self.assertEqual(after_error, before)
                self.assertTrue(completed["ok"])
                self.assertEqual(len(record["providerRequests"]), 2)
                self.assertEqual(record["providerRequests"][0]["body"]["messages"][-1]["content"], name)
                self.assertEqual(record["providerRequests"][1]["body"]["messages"][-1]["content"], "NEXT_DONE")
                self.assertFalse(any(tool["function"]["name"] in {"write", "edit"} for tool in record["providerRequests"][0]["body"].get("tools", [])))
                self.assertFalse(any(frame.get("event") == "tool.completed" and frame.get("itemID") == item_id for frame in events))
                self.assertFalse(any(message.get("role") == "tool" for message in history.get("result", {}).get("messages", [])))
                self.assertTrue(failed["error"]["message"])
                self.assertFalse(any(secret in failed["error"]["message"] for secret in ("blocked", "old", "new")))
                self.assertTrue(any(frame.get("event") == "execution.failed" and frame.get("code") == "PROVIDER_PROTOCOL" for frame in events))
                self.assertTrue(any(frame.get("event") == "execution.completed" and frame.get("itemID") == next_item for frame in events))

    def persist(self):
        path = ARTIFACTS / "original-comparison-inputs.json"
        path.write_text(json.dumps(self.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def cleanup_resources(cls):
        cleanup_failures = []
        for agent in cls.agents:
            try:
                result = agent.close()
            except Exception as error:
                result = {"error": str(error)}
            try:
                result["artifacts"] = artifact_snapshot(agent)
            except BaseException as error:
                result.setdefault("cleanupErrors", []).append({"stage": "artifact-snapshot", "type": type(error).__name__, "message": str(error)})
            cls.manifest.setdefault("cleanup", []).append(result)
            reply = result.get("reply") or {}
            if not (reply.get("ok") is True and result.get("exit") == 0 and result.get("elapsed", 11) <= 10 and result.get("fallback") is None and not result.get("errors") and not result.get("cleanupErrors") and all(result.get(key) is True for key in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"))):
                cleanup_failures.append(result)
            try:
                cls.manifest_path = ARTIFACTS / "original-comparison-inputs.json"
                cls.manifest_path.write_text(json.dumps(cls.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except BaseException as error:
                cls.manifest.setdefault("cleanupErrors", []).append({"stage": "manifest-persist", "type": type(error).__name__, "message": str(error)})
        provider = getattr(cls, "provider", None)
        if provider:
            for stage, action in (("provider-shutdown", provider.shutdown), ("provider-server-close", provider.server_close)):
                try:
                    action()
                except BaseException as error:
                    cls.manifest.setdefault("cleanupErrors", []).append({"stage": stage, "type": type(error).__name__, "message": str(error)})
        thread = getattr(cls, "thread", None)
        if thread:
            try:
                thread.join(timeout=5)
            except BaseException as error:
                cls.manifest.setdefault("cleanupErrors", []).append({"stage": "provider-thread-join", "type": type(error).__name__, "message": str(error)})
        try:
            cls.manifest_path = ARTIFACTS / "original-comparison-inputs.json"
            cls.manifest_path.write_text(json.dumps(cls.manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except BaseException as error:
            cls.manifest.setdefault("cleanupErrors", []).append({"stage": "final-manifest-persist", "type": type(error).__name__, "message": str(error)})
        if (cleanup_failures or cls.manifest.get("cleanupErrors")) and not cls.setup_failed:
            raise AssertionError("agent cleanup did not meet the public natural-close criteria")


if __name__ == "__main__":
    unittest.main()
