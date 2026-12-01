"""Observe managed 2.3.2 recovery after SIGKILL during an owned, finite echo callback."""
import base64
from contextlib import contextmanager
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parent
BINDING = json.loads((OUT.parent / "rust-epic1-v232-reference/fork-linux-arm64-verified.json").read_bytes())
BINARY = Path(BINDING["binary"]["path"]).resolve()
PROMPT = "Run the fixed safe echo witness."
TOKEN = "fixed-safe-echo"
RESULT = TOKEN + "-returned"
CALL = "call_original_held_echo"

def wait(check, label, seconds=38):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(.1)
    raise RuntimeError(label)

@contextmanager
def managed(project, env, log):
    with log.open("wb") as stream:
        process = subprocess.Popen([BINARY, "serve", "--service", "--hostname", "127.0.0.1", "--port", "0"],
                                   cwd=project, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            def ready():
                if process.poll() is not None:
                    raise RuntimeError("Managed release exited before readiness: "+str(process.returncode))
                return re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", log.read_bytes())
            yield process, wait(ready, "Managed service readiness")[1].decode()
        finally:
            if process.poll() is None:
                assert os.getpgid(process.pid) == process.pid
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(5)

def capture():
    with BINARY.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == BINDING["binary"]["sha256"]
    requests = []
    recovered = threading.Event()
    release_reply = threading.Event()
    restarting = False

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            primary = any(m.get("role") == "user" and PROMPT in str(m.get("content")) for m in data.get("messages", []))
            tools = [t.get("function", {}).get("name") for t in data.get("tools", [])]
            if primary:
                requests.append(dict(restart=restarting, payload=data, path=self.path))
            if primary and not restarting and "echo" in tools:
                delta = {"role":"assistant", "tool_calls":[{"index":0,"id":CALL,"type":"function",
                         "function":{"name":"echo","arguments":json.dumps({"text":TOKEN})}}]}
                finish = "tool_calls"
            else:
                if primary and restarting:
                    recovered.set()
                    release_reply.wait(25)
                delta, finish = {"role":"assistant","content":"Recovered safely."}, "stop"
            chunks = [{"choices":[{"index":0,"delta":delta,"finish_reason":None}]},
                      {"choices":[{"index":0,"delta":{},"finish_reason":finish}],
                       "usage":{"prompt_tokens":8,"completion_tokens":3,"total_tokens":11}}]
            output = ("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(output)))
            self.end_headers()
            self.wfile.write(output)

    with tempfile.TemporaryDirectory(prefix="m3-owned-echo-") as directory, ThreadingHTTPServer(("127.0.0.1",0), Model) as model:
        root=Path(directory)
        project,home,tmp,gate=[root / v for v in ("project","home","temp","gate")]
        for item in (project,home,tmp,gate): item.mkdir()
        subprocess.run(["git","init","-q",project],check=True)
        plugin=project/".opencode/plugins/held.ts"
        plugin.parent.mkdir(parents=True)
        plugin.write_text((OUT/"held.ts.in").read_text().replace("GATE_PATH",json.dumps(str(gate))))
        profile={"update":"disable","model":"test/test-model","providers":{"test":{"name":"Local",
                 "package":"@opencode/ai/providers/openai-compatible","settings":{"apiKey":"fixture","baseURL":f"http://127.0.0.1:{model.server_port}/v1"},
                 "models":{"test-model":{"name":"Local","capabilities":{"tools":True,"input":["text"],"output":["text"]},"limit":{"context":100000,"output":3000}}}}}}
        (project/"opencode.json").write_text(json.dumps(profile))
        env=dict(HOME=str(home),TMPDIR=str(tmp),PATH="/usr/bin:/bin",LANG="C.UTF-8",OPENCODE_DISABLE_MODELS_FETCH="1",OPENCODE_DISABLE_AUTOUPDATE="1")
        for key in ("XDG_CONFIG_HOME","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_DATA_HOME"):
            env[key]=str(home/key)
        def api(base,path,body=None):
            configs=Path(env["XDG_CONFIG_HOME"]).rglob("service*.json")
            password=next(json.loads(p.read_bytes())["password"] for p in configs if "password" in json.loads(p.read_bytes()))
            req=Request(base+path,data=None if body is None else json.dumps(body).encode(),
                        headers={"Authorization":"Basic "+base64.b64encode(("opencode:"+password).encode()).decode(),"Content-Type":"application/json"})
            with urlopen(req,timeout=12) as res: return json.load(res)
        def samples():
            p=gate/"callback.jsonl"
            return [json.loads(s) for s in p.read_text().splitlines() if s.endswith("}")] if p.exists() else []
        thread=threading.Thread(target=model.serve_forever,daemon=True)
        thread.start()
        try:
            with managed(project,env,root/"first.log") as (first,base):
                assert api(base,"/api/info")["version"]=="2.3.2"
                session=api(base,"/api/session",{"title":"Held echo","location":{"directory":str(project)}})["data"]
                prefix="/api/session/"+session["id"]
                def active():
                    plugins=api(base,"/api/plugin?"+urlencode({"location[directory]":str(project)}))["data"]
                    for p in plugins:
                        if p.get("state",{}).get("status")=="failed" and p.get("source",{}).get("type")=="local":
                            ref=p["state"].get("ref","")
                            for log in (home/"XDG_DATA_HOME").rglob("*"):
                                if log.is_file() and log.suffix in (".log",".jsonl"):
                                    for line in log.read_text(errors="replace").splitlines():
                                        if ref and ref in line: print(line[:2000])
                            raise RuntimeError(str(p["state"])[:900])
                    return any(p.get("id")=="fixture.held-echo" and p.get("state",{}).get("status")=="active" for p in plugins)
                wait(active,"Original local echo registration")
                admitted=api(base,prefix+"/prompt",{"id":"msg_fixed_safe_echo","text":PROMPT})["data"]
                wait(lambda:len([s for s in samples() if s["stage"]=="blocked"])>=2,"No two in-execute heartbeats. Offered tools: "+str(len(requests)))
                before=api(base,prefix+"/message")["data"]
                ticks=[s for s in samples() if s["stage"]=="blocked"][-2:]
                assert ticks[1]["count"]>ticks[0]["count"] and ticks[0]["invocation"]==ticks[1]["invocation"]
                assert all(s["stage"]!="return" for s in samples()) and not (gate/"release").exists()
                assert RESULT not in json.dumps(before) and os.getpgid(first.pid)==first.pid and os.getpgid(ticks[1]["pid"])==first.pid
                os.killpg(first.pid,signal.SIGKILL)
                assert first.wait(10)==-signal.SIGKILL
            restarting=True
            with managed(project,env,root/"reopened.log") as (second,base):
                assert first.pid!=second.pid and recovered.wait(38),"No first recovery request"
                during=api(base,prefix+"/message")["data"]
                release_reply.set()
                def finished():
                    rows=api(base,prefix+"/message")["data"]
                    return rows if "Recovered safely." in json.dumps(rows) else None
                after=wait(finished,"Recovery completion")
                assert not any(s["stage"]=="return" for s in samples()) and RESULT not in json.dumps(after)
                rec=[r for r in requests if r["restart"]][0]
                observation=dict(source=BINDING["sourceRevision"],version="2.3.2",binary_sha256=BINDING["binary"]["sha256"],
                  process_mode="serve --service",session=session["id"],admitted_id=admitted["id"],before=before,during=during,after=after,
                  heartbeats=ticks,owner=first.pid,reopened=second.pid,exit_status=first.returncode,no_return=True,request_path=rec["path"])
                raw=json.dumps(rec["payload"],ensure_ascii=False).encode()
                (OUT/"first-recovery-primary.json.gz").write_bytes(gzip.compress(raw,mtime=0))
                observation["primary_sha256"]=hashlib.sha256(raw).hexdigest()
        finally:
            release_reply.set()
            model.shutdown()
            thread.join(3)
    observation["profile_removed"]=not root.exists()
    return observation

if __name__=="__main__":
    result=capture()
    (OUT/"original.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print("PASS original managed safe-echo interruption")
