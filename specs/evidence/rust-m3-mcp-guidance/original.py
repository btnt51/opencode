"""Observe one 2.3.2 primary request with a connected Everything server and direct MCP tools."""
import base64
import os
import socket
from contextlib import ExitStack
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
marker = "REFERENCE-DISCOVERY"
prompt = "Selected direct MCP guidance witness"

class Model(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        messages = data.get("messages", [])
        if any(m.get("role") == "user" and prompt == m.get("content") for m in messages) or any(
            m.get("role") == "user" and prompt in str(m.get("content")) for m in messages
        ):
            records.append((self.path, data))
            arrived.set()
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

with ExitStack() as cleanup, tempfile.TemporaryDirectory(prefix="m3-mcp-original-") as directory, http.server.ThreadingHTTPServer(("127.0.0.1",0), Model) as model:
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
    node, everything = os.environ["OPENCODE_TEST_NODE24"], os.environ["OPENCODE_TEST_EVERYTHING_BIN"]
    with socket.socket() as available:
        available.bind(("127.0.0.1",0))
        port = available.getsockname()[1]
    server = subprocess.Popen([node, everything, "streamableHttp"], cwd=root,
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","HOST":"127.0.0.1","PORT":str(port)},
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def stop_server():
        server.terminate()
        try: server.wait(4)
        except subprocess.TimeoutExpired: server.kill(); server.wait(4)
    cleanup.callback(stop_server)
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=.2): break
        except ConnectionRefusedError: time.sleep(.1)
    else: raise RuntimeError("Everything startup")
    profile["mcp"]={"servers":{"echo":{"type":"remote","url":f"http://127.0.0.1:{port}/mcp","oauth":False,"codemode":False,"protocol":"legacy","timeout":{"startup":2000,"catalog":2000,"execution":2000}}}}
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
            _,session=call("/api/session",{"title":"Local MCP","location":{"directory":str(project)}})
            sid=session["data"]["id"]
            until=time.monotonic()+45
            while True:
                _,catalog=call("/api/mcp?"+urllib.parse.urlencode({"location[directory]":str(project)}))
                selected=next((v for v in catalog["data"] if v["name"]=="echo" and v["status"]["status"]=="connected"),None)
                if selected:
                    break
                assert time.monotonic()<until, "MCP registration: "+str(catalog)
                time.sleep(.15)
            started=datetime.datetime.now().astimezone()
            status,_=call("/api/session/"+sid+"/prompt",{"text":prompt})
            assert arrived.wait(45), "no primary request"
            assert len(records)==1 and status==200
            path,payload=records[0]
            ended=datetime.datetime.now().astimezone()
            captured=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
            capture_path=Path(__file__).with_name("original-primary.json.gz")
            capture_path.write_bytes(gzip.compress(captured,mtime=0))
            texts=[m["content"] for m in payload["messages"] if m.get("role") in ("system","developer")]
            text="\n".join(v if isinstance(v,str) else "\n".join(p.get("text","") for p in v) for v in texts)
            lines=text.splitlines()
            start=lines.index('<mcp_instructions>')
            end=lines.index('</mcp_instructions>',start)
            assert lines[start+1]=='  <server name="echo">' and lines[end-1]=='  </server>'
            assert all(line.startswith('    ') for line in lines[start+2:end-1])
            guidance="\n".join(line[4:] for line in lines[start+2:end-1])
            digest=hashlib.sha256(guidance.encode()).hexdigest()
            assert digest=="52577cc0e4c9a13bb437d0fb721bfab3acc065f2d981689c001e23418d6e7dd0",digest
            tool=next(t["function"] for t in payload["tools"] if t["function"]["name"]=="echo_echo")
            observed=dict(version=info["version"],binary_sha256=binding["binary"]["sha256"],source=binding["sourceRevision"],
                prompt_http=status,primary_requests=len(records),connected=selected,direct_tool=tool["name"],
                schema=tool.get("parameters"),instructions_sha256=digest,instructions_bytes=len(guidance.encode()),
                primary_sha256=hashlib.sha256(captured).hexdigest(),archive=capture_path.name)
        finally:
            proc.terminate()
            try: proc.wait(timeout=12)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
            proc.stdout.close()
            model.shutdown()
            thread.join(3)
assert not root.exists() and proc.poll() is not None and not thread.is_alive()
observed.update(temporary_profile_removed=True, original_reaped=True, provider_stopped=True,mcp_server_reaped=server.poll() is not None)
print(json.dumps(observed,ensure_ascii=False,indent=2))
