"""Public integration coverage for M4.07.c1 native search permissions."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_PATH = pathlib.Path(__file__).parents[1] / "native-search" / "test_search.py"
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("approved_agent_transport", API_PATH)
_api = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _api
_spec.loader.exec_module(_api)
Agent = _api.Agent

G = {"name": "glob", "arguments": {"pattern": "cases/a.txt", "hidden": False, "limit": 10}}
GS = {"name": "glob", "arguments": {"pattern": "a.txt", "path": "cases", "hidden": False, "limit": 10}}
R = {"name": "grep", "arguments": {"pattern": "needle", "path": "cases/a.txt", "include": "*.txt", "literal": True, "caseSensitive": True, "limit": 10}}
G_OUT = [{"path": "cases/a.txt", "type": "file"}]
R_OUT = [{"entry": {"path": "cases/a.txt", "type": "file"}, "line": 1, "offset": 0, "text": "needle\n", "submatches": [{"text": "needle", "start": 0, "end": 6}]}]
R_CONTENT = "Found 1 matches\nABS_PROJECT/cases/a.txt:\n  Line 1: needle\n"
ASK = [{"action": "*", "resource": "*", "effect": "ask"}]
ALLOW = [{"action": "*", "resource": "*", "effect": "allow"}]

class Provider:
    CALL_ITEMS = {"c01":"i01","c02":"i02","c03":"i03","c04":"i04","c051":"f05aitem","c052":"f05bitem","c061":"i061","c062":"i062","c063":"i063","c071":"i071","c072":"i072","c073":"i073","c074":"i074","c075":"i075","c081":"i081","c082":"i082","c090":"i090","c091":"i091","c092":"i092","c093":"i093","c101":"i101","c102":"i102","c111":"i111","c120":"i120","c121":"i121","c130":"i130"}
    def __init__(self, steps):
        self.routes={}
        current_item=None
        current_call=None
        for step in steps:
            if "tool" in step:
                current_item=self.CALL_ITEMS[step["id"]]
                current_call=step["id"]
            if step.get("itemID"):
                current_item=step["itemID"]
                current_call=None
            if current_item is None: raise ValueError("Provider response step must map to a public user item")
            self.routes.setdefault(current_item,[]).append({"step":step,"after_call":current_call if step.get("text")=="SEARCH_DONE" else None})
        self.bodies = []
        self.responses = []
        self.response_items = []
        self.errors = []
        self.lock = threading.Lock()
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                with owner.lock:
                    owner.bodies.append(body)
                    users=[message for message in body.get("messages",[]) if message.get("role")=="user"]
                    marker=str(users[-1].get("content")) if users else ""
                    matches=[item for item,queue in owner.routes.items() if queue and item in marker]
                    if len(matches)!=1:
                        owner.errors.append({"marker":marker,"matches":matches,"body":body})
                        self.send_error(500)
                        return
                    route=owner.routes[matches[0]].pop(0)
                    step=route["step"]
                    tool_rows=[message for message in body.get("messages",[]) if message.get("role")=="tool"]
                    if "tool" in step and any(row.get("tool_call_id")==step["id"] for row in tool_rows):
                        owner.errors.append({"marker":marker,"reason":"tool call already has a result","callID":step["id"]})
                        self.send_error(500)
                        return
                    if route["after_call"] and not any(row.get("tool_call_id")==route["after_call"] for row in tool_rows):
                        owner.errors.append({"marker":marker,"reason":"SEARCH_DONE without correlated tool result","callID":route["after_call"]})
                        self.send_error(500)
                        return
                    owner.responses.append(step)
                    owner.response_items.append(matches[0])
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                def emit(value): self.wfile.write(("data: " + json.dumps(value) + "\n\n").encode())
                base = {"id": "fixture", "object": "chat.completion.chunk", "created": 1, "model": "local-search-permission"}
                if "tool" in step:
                    call = step["tool"]
                    emit({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": 0, "id": step["id"], "type": "function", "function": {"name": call["name"], "arguments": json.dumps(call["arguments"], separators=(",", ":"))}}]}, "finish_reason": None}]})
                    emit({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})
                else:
                    emit({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": step["text"]}, "finish_reason": None}]})
                    emit({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
    def start(self): self.thread.start(); return self
    @property
    def url(self): return f"http://127.0.0.1:{self.server.server_port}/v1"
    def close(self):
        if getattr(self,"close_result",None): return self.close_result
        outcome={"shutdown_attempted":True,"shutdown":False,"socket_close_attempted":True,"socket_closed":False,"thread_join_attempted":True,"thread_joined":False,"thread_stopped":False,"errors":list(self.errors)}
        try:
            if self.thread.is_alive(): self.server.shutdown()
            outcome["shutdown"]=True
        except Exception as error: outcome["errors"].append("shutdown: "+str(error))
        try:
            self.server.server_close()
            outcome["socket_closed"]=self.server.fileno()==-1
        except Exception as error: outcome["errors"].append("socket close: "+str(error))
        try:
            if self.thread.ident is not None: self.thread.join(2)
            outcome["thread_joined"]=not self.thread.is_alive()
            outcome["thread_stopped"]=not self.thread.is_alive()
        except Exception as error: outcome["errors"].append("thread join: "+str(error))
        self.close_result=outcome
        return outcome

class SearchPermission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bin = os.environ["ROOT_SEARCH_PERMISSION_RUST_BIN"]
        cls.bun = os.environ["ROOT_SEARCH_PERMISSION_BUN"]
        cls.host = os.environ["ROOT_SEARCH_PERMISSION_HOST"]
        cls.project = pathlib.Path(os.environ["ROOT_SEARCH_PERMISSION_PROJECT_DIR"])
        cls.artifacts = pathlib.Path(os.environ["ROOT_SEARCH_PERMISSION_ARTIFACT_DIR"])
        cls.rg = os.environ["ROOT_SEARCH_RG_BIN"]
        cls.artifacts.mkdir(parents=True, exist_ok=True)
        cls.manifest_path = cls.artifacts / "original-comparison-inputs.json"
        cls.manifest = {"version": "1.0.2", "calls": [], "rules": [], "decisions": [], "expected": [], "actual": [], "provider_windows": [], "timings": [], "failures": [], "cleanup": [], "fixtures": {"project": str(cls.project), "external": str(cls.project.parent / "external")}}
        cls.manifest["reset_recipe"]="Fresh DB and projectID per independent flow; only flows 7 and 11 reuse their DB/projectID across the declared restart; preserve Root-owned fixture paths and bytes."
        cls.manifest["calls"] = [
            {"flow": 1, "calls": [G]}, {"flow": 2, "calls": [R]},
            {"flow": 3, "calls": [G]}, {"flow": 4, "calls": [G]},
            {"flow": 5, "calls": [G, R]}, {"flow": 6, "calls": [G, G, R]},
            {"flow": 7, "calls": [G, GS, R, GS, GS]},
            {"flow": 8, "calls": [G, R]},
            {"flow": 9, "calls": [
                {"name":"glob","arguments":{"pattern":"*","path":"missing"}},
                {"name":"glob","arguments":{"pattern":"*","path":"cases/a.txt"}},
                {"name":"grep","arguments":{"pattern":"[","path":"cases/a.txt","literal":False}},
                {"name":"grep","arguments":{"pattern":"needle","limit":0}},
            ]},
            {"flow": 10, "calls": [G, R]}, {"flow": 11, "calls": [R]},
            {"flow": 12, "calls": [
                {"name":"glob","arguments":{"pattern":"*","path":str(cls.project.parent/"external")}},
                {"name":"grep","arguments":{"pattern":"OUTSIDE_SENTINEL","path":"outside-link/outside.txt","literal":True}},
            ]},
            {"flow": 13, "calls": [{"name":"glob","arguments":{"pattern":"*","path":str(cls.project.parent/"external")}}]},
        ]
        cls.manifest["provider_sequences"] = {
            "flow1":[{"tool":G,"id":"c01"},{"text":"SEARCH_DONE"}],
            "flow2":[{"tool":R,"id":"c02"},{"text":"SEARCH_DONE"}],
            "flow3":[{"tool":G,"id":"c03"},{"text":"SEARCH_DONE"}],
            "flow3_fresh":[{"text":"NEXT_DONE","itemID":"i03next"}],
            "flow4":[{"tool":G,"id":"c04"},{"text":"SEARCH_DONE"}],
            "flow5":[{"tool":G,"id":"c051"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c052"},{"text":"SEARCH_DONE"}],
            "flow6":[{"tool":G,"id":"c061"},{"text":"SEARCH_DONE"},{"tool":G,"id":"c062"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c063"},{"text":"SEARCH_DONE"}],
            "flow7":[{"tool":G,"id":"c071"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c072"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c073"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c074"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c075"},{"text":"SEARCH_DONE"}],
            "flow8":[{"tool":G,"id":"c081"},{"tool":R,"id":"c082"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i083"}],
            "flow9":[{"tool":{"name":"glob","arguments":{"pattern":"*","path":"missing"}},"id":"c090"},{"text":"SEARCH_DONE"},{"tool":{"name":"glob","arguments":{"pattern":"*","path":"cases/a.txt"}},"id":"c091"},{"text":"SEARCH_DONE"},{"tool":{"name":"grep","arguments":{"pattern":"[","path":"cases/a.txt","literal":False}},"id":"c092"},{"text":"SEARCH_DONE"},{"tool":{"name":"grep","arguments":{"pattern":"needle","limit":0}},"id":"c093"},{"text":"SEARCH_DONE"}],
            "flow10":[{"tool":G,"id":"c101"},{"tool":R,"id":"c102"},{"text":"SEARCH_DONE"}],
            "flow11_waiting":[{"tool":R,"id":"c111"},{"text":"SEARCH_DONE"}], "flow11_fresh":[{"text":"NEXT_DONE","itemID":"i112"}],
            "flow12":[{"tool":{"name":"glob","arguments":{"pattern":"*","path":str(cls.project.parent/"external")}},"id":"c120"},{"tool":{"name":"grep","arguments":{"pattern":"OUTSIDE_SENTINEL","path":"outside-link/outside.txt","literal":True}},"id":"c121"}],
            "flow13":[{"tool":{"name":"glob","arguments":{"pattern":"*","path":str(cls.project.parent/"external")}},"id":"c130"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i131"}],
        }
        cls.manifest["rules"] = {
            "ask": ASK, "allow": ALLOW,
            "flow2": [{"action":"*","resource":"*","effect":"ask"},{"action":"grep","resource":"needle","effect":"allow"},{"action":"grep","resource":"cases/a.txt","effect":"deny"}],
            "flow3": [{"action":"glob","resource":"*","effect":"deny"},{"action":"grep","resource":"needle","effect":"allow"}],
            "flow4_session": [{"action":"glob","resource":"*","effect":"allow"}],
            "flow5_sessions": [[{"action":"glob","resource":"cases/a.txt","effect":"deny"}],[{"action":"grep","resource":"needle","effect":"deny"}]],
            "flow7_session": [{"action":"glob","resource":"a.txt","effect":"deny"}],
            "flow13": [{"action":"glob","resource":"*","effect":"allow"},{"action":"external_directory","resource":str(cls.project.parent/"external")+"/*","effect":"deny"}],
        }
        cls.manifest["decisions"] = [
            {"flow":6,"sequence":["once","once","once"]},
            {"flow":7,"sequence":["always","once"]},
            {"flow":8,"sequence":["reject","reject:Use a narrower search"]},
            {"flow":10,"sequence":["interrupt","stale-reply","once"]},
        ]
        cls.manifest["expected"] = {
            "glob": {"output": G_OUT, "metadata": {"count":1,"truncated":False}},
            "grep": {"output": R_OUT, "metadata": {"matches":1,"truncated":False}, "content": R_CONTENT},
            "errors": {"not_found": {"code":"NOT_FOUND","message":"Search path does not exist: missing"}, "not_directory": {"code":"NOT_DIRECTORY","message":"Search path is not a directory: cases/a.txt"}, "invalid_pattern": {"code":"INVALID_PATTERN","message_prefix":"Invalid regex pattern:"}, "invalid_arguments": {"code":"INVALID_ARGUMENTS","message":"Invalid search arguments"}, "permission_denied": {"code":"PERMISSION_DENIED","native_messages":{"glob":"Unable to find files matching cases/a.txt","grep":"Unable to grep for needle"},"model_messages":{"glob":"Permission denied: glob","grep":"Permission denied: grep"}}, "permission_corrected": {"code":"PERMISSION_CORRECTED","native_message":"Unable to grep for needle","model_message":"Unable to grep for needle"}, "tool_unavailable": {"code":"TOOL_UNAVAILABLE","message":"No tool named \"glob\" is currently available. Please use a tool from the available tool list."}, "external": {"code":"EXTERNAL_DIRECTORY_UNSUPPORTED","message":"External-directory search is not supported by this permission profile"}},
            "tool_calls":26, "internal_comparisons":24, "native_only_guards":2,
        }
        cls.manifest["fixtures"]["before"] = cls.fixture_snapshot()
        cls.save()
    @classmethod
    def fixture_snapshot(cls):
        snapshot={}
        roots=[cls.project,cls.project.parent/"external"]
        for root in roots:
            for path in sorted([root,*root.rglob("*")],key=lambda p:str(p)):
                rel=str(path.relative_to(root.parent))
                if path.is_symlink(): snapshot[rel]={"type":"symlink","target":os.readlink(path)}
                elif path.is_file(): snapshot[rel]={"type":"file","bytes_hex":path.read_bytes().hex()}
                elif path.is_dir(): snapshot[rel]={"type":"directory"}
        return snapshot
    @classmethod
    def save(cls): cls.manifest_path.write_text(json.dumps(cls.manifest, indent=2, sort_keys=True) + "\n")
    def command(self, db, provider, config=None):
        argv = [self.bin, "agent", "--db", str(db), "--directory", str(self.project), "--base-url", provider.url, "--model", "local-search-permission", "--bun", self.bun, "--host", self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "search", "--search-binary", self.rg, "--max-active-sessions", "2", "--max-steps", "4", "--timeout-ms", "5000"]
        if config: argv += ["--permission-config", str(config)]
        return argv
    def fresh_database(self, path):
        path=pathlib.Path(path)
        for candidate in (path,pathlib.Path(str(path)+"-wal"),pathlib.Path(str(path)+"-shm"),pathlib.Path(str(path)+"-journal")):
            candidate.unlink(missing_ok=True)
        return path
    def setUp(self): self.providers={}; self.databases={}; self.close_receipts={}
    def create_provider(self, steps):
        provider=Provider(steps)
        self.addCleanup(self.cleanup_provider,provider)
        return provider.start()
    def cleanup_provider(self, provider):
        result=provider.close()
        self.manifest["cleanup"].append({"provider_only":result})
        try: self.save()
        except Exception: pass
        self.assert_provider_close(result)
    def register(self, agent, provider, db):
        self.providers[id(agent)]=provider
        self.databases[id(agent)]=pathlib.Path(db)
        self.addCleanup(self.cleanup_owned,agent,provider)
    def attempt_agent_close(self, agent):
        if id(agent) in self.close_receipts: return self.close_receipts[id(agent)]
        try: result=agent.close()
        except Exception as error: result={"exception":str(error)}
        self.close_receipts[id(agent)]=result
        self.manifest["cleanup"].append({"agent_close_receipt":result})
        try: self.save()
        except Exception: pass
        return result
    def assert_provider_close(self, result):
        self.assertTrue(result.get("shutdown_attempted")); self.assertTrue(result.get("shutdown"))
        self.assertTrue(result.get("socket_close_attempted")); self.assertTrue(result.get("socket_closed"))
        self.assertTrue(result.get("thread_join_attempted")); self.assertTrue(result.get("thread_joined")); self.assertTrue(result.get("thread_stopped"))
        self.assertEqual(result.get("errors"),[])
    def create_session(self, agent, sid, permissions=None):
        return agent.send("session.create",_deadline=time.monotonic()+15,sessionID=sid,**({"permissions":permissions} if permissions else {}))
    def make_agent(self, name, steps, agent_rules=None, session_rules=None, restart=None):
        provider = self.create_provider(steps)
        db = self.fresh_database(self.artifacts / (name + ".sqlite"))
        config = None
        if agent_rules is not None:
            config = self.artifacts / (name + ".permission.json")
            config.write_text(json.dumps({"projectID": name, "agentRules": agent_rules}))
        agent = Agent(self.command(db, provider, config), self.artifacts, name)
        self.register(agent,provider,db)
        agent.start()
        created = self.create_session(agent,"s_"+name,session_rules)
        self.assertTrue(created["ok"], created)
        return agent, provider, "s_" + name, db
    def cleanup_owned(self, agent, provider):
        evidence={"provider_bodies":list(provider.bodies),"provider_responses":list(provider.responses),"provider_response_items":list(provider.response_items)}
        try: evidence["pre_cleanup_frames"]=list(agent.frames)
        except Exception as error: evidence["frames_error"]=str(error)
        try: evidence["pre_cleanup_events"]=list(agent.events)
        except Exception as error: evidence["events_error"]=str(error)
        for label in ("output","error_output"):
            try:
                path=getattr(agent,label)
                evidence[label]={"path":str(path),"exists":path.exists(),"size":path.stat().st_size if path.exists() else None}
            except Exception as error: evidence[label]={"error":str(error)}
        self.manifest["actual"].append(evidence)
        try: self.save()
        except Exception as error: evidence["pre_cleanup_manifest_error"]=str(error)
        try: result=self.attempt_agent_close(agent)
        except Exception as error: result={"exception":str(error)}
        try: server=provider.close()
        except Exception as error: server={"shutdown_attempted":True,"socket_close_attempted":True,"thread_join_attempted":True,"errors":[str(error)]}
        db=self.databases[id(agent)]; cleanup_paths=[db,pathlib.Path(str(db)+"-wal"),pathlib.Path(str(db)+"-shm"),pathlib.Path(str(db)+"-journal")]
        db_cleanup=[]
        for path in cleanup_paths:
            try:
                path.unlink(missing_ok=True)
                db_cleanup.append({"path":str(path),"removed":not path.exists()})
            except Exception as error: db_cleanup.append({"path":str(path),"removed":False,"error":str(error)})
        try: evidence["post_cleanup_frames"]=list(agent.frames)
        except Exception as error: evidence["post_cleanup_frames_error"]=str(error)
        try: evidence["post_cleanup_events"]=list(agent.events)
        except Exception as error: evidence["post_cleanup_events_error"]=str(error)
        outcome={"agent":result,"provider":server,"database":db_cleanup}
        self.manifest["cleanup"].append(outcome)
        try: self.save()
        except Exception as error: outcome["manifest_error"]=str(error)
        self.assert_close(result)
        self.assert_provider_close(server)
        self.assertTrue(all(row["removed"] for row in db_cleanup),db_cleanup)
        self.assertNotIn("manifest_error",outcome)
    def assert_close(self,result):
        self.assertTrue(result.get("reply",{}).get("ok"),result); self.assertEqual(result.get("exit"),0,result); self.assertLessEqual(result.get("elapsed",99),10,result); self.assertIsNone(result.get("fallback"),result); self.assertEqual(result.get("errors"),[],result)
        for key in ("reaped","readerStopped","stdinClosed","stdoutClosed"): self.assertTrue(result.get(key),result)
    def snapshot(self, agent): return {"frames": list(agent.frames), "events": list(agent.events)}
    def record_poll(self, kind, result):
        self.manifest["timings"].append({"at":time.time(),"kind":kind,"result":result}); self.save(); return result
    def history(self, agent, sid, deadline): return self.record_poll("session.history",agent.send("session.history", _deadline=deadline, sessionID=sid))
    def permissions(self, agent, sid, deadline): return self.record_poll("session.permission.list",agent.send("session.permission.list",_deadline=deadline,sessionID=sid))
    def assert_newest_user(self, provider, marker, index=-1):
        users=[message for message in provider.bodies[index].get("messages",[]) if message.get("role")=="user"]
        self.assertTrue(users)
        self.assertIn(marker,str(users[-1].get("content")))
    def wait_provider_item(self, provider, item, start, deadline):
        while time.monotonic()<deadline:
            matches=[i for i in range(start,len(provider.response_items)) if provider.response_items[i]==item]
            self.record_poll("provider-item-arrival",{"itemID":item,"response_items":list(provider.response_items)})
            if matches: return matches[-1]
            time.sleep(.02)
        self.fail("current provider item did not arrive")
    def assert_permission_request(self, request, events, tool, sid, call_id):
        args=tool["arguments"]
        metadata={"root":args.get("path",".") if tool["name"]=="glob" else "."}
        if "path" in args: metadata["path"]=args["path"]
        for key in ("hidden","limit","include","literal","caseSensitive"):
            if key in args: metadata[key]=args[key]
        self.assertEqual(request.get("sessionID"),sid)
        self.assertEqual(request.get("action"),tool["name"])
        self.assertEqual(request.get("resources"),[args["pattern"]])
        self.assertEqual(request.get("save"),["*"])
        self.assertEqual(request.get("metadata"),metadata)
        self.assertEqual(request.get("source",{}).get("type"),"tool")
        self.assertEqual(request.get("source",{}).get("id"),call_id)
        self.assertNotEqual(request.get("source",{}).get("messageID"),call_id)
        asks=[event["frame"] for event in events if event["frame"].get("event")=="permission.asked" and event["frame"].get("id")==request.get("id")]
        self.assertEqual(len(asks),1)
        for key in ("sessionID","action","resources","save","metadata","source"):
            self.assertEqual(asks[0].get(key),request.get(key))
    def run_call(self, agent, sid, item, tool, decision="once", reject_message=None, hidden=False, advertised=True):
        provider=self.providers[id(agent)]
        before={"frames":list(agent.frames),"events":list(agent.events),"provider_bodies":len(provider.bodies)}
        try:
            return self._run_call(agent,sid,item,tool,decision,reject_message,hidden,advertised)
        except Exception as error:
            self.manifest["failures"].append({"itemID":item,"sessionID":sid,"error":str(error),"partial":{"frames":list(agent.frames),"events":list(agent.events),"before":before,"provider_bodies":list(provider.bodies),"provider_responses":list(provider.responses)}})
            self.save()
            raise
    def _run_call(self, agent, sid, item, tool, decision="once", reject_message=None, hidden=False, advertised=True):
        start = len(agent.events)
        provider=self.providers[id(agent)]
        provider_start=len(provider.bodies)
        admission = agent.send("session.prompt", _deadline=time.monotonic()+15, sessionID=sid, itemID=item, text="search marker " + item, resume=True)
        self.assertTrue(admission["ok"], admission)
        deadline = time.monotonic() + 15
        self.wait_provider(provider,provider_start+1,deadline)
        self.assertEqual(provider.response_items[provider_start],item)
        functions=provider.bodies[-1].get("tools",[])
        names=[row.get("function",{}).get("name") for row in functions]
        self.assertEqual(tool["name"] in names,advertised)
        req = None
        while time.monotonic() < deadline:
            listed = self.permissions(agent,sid,min(deadline,time.monotonic()+2))
            self.assertTrue(listed["ok"], listed)
            current = [row for row in listed["result"] if row.get("sessionID") == sid]
            if current: req = current[0]; break
            hist = self.history(agent, sid, deadline)
            self.assertTrue(hist["ok"], hist)
            last = hist["result"].get("lastExecution", {})
            if last.get("itemID") == item and last.get("status") in ("completed", "failed", "interrupted"): break
            time.sleep(.03)
        if req:
            expected_call=provider.responses[provider_start].get("id")
            self.assert_permission_request(req,agent.events[start:],tool,sid,expected_call)
            self.assertFalse(any(e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")==expected_call for e in agent.events[start:]))
            if hidden: return {"request": req, "history": self.history(agent, sid, deadline)}
            self.assertEqual(len(provider.bodies),provider_start+1)
            pending=self.history(agent,sid,deadline)
            self.assertTrue(pending["ok"])
            self.assertFalse(any(message.get("role")=="tool" and message.get("tool_call_id")==expected_call for message in pending["result"]["messages"]))
            acknowledged=time.monotonic()
            reply = agent.send("session.permission.reply", _deadline=acknowledged+2, sessionID=sid, requestID=req["id"], decision=decision, **({"message": reject_message} if reject_message else {}))
            self.assertTrue(reply["ok"], reply)
            self.manifest["timings"].append({"permission_ack_started":acknowledged,"reply":reply,"decision":decision,"requestID":req["id"]}); self.save()
            deadline=time.monotonic()+15
        final=self.assertCurrentCompletion(agent, sid, item, start, deadline)
        self.assertEqual(final.get("lastExecution",{}).get("status"),"completed")
        history=self.history(agent,sid,deadline)
        if req:
            source=req["source"]
            call_id=source["id"]
            assistants=[m for m in history["result"]["messages"] if m.get("role")=="assistant" and any(c.get("id")==call_id for c in m.get("tool_calls",[]))]
            self.assertEqual(len(assistants),1)
            self.assertEqual(assistants[0].get("id"),source.get("messageID"))
            completions=[e["frame"] for e in agent.events[start:] if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")==call_id]
            self.assertEqual(len(completions),1)
            self.assertEqual(completions[0].get("sessionID"),sid)
            self.assertEqual(completions[0].get("itemID"),item)
        call_id=provider.responses[provider_start].get("id")
        if call_id:
            rows=[m for m in history["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")==call_id]
            events=[e["frame"] for e in agent.events[start:] if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")==call_id]
            self.assertEqual(len(rows),1); self.assertEqual(len(events),1)
            for field in ("content","output","isError","metadata"):
                self.assertEqual(rows[0].get(field),events[0].get(field))
            self.assertEqual(events[0].get("sessionID"),sid); self.assertEqual(events[0].get("itemID"),item)
            self.assertEqual(events[0].get("content"),rows[0].get("content"))
            self.assertEqual(len(provider.bodies),provider_start+2)
            self.assertEqual(provider.response_items[provider_start+1],item)
            self.assertEqual(provider.responses[provider_start+1].get("text"),"SEARCH_DONE")
            tool_messages=[message for message in provider.bodies[provider_start+1].get("messages",[]) if message.get("role")=="tool" and message.get("tool_call_id")==call_id]
            self.assertEqual(len(tool_messages),1); self.assertEqual(tool_messages[0].get("content"),rows[0].get("content"))
        if req:
            replies=[event["frame"] for event in agent.events[start:] if event["frame"].get("event")=="permission.replied" and event["frame"].get("requestID")==req["id"]]
            self.assertEqual(len(replies),1); self.assertEqual(replies[0].get("reply"),decision)
        observation={"itemID":item,"sessionID":sid,"call":tool,"request":req,"frames":list(agent.frames),"events":list(agent.events[start:]),"history":history,"provider_body":provider.bodies[-1],"provider_response":provider.responses[provider_start],"terminal":final.get("lastExecution")}
        self.manifest["actual"].append(observation); self.manifest["provider_windows"].append(provider.bodies[-1]); self.save()
        return {"request": req, "history": history}
    def assertCurrentCompletion(self, agent, sid, item, start, deadline):
        while time.monotonic() < deadline:
            history = self.history(agent, sid, deadline)
            self.assertTrue(history["ok"], history)
            last = history["result"].get("lastExecution", {})
            if last.get("itemID") == item and last.get("status") in ("completed", "failed", "interrupted"): return history["result"]
            time.sleep(.03)
        self.fail("current item did not reach terminal history state")
    def verify_tool(self, history, call_id, output, metadata, is_error=False, content=None):
        messages = history["messages"]
        rows = [m for m in messages if m.get("role") == "tool" and m.get("tool_call_id") == call_id]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].get("output"), output)
        self.assertEqual(rows[0].get("metadata"), metadata)
        self.assertEqual(rows[0].get("isError"), is_error)
        if content is not None: self.assertEqual(rows[0].get("content"),content)
    def test_01_trusted_glob(self):
        db=self.fresh_database(self.artifacts/"f01.sqlite"); p=self.create_provider([{"tool":G,"id":"c01"},{"text":"SEARCH_DONE"}]); a=Agent(self.command(db,p),self.artifacts,"f01"); self.register(a,p,db); a.start(); sid="s_f01"; self.assertTrue(self.create_session(a,sid)["ok"]); r=self.run_call(a,sid,"i01",G); self.assertIsNone(r["request"]); self.verify_tool(r["history"]["result"],"c01",G_OUT,{"count":1,"truncated":False})
    def test_02_pattern_rule_precedes_path_deny(self):
        rules=[{"action":"*","resource":"*","effect":"ask"},{"action":"grep","resource":"needle","effect":"allow"},{"action":"grep","resource":"cases/a.txt","effect":"deny"}]; a,p,sid,_=self.make_agent("f02",[{"tool":R,"id":"c02"},{"text":"SEARCH_DONE"}],rules); r=self.run_call(a,sid,"i02",R); self.assertIsNone(r["request"]); self.verify_tool(r["history"]["result"],"c02",R_OUT,{"matches":1,"truncated":False},content=f"Found 1 matches\n{self.project}/cases/a.txt:\n  Line 1: needle\n")
    def test_03_hidden_glob_and_04_session_allow_restores_it(self):
        rules=[{"action":"glob","resource":"*","effect":"deny"},{"action":"grep","resource":"needle","effect":"allow"}]
        a,p,sid,_=self.make_agent("f03",[{"tool":G,"id":"c03"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i03next"},{"tool":G,"id":"c04"},{"text":"SEARCH_DONE"}],rules)
        r=self.run_call(a,sid,"i03",G,advertised=False)
        self.assertIsNone(r["request"])
        unavailable=[e["frame"] for e in a.events if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")=="c03"]
        self.assertEqual(len(unavailable),1)
        self.assertEqual(unavailable[0].get("output"),{"type":"error","code":"TOOL_UNAVAILABLE","message":"No tool named \"glob\" is currently available. Please use a tool from the available tool list."})
        self.assertEqual(unavailable[0].get("isError"),True)
        self.assertEqual(unavailable[0].get("content"),json.dumps({"error":{"type":"tool.execution","message":"No tool named \"glob\" is currently available. Please use a tool from the available tool list."},"content":[]},separators=(",",":")))
        denied_row=[m for m in r["history"]["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c03"]
        self.assertEqual(len(denied_row),1); self.assertEqual(denied_row[0].get("output"),unavailable[0].get("output")); self.assertEqual(denied_row[0].get("content"),unavailable[0].get("content"))
        before=len(p.bodies)
        self.assertTrue(a.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i03next",text="fresh marker NEXT i03next",resume=True)["ok"])
        fresh_deadline=time.monotonic()+15
        self.wait_provider(p,before+1,fresh_deadline)
        self.assertEqual(p.response_items[-1],"i03next")
        self.assertEqual(len(p.bodies),before+1); self.assertEqual(len(p.responses),before+1)
        self.assertEqual(p.responses[-1].get("text"),"NEXT_DONE")
        fresh_history=self.wait_item(a,sid,"i03next",fresh_deadline); self.assertEqual(fresh_history.get("lastExecution",{}).get("status"),"completed")
        sid2="s_f03_allow"
        self.assertTrue(self.create_session(a,sid2,[{"action":"glob","resource":"*","effect":"allow"}])["ok"])
        r=self.run_call(a,sid2,"i04",G)
        self.assertIsNone(r["request"])
        self.verify_tool(r["history"]["result"],"c04",G_OUT,{"count":1,"truncated":False})
    def wait_provider(self, provider, count, deadline=None):
        if deadline is None: deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            observed={"count":len(provider.bodies),"expected":count}
            self.record_poll("provider-arrival",observed)
            if observed["count"]>=count:return
            time.sleep(.02)
        self.fail("current provider request did not arrive")
    def test_05_configured_denies_override_saved_allow(self):
        p=self.create_provider([{"tool":G,"id":"c051"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c052"},{"text":"SEARCH_DONE"}])
        config=self.artifacts/"f05.permission.json"; config.write_text(json.dumps({"projectID":"f05","agentRules":ALLOW}))
        db=self.fresh_database(self.artifacts/"f05.sqlite"); a=Agent(self.command(db,p,config),self.artifacts,"f05"); self.register(a,p,db); a.start()
        for n,tool,call_id in (("f05a",G,"c051"),("f05b",R,"c052")):
            sid="s_"+n; self.assertTrue(self.create_session(a,sid,[{"action":tool["name"],"resource":tool["arguments"]["pattern"],"effect":"deny"}])["ok"])
            out=self.run_call(a,sid,n+"item",tool)
            self.assertIsNone(out["request"])
            self.assertEqual(out["history"]["result"]["lastExecution"]["status"],"completed")
            event=[e["frame"] for e in a.events if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")==call_id]
            self.assertEqual(len(event),1)
            leaf="Unable to find files matching "+tool["arguments"]["pattern"] if tool["name"]=="glob" else "Unable to grep for "+tool["arguments"]["pattern"]
            payload={"type":"error","code":"PERMISSION_DENIED","message":leaf}
            self.assertEqual(event[0].get("output"),payload)
            self.assertEqual(event[0].get("isError"),True)
            self.assertEqual(event[0].get("content"),json.dumps({"error":{"type":"permission.rejected","message":"Permission denied: "+tool["name"]},"content":[]},separators=(",",":")))
    def test_06_ask_repeated_glob_and_grep(self):
        a,p,sid,_=self.make_agent("f06",[{"tool":G,"id":"c061"},{"text":"SEARCH_DONE"},{"tool":G,"id":"c062"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c063"},{"text":"SEARCH_DONE"}],ASK)
        for i,t in enumerate((G,G,R),1):
            result=self.run_call(a,sid,"i06"+str(i),t)
            self.assertIsNotNone(result["request"])
            if t==R: self.verify_tool(result["history"]["result"],"c06"+str(i),R_OUT,{"matches":1,"truncated":False},content=f"Found 1 matches\n{self.project}/cases/a.txt:\n  Line 1: needle\n")
            else: self.verify_tool(result["history"]["result"],"c06"+str(i),G_OUT,{"count":1,"truncated":False})
        self.assertEqual(a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f06")["result"],[])
    def test_07_always_grant_persists_by_pattern_across_restart(self):
        db=self.fresh_database(self.artifacts/"f07.sqlite"); cfg=self.artifacts/"f07.permission.json"; cfg.write_text(json.dumps({"projectID":"f07","agentRules":ASK}))
        p=self.create_provider([{"tool":G,"id":"c071"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c072"},{"text":"SEARCH_DONE"},{"tool":R,"id":"c073"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c074"},{"text":"SEARCH_DONE"},{"tool":GS,"id":"c075"},{"text":"SEARCH_DONE"}])
        command=self.command(db,p,cfg); a=Agent(command,self.artifacts,"f07a"); self.register(a,p,db); a.start()
        s1="s_f07a"; s2="s_f07b"; s3="s_f07c"
        for sid in (s1,s2,s3): self.assertTrue(self.create_session(a,sid)["ok"])
        r1=self.run_call(a,s1,"i071",G,decision="always"); self.assertIsNotNone(r1["request"]); self.verify_tool(r1["history"]["result"],"c071",G_OUT,{"count":1,"truncated":False})
        r2=self.run_call(a,s2,"i072",GS); self.assertIsNone(r2["request"]); self.verify_tool(r2["history"]["result"],"c072",G_OUT,{"count":1,"truncated":False})
        r3=self.run_call(a,s3,"i073",R); self.assertIsNotNone(r3["request"]); self.verify_tool(r3["history"]["result"],"c073",R_OUT,{"matches":1,"truncated":False},content=f"Found 1 matches\n{self.project}/cases/a.txt:\n  Line 1: needle\n")
        saved=a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f07"); self.assertTrue(saved["ok"])
        self.assertEqual([(x.get("action"),x.get("resource")) for x in saved["result"]],[("glob","*")])
        self.manifest["actual"].append({"flow":7,"saved_before_restart":saved["result"]}); self.save()
        # The process is closed naturally, then restarted against the same DB and config.
        close=self.attempt_agent_close(a); self.assert_close(close)
        a2=Agent(command,self.artifacts,"f07-restart"); self.register(a2,p,db); a2.start()
        s4="s_f07d"; s5="s_f07e"
        self.assertTrue(self.create_session(a2,s4)["ok"])
        r4=self.run_call(a2,s4,"i074",GS); self.assertIsNone(r4["request"]); self.verify_tool(r4["history"]["result"],"c074",G_OUT,{"count":1,"truncated":False})
        self.assertTrue(self.create_session(a2,s5,[{"action":"glob","resource":"a.txt","effect":"deny"}])["ok"])
        denied=self.run_call(a2,s5,"i075",GS)
        self.assertIsNone(denied["request"])
        self.assertEqual(denied["history"]["result"]["lastExecution"]["status"],"completed")
        deny_event=[e["frame"] for e in a2.events if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")=="c075"]
        self.assertEqual(len(deny_event),1); self.assertEqual(deny_event[0].get("output"),{"type":"error","code":"PERMISSION_DENIED","message":"Unable to find files matching a.txt"})
        deny_row=[m for m in denied["history"]["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c075"]
        self.assertEqual(len(deny_row),1); self.assertEqual(deny_row[0].get("content"),json.dumps({"error":{"type":"permission.rejected","message":"Permission denied: glob"},"content":[]},separators=(",",":")))
        self.assertEqual(a2.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f07")["result"],saved["result"])
    def test_08_rejection_and_feedback_are_durable(self):
        a,p,sid,_=self.make_agent("f08",[{"tool":G,"id":"c081"},{"tool":R,"id":"c082"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i083"}],ASK)
        admission=a.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i081",text="plain rejection i081",resume=True); self.assertTrue(admission["ok"])
        deadline=time.monotonic()+15
        self.wait_provider(p,1,deadline); self.assert_newest_user(p,"plain rejection i081")
        q=self.wait_permission(a,sid,deadline)
        self.assert_permission_request(q,a.events,G,sid,"c081")
        self.assertEqual(q.get("sessionID"),sid); self.assertEqual(q.get("source",{}).get("id"),"c081"); self.assertNotEqual(q.get("source",{}).get("messageID"),"c081")
        pending=a.send("session.history",_deadline=deadline,sessionID=sid); self.assertTrue(pending["ok"])
        self.assertFalse(any(m.get("role")=="tool" and m.get("tool_call_id")=="c081" for m in pending["result"]["messages"]))
        rejected=a.send("session.permission.reply",_deadline=time.monotonic()+2,sessionID=sid,requestID=q["id"],decision="reject"); self.assertTrue(rejected["ok"]); settlement_deadline=time.monotonic()+15
        plain_replies=[event["frame"] for event in a.events if event["frame"].get("event")=="permission.replied" and event["frame"].get("requestID")==q["id"]]
        self.assertEqual(len(plain_replies),1); self.assertEqual(plain_replies[0].get("reply"),"reject")
        rejected_history=self.wait_item(a,sid,"i081",settlement_deadline); self.assertEqual(rejected_history.get("lastExecution",{}).get("status"),"interrupted")
        self.assertEqual(len(p.responses),1)
        h=self.history(a,sid,settlement_deadline); self.assertTrue(h["ok"])
        error=[m for m in h["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c081"]
        self.assertEqual(len(error),1); self.assertEqual(error[0].get("content"),json.dumps({"error":{"type":"aborted","message":"The user declined this tool call"},"content":[]},separators=(",",":")))
        feedback=self.run_call(a,sid,"i082",R,"reject","Use a narrower search")
        corrected=[e["frame"] for e in a.events if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")=="c082"]
        self.assertEqual(len(corrected),1); self.assertEqual(corrected[0].get("output"),{"type":"error","code":"PERMISSION_CORRECTED","message":"Unable to grep for needle"})
        rows=[m for m in feedback["history"]["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c082"]
        self.assertEqual(len(rows),1); self.assertEqual(rows[0].get("content"),json.dumps({"error":{"type":"tool.execution","message":"Unable to grep for needle"},"content":[]},separators=(",",":")))
        admission=a.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i083",text="fresh marker i083",resume=True); self.assertTrue(admission["ok"]); fresh_deadline=time.monotonic()+15; self.wait_provider(p,4,fresh_deadline); self.assert_newest_user(p,"fresh marker i083"); self.assertEqual(p.response_items[-1],"i083"); self.assertEqual(len(p.bodies),4); self.assertEqual(len(p.responses),4)
        self.assertEqual(p.responses[-1].get("text"),"NEXT_DONE")
        final=self.wait_item(a,sid,"i083",fresh_deadline); self.assertEqual(final.get("lastExecution",{}).get("status"),"completed")
        for call_id,payload in (("c081",{"error":{"type":"aborted","message":"The user declined this tool call"},"content":[]}),("c082",{"error":{"type":"tool.execution","message":"Unable to grep for needle"},"content":[]})):
            retained=[m for m in final["messages"] if m.get("role")=="tool" and m.get("tool_call_id")==call_id]
            self.assertEqual(len(retained),1); self.assertEqual(retained[0].get("content"),json.dumps(payload,separators=(",",":")))
        self.assertEqual(a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f08")["result"],[])
    def wait_permission(self, agent, sid, deadline=None):
        if deadline is None: deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            rows=self.permissions(agent,sid,min(deadline,time.monotonic()+2))
            self.assertTrue(rows["ok"],rows)
            if rows["result"]: return rows["result"][0]
            time.sleep(.03)
        self.fail("permission request did not arrive")
    def wait_item(self, agent, sid, item, deadline):
        while time.monotonic()<deadline:
            h=self.history(agent,sid,deadline); self.assertTrue(h["ok"],h)
            last=h["result"].get("lastExecution",{})
            if last.get("itemID")==item and last.get("status") in ("completed","failed","interrupted"): return h["result"]
            time.sleep(.03)
        self.fail("item did not settle")
    def test_09_search_errors_after_approval(self):
        bad=[{"name":"glob","arguments":{"pattern":"*","path":"missing"}},{"name":"glob","arguments":{"pattern":"*","path":"cases/a.txt"}},{"name":"grep","arguments":{"pattern":"[","path":"cases/a.txt","literal":False}},{"name":"grep","arguments":{"pattern":"needle","limit":0}}]; steps=[]
        for i,t in enumerate(bad): steps.extend([{"tool":t,"id":"c09"+str(i)},{"text":"SEARCH_DONE"}])
        a,p,sid,_=self.make_agent("f09",steps,ASK)
        expected=[("NOT_FOUND","Search path does not exist: missing"),("NOT_DIRECTORY","Search path is not a directory: cases/a.txt"),("INVALID_PATTERN","Invalid regex pattern:"),("INVALID_ARGUMENTS","Invalid search arguments")]
        for i,t in enumerate(bad):
            result=self.run_call(a,sid,"i09"+str(i),t)
            event=[e["frame"] for e in a.events if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")=="c09"+str(i)]
            self.assertEqual(len(event),1)
            self.assertEqual(event[0].get("output",{}).get("type"),"error")
            self.assertEqual(event[0].get("output",{}).get("code"),expected[i][0])
            self.assertTrue(event[0].get("output",{}).get("message","").startswith(expected[i][1]))
            self.assertTrue(event[0].get("isError"))
            self.assertEqual(result["request"] is not None,i<3)
            row=[m for m in result["history"]["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c09"+str(i)]
            self.assertEqual(len(row),1)
            self.assertEqual(row[0].get("content"),json.dumps({"error":{"type":"tool.execution","message":event[0]["output"]["message"]},"content":[]},separators=(",",":")))
            if i==3:self.assertEqual(event[0]["output"]["message"],expected[i][1])
    def test_10_interrupt_pending_then_grep(self):
        a,p,sid,_=self.make_agent("f10",[{"tool":G,"id":"c101"},{"tool":R,"id":"c102"},{"text":"SEARCH_DONE"}],ASK); admission=a.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i101",text="interrupt marker i101",resume=True); self.assertTrue(admission["ok"]); deadline=time.monotonic()+15; req=None
        while time.monotonic()<deadline:
            rows=self.permissions(a,sid,min(deadline,time.monotonic()+2)); self.assertTrue(rows["ok"])
            if rows["result"]: req=rows["result"][0]; break
            time.sleep(.03)
        self.assertIsNotNone(req); self.assert_permission_request(req,a.events,G,sid,"c101")
        pending=a.send("session.history",_deadline=deadline,sessionID=sid); self.assertTrue(pending["ok"]); self.assertFalse(any(m.get("role")=="tool" and m.get("tool_call_id")=="c101" for m in pending["result"]["messages"]))
        out=a.send("session.interrupt",_deadline=time.monotonic()+15,sessionID=sid,awaitSettlement=True); self.assertTrue(out["ok"]); self.assertTrue(out["result"].get("interrupted")); stale=a.send("session.permission.reply",_deadline=time.monotonic()+2,sessionID=sid,requestID=req["id"],decision="once"); self.assertFalse(stale["ok"]); self.assertEqual(stale["error"].get("code"),"PERMISSION_NOT_FOUND")
        interrupted_history=self.history(a,sid,time.monotonic()+15); self.assertTrue(interrupted_history["ok"]); self.assertEqual(interrupted_history["result"].get("lastExecution",{}).get("itemID"),"i101"); self.assertEqual(interrupted_history["result"].get("lastExecution",{}).get("status"),"interrupted")
        self.assertEqual(len(p.responses),1)
        fresh=self.run_call(a,sid,"i102",R); self.assertIsNotNone(fresh["request"])
        final=fresh["history"]
        interrupted=[m for m in final["result"]["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c101"]
        self.assertEqual(len(interrupted),1); self.assertEqual(interrupted[0].get("content"),json.dumps({"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]},separators=(",",":")))
        self.assertEqual(a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f10")["result"],[])
        self.verify_tool(fresh["history"]["result"],"c102",R_OUT,{"matches":1,"truncated":False},content=f"Found 1 matches\n{self.project}/cases/a.txt:\n  Line 1: needle\n")
    def test_11_close_waiting_and_restart(self):
        db=self.fresh_database(self.artifacts/"f11.sqlite"); cfg=self.artifacts/"f11.permission.json"; cfg.write_text(json.dumps({"projectID":"f11","agentRules":ASK})); p=self.create_provider([{"tool":R,"id":"c111"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i112"}]); command=self.command(db,p,cfg); a=Agent(command,self.artifacts,"f11"); self.register(a,p,db); a.start(); self.assertTrue(self.create_session(a,"s_f11")["ok"]); self.assertTrue(a.send("session.prompt",_deadline=time.monotonic()+15,sessionID="s_f11",itemID="i111",text="close marker i111",resume=True)["ok"]); deadline=time.monotonic()+15
        q=self.wait_permission(a,"s_f11",deadline); self.assert_permission_request(q,a.events,R,"s_f11","c111")
        self.wait_provider(p,1,deadline); self.assert_newest_user(p,"close marker i111")
        pending=self.history(a,"s_f11",deadline); self.assertTrue(pending["ok"])
        self.assertFalse(any(m.get("role")=="tool" and m.get("tool_call_id")=="c111" for m in pending["result"]["messages"]))
        self.assertEqual(len(p.responses),1)
        self.assertEqual(a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f11")["result"],[])
        closed=self.attempt_agent_close(a); self.assert_close(closed)
        a2=Agent(command,self.artifacts,"f11-restart"); self.register(a2,p,db); a2.start()
        self.assertEqual(a2.send("permission.request.list",_deadline=time.monotonic()+2)["result"],[]); self.assertEqual(a2.send("permission.saved.list",_deadline=time.monotonic()+2,projectID="f11")["result"],[])
        idle_started=time.monotonic(); idle_reply=a2.send("session.awaitIdle",_deadline=idle_started+15,sessionID="s_f11")
        self.manifest["actual"].append({"flow":11,"awaitIdle_reply":idle_reply})
        self.manifest["timings"].append({"at":time.time(),"flow":11,"operation":"session.awaitIdle","started":idle_started,"deadline":idle_started+15,"reply":idle_reply})
        self.save()
        self.assertTrue(idle_reply["ok"]); self.assertIsNone(idle_reply["result"])
        provider_start=len(p.response_items); admission=a2.send("session.prompt",_deadline=time.monotonic()+15,sessionID="s_f11",itemID="i112",text="fresh marker i112",resume=True); self.assertTrue(admission["ok"]); fresh_deadline=time.monotonic()+15; fresh_index=self.wait_provider_item(p,"i112",provider_start,fresh_deadline); self.assert_newest_user(p,"fresh marker i112",fresh_index)
        self.assertEqual(p.responses[fresh_index].get("text"),"NEXT_DONE"); self.assertEqual(p.response_items[fresh_index],"i112")
        self.assertEqual(p.response_items[0],"i111"); self.assertEqual(p.responses[0].get("id"),"c111")
        recovery=p.responses[1:fresh_index]; self.assertLessEqual(len(recovery),1)
        for item,response in zip(p.response_items[1:fresh_index],recovery): self.assertEqual((item,response.get("text")),("i111","SEARCH_DONE"))
        restarted=self.wait_item(a2,"s_f11","i112",fresh_deadline); self.assertEqual(restarted.get("lastExecution",{}).get("status"),"completed")
    def test_12_external_directory_guards(self):
        tools=[{"name":"glob","arguments":{"pattern":"*","path":str(self.project.parent/"external")}}, {"name":"grep","arguments":{"pattern":"OUTSIDE_SENTINEL","path":"outside-link/outside.txt","literal":True}}]
        for i,t in enumerate(tools):
            name="f12"+str(i); config=self.artifacts/(name+".permission.json"); config.write_text(json.dumps({"projectID":name,"agentRules":ASK})); p=self.create_provider([{"tool":t,"id":"c12"+str(i)},{"text":"SEARCH_DONE"}]); db=self.fresh_database(self.artifacts/(name+".sqlite")); a=Agent(self.command(db,p,config),self.artifacts,name); self.register(a,p,db); a.start(); sid="s_"+name; self.assertTrue(self.create_session(a,sid)["ok"])
            start=len(a.events); admission=a.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i12"+str(i),text="external guard i12"+str(i),resume=True); self.assertTrue(admission["ok"]); event_deadline=time.monotonic()+15; self.wait_provider(p,1,event_deadline); self.assert_newest_user(p,"external guard i12"+str(i)); event=None
            while time.monotonic()<event_deadline:
                matches=[e["frame"] for e in a.events[start:] if e["frame"].get("event")=="tool.completed" and e["frame"].get("callID")=="c12"+str(i)]
                event=matches[0] if matches else None
                self.record_poll("external-guard-event",{"callID":"c12"+str(i),"event":event,"window":list(a.events)})
                if event:break
                time.sleep(.02)
            self.assertIsNotNone(event); self.assertEqual(len(matches),1); expected={"type":"error","code":"EXTERNAL_DIRECTORY_UNSUPPORTED","message":"External-directory search is not supported by this permission profile"}; self.assertEqual(event.get("output"),expected); self.assertTrue(event.get("isError")); self.assertEqual(event.get("sessionID"),sid); self.assertEqual(event.get("itemID"),"i12"+str(i))
            self.assertFalse(a.send("session.permission.list",_deadline=time.monotonic()+2,sessionID=sid)["result"])
            hist=self.wait_item(a,sid,"i12"+str(i),event_deadline); self.assertEqual(hist.get("lastExecution",{}).get("status"),"completed"); row=[m for m in hist["messages"] if m.get("role")=="tool" and m.get("tool_call_id")=="c12"+str(i)]; self.assertEqual(len(row),1); self.assertEqual(row[0].get("output"),expected); self.assertEqual(row[0].get("content"),json.dumps({"error":{"type":"tool.execution","message":expected["message"]},"content":[]},separators=(",",":"))); self.assertNotIn("OUTSIDE_SENTINEL\n",str(row[0].get("content")))
            for field in ("content","output","metadata","isError"): self.assertEqual(event.get(field),row[0].get(field))
            self.assertEqual(len(p.bodies),2); self.assertEqual(p.response_items,["i12"+str(i),"i12"+str(i)]); self.assertEqual(p.responses[1].get("text"),"SEARCH_DONE")
            provider_rows=[message for message in p.bodies[1].get("messages",[]) if message.get("role")=="tool" and message.get("tool_call_id")=="c12"+str(i)]
            self.assertEqual(len(provider_rows),1); self.assertEqual(provider_rows[0].get("content"),row[0].get("content"))
            self.assertEqual(a.send("permission.saved.list",_deadline=time.monotonic()+2,projectID=name)["result"],[])
    def test_13_external_directory_glob_denied(self):
        name="f13"; external=(self.project.parent/"external").resolve(); call={"name":"glob","arguments":{"pattern":"*","path":str(external)}}
        config=self.artifacts/(name+".permission.json"); config.write_text(json.dumps({"projectID":name,"agentRules":[{"action":"glob","resource":"*","effect":"allow"},{"action":"external_directory","resource":str(external)+"/*","effect":"deny"}]}))
        provider=self.create_provider([{"tool":call,"id":"c130"},{"text":"SEARCH_DONE"},{"text":"NEXT_DONE","itemID":"i131"}]); db=self.fresh_database(self.artifacts/(name+".sqlite")); agent=Agent(self.command(db,provider,config),self.artifacts,name); self.register(agent,provider,db); agent.start(); sid="s_"+name; self.assertTrue(self.create_session(agent,sid)["ok"])
        start=len(agent.events); admission=agent.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i130",text="external denial marker i130",resume=True); deadline=time.monotonic()+15
        self.assertTrue(admission["ok"],admission); self.wait_provider(provider,1,deadline); self.assert_newest_user(provider,"external denial marker i130")
        rows={"result":[]}
        while time.monotonic()<deadline:
            rows=self.permissions(agent,sid,min(deadline,time.monotonic()+2)); self.assertTrue(rows["ok"],rows)
            if rows["result"]: break
            history=self.history(agent,sid,deadline); self.assertTrue(history["ok"],history)
            last=history["result"].get("lastExecution",{})
            if last.get("itemID")=="i130" and last.get("status") in ("completed","failed","interrupted"): break
            time.sleep(.03)
        event_rows=[entry["frame"] for entry in agent.events[start:] if entry["frame"].get("event")=="tool.completed" and entry["frame"].get("callID")=="c130"]
        history=self.history(agent,sid,deadline); provider_window=list(provider.bodies)
        advertised=[tool.get("function",{}).get("name") for tool in provider_window[0].get("tools",[])]
        permission_asks=[entry["frame"] for entry in agent.events[start:] if entry["frame"].get("event")=="permission.asked" and entry["frame"].get("sessionID")==sid]
        observation={"flow":13,"call":call,"permissions":rows["result"],"events":list(agent.events[start:]),"permission_asks":permission_asks,"completion":event_rows,"history":history,"advertised_tools":advertised,"provider_bodies":provider_window,"provider_responses":list(provider.responses),"provider_response_items":list(provider.response_items)}
        self.manifest["actual"].append(observation); self.manifest["provider_windows"].append(provider_window); self.save()
        self.assertIn("glob",advertised); self.assertFalse(rows["result"]); self.assertFalse(permission_asks); self.assertTrue(history["ok"],history); self.assertEqual(len(event_rows),1)
        expected_output={"type":"error","code":"PERMISSION_DENIED","message":"Permission denied: external_directory"}
        event=event_rows[0]; self.assertEqual(event.get("output"),expected_output); self.assertTrue(event.get("isError")); self.assertEqual(event.get("callID"),"c130"); self.assertEqual(event.get("sessionID"),sid); self.assertEqual(event.get("itemID"),"i130")
        content=json.dumps({"error":{"type":"permission.rejected","message":"Permission denied: external_directory"},"content":[]},separators=(",",":"))
        final=self.wait_item(agent,sid,"i130",deadline); self.assertEqual(final.get("lastExecution",{}).get("status"),"completed")
        tool_rows=[message for message in final["messages"] if message.get("role")=="tool" and message.get("tool_call_id")=="c130"]
        self.assertEqual(len(tool_rows),1); row=tool_rows[0]; self.assertEqual(row.get("content"),content); self.assertEqual(row.get("output"),expected_output); self.assertTrue(row.get("isError"))
        for field in ("content","output","metadata","isError"): self.assertEqual(event.get(field),row.get(field))
        self.assertEqual(len(provider.bodies),2); self.assertEqual(provider.response_items,["i130","i130"]); self.assertEqual(provider.responses[1].get("text"),"SEARCH_DONE")
        model_tool_rows=[message for message in provider.bodies[1].get("messages",[]) if message.get("role")=="tool" and message.get("tool_call_id")=="c130"]
        self.assertEqual(len(model_tool_rows),1); self.assertEqual(model_tool_rows[0].get("content"),content)
        for body in provider.bodies:
            self.assertNotIn("outside.txt",json.dumps(body)); self.assertNotIn("OUTSIDE_SENTINEL",json.dumps(body))
        fresh=agent.send("session.prompt",_deadline=time.monotonic()+15,sessionID=sid,itemID="i131",text="fresh marker i131",resume=True); self.manifest["actual"].append({"flow":13,"fresh_admission":fresh}); self.save(); self.assertTrue(fresh["ok"],fresh)
        fresh_deadline=time.monotonic()+15; self.wait_provider_item(provider,"i131",2,fresh_deadline); fresh_history=self.wait_item(agent,sid,"i131",fresh_deadline)
        self.manifest["actual"].append({"flow":13,"fresh_response":provider.responses[-1],"fresh_item":provider.response_items[-1],"fresh_history":fresh_history,"provider_bodies":list(provider.bodies)}); self.save()
        self.assertEqual(provider.responses[-1].get("text"),"NEXT_DONE"); self.assertEqual(provider.response_items[-1],"i131"); self.assert_newest_user(provider,"fresh marker i131",-1)
        self.assertEqual(fresh_history.get("lastExecution",{}).get("status"),"completed")
        self.assertEqual(len(provider.bodies),3); self.assertEqual(provider.response_items,["i130","i130","i131"])
        messages=fresh_history["messages"]
        user_i130=[i for i,message in enumerate(messages) if message.get("role")=="user" and "external denial marker i130" in json.dumps(message.get("content"))]
        user_i131=[i for i,message in enumerate(messages) if message.get("role")=="user" and "fresh marker i131" in json.dumps(message.get("content"))]
        self.assertEqual(len(user_i130),1); self.assertEqual(len(user_i131),1); self.assertLess(user_i130[0],user_i131[0])
        assistant_i130=[i for i in range(user_i130[0]+1,user_i131[0]) if messages[i].get("role")=="assistant" and "SEARCH_DONE" in json.dumps(messages[i].get("content"))]
        assistant_i131=[i for i in range(user_i131[0]+1,len(messages)) if messages[i].get("role")=="assistant" and "NEXT_DONE" in json.dumps(messages[i].get("content"))]
        tool_i130=[i for i,message in enumerate(messages) if message.get("role")=="tool" and message.get("tool_call_id")=="c130"]
        self.assertEqual(len(tool_i130),1); self.assertEqual(len(assistant_i130),1); self.assertEqual(len(assistant_i131),1)
        self.assertLess(tool_i130[0],assistant_i130[0]); self.assertLess(user_i131[0],assistant_i131[0])
        for body in provider.bodies:
            self.assertNotIn("outside.txt",json.dumps(body)); self.assertNotIn("OUTSIDE_SENTINEL",json.dumps(body))
        self.assertEqual(self.fixture_snapshot(),self.manifest["fixtures"]["before"])
        self.assertEqual(agent.send("permission.saved.list",_deadline=time.monotonic()+2,projectID=name)["result"],[])
        closed=self.attempt_agent_close(agent); self.assert_close(closed); self.assertIsNone(closed.get("reply",{}).get("result"))
    def assert_close(self,result):
        self.assertTrue(result.get("reply",{}).get("ok"),result); self.assertEqual(result.get("exit"),0,result); self.assertLessEqual(result.get("elapsed",99),10,result); self.assertIsNone(result.get("fallback"),result); self.assertEqual(result.get("errors"),[],result)
        for key in ("reaped","readerStopped","stdinClosed","stdoutClosed"): self.assertTrue(result.get(key),result)
    @classmethod
    def tearDownClass(cls):
        after=cls.fixture_snapshot(); cls.manifest["fixtures"]["after"]=after
        cls.manifest["fixtures"]["unchanged"]=after==cls.manifest["fixtures"]["before"]
        cls.save()
    def test_source_is_valid_python(self): ast.parse(pathlib.Path(__file__).read_text())
    def test_00_owned_fixture_contract(self):
        snapshot=self.manifest["fixtures"]["before"]
        self.assertEqual(snapshot[str(self.project.relative_to(self.project.parent))+"/cases/a.txt"],{"type":"file","bytes_hex":b"needle\n".hex()})
        self.assertEqual(snapshot[str(self.project.relative_to(self.project.parent))+"/cases/b.bin"],{"type":"file","bytes_hex":b"other\n".hex()})
        outside=self.project.parent/"external"
        self.assertEqual(snapshot["external/outside.txt"],{"type":"file","bytes_hex":b"OUTSIDE_SENTINEL\n".hex()})
        self.assertEqual((self.project/"outside-link").resolve(),outside.resolve())
    def test_99_owned_fixtures_unchanged(self):
        self.assertEqual(self.fixture_snapshot(),self.manifest["fixtures"]["before"])

if __name__ == "__main__": unittest.main()
