"""One isolated OpenCode 2.3.2 Chat request, to resolve the changed producer order."""
import base64
import datetime
import gzip
import hashlib
import http.server
import json
import re
import secrets
import select
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

binding = json.loads(Path("specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json").read_bytes())
binary = Path(binding["binary"]["path"]).resolve()
with binary.open("rb") as file:
    assert hashlib.file_digest(file,"sha256").hexdigest() == binding["binary"]["sha256"]
records = []
arrived = threading.Event()
marker = "ASSEMBLY-DISCOVERY-A"
prompt = "Selected primary assembly witness 4-004"

class Model(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = data.get("messages", [])
        users=[m for m in messages if m.get("role")=="user"]
        if users and "EPOCH-TEST-" in str(users[-1].get("content")):
            records.append((self.path, data))
        chunks = [
            {"choices":[{"index":0,"delta":{"role":"assistant","content":"Assembly received."},"finish_reason":None}]},
            {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":7,"completion_tokens":3,"total_tokens":10}},
        ]
        output = ("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.send_header("Content-Length",str(len(output)))
        self.end_headers()
        self.wfile.write(output)

with tempfile.TemporaryDirectory(prefix="m3-assembly-original-") as directory, http.server.ThreadingHTTPServer(("127.0.0.1",0), Model) as model:
    root = Path(directory)
    project = root/"project"
    project.mkdir()
    home = root/"home"
    home.mkdir()
    tmp = root/"tmp"
    tmp.mkdir()
    subprocess.run(["git","init","-q",project],check=True)
    (project/"AGENTS.md").write_text(marker+"\n")
    package = "@opencode/ai/providers/openai-compatible"
    profile = {"update":"disable","model":"test/test-model","providers":{"test":{"name":"Local","package":package,
        "settings":{"apiKey":"fixture","baseURL":f"http://127.0.0.1:{model.server_port}/v1"},
        "models":{"test-model":{"name":"Local","capabilities":{"tools":True,"input":["text"],"output":["text"]},"limit":{"context":100000,"output":3000}}}}}}
    (project/"opencode.json").write_text(json.dumps(profile))
    password = secrets.token_hex(20)
    auth = "Basic "+base64.b64encode(("opencode:"+password).encode()).decode()
    env = dict(HOME=str(home),TMPDIR=str(tmp),LANG="C.UTF-8",PATH="/usr/bin:/bin",OPENCODE_PASSWORD=password,
               OPENCODE_DISABLE_MODELS_FETCH="1",OPENCODE_DISABLE_AUTOUPDATE="1")
    env.update({k:str(home/k) for k in ("XDG_DATA_HOME","XDG_CONFIG_HOME","XDG_STATE_HOME","XDG_CACHE_HOME")})
    thread = threading.Thread(target=model.serve_forever,daemon=True)
    thread.start()
    with tempfile.TemporaryFile() as logs:
        proc = subprocess.Popen([binary,"serve","--hostname","127.0.0.1","--port","0"],cwd=project,env=env,stdout=subprocess.PIPE,stderr=logs)
        try:
            until = time.monotonic()+35
            base = None
            while time.monotonic()<until and proc.poll() is None:
                if select.select([proc.stdout],[],[],1)[0]:
                    m = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)",proc.stdout.readline())
                    if m:
                        base = m.group(1).decode()
                        break
                logs.seek(0)
                m = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)",logs.read())
                if m:
                    base=m.group(1).decode()
                    break
            assert base, "Original server readiness"
            def call(path, body=None, method=None):
                req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),method=method,
                    headers={"Authorization":auth,"Accept":"application/json","Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=25) as response:
                    raw=response.read()
                    return response.status,json.loads(raw) if raw else None
            _,info=call("/api/info")
            assert info["version"]=="2.3.2"
            observed=dict(version=info["version"],binary_sha256=binding["binary"]["sha256"],source=binding["sourceRevision"],cases={})
            for label, tail in ((("fork","C"),) if "fork" in __import__("sys").argv[1:] else (("change","C"), ("steady","B"))):
                _,session=call("/api/session",{"title":"Instruction epoch "+label,"location":{"directory":str(project)}})
                sid=session["data"]["id"];basepath="/api/session/"+sid
                def entry(value):
                    status,_=call("/api/experimental/session/"+sid+"/instructions/entries/epoch",{"value":value},"PUT")
                    assert status==204
                def send_prompt(name):
                    msg="EPOCH-TEST-"+label+"-"+name
                    _,item=call(basepath+"/prompt",{"text":msg})
                    mid=item["data"]["id"]
                    deadline=time.monotonic()+35
                    while time.monotonic()<deadline:
                        payload=next((d for _,d in reversed(records) if msg in str([m for m in d["messages"] if m.get("role")=="user"][-1].get("content"))),None)
                        _,status=call(basepath)
                        times=status["data"]["time"]
                        if payload and times.get("idle") and times["idle"]>=times.get("busy",times["idle"]) and status["data"].get("outcome")=="succeeded":return mid,payload
                        time.sleep(.15)
                    raise RuntimeError("prompt not settled "+name)
                entry("EPOCH-VALUE-A");send_prompt("First")
                entry("EPOCH-VALUE-B");second,_=send_prompt("Second")
                if label=="fork":
                    entry("EPOCH-VALUE-C");send_prompt("Third")
                    forked,child=call(basepath+"/fork",{"before":second});assert forked==200
                    parent=sid;sid=child["data"]["id"];assert sid!=parent;basepath="/api/session/"+sid
                    _,payload=send_prompt("Child")
                    _,ctx=call(basepath+"/context")
                    msgs=payload["messages"];wire=[{"role":m.get("role"),"markers":re.findall(r"EPOCH-(?:VALUE-[ABC]|TEST-fork-[A-Za-z]+)",str(m.get("content")))} for m in msgs]
                    packed=json.dumps({"messages":msgs,"context":ctx["data"]},ensure_ascii=False,separators=(",",":")).encode()
                    archive=Path(__file__).with_name("original-fork.json.gz");archive.write_bytes(gzip.compress(packed,mtime=0))
                    observed["cases"]["fork"]=dict(wire=wire,fork_http=forked,distinct_child=sid!=parent,archive=archive.name,sha256=hashlib.sha256(packed).hexdigest())
                    assert "EPOCH-VALUE-C" in wire[0]["markers"]
                    continue
                boundary,_=send_prompt("Third")
                entry("EPOCH-VALUE-"+tail);send_prompt("Fourth")
                staged,body=call(basepath+"/revert/stage",{"messageID":boundary,"files":False})
                assert staged==200 and boundary in str(body)
                committed,_=call(basepath+"/revert/commit",{}, "POST")
                assert committed in (200,204)
                _,payload=send_prompt("After")
                systems=[str(m["content"]) for m in payload["messages"] if m.get("role") in ("system","developer")]
                found=[[tag for tag in ("EPOCH-VALUE-A","EPOCH-VALUE-B","EPOCH-VALUE-C") if tag in text] for text in systems]
                users=[str(m.get("content")) for m in payload["messages"] if m.get("role")=="user"]
                _,context=call(basepath+"/context")
                msgs=payload["messages"]
                wire=[{"role":m.get("role"), "markers":re.findall(r"EPOCH-(?:VALUE-[ABC]|TEST-(?:steady|change)-[A-Za-z]+)", str(m.get("content")))} for m in msgs]
                selected_context=[item for item in context.get("data",[]) if "EPOCH-" in json.dumps(item)]
                packed=json.dumps({"messages":msgs,"context":context["data"]},ensure_ascii=False,separators=(",",":")).encode()
                archive=Path(__file__).with_name("original-"+label+".json.gz")
                archive.write_bytes(gzip.compress(packed,mtime=0))
                observed["cases"][label]=dict(baseline=found[0],wire=wire,stage_http=staged,commit_http=committed,
                    public_context_records=len(selected_context),archive=archive.name,sha256=hashlib.sha256(packed).hexdigest())
                assert found[0]==["EPOCH-VALUE-"+("C" if label=="change" else "A")],(label,found)
                assert not any("-Third" in str(m.get("content")) or "-Fourth" in str(m.get("content")) for m in msgs),wire
        finally:
            proc.terminate()
            try: proc.wait(timeout=12)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
            proc.stdout.close()
            model.shutdown()
            thread.join(3)
assert not root.exists() and proc.poll() is not None and not thread.is_alive()
observed.update(temporary_profile_removed=True, original_reaped=True, provider_stopped=True)
print(json.dumps(observed,ensure_ascii=False,indent=2))
