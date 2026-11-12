"""Black-box tests for the public native patch contract."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[4]
AGENT_API = ROOT / "rust" / "e2e" / "tests" / "native-search" / "test_search.py"
ARTIFACT_ENV = "ROOT_PATCH_ARTIFACT_DIR"

# Corpus recipes and independently expected final bytes. Patch text is assembled
# from each recipe; the provider receives only these public fixture values.
CASES = [
    ("01_two_adds", {}, ["*** Add File: new/deep/a.txt\n+Я🙂", "*** Add File: new/empty.txt"], {"new/deep/a.txt": "Я🙂\n", "new/empty.txt": ""}, ["A new/deep/a.txt", "A new/empty.txt"], None),
    ("02_mixed", {"edit.txt":"old\n", "delete.txt":"gone\n"}, ["*** Add File: new.txt\n+added", "*** Update File: edit.txt\n@@\n-old\n+new", "*** Delete File: delete.txt"], {"edit.txt":"new\n", "new.txt":"added\n"}, ["A new.txt", "M edit.txt", "D delete.txt"], None),
    ("03_move", {"from.txt":"old\n", "dest/new.txt":"prior\n"}, ["*** Update File: from.txt\n*** Move to: dest/new.txt\n@@\n-old\n+new"], {"dest/new.txt":"new\n"}, ["M dest/new.txt"], None),
    ("04_repeated_updates", {"a.fmt":"one\n"}, ["*** Update File: a.fmt\n@@\n-one\n+two", "*** Update File: a.fmt\n@@\n-two\n+three"], {"a.fmt":"THREE\n"}, ["M a.fmt", "M a.fmt"], None),
    ("05_context_selector", {"selector.txt":"section1\nold\nsection2\nold\n"}, ["*** Update File: selector.txt\n@@ section2\n-old\n+new"], {"selector.txt":"section1\nold\nsection2\nnew\n"}, ["M selector.txt"], None),
    ("06_eof_anchor", {"eof.txt":"section1\nold\nsection2\nold\n"}, ["*** Update File: eof.txt\n@@\n-old\n+new\n*** End of File"], {"eof.txt":"section1\nold\nsection2\nnew\n"}, ["M eof.txt"], None),
    ("07_fallbacks", {"exact.txt":" old\nold\n", "trailing.txt":"old  \n", "indent.txt":"  old \n", "typography.txt":"curly “x”\n"}, ["*** Update File: exact.txt\n@@\n-old\n+new", "*** Update File: trailing.txt\n@@\n-old\n+new", "*** Update File: indent.txt\n@@\n-old\n+    new", "*** Update File: typography.txt\n@@\n-curly \"x\"\n+new"], {"exact.txt":" old\nnew\n", "trailing.txt":"new\n", "indent.txt":"    new\n", "typography.txt":"new\n"}, ["M exact.txt", "M trailing.txt", "M indent.txt", "M typography.txt"], None),
    ("08_append_only", {"append.txt":"head"}, ["*** Update File: append.txt\n@@\n+tail"], {"append.txt":"head\ntail\n"}, ["M append.txt"], None),
    ("09_add_overwrite", {"overwrite.txt":"\ufeffprior\n"}, ["*** Add File: overwrite.txt\n+replacement"], {"overwrite.txt":"replacement\n"}, ["A overwrite.txt"], None),
    ("10_bom_crlf", {"bom.txt":"\ufeffa\r\nb\r\n"}, ["*** Update File: bom.txt\n@@\n-a\n+A"], {"bom.txt":"\ufeffA\nb\r\n"}, ["M bom.txt"], None),
    ("11_literal_wrapper", {}, ["LITERAL:cat <<'PATCH'\r\n*** Begin Patch\r\n*** Environment ID: owned\r\n*** Add File: wrapper.txt\r\n+ok\r\n*** End Patch\r\nPATCH\r\n"], {"wrapper.txt":"ok\n"}, ["A wrapper.txt"], None),
    ("12_literal_not_patch", {}, ["LITERAL:not a patch"], {}, [], "INVALID_PATCH"),
    ("13_empty_patch", {}, ["LITERAL:*** Begin Patch\n*** End Patch"], {}, [], "EMPTY_PATCH"),
    ("14_prepare_missing_after_add", {}, ["*** Add File: first.txt\n+done", "*** Update File: absent.txt\n@@\n-old\n+new"], {}, [], "PREPARATION_FAILED"),
    ("15_prepare_missing_after_delete", {"keep.txt":"keep\n", "target.txt":"original\n"}, ["*** Delete File: keep.txt", "*** Update File: target.txt\n@@\n-absent\n+changed"], {"keep.txt":"keep\n", "target.txt":"original\n"}, [], "PREPARATION_FAILED"),
    ("16_apply_partial", {"blocker":"sentinel\n"}, ["*** Add File: first.txt\n+done", "*** Add File: blocker/child.txt\n+blocked"], {"blocker":"sentinel\n", "first.txt":"done\n"}, ["A first.txt"], "APPLY_FAILED"),
    ("17_formatter_partial", {"a.partial":"\ufeffold\n"}, ["*** Update File: a.partial\n@@\n-old\n+raw"], {"a.partial":"PARTIAL\n"}, ["M a.partial"], None),
    ("18_malformed_add", {}, ["*** Add File: bad.txt\nbad"], {}, [], "INVALID_PATCH"),
    ("20_unicode_space_matching", {"unicode-space.txt":"a\u00a0b\u2002c\u2003d\u2004e\u2005f\u2006g\u2007h\u2008i\u2009j\u200ak\u202fl\u205fm\u3000n\n"}, ["*** Update File: unicode-space.txt\n@@\n-a b c d e f g h i j k l m n\n+normalized"], {"unicode-space.txt":"normalized\n"}, ["M unicode-space.txt"], None),
    ("21_reread_after_delete", {"transient.txt":"a\n"}, ["*** Update File: transient.txt\n@@\n-a\n+b", "*** Delete File: transient.txt"], {}, [], "APPLY_FAILED"),
]


def patch_for(parts):
    if len(parts) == 1 and parts[0].startswith("LITERAL:"):
        return parts[0][8:]
    return "*** Begin Patch\n" + "\n".join(parts) + "\n*** End Patch"


def snapshot(root):
    result = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink(): result[rel] = {"type":"symlink", "target":os.readlink(p)}
        elif p.is_dir(): result[rel] = {"type":"directory"}
        elif p.is_file():
            b = p.read_bytes(); result[rel] = {"type":"file", "hex":b.hex(), "sha256":hashlib.sha256(b).hexdigest()}
        else: result[rel] = {"type":"other"}
    return result


def expected_snapshot(files):
    result = {}
    for name, content in files.items():
        parts = pathlib.PurePosixPath(name).parts
        for index in range(1, len(parts)):
            result["/".join(parts[:index])] = {"type":"directory"}
        data = content.encode("utf-8")
        result[name] = {"type":"file", "hex":data.hex(), "sha256":hashlib.sha256(data).hexdigest()}
    return dict(sorted(result.items()))


def fixture_directories(files):
    return sorted({"/".join(pathlib.PurePosixPath(name).parts[:index]) for name in files for index in range(1, len(pathlib.PurePosixPath(name).parts))})


class Provider:
    def __init__(self, patches):
        self.patches = patches
        self.requests = []
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path != "/v1/chat/completions":
                    self.send_error(404); return
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.requests.append(body)
                messages = body.get("messages", [])
                latest = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
                case = latest.removeprefix("run ")
                has_tool = any(m.get("role") == "tool" and m.get("tool_call_id") == f"call-{case}" for m in messages)
                if latest.startswith("continue "):
                    response = {"role":"assistant", "content":"NEXT_DONE"}
                    finish = "stop"
                elif has_tool:
                    response = {"role":"assistant", "content":"PATCH_DONE"}
                    finish = "stop"
                else:
                    value = owner.patches[case]
                    response = {"role":"assistant", "tool_calls":[{"index":0,"id":f"call-{case}","type":"function","function":{"name":"patch","arguments":json.dumps({"patchText":value}, ensure_ascii=False)}}]}
                    finish = "tool_calls"
                chunks = [
                    {"id":"fixture","object":"chat.completion.chunk","created":1,"model":"gpt-native-patch","choices":[{"index":0,"delta":response,"finish_reason":None}]},
                    {"id":"fixture","object":"chat.completion.chunk","created":1,"model":"gpt-native-patch","choices":[{"index":0,"delta":{},"finish_reason":finish}],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}},
                ]
                self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
                for chunk in chunks: self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            def log_message(self, *_): pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
    def close(self):
        result = {"shutdown":False,"serverClosed":False,"joined":False,"threadAlive":None,"errors":[]}
        for name, operation in (("shutdown", self.server.shutdown), ("serverClosed", self.server.server_close), ("joined", lambda:self.thread.join(timeout=3))):
            try: operation(); result[name] = True
            except Exception as error: result["errors"].append(type(error).__name__)
        result["threadAlive"] = self.thread.is_alive()
        return result


def load_agent():
    spec = importlib.util.spec_from_file_location("approved_agent_api", AGENT_API)
    module = importlib.util.module_from_spec(spec); sys.modules[spec.name] = module; spec.loader.exec_module(module)
    return module.Agent


def tool_event(agent, start, sid, iid):
    return next((x["frame"] for x in agent.events[start:] if x["frame"].get("event") == "tool.completed" and x["frame"].get("sessionID") == sid and x["frame"].get("itemID") == iid), None)


class NativePatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(cls._persist_after_cleanup)
        for key in ("ROOT_PATCH_RUST_BIN", "ROOT_PATCH_BUN", "ROOT_PATCH_HOST", "ROOT_PATCH_PROJECT_DIR", ARTIFACT_ENV):
            if not os.environ.get(key): raise unittest.SkipTest(f"coordinator input missing: {key}")
        cls.bin = os.environ["ROOT_PATCH_RUST_BIN"]; cls.bun = os.environ["ROOT_PATCH_BUN"]
        cls.host = os.environ["ROOT_PATCH_HOST"]; cls.project = pathlib.Path(os.environ["ROOT_PATCH_PROJECT_DIR"])
        if not all(pathlib.Path(value).is_absolute() for value in (cls.bin, cls.bun, cls.host, str(cls.project))):
            raise AssertionError("coordinator paths must be absolute")
        if not cls.project.is_dir(): raise AssertionError("owned project directory must exist")
        cls.artifacts = pathlib.Path(os.environ[ARTIFACT_ENV]); cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.work = cls.artifacts / "native-patch-fixture"; cls.work.mkdir(parents=True, exist_ok=True)
        cls.db_tmp = tempfile.TemporaryDirectory(prefix="native-patch-db-")
        cls.db_dir = pathlib.Path(cls.db_tmp.name)
        cls.addClassCleanup(cls._cleanup_database)
        cls.log = cls.work / "formatter.jsonl"; cls.log.write_text("", encoding="utf-8")
        cls.script = cls.work / "formatter.py"
        cls.script.write_text("""import json,os,pathlib,sys\nmode,target=sys.argv[1:]\np=pathlib.Path(target)\nwith open(os.environ['FMT_LOG'],'a',encoding='utf-8') as f:f.write(json.dumps({'mode':mode,'target':str(p.resolve()),'cwd':str(pathlib.Path.cwd()),'value':os.environ.get('FMT_VALUE')})+'\\n')\nif mode=='upper': p.write_text(p.read_text(encoding='utf-8').lstrip('\\ufeff').replace('\\r\\n','\\n').upper(),encoding='utf-8')\nelse: p.write_text('PARTIAL\\n',encoding='utf-8');sys.exit(23)\n""", encoding="utf-8")
        cls.config = cls.work / "formatter.json"
        python = os.environ.get("ROOT_PATCH_PYTHON", shutil.which("python3") or "/usr/bin/python3")
        formatter_map = {"upper":{"command":[python,str(cls.script),"upper","$FILE"],"extensions":[".fmt"],"environment":{"FMT_LOG":str(cls.log),"FMT_VALUE":"FORMATTER_ENV"}},"partial":{"command":[python,str(cls.script),"partial","$FILE"],"extensions":[".partial"],"environment":{"FMT_LOG":str(cls.log)}}}
        cls.config.write_text(json.dumps({"formatter":formatter_map}), encoding="utf-8")
        cls.prior_env = {key:os.environ.get(key) for key in ("FMT_LOG", "FMT_VALUE")}
        cls.addClassCleanup(cls._restore_environment)
        os.environ["FMT_LOG"] = str(cls.log); os.environ["FMT_VALUE"] = "INHERITED"
        cls.patches = {case[0]: patch_for(case[2]) for case in CASES}
        cls.patches["19_none_guard"] = patch_for(["*** Add File: forbidden.txt\n+denied"])
        cls.provider = Provider(cls.patches)
        cls.addClassCleanup(cls._cleanup_provider)
        cls.Agent = load_agent()
        cls.manifest = {"version":1, "resources":{}, "cases":[], "cleanup":[]}
        for var in ("ROOT_PATCH_RUST_BIN", "ROOT_PATCH_BUN", "ROOT_PATCH_HOST", "ROOT_PATCH_PROJECT_DIR"):
            cls.manifest["resources"][var] = str(pathlib.Path(os.environ[var]))
        cls.manifest["resources"].update({"project":str(cls.project), "script":str(cls.script), "scriptSha256":hashlib.sha256(cls.script.read_bytes()).hexdigest(), "config":str(cls.config), "configSha256":hashlib.sha256(cls.config.read_bytes()).hexdigest(), "log":str(cls.log), "logSha256":hashlib.sha256(cls.log.read_bytes()).hexdigest(), "inheritedEnvironment":{"FMT_LOG":str(cls.log),"FMT_VALUE":"INHERITED"}, "configMap":json.loads(cls.config.read_text())})

    @classmethod
    def _record_cleanup(cls, name, outcome):
        if hasattr(cls, "manifest"):
            cls.manifest["cleanup"].append({"resource":name,"outcome":outcome})

    @classmethod
    def _persist_after_cleanup(cls):
        if not hasattr(cls, "manifest"): return
        try:
            (cls.artifacts / "original-comparison-inputs.json").write_text(json.dumps(cls.manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        except Exception:
            return

    @classmethod
    def _cleanup_database(cls):
        try:
            cls.db_tmp.cleanup()
            cls._record_cleanup("temporary-database", {"removed":not cls.db_dir.exists()})
        except Exception as error:
            cls._record_cleanup("temporary-database", {"removed":False,"error":type(error).__name__})

    @classmethod
    def _restore_environment(cls):
        if not hasattr(cls, "prior_env"): return
        outcome = {}
        for key, value in cls.prior_env.items():
            try:
                if value is None: os.environ.pop(key, None)
                else: os.environ[key] = value
                outcome[key] = True
            except Exception as error:
                outcome[key] = type(error).__name__
        cls._record_cleanup("environment", outcome)

    @classmethod
    def _cleanup_provider(cls):
        try:
            cls._record_cleanup("provider", cls.provider.close())
        except Exception as error:
            cls._record_cleanup("provider", {"errors":[type(error).__name__]})

    def _persist_manifest(self):
        (self.artifacts / "original-comparison-inputs.json").write_text(json.dumps(self.manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

    def _finalize_case(self, record, agent, frame_start, event_start, request_start):
        actual = record["actual"]
        actual.setdefault("unavailable", {})
        if actual.get("toolResult") is None:
            completion = tool_event(agent, event_start, record["sessionID"], record["itemID"])
            if completion is not None:
                actual["toolResult"] = completion
        if actual.get("toolResult") is None and record["caseID"] != "19_none_guard":
            actual["unavailable"]["toolResult"] = {"available":False,"reason":"no matching completion captured"}
        def capture(key, action):
            try:
                actual[key] = action()
            except Exception as error:
                if isinstance(error, TimeoutError): self._stop_group = True
                actual[key] = {"available":False,"error":type(error).__name__}
        if actual["history"] is None:
            def read_history():
                reply = agent.send("session.history", sessionID=record["sessionID"], _deadline=time.monotonic()+2)
                if not reply.get("ok"):
                    return {"available":False,"error":reply.get("error",{}).get("code","UNKNOWN")}
                return reply.get("result")
            capture("history", read_history)
        capture("projectScope", lambda:snapshot(self.project))
        capture("logRows", lambda:[json.loads(row) for row in self.log.read_text(encoding="utf-8").splitlines()])
        capture("providerRequests", lambda:self.provider.requests[request_start:])
        capture("frames", lambda:list(agent.frames[frame_start:]))
        capture("events", lambda:list(agent.events[event_start:]))
        try: self._persist_manifest()
        except Exception as error: actual["manifestUnavailable"] = {"available":False,"error":type(error).__name__}

    def _send(self, agent, operation, **fields):
        try:
            return agent.send(operation, _deadline=time.monotonic()+15, **fields)
        except Exception:
            self._stop_group = True
            raise

    def _run_cases(self, cases, policy, formatter=True):
        db = self.db_dir / (policy + "-fresh.sqlite")
        command = [self.bin, "agent", "--db", str(db), "--directory", str(self.project), "--base-url", self.provider.url, "--model", "gpt-native-patch", "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", policy, "--max-steps", "4", "--timeout-ms", "5000"]
        if formatter: command += ["--formatter-config", str(self.config)]
        agent = self.Agent(command, self.artifacts, "native-patch-" + policy)
        owned = [agent]
        self.addCleanup(self._close_agents, owned)
        self._stop_group = False
        agent.start()
        for case_id, initial, parts, expected_files, expected_applied, error_code in cases:
            record = None
            with self.subTest(case=case_id):
                for child in list(self.project.iterdir()):
                    if child.is_dir(): shutil.rmtree(child)
                    else: child.unlink()
                for name, content in initial.items():
                    p = self.project / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(content.encode("utf-8"))
                self.log.write_text("", encoding="utf-8")
                start_frames, start_events, start_req = len(agent.frames), len(agent.events), len(self.provider.requests)
                sid, iid = "s_" + case_id, "i_" + case_id
                op_type = {"A":"add", "M":"update", "D":"delete"}
                expected_resources = [{"type":op_type[x.split(" ",1)[0]],"resource":x.split(" ",1)[1],"target":str((self.project / x.split(" ",1)[1]).resolve())} for x in expected_applied]
                expected = {"files":expected_files,"fileBytes":{name:value.encode("utf-8").hex() for name,value in expected_files.items()},"applied":expected_applied,"appliedResources":expected_resources,"errorCode":error_code}
                if case_id == "20_unicode_space_matching": expected["fileCounts"] = {"unicode-space.txt":{"additions":1,"deletions":1}}
                if case_id == "21_reread_after_delete": expected["completedBeforeFailure"] = ["transient.txt", "transient.txt"]
                record = {"caseID":case_id, "paired":policy == "patch", "tool":"patch", "arguments":{"patchText":self.patches[case_id]}, "resetRecipe":{"scopeRoot":str(self.project),"files":initial,"directories":fixture_directories(initial),"logReset":str(self.log)}, "expected":expected, "beforeScope":snapshot(self.project), "sessionID":sid,"itemID":iid,"actual":{"projectScope":None,"logRows":None,"toolResult":None,"history":None,"providerRequests":None,"frames":None,"events":None,"replies":{}}}
                self.manifest["cases"].append(record)
                self._persist_manifest()
                self.assertEqual(expected_snapshot(initial), record["beforeScope"])
                self.assertEqual(hashlib.sha256(self.script.read_bytes()).hexdigest(), self.manifest["resources"]["scriptSha256"])
                self.assertEqual(hashlib.sha256(self.config.read_bytes()).hexdigest(), self.manifest["resources"]["configSha256"])
                create = self._send(agent, "session.create", sessionID=sid)
                record["actual"]["replies"]["create"] = create
                self._persist_manifest()
                self.assertTrue(create["ok"])
                admitted = self._send(agent, "session.prompt", sessionID=sid, itemID=iid, text="run " + case_id, resume=False)
                record["actual"]["replies"]["admit"] = admitted
                self._persist_manifest()
                if not admitted["ok"]: self._stop_group = True
                self.assertTrue(admitted["ok"])
                resume = self._send(agent, "session.resume", sessionID=sid)
                record["actual"]["replies"]["resume"] = resume
                completion = tool_event(agent, start_events, sid, iid)
                record["actual"]["toolResult"] = completion
                record["actual"]["frames"] = list(agent.frames[start_frames:])
                record["actual"]["events"] = list(agent.events[start_events:])
                self._persist_manifest()
                if policy == "none":
                    self.assertFalse(resume["ok"]); self.assertEqual("PROVIDER_PROTOCOL", resume["error"]["code"])
                else:
                    if not resume["ok"]: self._stop_group = True
                    self.assertTrue(resume["ok"])
                none_guard = policy == "none"
                record["actual"]["frames"] = list(agent.frames[start_frames:])
                record["actual"]["events"] = list(agent.events[start_events:])
                record["actual"]["projectScope"] = snapshot(self.project)
                record["actual"]["logRows"] = [json.loads(row) for row in self.log.read_text(encoding="utf-8").splitlines()]
                record["actual"]["providerRequests"] = self.provider.requests[start_req:]
                self._persist_manifest()
                if completion is None and not none_guard:
                    self._stop_group = True
                    self.fail("matching public tool.completed event missing")
                record["actual"]["toolResult"] = completion
                self._persist_manifest()
                if none_guard:
                    self.assertIsNone(completion)
                else:
                    self.assertEqual("patch", completion["name"])
                    self.assertEqual(f"call-{case_id}", completion["callID"])
                    result = completion["output"]
                    if error_code:
                        self.assertEqual({"type":"error","code":error_code,"message":result["message"]}, result)
                        self.assertEqual(result["message"], completion["content"]); self.assertTrue(completion["isError"])
                        if case_id in {"12_literal_not_patch", "18_malformed_add"}: self.assertTrue(result["message"].startswith("patch verification failed:"))
                        if case_id == "13_empty_patch": self.assertEqual("patch rejected: empty patch", result["message"])
                        if case_id == "14_prepare_missing_after_add": self.assertIn("absent.txt", result["message"])
                        if case_id == "15_prepare_missing_after_delete": self.assertIn("target.txt", result["message"])
                        if case_id == "16_apply_partial":
                            self.assertIn("blocker/child.txt", result["message"])
                            self.assertIn("Completed before failure: first.txt", result["message"])
                        if case_id == "21_reread_after_delete":
                            expected_message = f"Failed to read {(self.project / 'transient.txt').resolve()}: file does not exist. Completed before failure: transient.txt, transient.txt"
                            self.assertEqual(expected_message, result["message"])
                    else:
                        self.assertFalse(completion["isError"])
                        operation = {"add":"A", "update":"M", "delete":"D"}
                        self.assertEqual(expected_applied, [operation[x["type"]]+" "+x["resource"] for x in result["applied"]])
                        for observed, expected_resource in zip(result["applied"], expected_resources):
                            self.assertEqual(expected_resource, {"type":observed["type"],"resource":observed["resource"],"target":observed["target"]})
                        self.assertEqual("Success. Updated the following files:\n"+"\n".join(expected_applied), completion["content"])
                        self.assertEqual(result["files"], completion["metadata"]["files"])
                        self.assertEqual(len(expected_applied), len(result["files"]))
                        for row, expected in zip(result["files"], expected_applied):
                            resource = expected.split(" ",1)[1]
                            self.assertEqual(resource, row["file"])
                            self.assertEqual({"A":"added", "M":"modified", "D":"deleted"}[expected[0]], row["status"])
                            self.assertIsInstance(row["patch"], str)
                            self.assertIsInstance(row["additions"], int); self.assertIsInstance(row["deletions"], int)
                            if case_id == "20_unicode_space_matching":
                                self.assertEqual(1, row["additions"]); self.assertEqual(1, row["deletions"])
                            if case_id == "17_formatter_partial":
                                self.assertIn("+raw", row["patch"])
                                self.assertNotIn("+PARTIAL", row["patch"])
                self.assertEqual(expected_snapshot(expected_files), snapshot(self.project))
                history_reply = self._send(agent, "session.history", sessionID=sid)
                record["actual"]["replies"]["history"] = history_reply
                history = history_reply["result"]; record["actual"]["history"] = history
                self._persist_manifest()
                reqs = self.provider.requests[start_req:]
                self.assertEqual(1 if none_guard else 2, len(reqs))
                record["actual"]["providerRequests"] = reqs
                self._persist_manifest()
                first = reqs[0]["messages"]
                self.assertEqual("run " + case_id, next(m["content"] for m in reversed(first) if m["role"] == "user"))
                self.assertEqual("gpt-native-patch", reqs[0]["model"])
                if none_guard:
                    self.assertFalse(any(t.get("function", {}).get("name") == "patch" for t in reqs[0].get("tools", [])))
                else:
                    tool_schema = next(t["function"] for t in reqs[0]["tools"] if t["function"]["name"] == "patch")
                    self.assertEqual({"type":"object","properties":{"patchText":{"type":"string"}},"required":["patchText"],"additionalProperties":False}, tool_schema["parameters"])
                if none_guard:
                    self.assertFalse(any(m.get("role") == "tool" for m in history["messages"]))
                    self.assertNotIn("denied", json.dumps(history))
                    self.assertEqual("PROVIDER_PROTOCOL", resume["error"]["code"])
                    self.assertTrue(any(x["frame"].get("event") == "execution.failed" and x["frame"].get("code") == "PROVIDER_PROTOCOL" for x in agent.events[start_events:]))
                else:
                    second = reqs[1]["messages"]
                    self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == completion["callID"] and m.get("content") == completion["content"] for m in second))
                    durable_tool = next(m for m in history["messages"] if m.get("role") == "tool" and m.get("tool_call_id") == completion["callID"])
                    self.assertEqual(completion["content"], durable_tool["content"])
                    call = next(c for m in history["messages"] if m.get("role") == "assistant" for c in m.get("tool_calls", []) if c["id"] == completion["callID"])
                    self.assertEqual("patch", call["function"]["name"])
                    for message in second:
                        self.assertFalse({"output","isError","metadata"} & set(message))
                    self.assertEqual("PATCH_DONE", next(m["content"] for m in history["messages"] if m.get("role") == "assistant" and m.get("content") == "PATCH_DONE"))
                terminal = "execution.failed" if none_guard else "execution.completed"
                if not any(x["frame"].get("event") == terminal and x["frame"].get("sessionID") == sid and x["frame"].get("itemID") == iid for x in agent.events[start_events:]):
                    self._stop_group = True
                    self.fail("matching public terminal event missing")
                if error_code or none_guard:
                    next_iid = "n_" + case_id
                    next_admit = self._send(agent, "session.prompt", sessionID=sid, itemID=next_iid, text="continue " + case_id, resume=False)
                    record["actual"]["replies"]["nextAdmit"] = next_admit
                    self.assertTrue(next_admit["ok"])
                    next_resume = self._send(agent, "session.resume", sessionID=sid)
                    record["actual"]["replies"]["nextResume"] = next_resume
                    self.assertTrue(next_resume["ok"])
                    fresh = self.provider.requests[-1]
                    self.assertEqual("continue " + case_id, next(m["content"] for m in reversed(fresh["messages"]) if m["role"] == "user"))
                    if error_code and not none_guard:
                        self.assertTrue(any(m.get("role") == "tool" and m.get("tool_call_id") == f"call-{case_id}" for m in fresh["messages"]))
                    final_history_reply = self._send(agent, "session.history", sessionID=sid)
                    record["actual"]["replies"]["nextHistory"] = final_history_reply
                    final_history = final_history_reply["result"]
                    record["actual"]["history"] = final_history
                    self.assertEqual("NEXT_DONE", next(m["content"] for m in final_history["messages"] if m.get("role") == "assistant" and m.get("content") == "NEXT_DONE"))
                    self.assertEqual(2 if none_guard else 3, len(self.provider.requests[start_req:]))
                else:
                    self.assertEqual(2, len(self.provider.requests[start_req:]))
                record["actual"]["providerRequests"] = self.provider.requests[start_req:]
                record["actual"]["projectScope"] = snapshot(self.project)
                record["actual"]["logRows"] = [json.loads(row) for row in self.log.read_text(encoding="utf-8").splitlines()]
                record["actual"]["frames"] = agent.frames[start_frames:]
                record["actual"]["events"] = agent.events[start_events:]
                formatter_rows = record["actual"]["logRows"]
                expected_formatter_rows = []
                if case_id == "04_repeated_updates": expected_formatter_rows = [{"mode":"upper","target":str((self.project / "a.fmt").resolve()),"cwd":str(self.project),"value":"FORMATTER_ENV"}]
                if case_id == "17_formatter_partial": expected_formatter_rows = [{"mode":"partial","target":str((self.project / "a.partial").resolve()),"cwd":str(self.project),"value":"INHERITED"}]
                self.assertEqual(expected_formatter_rows, formatter_rows)
                self._persist_manifest()
                self.assertEqual(expected_snapshot(expected_files), snapshot(self.project))
            if record is None:
                self._stop_group = True
                break
            self._finalize_case(record, agent, start_frames, start_events, start_req)
            if self._stop_group:
                break

    def _close_agents(self, agents):
        for agent in agents:
            try:
                result = agent.close()
            except Exception as error:
                result = {"reply":None,"exit":None,"elapsed":None,"fallback":None,"errors":[type(error).__name__],"reaped":False,"readerStopped":False,"stdinClosed":False,"stdoutClosed":False}
            self.manifest["cleanup"].append(result)
            self._persist_manifest()
            self.assertTrue(result["reply"] and result["reply"].get("ok"), "agent close reply failed")
            self.assertEqual(0, result["exit"]); self.assertLessEqual(result["elapsed"], 10)
            self.assertIsNone(result["fallback"]); self.assertFalse(result["errors"])
            self.assertTrue(result["reaped"] and result["readerStopped"] and result["stdinClosed"] and result["stdoutClosed"])

    def test_pooled_patch_agent_twenty_cases(self):
        self._run_cases(CASES, "patch", True)

    def test_zz_none_policy_unadvertised_native_tool_and_recovery(self):
        case = ("19_none_guard", {}, ["*** Add File: forbidden.txt\n+denied"], {}, [], "PROVIDER_PROTOCOL")
        before = len(self.manifest["cases"])
        self._run_cases([case], "none", False)
        record = self.manifest["cases"][before]
        self.assertIsNone(record["actual"]["toolResult"])
        self.assertNotIn("denied", json.dumps(record["actual"]["history"]))
        self.assertFalse((self.project / "forbidden.txt").exists())


if __name__ == "__main__":
    unittest.main()
