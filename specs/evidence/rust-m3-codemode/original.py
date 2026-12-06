"""Observe two model requests in a 2.3.2 Session with one permitted Code Mode echo tool."""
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
code = 'const a = await tools.echo.echo({message:"CODE-MODE-A"}); const b = await tools.echo.echo({message:"CODE-MODE-B"}); return [a, b];'
records = []
arrived = threading.Event()
marker = "REFERENCE-DISCOVERY"
prompt = "Selected Code Mode echo witness"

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
        if any(m.get("role")=="user" and prompt in str(m.get("content")) for m in messages) and len(records)==1:
            chunks = [{"choices":[{"index":0,"delta":{"role":"assistant","tool_calls":[{"index":0,"id":"call_codemode_013","type":"function","function":{"name":"execute","arguments":json.dumps({"code":code})}}]},"finish_reason":None}]},
                      {"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}]
        output = ("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.send_header("Content-Length",str(len(output)))
        self.end_headers()
        self.wfile.write(output)

with ExitStack() as cleanup, tempfile.TemporaryDirectory(prefix="m3-codemode-original-") as directory, http.server.ThreadingHTTPServer(("127.0.0.1",0), Model) as model:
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
    profile["mcp"]={"servers":{"echo":{"type":"remote","url":f"http://127.0.0.1:{port}/mcp","oauth":False,"codemode":True,"protocol":"legacy","timeout":{"startup":2000,"catalog":2000,"execution":2000}}}}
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
            _,session=call("/api/session",{"title":"Local Code Mode","permissions":[{"action":"*","resource":"*","effect":"deny"},{"action":"execute","resource":"*","effect":"allow"},{"action":"echo_echo","resource":"*","effect":"allow"}],"location":{"directory":str(project)}})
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
            deadline=time.monotonic()+35
            while len(records)<2 and time.monotonic()<deadline: time.sleep(.15)
            assert records and status==200
            path,payload=records[0]
            text="\n".join(str(m["content"]) for m in payload["messages"] if m.get("role") in ("system","developer"))
            tools=[t["function"] for t in payload.get("tools",[])]
            out=Path(__file__).parent
            primary=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
            (out/"original-primary.json.gz").write_bytes(gzip.compress(primary,mtime=0))
            results=[m for _,request in records[1:] for m in request["messages"] if m.get("tool_call_id")=="call_codemode_013"]
            observed=dict(version=info["version"],binary_sha256=binding["binary"]["sha256"],source=binding["sourceRevision"],
                prompt_http=status,primary_requests=len(records),connected=selected,wire_tools=[t["name"] for t in tools],
                execute_schema=next((t.get("parameters") for t in tools if t["name"]=="execute"),None),
                catalog_lines=[l for l in text.splitlines() if "tools.echo" in l or "Code Mode tools" in l],
                code=code,results=results,primary_sha256=hashlib.sha256(primary).hexdigest())
            observed.update(catalog=text[text.index("# Code Mode"):text.index("<mcp_instructions>")].rstrip(),
                mcp_advice='Use tools from this server through `execute` under `tools["echo"]`.',
                scenario={"server":"@modelcontextprotocol/server-everything@2.4.1","codemode":True,"denyAllExcept":["execute","echo_echo"],"backend":"openai-compatible Chat Completions","primary_model_tool_calls":1,"inner_echo_calls_from_code":2},
                archive="original-primary.json.gz")
            assert "execute" in observed["wire_tools"] and "echo_echo" not in observed["wire_tools"] and "tools.echo.echo" in text
            assert len(results)==1 and all("Echo: CODE-MODE-"+ch in str(results[0]) for ch in ("A","B")),results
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
