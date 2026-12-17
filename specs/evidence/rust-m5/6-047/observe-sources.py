"""One disposable profile per unresolved failure. Expose only the declared static inputs."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

src = Path(__file__).parent
out = Path(sys.argv[1]) / "original.json"
inputs = json.loads((src / "inputs.json").read_bytes())
registry = src.parent / "6-026/registry"
fixture = json.loads((registry / "inputs.json").read_bytes())
binding = json.loads(Path("specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json").read_bytes())
binary = Path(binding["binary"]["path"]).absolute()
with binary.open("rb") as f:
    actual = hashlib.file_digest(f, "sha256").hexdigest()
assert actual == binding["binary"]["sha256"] == "8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f"
assert not json.loads(subprocess.check_output(["ip", "-j", "route", "show", "default"]))
assert ["lo"] == [x["ifname"] for x in json.loads(subprocess.check_output(["ip", "-j", "address", "show"]))]
assert os.getpid() == 1
sandbox = Path("/sandbox")
markers = sandbox / "markers"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verified():
    return all(digest(sandbox / p) == sha for p, sha in inputs["files"].items()) and all(
        digest(registry / item["file"]) == item["sha256"] for item in fixture["inputs"].values())

assert verified()
record = dict(source_revision=binding["sourceRevision"], binary_sha256=actual, platform=binding["platform"],
              network="loopback", net=os.readlink("/proc/self/ns/net"), observer_sha256=digest(Path(__file__)),
              inputs_sha256=digest(src / "inputs.json"), registry_sha256=digest(registry / "inputs.json"), profiles=[])

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def serve(self):
        path = urllib.parse.urlsplit(self.path).path
        site = self.server.server_port
        item = fixture["inputs"].get(path)
        location = None
        mime = "application/octet-stream"
        if site == 49376 and item and path != inputs["leaf"]:
            location = registry / item["file"]
            if not path.endswith(".tgz"):
                mime = "application/json"
        if site == 49377 and path.startswith("/plugin.git/") and "git" + path in inputs["files"]:
            location = sandbox / ("git" + path)
            if path in ["/plugin.git/HEAD", "/plugin.git/info/refs"]:
                mime = "text/plain"
        status = 200 if location else 404
        raw = location.read_bytes() if location else b'{"error":"Not found"}'
        case["traffic"].append(dict(port=site, path=path, method=self.command, status=status,
                                    authorization="authorization" in self.headers))
        self.send_response(status)
        self.send_header("Content-Type", mime if location else "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    do_GET = do_HEAD = do_POST = serve

def observe(proc, logs, project, auth):
    end = time.monotonic() + 55
    while proc.poll() is None and time.monotonic() < end:
        found = re.search(rb"server listening on (http://127\.0\.0\.1:\d+)", os.pread(logs.fileno(), 1000000, 0))
        if found:
            break
        time.sleep(.15)
    else:
        raise TimeoutError("service startup")
    def get(path):
        url = found[1].decode() + path
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization":auth}), timeout=20) as res:
            assert res.status == 200
            body = json.load(res)
            return body.get("data",body)
    case["version"] = get("/api/info")["version"]
    assert case["version"] == "2.3.2"
    url = "/api/plugin?" + urllib.parse.urlencode({"location[directory]":str(project)})
    case["url"] = url
    case["reads"] = 0
    end = time.monotonic() + 70
    while time.monotonic() < end:
        plugins = get(url)
        case["reads"] += 1
        case["plugins"] = [p for p in plugins if p["source"]["type"] != "builtin"]
        states = [p["state"]["status"] for p in case["plugins"]]
        if "failed" in states and "active" in states and (markers / "j.json").exists():
            case["terminal"] = True
            return
        time.sleep(.20)
    raise TimeoutError("terminal inventory")

for name in sys.argv[2:] or inputs["targets"]:
    target = inputs["targets"][name]
    assert not list(markers.iterdir())
    case = dict(name=name, target=target, traffic=[], forced_kill=False, terminal=False)
    record["profiles"].append(case)
    try:
        with tempfile.TemporaryDirectory(prefix="sources-232-") as tmp:
            owned = Path(tmp)
            project = owned / "project"
            project.mkdir()
            env = {k:str(owned / k.lower()) for k in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME",
                "XDG_STATE_HOME","XDG_RUNTIME_DIR","TMPDIR","OPENCODE_CONFIG_DIR")}
            for path in env.values():
                Path(path).mkdir(mode=0o700)
            config = owned / "trusted.json"
            case["config"] = {"plugins":[{"package":p} for p in [inputs["good"], target]]}
            config.write_text(json.dumps(case["config"]))
            url = fixture["origin"] + "/"
            (Path(env["HOME"]) / ".npmrc").write_text("registry=" + url + "\nfetch-retries=0\naudit=false\n")
            password = secrets.token_hex(24)
            auth = "Basic " + base64.b64encode(("opencode:" + password).encode()).decode()
            env.update(PATH="/usr/local/bin:/usr/sbin:/usr/bin:/bin", SHELL="/bin/bash", LANG="C.UTF-8", NO_COLOR="1",
                       OPENCODE_CONFIG=str(config), OPENCODE_TEST_HOME=env["HOME"], OPENCODE_PASSWORD=password,
                       OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_AUTOUPDATE="1", GIT_TERMINAL_PROMPT="0",
                       GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", npm_config_registry=url,
                       npm_config_fetch_retries="0", npm_config_audit="false")
            servers = []
            try:
                for port in [49376,49377]:
                    server = ThreadingHTTPServer(("127.0.0.1",port), Handler)
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    servers.append((server,thread))
                with tempfile.TemporaryFile() as logs:
                    proc = subprocess.Popen([binary,"serve","--hostname","127.0.0.1","--port","0"], env=env, cwd=project,
                                            stdin=subprocess.DEVNULL, stdout=logs, stderr=logs)
                    try:
                        observe(proc, logs, project, auth)
                    finally:
                        case["alive"] = proc.poll() is None
                        if case["alive"]:
                            proc.send_signal(signal.SIGINT)
                        try:
                            proc.wait(20)
                        except subprocess.TimeoutExpired:
                            case["forced_kill"] = True
                            proc.kill()
                            proc.wait(5)
                        case["exit_code"] = proc.returncode
                        case["reaped"] = proc.poll() is not None
            finally:
                for server, thread in servers:
                    server.shutdown()
                    server.server_close()
                    thread.join(3)
                case["servers_closed"] = all(not thread.is_alive() for _,thread in servers)
                case["markers"] = {p.name:json.loads(p.read_bytes()) for p in markers.iterdir()}
                for p in markers.iterdir():
                    p.unlink()
                case["inputs_unchanged"] = verified() and json.loads(config.read_bytes()) == case["config"]
                end = time.monotonic() + 3
                while time.monotonic() < end:
                    try:
                        pid, _ = os.waitpid(-1, os.WNOHANG)
                    except ChildProcessError:
                        break
                    if not pid:
                        time.sleep(.02)
                case["remaining"] = [p.parent.name for p in Path("/proc").glob("[0-9]*/stat") if p.parent.name != "1" and p.exists()]
    finally:
        case["temporary_profile_removed"] = not owned.exists()
        data = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
        assert password not in data and auth not in data
        out.write_text(data)
    print(name, case["version"], case["reads"], case["exit_code"], case["remaining"], len(case["traffic"]), flush=True)
