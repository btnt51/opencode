"""One real 2.3.2 process restart against a loopback Responses fixture."""
import base64
import contextlib
import gzip
import hashlib
import json
from pathlib import Path
import re
import secrets
import select
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BINDING = json.loads((ROOT / "specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json").read_bytes())
BIN = ROOT / BINDING["binary"]["path"]
FIXTURE_REV = "c6af6f66f0663aa6c03faebf6f5b912312b65513"
FIXTURE_PATH = "rust/e2e/tests/m3-prepared-compaction/test_prepared_compaction.py"
with BIN.open("rb") as stream:
    assert hashlib.file_digest(stream, "sha256").hexdigest() == BINDING["binary"]["sha256"]
fixture = {"__file__": str(ROOT / FIXTURE_PATH), "__name__": "public_provider"}
source = subprocess.check_output(["git", "-C", ROOT / "rust/target/continuation-worktree", "show", f"{FIXTURE_REV}:{FIXTURE_PATH}"])
exec(compile(source, FIXTURE_PATH, "exec"), fixture)

@contextlib.contextmanager
def serve(project, env):
    with tempfile.TemporaryFile() as logs:
        owner = subprocess.Popen([BIN, "serve", "--hostname", "127.0.0.1", "--port", "0"], cwd=project, env=env, stdout=subprocess.PIPE, stderr=logs)
        try:
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline and owner.poll() is None:
                if select.select([owner.stdout], [], [], 0.4)[0]:
                    line = owner.stdout.readline()
                    match = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", line)
                    if match:
                        break
                logs.seek(0)
                match = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", logs.read())
                if match:
                    break
            else:
                raise RuntimeError("2.3.2 failed to become ready")
            yield match[1].decode(), owner.pid
        finally:
            owner.terminate()
            try:
                owner.wait(timeout=12)
            except subprocess.TimeoutExpired:
                owner.kill()
                owner.wait(timeout=5)
            owner.stdout.close()

def main():
    provider = fixture["LoopbackProvider"]()
    try:
        with tempfile.TemporaryDirectory(prefix="native-window-reference-") as directory:
            root = Path(directory)
            home, tmp, project = (root / s for s in ("home", "tmp", "project"))
            for path in (home, tmp, project):
                path.mkdir()
            subprocess.run(["git", "init", "-q", project], check=True)
            model = "gpt-5.4-mini"
            profile = {"update":"disable","model":f"openai/{model}","providers":{"openai":{"settings":{"apiKey":"fixture","baseURL":provider.url,"transport":"http"},"models":{model:{"name":"Local Responses","settings":{"compaction":{"type":"native"}},"capabilities":{"tools":True,"input":["text"],"output":["text"]},"limit":{"context":200000,"output":32000}}}}}}
            (project / "opencode.json").write_text(json.dumps(profile))
            (project / "AGENTS.md").write_text("NW original before restart")
            password = secrets.token_hex(24)
            auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
            env = dict(HOME=str(home), TMPDIR=str(tmp), PATH="/usr/bin:/bin", LANG="C.UTF-8", OPENCODE_PASSWORD=password, OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_AUTOUPDATE="1")
            env.update({key:str(home/key) for key in ["XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_STATE_HOME","XDG_CACHE_HOME"]})
            def call(base, path, body=None):
                req = Request(base + path, data=None if body is None else json.dumps(body).encode(), headers={"Authorization":auth,"Accept":"application/json","Content-Type":"application/json"})
                with urlopen(req,timeout=12) as res:
                    data = res.read()
                    return json.loads(data) if data else None
            def settled(base, session, start):
                path = "/api/session/" + session
                until = time.monotonic() + 45
                while time.monotonic() < until:
                    state=call(base,path)["data"]
                    clock=state["time"]
                    if len(provider.requests)>start and clock.get("idle") and clock["idle"]>=clock.get("busy",clock["idle"]) and state.get("outcome")=="succeeded":
                        return
                    time.sleep(.15)
                raise RuntimeError(f"Original did not settle: calls={len(provider.requests)-start}, outcome={state.get('outcome')}")
            with serve(project,env) as (base,first):
                assert call(base,"/api/info")["version"]=="2.3.2"
                session=call(base,"/api/session",{"title":"4-055 restart probe","location":{"directory":str(project)}})["data"]["id"]
                prefix="/api/session/"+session
                start=len(provider.requests)
                call(base,prefix+"/prompt",{"text":"NW_FIRST_REAL_USER"})
                settled(base,session,start)
                start=len(provider.requests)
                call(base,prefix+"/compact",{})
                settled(base,session,start)
                assert any({"type":"compaction_trigger"} in r["body"].get("input",[]) for r in provider.requests[start:])
            (project / "AGENTS.md").write_text("NW original after restart")
            with serve(project,env) as (base,second):
                assert first!=second
                start=len(provider.requests)
                call(base,prefix+"/prompt",{"text":"NW_POST_RESTART_USER"})
                settled(base,session,start)
                choices=[r for r in provider.requests[start:] if "NW_POST_RESTART_USER" in str(r["body"])]
                assert choices, "Missing continued wire"
                body=choices[-1]["body"]
                items=body["input"]
                checkpoints=[r for r in items if r.get("type")=="compaction"]
                assert any(r.get("encrypted_content")=="opaque" for r in checkpoints), "Missing restored checkpoint"
                assert "NW_FIRST_REAL_USER" in str(items)
            wire=OUT/"original-reopen-wire.json.gz"
            wire.write_bytes(gzip.compress(json.dumps(body,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))
            result={"release":"2.3.2","revision":BINDING["sourceRevision"],"binary_sha256":BINDING["binary"]["sha256"],"fixture_revision":FIXTURE_REV,"real_process_restart":True,"session_id":session,"first_pid":first,"reopened_pid":second,"checkpoint":checkpoints,"wire":wire.name,"wire_sha256":hashlib.sha256(wire.read_bytes()).hexdigest()}
            result["observed_input"]=[{"type":i.get("type"),"role":i["role"]} if "role" in i else {"type":i.get("type")} for i in items]
            result["instruction_markers"]={v:v in str(body) for v in ("NW original before restart","NW original after restart")}
            result["session_core_codec_cases"]="specs/evidence/rust-m3-route-compaction/reference.json"
            (OUT/"reference.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
            print("Original 2.3.2 retained its checkpoint across two distinct server processes")
    finally:
        provider.close()
if __name__=="__main__":
    main()
