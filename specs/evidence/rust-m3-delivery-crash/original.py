"""Observe the released managed server across a delivered prompt before model output."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import signal
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parent
REFERENCE = runpy.run_path(str(OUT.parent / "rust-m3-crash-owned-work/original.py"))
TEXT = "Report the fixed local delivery receipt."
ANSWER = "Delivery recovered."
ITEM = "msg_native_delivery_cut"


def capture():
    binding = REFERENCE["BINDING"]
    with REFERENCE["BINARY"].open("rb") as binary:
        assert hashlib.file_digest(binary, "sha256").hexdigest() == binding["binary"]["sha256"]
    first_request = threading.Event()
    release_first = threading.Event()
    recovered_request = threading.Event()
    request_count = []
    response_bytes = []
    class Model(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            primary = any(m.get("role") == "user" and TEXT in str(m.get("content")) for m in data["messages"])
            if primary:
                request_count.append(self.path)
                if len(request_count) == 1:
                    first_request.set()
                    release_first.wait(60)
                    return
                recovered_request.set()
            chunks = [{"choices":[{"index":0,"delta":{"role":"assistant","content":ANSWER},"finish_reason":None}]},
                      {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":6,"completion_tokens":2,"total_tokens":8}}]
            raw = ("".join("data: "+json.dumps(c)+"\n\n" for c in chunks)+"data: [DONE]\n\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/event-stream")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            if primary:
                response_bytes.append(len(raw))

    with tempfile.TemporaryDirectory(prefix="m3-delivery-original-") as dirname, ThreadingHTTPServer(("127.0.0.1",0), Model) as model:
        root = Path(dirname)
        project,home,tmp = [root/name for name in ("project","home","temp")]
        for path in (project,home,tmp):
            path.mkdir()
        subprocess.run(["git","init","-q",project],check=True)
        profile = {"update":"disable","model":"test/test-model","providers":{"test":{"name":"Local",
                   "package":"@opencode/ai/providers/openai-compatible","settings":{"apiKey":"fixture","baseURL":f"http://127.0.0.1:{model.server_port}/v1"},
                   "models":{"test-model":{"name":"Local","capabilities":{"tools":False,"input":["text"],"output":["text"]},"limit":{"context":100000,"output":3000}}}}}}
        (project/"opencode.json").write_text(json.dumps(profile))
        env = dict(HOME=str(home),TMPDIR=str(tmp),PATH="/usr/bin:/bin",LANG="C.UTF-8",OPENCODE_DISABLE_MODELS_FETCH="1",OPENCODE_DISABLE_AUTOUPDATE="1")
        for key in ("XDG_CONFIG_HOME","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_DATA_HOME"):
            env[key] = str(home/key)

        def api(base,path,body=None):
            configs = Path(env["XDG_CONFIG_HOME"]).rglob("service*.json")
            password = next(v["password"] for p in configs if (v := json.loads(p.read_bytes())).get("password"))
            auth = base64.b64encode(("opencode:"+password).encode()).decode()
            req = Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={"Authorization":"Basic "+auth,"Content-Type":"application/json"})
            with urlopen(req, timeout=12) as res:
                return json.load(res)

        def users(base):
            rows = api(base,prefix+"/message")["data"]
            return [r for r in rows if r.get("type") == "user" and r.get("text") == TEXT]

        thread = threading.Thread(target=model.serve_forever,daemon=True)
        thread.start()
        managed = REFERENCE["managed"]
        try:
            with managed(project,env,root/"first.log") as (first,base):
                assert api(base,"/api/info")["version"] == "2.3.2"
                sid = api(base,"/api/session",{"title":"Delivery cut","location":{"directory":str(project)}})["data"]["id"]
                prefix = "/api/session/"+sid
                ack = api(base,prefix+"/prompt",{"id":ITEM,"text":TEXT,"metadata":{"case":"delivery"}})["data"]
                assert first_request.wait(38), "no primary model request"
                before = users(base)
                assert [u["id"] for u in before] == [ITEM] and before[0]["metadata"] == {"case":"delivery"}
                assert not api(base,prefix+"/inbox")["data"] and len(request_count)==1 and not response_bytes
                assert os.getpgid(first.pid) == first.pid
                os.killpg(first.pid,signal.SIGKILL)
                assert first.wait(10) == -signal.SIGKILL
            release_first.set()
            with managed(project,env,root/"second.log") as (second,base):
                assert recovered_request.wait(40), "no recovered primary request"
                def completed():
                    messages = api(base,prefix+"/message")["data"]
                    return ANSWER in json.dumps(messages) and sid not in api(base,"/api/session/active")["data"]
                REFERENCE["wait"](completed,"missing completed response")
                assert users(base)==before and api(base,prefix+"/inbox")["data"]==[]
                terminal_count=len(request_count)
            with managed(project,env,root/"terminal.log") as (third,base):
                assert users(base)==before and not api(base,prefix+"/inbox")["data"]
                time.sleep(1)
                assert sid not in api(base,"/api/session/active")["data"] and len(request_count)==terminal_count
            return dict(version="2.3.2",source=binding["sourceRevision"],binary_sha256=binding["binary"]["sha256"],
                        process_mode="serve --service",session=sid,item=ITEM,admitted=ack["time"],
                        user_before=before[0],user_preserved=True,inbox_empty=True,owner=first.pid,
                        exit_status=first.returncode,recovered_owner=second.pid,terminal_owner=third.pid,
                        primary_requests_before_kill=1,response_bytes_before_kill=0,
                        requests_through_recovery=terminal_count,requests_after_terminal_reopen=len(request_count))
        finally:
            release_first.set()
            model.shutdown()
            thread.join(3)

if __name__ == "__main__":
    result = capture()
    (OUT/"original.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print("PASS released managed delivery crash before first model output")
