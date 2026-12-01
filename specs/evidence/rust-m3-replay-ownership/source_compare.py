"""Public diagnostic: an offline native assistant run followed by a cold TUI history read. No replay library."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

rust = Path(sys.argv[1]).resolve(strict=True)
sys.path.insert(0,str(rust/"e2e"))
from test_m3a_recovery import Agent, Provider

path=rust/"e2e/tests/m3-replay-ownership/test_replay_ownership.py"
spec=importlib.util.spec_from_file_location("public_replay_fixture",path)
fixture=importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
provider=Provider()
try:
    with tempfile.TemporaryDirectory(prefix="m3-sourceread-") as work:
        root=Path(work)/"profile";root.mkdir();project=root/"project";project.mkdir()
        server=fixture.PublicServer(root,root/"db.sqlite",project,provider)
        try:
            status,created=server.call("POST","/api/session",{"location":{"directory":str(project)}})
            assert status==200
            session=created["data"]["id"]
            status,_=server.call("POST",f"/api/session/{session}/prompt",{"id":"delivery-user","text":"real delivered User text","metadata":{"origin":"native-resume-fixture"},"delivery":"queue","resume":False})
            assert status==200
        finally:
            server.stop()
        source=Path(work)/"source";shutil.copytree(root,source)
        agent=Agent(source,provider,"--restart-recovery","managed",directory=str(project),base_url=provider.url,timeout_ms="15000")
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                reply=pool.submit(agent.command,{"id":"resume","op":"session.resume","sessionID":session})
                request=provider.next_request(timeout=10)
                provider.release(request)
                assert reply.result(timeout=12)["ok"]
            history=agent.command({"id":"history","op":"session.history","sessionID":session})["result"]
            assert [v.get("itemID") for v in history["messages"] if v["role"]=="user"]==["delivery-user"]
            assert any(v["role"]=="assistant" for v in history["messages"])
            agent.command({"id":"close","op":"close"});assert agent.wait_exit()==0
        finally:
            if agent.proc.poll() is None: agent.kill()
        server=fixture.PublicServer(source,source/"db.sqlite",project,provider)
        try:
            status,body=server.call("GET",f"/api/session/{session}/message?limit=100&order=asc")
            assert status in (200,503)
        finally:
            server.stop()
        print(json.dumps(dict(profile="native source without live V2 observer",status=status,body=body,
            roles=[v["role"] for v in history["messages"]],native_resume="ack",provider_requests=provider.request_count,
            binary_sha256=hashlib.sha256(Path(os.environ["OPENCODE_RUST_BIN"]).read_bytes()).hexdigest(),
            host_sha256=hashlib.sha256(Path(os.environ["OPENCODE_BRIDGE_HOST"]).read_bytes()).hexdigest())))
finally:
    provider.close()
