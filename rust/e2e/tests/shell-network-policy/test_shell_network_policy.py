"""Public JSONL acceptance coverage for managed shell network policy."""

import importlib.util
import base64
import hashlib
import json
import os
import pathlib
import shlex
import subprocess
import threading
import time
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ENDPOINT_HOST = "10.77.0.1"
TRANSPORT_PATH = pathlib.Path(
    __file__
).resolve().parents[1] / "native-search" / "test_search.py"
spec = importlib.util.spec_from_file_location("approved_agent_transport", TRANSPORT_PATH)
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)
Agent = transport.Agent


def env_path(name):
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"missing required environment variable {name}")
    return pathlib.Path(value).resolve()


class FixtureProvider(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), ProviderHandler)
        self.lock = threading.Lock()
        self.requests = []
        self.responses = []
        self.continuation_content = "NET_DONE"
        self.followup_content = "NEXT_DONE"


class ProviderHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, _format, *_args):
        return

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw)
        with self.server.lock:
            self.server.requests.append({"path": self.path, "body": body, "raw": raw.decode("utf-8")})
        messages = body.get("messages", [])
        tool_reply = any(message.get("role") == "tool" for message in messages)
        latest_user = next((str(message.get("content", "")) for message in reversed(messages) if message.get("role") == "user"), "")
        if tool_reply:
            content = self.server.followup_content if "NEXT" in latest_user else self.server.continuation_content
            payload = {"id": "fixture-completion", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": "stop"}]}
        else:
            arguments = json.dumps(self.server.call_arguments, separators=(",", ":"))
            payload = {"id": "fixture-completion", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"tool_calls": [{"index": 0, "id": self.server.call_id, "type": "function", "function": {"name": "shell", "arguments": arguments}}]}, "finish_reason": None}]}
        if not tool_reply:
            terminal = {"id": "fixture-completion", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
        else:
            terminal = None
        chunks = [payload]
        if terminal:
            chunks.append(terminal)
        chunks.append("[DONE]")
        with self.server.lock:
            self.server.responses.append(chunks)
        wire = "".join("data: " + (chunk if isinstance(chunk, str) else json.dumps(chunk, separators=(",", ":"))) + "\n\n" for chunk in chunks).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(wire)))
        self.end_headers()
        self.wfile.write(wire)


class UpstreamHandler(BaseHTTPRequestHandler):
    def log_message(self, _format, *_args):
        return

    def do_GET(self):
        redirect_to = getattr(self.server, "redirect_to", None) if self.path == "/start" else None
        if redirect_to:
            observation = {"method": self.command, "path": self.path, "status": 302, "location": redirect_to, "contentLength": "0", "headers": dict(self.headers.items())}
            with self.server.lock:
                self.server.observations.append(observation)
            self.send_response(302)
            self.send_header("Location", redirect_to)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        with self.server.lock:
            self.server.observations.append({"method": self.command, "path": self.path, "status": 200, "headers": dict(self.headers.items())})
        body = b"PB_ALLOWED\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class CountingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, UpstreamHandler)
        self.lock = threading.Lock()
        self.observations = []
        self.accepts = 0
        self.redirect_to = None

    def get_request(self):
        sock, address = super().get_request()
        with self.lock:
            self.accepts += 1
        return sock, address


class ShellNetworkPolicyTests(unittest.TestCase):
    def setUp(self):
        self.artifacts = env_path("ROOT_NETWORK_ARTIFACT_DIR")
        self.project = env_path("ROOT_NETWORK_PROJECT_DIR")
        self.rust_bin = str(env_path("ROOT_NETWORK_RUST_BIN"))
        self.bun = str(env_path("ROOT_NETWORK_BUN"))
        self.host = os.environ["ROOT_NETWORK_HOST"]
        self.unavailable_host = os.environ["ROOT_NETWORK_UNAVAILABLE_HOST"]
        self.artifacts.mkdir(parents=True, exist_ok=True)
        manifests = {
            "test_allowed_private_destination_and_capability_guard": ("shell-network-policy-evidence.json", "NETALLOW01-03"),
            "test_proxy_denied_destination_and_same_session_recovery": ("shell-network-relay-deny-evidence.json", "RELAYDENY01-03"),
            "test_proxy_environment_normalization_and_denied_probe": ("shell-network-proxy-evidence.json", "PROXY01-03"),
            "test_redirect_to_denied_destination_is_followed_and_blocked": ("shell-network-redirect-evidence.json", "REDIRECT01-03"),
            "test_agent_lang_is_process_scoped_and_fixture_unchanged": ("shell-network-allowenv-evidence.json", "ALLOWENV01-03"),
            "test_agent_omits_controller_secret_and_fixture_unchanged": ("shell-network-envomit-evidence.json", "ENVOMIT01-03"),
        }
        manifest_name, contract = manifests.get(self._testMethodName, ("shell-network-proxy-evidence.json", "PROXY01-03"))
        self.manifest_path = self.artifacts / manifest_name
        self.manifest = {"contract": contract, "cases": [], "cleanup": []}
        self.addCleanup(self._save)
        self.provider = FixtureProvider()
        self._start_owned_server(self.provider, "provider")
        self.provider.call_id = "call-" + uuid.uuid4().hex[:12]
        self.upstream = CountingHTTPServer((ENDPOINT_HOST, 0))
        self._start_owned_server(self.upstream, "upstream")
        self._save()

    def _start_owned_server(self, server, label):
        state = {"started": False}
        self.addCleanup(self._close_socket, server, label)
        thread = threading.Thread(target=server.serve_forever, daemon=True, name=f"shell-network-{label}")
        self.addCleanup(self._join_thread, thread, label)
        thread.start()
        state["started"] = True
        self.addCleanup(self._shutdown_server, server, state, label)
        setattr(self, f"{label}_thread", thread)

    def _shutdown_server(self, server, state, label):
        result = {"kind": f"{label}.shutdown", "started": state["started"], "ok": True}
        try:
            if state["started"]:
                server.shutdown()
        except Exception as error:
            result.update({"ok": False, "error": f"{type(error).__name__}: {error}"})
        self.manifest["cleanup"].append(result)
        self._save()
        if not result["ok"]:
            raise AssertionError(f"{label} server shutdown failed")

    def _join_thread(self, thread, label):
        result = {"kind": f"{label}.join", "ok": True}
        try:
            thread.join(timeout=10)
            result["alive"] = thread.is_alive()
            result["ok"] = not result["alive"]
        except RuntimeError as error:
            result.update({"ok": False, "error": f"{type(error).__name__}: {error}"})
        self.manifest["cleanup"].append(result)
        self._save()
        if not result["ok"]:
            raise AssertionError(f"{label} thread join failed")

    def _close_socket(self, server, label):
        result = {"kind": f"{label}.socket-close", "ok": True}
        try:
            server.server_close()
        except Exception as error:
            result.update({"ok": False, "error": f"{type(error).__name__}: {error}"})
        self.manifest["cleanup"].append(result)
        self._save()
        if not result["ok"]:
            raise AssertionError(f"{label} socket close failed")

    def _save(self):
        self.manifest_path.write_text(json.dumps(self.manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def _project_fixture_snapshot(self, witness_path):
        files = {}
        for entry in sorted(self.project.iterdir(), key=lambda item: item.name):
            if entry == witness_path:
                continue
            info = entry.lstat()
            item = {"identity": {"device": info.st_dev, "inode": info.st_ino}}
            if entry.is_symlink():
                item.update({"kind": "symlink", "target": os.readlink(entry)})
            elif entry.is_file():
                content = entry.read_bytes()
                item.update({"kind": "file", "size": len(content), "sha256": hashlib.sha256(content).hexdigest(), "contentBase64": base64.b64encode(content).decode("ascii")})
            elif entry.is_dir():
                item["kind"] = "directory"
            else:
                item["kind"] = "other"
            files[entry.name] = item
        return {"files": files}

    def _listener_snapshot(self, server):
        with server.lock:
            return {"accepts": server.accepts, "requests": list(server.observations)}

    def _witness_snapshot(self, witness_path):
        if not witness_path.exists():
            return {"path": str(witness_path), "exists": False}
        info = witness_path.lstat()
        content = witness_path.read_bytes()
        return {"path": str(witness_path), "exists": True, "identity": {"device": info.st_dev, "inode": info.st_ino}, "size": len(content), "sha256": hashlib.sha256(content).hexdigest(), "contentBase64": base64.b64encode(content).decode("ascii")}

    def _policy(self, label, host=ENDPOINT_HOST, port=None):
        path = self.artifacts / f"{label}-{uuid.uuid4().hex}.json"
        path.write_text(json.dumps({"allow": [{"host": host, "ports": [port or self.upstream.server_address[1]], "private": True}]}), encoding="utf-8")
        return path

    def _argv(self, db_path, policy_path, extra=(), cli_host=None):
        argv = [self.rust_bin, "agent", "--db", str(db_path), "--directory", str(self.project), "--base-url", f"http://127.0.0.1:{self.provider.server_address[1]}/v1", "--model", "local-shell-network", "--bun", self.bun, "--host", cli_host or self.host, "--step-accounting", "logical", "--restart-recovery", "managed", "--tool-policy", "shell", "--shell-network-policy", str(policy_path), "--max-steps", "4", "--timeout-ms", "5000"]
        if "--tool-policy" in extra:
            argv[argv.index("--tool-policy") + 1] = extra[extra.index("--tool-policy") + 1]
            return argv
        return [*argv, *extra]

    def _snippet_command(self, port):
        code = "import os,sys,urllib.request; req=urllib.request.Request(" + repr(f"http://{ENDPOINT_HOST}:{port}/") + ",headers={'X-Fixture-Netns':os.readlink('/proc/self/ns/net')}); sys.stdout.buffer.write(urllib.request.urlopen(req,timeout=4).read())"
        return "/usr/bin/python3 -c " + shlex.quote(code)

    def _lang_probe_command(self, outer_namespace):
        code = f"import os,sys; lang=os.environ.get('LANG'); assert lang == 'C.UTF-8'; assert os.readlink('/proc/self/ns/net') != {outer_namespace!r}; sys.stdout.write(lang + '\\n')"
        return "/usr/bin/python3 -c " + shlex.quote(code)

    def _secret_absence_command(self, outer_namespace):
        return f"if [ \"$(readlink /proc/self/ns/net)\" = {shlex.quote(outer_namespace)} ]; then exit 1; fi; if [ -z \"${{OPENCODE_TEST_SECRET+x}}\" ]; then printf 'secret-absent=yes\\n'; else printf 'secret-absent=no\\n'; exit 1; fi"

    def _proxy_probe_command(self, blocked_port, witness_path):
        code = f"""import json,os,socket,sys,urllib.parse
witness={str(witness_path)!r}
target={ENDPOINT_HOST!r}
port={blocked_port}
def save(stage, **extra):
    try:
        with open(witness, "r", encoding="utf-8") as stream:
            stages=json.load(stream).get("stages", [])
    except FileNotFoundError:
        stages=[]
    stages.append({{"stage": stage, "netns": os.readlink("/proc/self/ns/net"), **extra}})
    with open(witness, "w", encoding="utf-8") as stream:
        json.dump({{"stage": stage, "netns": os.readlink("/proc/self/ns/net"), "stages": stages, **extra}}, stream)
        stream.flush()
proxy=os.environ["http_proxy"]
parsed=urllib.parse.urlsplit(proxy)
if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost") or parsed.port is None:
    raise ValueError("configured proxy must be a loopback HTTP URL")
save("proxy_parsed", proxyURL=proxy)
sock=socket.create_connection(("127.0.0.1", parsed.port), timeout=3)
sock.settimeout(3)
save("proxy_connected", proxyURL=proxy)
request=(f"GET http://{{target}}:{{port}}/relay-deny HTTP/1.1\\r\\nHost: {{target}}:{{port}}\\r\\nConnection: close\\r\\n\\r\\n").encode("ascii")
sock.sendall(request)
save("request_sent", proxyURL=proxy, requestBytes=len(request), requestLine=f"GET http://{{target}}:{{port}}/relay-deny HTTP/1.1")
received=bytearray()
reset=False
eof=False
try:
    while True:
        try:
            chunk=sock.recv(4096)
        except ConnectionResetError:
            reset=True
            break
        if not chunk:
            eof=True
            break
        received.extend(chunk)
except socket.timeout:
    save("response_timeout", responseBytes=len(received))
    raise
finally:
    sock.close()
if received:
    save("response_received", responseBytes=len(received), responsePrefix=bytes(received[:512]).decode("latin1"))
    raise SystemExit(23)
if not (eof or reset):
    save("no_denial", responseBytes=0)
    raise RuntimeError("proxy response did not reach EOF or reset")
save("denied", proxyURL=proxy, requestBytes=len(request), responseBytes=0, termination="reset" if reset else "eof")
sys.stdout.write("DENIED\\n")"""
        return "/usr/bin/python3 -c " + shlex.quote(code)

    def _environment_proxy_command(self, denied_port, witness_path, synthetic_proxy):
        code = f"""import http.client,json,os,sys,urllib.error,urllib.request
witness={str(witness_path)!r}
target={ENDPOINT_HOST!r}
port={denied_port}
synthetic={synthetic_proxy!r}
expected_proxy="http://127.0.0.1:18080"
keys=("HTTP_PROXY","http_proxy","HTTPS_PROXY","https_proxy","NO_PROXY","no_proxy","ALL_PROXY","all_proxy")
expected={{"HTTP_PROXY":expected_proxy,"http_proxy":expected_proxy,"HTTPS_PROXY":expected_proxy,"https_proxy":expected_proxy,"NO_PROXY":"","no_proxy":"","ALL_PROXY":None,"all_proxy":None}}
def safe_values():
    def safe_value(key):
        value=os.environ.get(key)
        if value==synthetic:
            return "<synthetic_fixture_value>"
        if value in (expected_proxy,"10.77.0.1,127.0.0.1","",None):
            return value
        return "<unexpected>"
    return {{key:safe_value(key) for key in keys}}
def save(stage, **extra):
    with open(witness,"w",encoding="utf-8") as stream:
        json.dump({{"stage":stage,"namespace":os.readlink("/proc/self/ns/net"),"effective":safe_values(),**extra}},stream)
try:
    observed={{key:os.environ.get(key) for key in keys}}
    credentials_visible=any("synthetic-user" in (value or "") or "synthetic-secret" in (value or "") for value in observed.values())
    if observed!=expected or credentials_visible:
        raise RuntimeError("proxy environment normalization mismatch")
    save("environment_verified",credentialVisible=credentials_visible)
    try:
        with urllib.request.urlopen(f"http://{{target}}:{{port}}/proxy-deny",timeout=4) as response:
            save("unexpected_response",responseStatus=response.status)
        raise RuntimeError("denied destination returned an HTTP response")
    except Exception as error:
        if isinstance(error,RuntimeError) and str(error)=="denied destination returned an HTTP response":
            raise
        reason=getattr(error,"reason",None)
        cause=reason if isinstance(reason,BaseException) else error
        cause_name=type(cause).__module__+"."+type(cause).__name__
        refused=isinstance(cause,(http.client.RemoteDisconnected,ConnectionResetError)) and not isinstance(cause,ConnectionRefusedError)
        save("request_refused" if refused else "request_failed",credentialVisible=credentials_visible,errorClass=type(error).__module__+"."+type(error).__name__,errorReason=str(error),causeClass=cause_name,causeReason=str(cause),refusal=refused)
        if not refused:
            raise
        sys.stdout.write("PROXY_DENIED\\n")
except Exception as error:
    save("setup_or_request_error",errorClass=type(error).__module__+"."+type(error).__name__,errorReason=str(error),refusal=False)
    raise"""
        return "/usr/bin/python3 -c " + shlex.quote(code)

    def _redirect_probe_command(self, allowed_port, denied_port, witness_path):
        code = f"""import http.client,json,os,sys,urllib.request
witness={str(witness_path)!r}
initial=f"http://{ENDPOINT_HOST}:{allowed_port}/start"
denied=f"http://{ENDPOINT_HOST}:{denied_port}/final"
attempted=[]
redirects=[]
class AuditHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, request):
        attempted.append({{"method":request.get_method(),"url":request.full_url}})
        return super().http_open(request)
class AuditRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, newurl):
        redirects.append({{"status":code,"method":request.get_method(),"from":request.full_url,"location":headers.get("Location"),"contentLength":headers.get("Content-Length"),"to":newurl}})
        return super().redirect_request(request,response,code,message,headers,newurl)
def save(stage, **extra):
    with open(witness,"w",encoding="utf-8") as stream:
        json.dump({{"stage":stage,"namespace":os.readlink("/proc/self/ns/net"),"attempted":attempted,"redirects":redirects,**extra}},stream)
opener=urllib.request.build_opener(AuditHTTPHandler(),AuditRedirectHandler())
try:
    try:
        with opener.open(initial,timeout=4) as response:
            response.read(4096)
        save("unexpected_response",responseStatus=response.status)
        raise RuntimeError("redirected denied destination returned an HTTP response")
    except Exception as error:
        if isinstance(error,RuntimeError) and str(error)=="redirected denied destination returned an HTTP response":
            raise
        reason=getattr(error,"reason",None)
        cause=reason if isinstance(reason,BaseException) else error
        cause_name=type(cause).__module__+"."+type(cause).__name__
        refused=isinstance(cause,(http.client.RemoteDisconnected,ConnectionResetError)) and not isinstance(cause,ConnectionRefusedError)
        save("request_refused" if refused else "request_failed",errorClass=type(error).__module__+"."+type(error).__name__,errorReason=str(error),causeClass=cause_name,causeReason=str(cause),refusal=refused)
        if not refused:
            raise
        result={{"redirects":len(redirects),"attempted":[entry["url"] for entry in attempted],"denied":True}}
        sys.stdout.write(json.dumps(result,separators=(",",":"))+"\\n")
except Exception as error:
    save("setup_or_request_error",errorClass=type(error).__module__+"."+type(error).__name__,errorReason=str(error),refusal=False)
    raise"""
        return "/usr/bin/python3 -c " + shlex.quote(code)

    def test_proxy_denied_destination_and_same_session_recovery(self):
        blocked = CountingHTTPServer((ENDPOINT_HOST, 0))
        self._start_owned_server(blocked, "blocked")
        allowed_port = self.upstream.server_address[1]
        blocked_port = blocked.server_address[1]
        self.assertNotEqual(allowed_port, blocked_port)
        policy = self._policy("relay-deny", port=allowed_port)
        witness_path = self.project / ("relay-deny-witness-" + uuid.uuid4().hex + ".json")
        command = self._proxy_probe_command(blocked_port, witness_path)
        session_id = "relay-deny-" + uuid.uuid4().hex[:8]
        item_id = "relay-item-" + uuid.uuid4().hex[:8]
        followup_item_id = "relay-next-" + uuid.uuid4().hex[:8]
        self.provider.call_id = "call-" + uuid.uuid4().hex[:12]
        self.provider.call_arguments = {"command": command, "timeout": 5000}
        with self.provider.lock:
            provider_start = len(self.provider.requests)
            response_start = len(self.provider.responses)
        with self.upstream.lock:
            allowed_accepts_before = self.upstream.accepts
            allowed_requests_before = list(self.upstream.observations)
        with blocked.lock:
            blocked_accepts_before = blocked.accepts
            blocked_requests_before = list(blocked.observations)
        observation = {
            "name": "proxy-denied-destination",
            "argv": self._argv(self.artifacts / f"relay-deny-{uuid.uuid4().hex}.db", policy),
            "profile": json.loads(policy.read_text(encoding="utf-8")),
            "allowedPort": allowed_port,
            "blockedPort": blocked_port,
            "sessionID": session_id,
            "itemID": item_id,
            "followupItemID": followup_item_id,
            "command": command,
            "witnessPath": str(witness_path),
            "providerRequests": [],
            "providerResponses": [],
            "events": [],
            "frames": [],
            "history": None,
            "followupHistory": None,
            "listenerBefore": {"allowedAccepts": allowed_accepts_before, "allowedRequests": allowed_requests_before, "blockedAccepts": blocked_accepts_before, "blockedRequests": blocked_requests_before},
            "cleanup": None,
        }
        self.manifest["cases"].append({"requirement": "RELAYDENY01-03", "expected": {"stdout": "DENIED\n", "followup": "NEXT_DONE"}, "observed": observation})
        observation["projectBeforeStart"] = self._project_fixture_snapshot(witness_path)
        observation["witnessBeforeStart"] = self._witness_snapshot(witness_path)
        self._save()
        agent = Agent(observation["argv"], self.artifacts, "relay-deny-" + uuid.uuid4().hex[:8])
        self.addCleanup(self._close_agent, agent, observation)
        ready_started = time.monotonic()
        observation["readyStartedAt"] = ready_started
        self._save()
        agent.start()
        observation["readyWaitSeconds"] = time.monotonic() - ready_started
        created = agent.send("session.create", sessionID=session_id)
        execution_started = time.monotonic()
        first_prompt = agent.send("session.prompt", sessionID=session_id, itemID=item_id, text=json.dumps({"kind": "plain", "text": "RELAYDENY"}), resume=True)
        self._wait_provider_count(provider_start + 1, execution_started + 15)
        first_idle = agent.send("session.awaitIdle", sessionID=session_id, _deadline=time.monotonic() + 15)
        self._wait_provider_count(provider_start + 2, execution_started + 15)
        first_history = agent.send("session.history", sessionID=session_id)
        with self.upstream.lock:
            allowed_accepts_after_probe = self.upstream.accepts
            allowed_requests_after_probe = list(self.upstream.observations)
        with blocked.lock:
            blocked_accepts_after_probe = blocked.accepts
            blocked_requests_after_probe = list(blocked.observations)
        observation["listenerAfterProbe"] = {"allowedAccepts": allowed_accepts_after_probe, "allowedRequests": allowed_requests_after_probe, "blockedAccepts": blocked_accepts_after_probe, "blockedRequests": blocked_requests_after_probe}
        observation["projectAfterProbe"] = self._project_fixture_snapshot(witness_path)
        observation["witnessAfterProbe"] = self._witness_snapshot(witness_path)
        if witness_path.exists():
            observation["commandWitness"] = json.loads(witness_path.read_text(encoding="utf-8"))
        observation["firstCalls"] = [created, first_prompt, first_idle, first_history]
        observation["history"] = first_history
        observation["eventsAfterProbe"] = list(agent.events)
        observation["framesAfterProbe"] = list(agent.frames)
        with self.provider.lock:
            observation["providerRequests"] = list(self.provider.requests[provider_start:])
            observation["providerResponses"] = list(self.provider.responses[response_start:])
        observation["providerRequestsAfterProbe"] = list(observation["providerRequests"])
        observation["providerResponsesAfterProbe"] = list(observation["providerResponses"])
        self._save()

        second_started = time.monotonic()
        second_prompt = agent.send("session.prompt", sessionID=session_id, itemID=followup_item_id, text=json.dumps({"kind": "plain", "text": "NEXT"}), resume=True)
        second_idle = agent.send("session.awaitIdle", sessionID=session_id, _deadline=time.monotonic() + 15)
        self._wait_provider_count(provider_start + 3, second_started + 15)
        second_history = agent.send("session.history", sessionID=session_id)
        observation["followupCalls"] = [second_prompt, second_idle, second_history]
        observation["followupHistory"] = second_history
        observation["events"] = list(agent.events)
        observation["frames"] = list(agent.frames)
        with self.provider.lock:
            observation["providerRequests"] = list(self.provider.requests[provider_start:])
            observation["providerResponses"] = list(self.provider.responses[response_start:])
        with self.upstream.lock:
            allowed_accepts_final = self.upstream.accepts
            allowed_requests_final = list(self.upstream.observations)
        with blocked.lock:
            blocked_accepts_final = blocked.accepts
            blocked_requests_final = list(blocked.observations)
        observation["listenersFinal"] = {"allowedAccepts": allowed_accepts_final, "allowedRequests": allowed_requests_final, "blockedAccepts": blocked_accepts_final, "blockedRequests": blocked_requests_final}
        observation["projectAfterFollowup"] = self._project_fixture_snapshot(witness_path)
        observation["witnessAfterFollowup"] = self._witness_snapshot(witness_path)
        observation["transportCapture"] = {"stdout": str(agent.output), "stdoutBytes": agent.output.stat().st_size if agent.output.exists() else None, "stderr": str(agent.error_output), "stderrBytes": agent.error_output.stat().st_size if agent.error_output.exists() else None, "testNamespace": os.readlink("/proc/self/ns/net")}
        self._save()

        self.assertTrue(created["ok"], created)
        self.assertTrue(first_prompt["ok"], first_prompt)
        self.assertTrue(first_idle["ok"], first_idle)
        self.assertTrue(first_history["ok"], first_history)
        self.assertEqual(len(observation["providerRequests"]), 3)
        self.assertEqual(len(observation["providerResponses"]), 3)
        self.assertEqual(len(observation["providerRequestsAfterProbe"]), 2)
        self.assertEqual(len(observation["providerResponsesAfterProbe"]), 2)
        self.assertFalse(observation["witnessBeforeStart"]["exists"])
        self.assertEqual(observation["projectBeforeStart"]["files"], observation["projectAfterProbe"]["files"])
        self.assertEqual(observation["projectBeforeStart"]["files"], observation["projectAfterFollowup"]["files"])
        self.assertTrue(observation["witnessAfterProbe"]["exists"])
        self.assertEqual(observation["witnessAfterProbe"]["identity"], observation["witnessAfterFollowup"]["identity"])
        self.assertEqual(observation["witnessAfterProbe"]["contentBase64"], observation["witnessAfterFollowup"]["contentBase64"])
        self.assertEqual(observation["listenerBefore"], {"allowedAccepts": 0, "allowedRequests": [], "blockedAccepts": 0, "blockedRequests": []})
        witness = observation["commandWitness"]
        self.assertEqual([stage["stage"] for stage in witness["stages"]], ["proxy_parsed", "proxy_connected", "request_sent", "denied"])
        self.assertEqual(witness["stage"], "denied")
        self.assertEqual(witness["responseBytes"], 0)
        proxy_urls = [stage["proxyURL"] for stage in witness["stages"]]
        self.assertTrue(all(proxy_url == proxy_urls[0] for proxy_url in proxy_urls))
        self.assertTrue(proxy_urls[0].startswith("http://127.0.0.1:") or proxy_urls[0].startswith("http://localhost:"))
        expected_request = f"GET http://{ENDPOINT_HOST}:{blocked_port}/relay-deny HTTP/1.1\r\nHost: {ENDPOINT_HOST}:{blocked_port}\r\nConnection: close\r\n\r\n".encode("ascii")
        self.assertEqual(witness["requestBytes"], len(expected_request))
        self.assertIn(witness["termination"], ("eof", "reset"))
        self.assertRegex(witness["netns"], r"^net:\[\d+\]$")
        self.assertNotEqual(witness["netns"], observation["transportCapture"]["testNamespace"])
        sent_stage = next(stage for stage in witness["stages"] if stage["stage"] == "request_sent")
        self.assertEqual(sent_stage["requestLine"], f"GET http://{ENDPOINT_HOST}:{blocked_port}/relay-deny HTTP/1.1")
        self.assertEqual(observation["listenerAfterProbe"], {"allowedAccepts": 0, "allowedRequests": [], "blockedAccepts": 0, "blockedRequests": []})
        call = self._shell_call(observation)
        self.assertEqual(call["id"], self.provider.call_id)
        self.assertEqual(call["function"]["name"], "shell")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": command, "timeout": 5000})
        first_response_call = observation["providerResponsesAfterProbe"][0][0]["choices"][0]["delta"]["tool_calls"][0]
        self.assertEqual(first_response_call["id"], call["id"])
        self.assertEqual(first_response_call["function"]["name"], call["function"]["name"])
        self.assertEqual(json.loads(first_response_call["function"]["arguments"]), json.loads(call["function"]["arguments"]))
        result = self._tool_result(observation)
        self.assertEqual(result, {"stdout": "DENIED\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        matching_completion = [entry["frame"] for entry in observation["eventsAfterProbe"] if entry.get("frame", {}).get("event") == "tool.completed" and entry["frame"].get("callID") == call["id"]]
        self.assertEqual(len(matching_completion), 1)
        self.assertEqual(json.loads(matching_completion[0]["content"]), result)
        stdout_events = [entry["frame"] for entry in observation["eventsAfterProbe"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stdout"]
        stderr_events = [entry["frame"] for entry in observation["eventsAfterProbe"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stderr"]
        self.assertEqual("".join(frame.get("text", "") for frame in stdout_events), "DENIED\n")
        self.assertEqual("".join(frame.get("text", "") for frame in stderr_events), "")
        history_tool = self._history_tool(observation, call["id"])
        provider_tool = next(message for message in observation["providerRequests"][1]["body"]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call["id"])
        self.assertEqual(matching_completion[0]["content"], history_tool["content"])
        self.assertEqual(provider_tool["content"], history_tool["content"])
        self.assertEqual(self._assistant_continuation(observation), "NET_DONE")
        self.assertEqual(observation["providerResponsesAfterProbe"][1][0]["choices"][0]["delta"]["content"], "NET_DONE")
        self.assertTrue(second_prompt["ok"], second_prompt)
        self.assertTrue(second_idle["ok"], second_idle)
        self.assertTrue(second_history["ok"], second_history)
        self.assertNotEqual(item_id, followup_item_id)
        self.assertEqual(len(observation["providerRequests"]), 3)
        self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE" for message in second_history["result"]["messages"]))
        self.assertEqual(observation["providerResponses"][2][0]["choices"][0]["delta"]["content"], "NEXT_DONE")
        self.assertTrue(any(message.get("role") == "user" and "NEXT" in str(message.get("content")) for message in observation["providerRequests"][2]["body"]["messages"]))
        self.assertEqual(observation["listenersFinal"], {"allowedAccepts": 0, "allowedRequests": [], "blockedAccepts": 0, "blockedRequests": []})

    def _run_agent_case(self, name, policy, command, expected_code=None, marker=None, cli_host=None, startup_env=None, public_evidence=None, assert_calls=True, argv_prefix=None):
        session_id = "net-" + name + "-" + uuid.uuid4().hex[:8]
        item_id = "item-" + name + "-" + uuid.uuid4().hex[:8]
        self.provider.call_id = "call-" + uuid.uuid4().hex[:12]
        self.provider.call_arguments = {"command": command, "timeout": 5000}
        with self.provider.lock:
            provider_start = len(self.provider.requests)
            response_start = len(self.provider.responses)
        with self.upstream.lock:
            upstream_start = len(self.upstream.observations)
        database = self.artifacts / f"{name}-{uuid.uuid4().hex}.db"
        argv = [*(argv_prefix or []), *self._argv(database, policy, cli_host=cli_host)]
        observation = {"name": name, "argv": argv, "profile": json.loads(policy.read_text(encoding="utf-8")), "sessionID": session_id, "itemID": item_id, "command": command, "providerRequests": [], "upstream": [], "calls": [], "events": [], "frames": [], "history": None, "cleanup": None, "marker": str(marker) if marker else None}
        if startup_env is not None:
            observation["startupEnv"] = dict(startup_env)
        if public_evidence:
            observation.update(public_evidence)
        record = {"expected": {"code": expected_code}, "observed": observation}
        self.manifest["cases"].append(record)
        self._save()
        agent = Agent(argv, self.artifacts, "network-" + name + "-" + uuid.uuid4().hex[:8])
        self.addCleanup(self._close_agent, agent, observation)
        ready_started = time.monotonic()
        observation["readyStartedAt"] = ready_started
        self._save()
        self._start_agent(agent, startup_env)
        observation["readyWaitSeconds"] = time.monotonic() - ready_started
        self._save()
        created = agent.send("session.create", sessionID=session_id)
        execution_started = time.monotonic()
        prompted = agent.send("session.prompt", sessionID=session_id, itemID=item_id, text=json.dumps({"kind": "plain", "text": "NET " + name}), resume=True)
        observation["executionStartedAt"] = execution_started
        self._wait_provider_count(provider_start + 1, execution_started + 15)
        idle = agent.send("session.awaitIdle", sessionID=session_id, _deadline=time.monotonic() + 15)
        history = agent.send("session.history", sessionID=session_id)
        observation["calls"] = [created, prompted, idle, history]
        observation["events"] = list(agent.events)
        observation["frames"] = list(agent.frames)
        observation["history"] = history
        with self.provider.lock:
            observation["providerRequests"] = list(self.provider.requests[provider_start:])
            observation["providerResponses"] = list(self.provider.responses[response_start:])
        with self.upstream.lock:
            observation["upstream"] = list(self.upstream.observations[upstream_start:])
        if marker:
            observation["markerExists"] = marker.exists()
        observation["transportCapture"] = {
            "stdout": str(agent.output),
            "stdoutBytes": agent.output.stat().st_size if agent.output.exists() else None,
            "stderr": str(agent.error_output),
            "stderrBytes": agent.error_output.stat().st_size if agent.error_output.exists() else None,
            "processExit": agent.process.poll() if agent.process else None,
            "testNamespace": os.readlink("/proc/self/ns/net"),
        }
        observation["elapsed"] = time.monotonic() - execution_started
        self._save()
        if assert_calls:
            self.assertTrue(created["ok"], created)
            self.assertTrue(prompted["ok"], prompted)
            self.assertTrue(idle["ok"], idle)
            self.assertTrue(history["ok"], history)
        return observation

    def _start_agent(self, agent, overrides=None):
        if not overrides:
            agent.start()
            return
        original = {key: os.environ.get(key) for key in overrides}
        try:
            os.environ.update(overrides)
            agent.start()
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                    continue
                os.environ[key] = value

    def _capture_agent_close(self, agent, observation):
        try:
            receipt = agent.close()
        except Exception as error:
            receipt = {"error": f"{type(error).__name__}: {error}"}
        observation["cleanup"] = receipt
        observation["cleanupCaptured"] = True
        self.manifest["cleanup"].append({"kind": "agent.close", "case": observation["name"], "result": receipt})
        self._save()
        return receipt

    def _record_outer_lang_after_cleanup(self, holder):
        after = os.environ.get("LANG")
        unchanged = after == holder["before"]
        result = {"kind": "outer-lang-after-agent-cleanup", "before": holder["before"], "after": after, "unchanged": unchanged}
        if holder.get("observation") is not None:
            holder["observation"]["outerLANGAfterCleanup"] = after
        self.manifest["cleanup"].append(result)
        self._save()
        if not unchanged:
            raise AssertionError("outer LANG changed during the Agent lifecycle")

    def _record_secret_membership_after_cleanup(self, holder):
        after = holder["key"] in os.environ
        unchanged = after == holder["before"]
        result = {"kind": "outer-secret-membership-after-agent-cleanup", "key": holder["key"], "presentBefore": holder["before"], "presentAfter": after, "unchanged": unchanged}
        if holder.get("observation") is not None:
            holder["observation"]["secretPresentAfterCleanup"] = after
        self.manifest["cleanup"].append(result)
        self._save()
        if not unchanged:
            raise AssertionError("outer secret-key membership changed during the Agent lifecycle")

    def _close_agent(self, agent, observation):
        receipt = observation.get("cleanup")
        if receipt is None:
            receipt = self._capture_agent_close(agent, observation)
        natural = isinstance(receipt, dict) and receipt.get("reply", {}).get("ok") is True and receipt.get("exit") == 0 and receipt.get("elapsed", 999) <= 10 and receipt.get("fallback") is None and not receipt.get("errors") and all(receipt.get(key) is True for key in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed"))
        if not natural:
            raise AssertionError(f"Agent cleanup was not a successful natural close for {observation['name']}")

    def _wait_provider_count(self, count, deadline):
        while time.monotonic() < deadline:
            with self.provider.lock:
                if len(self.provider.requests) >= count:
                    return
            time.sleep(0.02)
        self.fail(f"fixture provider did not receive {count} request(s) before deadline")

    def test_allowed_private_destination_and_capability_guard(self):
        port = self.upstream.server_address[1]
        allow_policy = self._policy("allow", port=port)
        success = self._run_agent_case("allow", allow_policy, self._snippet_command(port))
        self._save()
        self.assertEqual(len(success["providerRequests"]), 2)
        self.assertEqual(len(success["upstream"]), 1)
        self.assertEqual((success["upstream"][0]["method"], success["upstream"][0]["path"]), ("GET", "/"))
        headers = {k.lower(): v for k, v in success["upstream"][0]["headers"].items()}
        witness = headers.get("x-fixture-netns", "")
        self.assertRegex(witness, r"^net:\[\d+\]$")
        self.assertNotEqual(witness, os.readlink("/proc/self/ns/net"))
        self.assertEqual(self._shell_result(success), {"stdout": "PB_ALLOWED\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        self.assertEqual(self._assistant_continuation(success), "NET_DONE")
        self.assertEqual(len(success["providerRequests"]), 2)
        completed = [entry["frame"] for entry in success["events"] if entry.get("frame", {}).get("event") == "tool.completed"]
        self.assertEqual(len(completed), 1)
        first_call = self._shell_call(success)
        self.assertEqual(first_call["id"], self.provider.call_id)
        self.assertEqual(first_call["function"]["name"], "shell")
        self.assertEqual(json.loads(first_call["function"]["arguments"]), {"command": self._snippet_command(port), "timeout": 5000})
        self.assertEqual(completed[0].get("callID"), first_call["id"])
        shell_result = self._shell_result(success)
        self.assertEqual(json.loads(completed[0].get("content", "{}")), shell_result)
        second_request = success["providerRequests"][1]["body"]
        returned_tool = next(message for message in second_request["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == first_call["id"])
        history_tool = self._history_tool(success, first_call["id"])
        self.assertEqual(returned_tool.get("content"), history_tool.get("content"))
        self.assertEqual(self._assistant_continuation(success), "NET_DONE")

        marker = self.project / ("network-guard-" + uuid.uuid4().hex + ".txt")
        self.assertFalse(marker.exists())
        guard = self._run_agent_case("unavailable", allow_policy, f"printf 'UNEXPECTED\\n' > {shlex.quote(str(marker))}", "NETWORK_POLICY_UNAVAILABLE", marker, cli_host=self.unavailable_host)
        self._save()
        self.assertFalse(guard["markerExists"])
        self.assertEqual(guard["upstream"], [])
        self.assertEqual(len(guard["providerRequests"]), 2)
        self.assertFalse(self._has_event(guard, "tool.started"))
        self.assertEqual(self._tool_error_code(guard), "NETWORK_POLICY_UNAVAILABLE")
        guard_call = self._shell_call(guard)
        self.assertEqual(guard_call["id"], self.provider.call_id)
        self.assertEqual(guard_call["function"]["name"], "shell")
        self.assertEqual(json.loads(guard_call["function"]["arguments"]), {"command": f"printf 'UNEXPECTED\\n' > {shlex.quote(str(marker))}", "timeout": 5000})
        guard_tool = self._history_tool(guard, guard_call["id"])
        guard_second = guard["providerRequests"][1]["body"]
        guard_returned = next(message for message in guard_second["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == guard_call["id"])
        self.assertEqual(guard_returned.get("content"), guard_tool.get("content"))
        self.assertEqual(self._assistant_continuation(guard), "NET_DONE")
        self._invalid_profiles_reject_before_ready()

    def test_agent_lang_is_process_scoped_and_fixture_unchanged(self):
        outer_lang_before = os.environ.get("LANG")
        outer_namespace = os.readlink("/proc/self/ns/net")
        absent_witness = self.project / ("lang-probe-no-witness-" + uuid.uuid4().hex + ".json")
        fixture_before = self._project_fixture_snapshot(absent_witness)
        port = self.upstream.server_address[1]
        policy = self._policy("allowenv", port=port)
        argv_prefix = ["/usr/bin/env", "LANG=C.UTF-8"]
        holder = {"before": outer_lang_before, "observation": None}
        self.addCleanup(self._record_outer_lang_after_cleanup, holder)
        observation = self._run_agent_case(
            "allowenv",
            policy,
            self._lang_probe_command(outer_namespace),
            public_evidence={
                "argvPrefix": argv_prefix,
                "outerLANGBefore": outer_lang_before,
                "outerNamespace": outer_namespace,
                "fixtureBefore": fixture_before,
                "noWitnessPath": str(absent_witness),
                "listenerBefore": self._listener_snapshot(self.upstream),
            },
            assert_calls=False,
            argv_prefix=argv_prefix,
        )
        holder["observation"] = observation
        observation["outerLANGAfterRun"] = os.environ.get("LANG")
        observation["fixtureAfterRun"] = self._project_fixture_snapshot(absent_witness)
        observation["noWitnessCreated"] = absent_witness.exists()
        observation["listenerAfterRun"] = self._listener_snapshot(self.upstream)
        self._save()

        self.assertEqual(outer_lang_before, "C")
        self.assertEqual(observation["outerLANGAfterRun"], outer_lang_before)
        self.assertEqual(observation["argv"][:2], ["/usr/bin/env", "LANG=C.UTF-8"])
        self.assertEqual(observation["profile"]["allow"], [{"host": ENDPOINT_HOST, "ports": [port], "private": True}])
        self.assertEqual(observation["fixtureBefore"], observation["fixtureAfterRun"])
        self.assertFalse(observation["noWitnessCreated"])
        self.assertEqual(observation["listenerBefore"], {"accepts": 0, "requests": []})
        self.assertEqual(observation["listenerAfterRun"], {"accepts": 0, "requests": []})
        self.assertTrue(all(call["ok"] for call in observation["calls"]), observation["calls"])
        self.assertEqual(len(observation["providerRequests"]), 2)
        self.assertEqual(len(observation["providerResponses"]), 2)
        call = self._shell_call(observation)
        self.assertEqual(call["id"], self.provider.call_id)
        self.assertEqual(call["function"]["name"], "shell")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": self._lang_probe_command(outer_namespace), "timeout": 5000})
        first_response_call = observation["providerResponses"][0][0]["choices"][0]["delta"]["tool_calls"][0]
        self.assertEqual(first_response_call["id"], call["id"])
        self.assertEqual(first_response_call["function"]["name"], "shell")
        self.assertEqual(json.loads(first_response_call["function"]["arguments"]), {"command": self._lang_probe_command(outer_namespace), "timeout": 5000})
        result = self._tool_result(observation)
        self.assertEqual(result, {"stdout": "C.UTF-8\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        completions = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.completed" and entry["frame"].get("callID") == call["id"]]
        self.assertEqual(len(completions), 1)
        self.assertEqual(json.loads(completions[0]["content"]), result)
        history_tool = self._history_tool(observation, call["id"])
        provider_tool = next(message for message in observation["providerRequests"][1]["body"]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call["id"])
        self.assertEqual(completions[0]["content"], history_tool["content"])
        self.assertEqual(provider_tool["content"], history_tool["content"])
        self.assertEqual(self._assistant_continuation(observation), "NET_DONE")
        self.assertEqual(observation["providerResponses"][1][0]["choices"][0]["delta"]["content"], "NET_DONE")

    def test_agent_omits_controller_secret_and_fixture_unchanged(self):
        secret_key = "OPENCODE_TEST_SECRET"
        secret_present_before = secret_key in os.environ
        outer_namespace = os.readlink("/proc/self/ns/net")
        absent_witness = self.project / ("envomit-no-witness-" + uuid.uuid4().hex + ".json")
        fixture_before = self._project_fixture_snapshot(absent_witness)
        port = self.upstream.server_address[1]
        policy = self._policy("envomit", port=port)
        argv_prefix = ["/usr/bin/env", f"{secret_key}=owned-synthetic-secret"]
        holder = {"key": secret_key, "before": secret_present_before, "observation": None}
        self.addCleanup(self._record_secret_membership_after_cleanup, holder)
        command = self._secret_absence_command(outer_namespace)
        observation = self._run_agent_case(
            "envomit",
            policy,
            command,
            public_evidence={
                "argvPrefix": argv_prefix,
                "secretKey": secret_key,
                "secretPresentBefore": secret_present_before,
                "outerNamespace": outer_namespace,
                "fixtureBefore": fixture_before,
                "noWitnessPath": str(absent_witness),
                "listenerBefore": self._listener_snapshot(self.upstream),
            },
            assert_calls=False,
            argv_prefix=argv_prefix,
        )
        holder["observation"] = observation
        observation["secretPresentAfterRun"] = secret_key in os.environ
        observation["fixtureAfterRun"] = self._project_fixture_snapshot(absent_witness)
        observation["noWitnessCreated"] = absent_witness.exists()
        observation["listenerAfterRun"] = self._listener_snapshot(self.upstream)
        self._save()

        self.assertFalse(secret_present_before)
        self.assertFalse(observation["secretPresentAfterRun"])
        self.assertEqual(observation["argv"][:2], ["/usr/bin/env", f"{secret_key}=owned-synthetic-secret"])
        self.assertEqual(observation["profile"]["allow"], [{"host": ENDPOINT_HOST, "ports": [port], "private": True}])
        self.assertEqual(observation["fixtureBefore"], observation["fixtureAfterRun"])
        self.assertFalse(observation["noWitnessCreated"])
        self.assertEqual(observation["listenerBefore"], {"accepts": 0, "requests": []})
        self.assertEqual(observation["listenerAfterRun"], {"accepts": 0, "requests": []})
        self.assertTrue(all(call["ok"] for call in observation["calls"]), observation["calls"])
        self.assertEqual(len(observation["providerRequests"]), 2)
        self.assertEqual(len(observation["providerResponses"]), 2)
        call = self._shell_call(observation)
        self.assertEqual(call["id"], self.provider.call_id)
        self.assertEqual(call["function"]["name"], "shell")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": command, "timeout": 5000})
        first_response_call = observation["providerResponses"][0][0]["choices"][0]["delta"]["tool_calls"][0]
        self.assertEqual(first_response_call["id"], call["id"])
        self.assertEqual(first_response_call["function"]["name"], "shell")
        self.assertEqual(json.loads(first_response_call["function"]["arguments"]), {"command": command, "timeout": 5000})
        result = self._tool_result(observation)
        self.assertEqual(result, {"stdout": "secret-absent=yes\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        completions = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.completed" and entry["frame"].get("callID") == call["id"]]
        self.assertEqual(len(completions), 1)
        self.assertEqual(json.loads(completions[0]["content"]), result)
        history_tool = self._history_tool(observation, call["id"])
        provider_tool = next(message for message in observation["providerRequests"][1]["body"]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call["id"])
        self.assertEqual(completions[0]["content"], history_tool["content"])
        self.assertEqual(provider_tool["content"], history_tool["content"])
        self.assertEqual(self._assistant_continuation(observation), "NET_DONE")
        self.assertEqual(observation["providerResponses"][1][0]["choices"][0]["delta"]["content"], "NET_DONE")

    def test_proxy_environment_normalization_and_denied_probe(self):
        denied = CountingHTTPServer((ENDPOINT_HOST, 0))
        self._start_owned_server(denied, "proxy-denied")
        fake_proxy = CountingHTTPServer((ENDPOINT_HOST, 0))
        self._start_owned_server(fake_proxy, "fake-proxy")
        allowed_port = self.upstream.server_address[1]
        denied_port = denied.server_address[1]
        fake_proxy_port = fake_proxy.server_address[1]
        self.assertEqual(len({allowed_port, denied_port, fake_proxy_port}), 3)
        policy = self._policy("proxy-normalization", port=allowed_port)
        witness_path = self.project / ("proxy-env-witness-" + uuid.uuid4().hex + ".json")
        synthetic_proxy = f"http://synthetic-user:synthetic-secret@{ENDPOINT_HOST}:{fake_proxy_port}"
        startup_env = {
            "HTTP_PROXY": synthetic_proxy,
            "http_proxy": synthetic_proxy,
            "HTTPS_PROXY": synthetic_proxy,
            "https_proxy": synthetic_proxy,
            "ALL_PROXY": synthetic_proxy,
            "all_proxy": synthetic_proxy,
            "NO_PROXY": f"{ENDPOINT_HOST},127.0.0.1",
            "no_proxy": f"{ENDPOINT_HOST},127.0.0.1",
        }
        command = self._environment_proxy_command(denied_port, witness_path, synthetic_proxy)
        with self.upstream.lock:
            allowed_before = {"accepts": self.upstream.accepts, "requests": list(self.upstream.observations)}
        denied_before = self._listener_snapshot(denied)
        fake_proxy_before = self._listener_snapshot(fake_proxy)
        public_evidence = {
            "allowedPort": allowed_port,
            "deniedPort": denied_port,
            "fakeProxyPort": fake_proxy_port,
            "syntheticProxy": synthetic_proxy,
            "syntheticEnvKeys": sorted(startup_env),
            "witnessPath": str(witness_path),
            "listenerBefore": {"allowed": allowed_before, "denied": denied_before, "fakeProxy": fake_proxy_before},
        }
        observation = self._run_agent_case(
            "proxy-normalization",
            policy,
            command,
            startup_env=startup_env,
            public_evidence=public_evidence,
            assert_calls=False,
        )
        observation["commandWitness"] = json.loads(witness_path.read_text(encoding="utf-8")) if witness_path.exists() else None
        observation["listenersFinal"] = {
            "allowed": self._listener_snapshot(self.upstream),
            "denied": self._listener_snapshot(denied),
            "fakeProxy": self._listener_snapshot(fake_proxy),
        }
        self._save()

        self.assertTrue(all(call["ok"] for call in observation["calls"]), observation["calls"])
        self.assertEqual(observation["profile"]["allow"], [{"host": ENDPOINT_HOST, "ports": [allowed_port], "private": True}])
        self.assertEqual(len(observation["providerRequests"]), 2)
        self.assertEqual(len(observation["providerResponses"]), 2)
        witness = observation["commandWitness"]
        self.assertIsNotNone(witness)
        self.assertEqual(witness["stage"], "request_refused")
        self.assertEqual(witness["effective"], {"HTTP_PROXY": "http://127.0.0.1:18080", "http_proxy": "http://127.0.0.1:18080", "HTTPS_PROXY": "http://127.0.0.1:18080", "https_proxy": "http://127.0.0.1:18080", "NO_PROXY": "", "no_proxy": "", "ALL_PROXY": None, "all_proxy": None})
        self.assertFalse(witness["credentialVisible"])
        self.assertRegex(witness["namespace"], r"^net:\[\d+\]$")
        self.assertNotEqual(witness["namespace"], observation["transportCapture"]["testNamespace"])
        self.assertIn(witness["causeClass"], ("http.client.RemoteDisconnected", "builtins.ConnectionResetError"))
        self.assertTrue(witness["errorReason"])
        self.assertTrue(witness["causeReason"])
        self.assertTrue(witness["refusal"])
        self.assertEqual(observation["listenersFinal"], {"allowed": {"accepts": 0, "requests": []}, "denied": {"accepts": 0, "requests": []}, "fakeProxy": {"accepts": 0, "requests": []}})
        call = self._shell_call(observation)
        self.assertEqual(call["id"], self.provider.call_id)
        self.assertEqual(call["function"]["name"], "shell")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": command, "timeout": 5000})
        first_response_call = observation["providerResponses"][0][0]["choices"][0]["delta"]["tool_calls"][0]
        self.assertEqual(first_response_call["id"], call["id"])
        self.assertEqual(first_response_call["function"]["name"], call["function"]["name"])
        self.assertEqual(json.loads(first_response_call["function"]["arguments"]), json.loads(call["function"]["arguments"]))
        result = self._tool_result(observation)
        self.assertEqual(result, {"stdout": "PROXY_DENIED\n", "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        completions = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.completed" and entry["frame"].get("callID") == call["id"]]
        self.assertEqual(len(completions), 1)
        self.assertEqual(json.loads(completions[0]["content"]), result)
        stdout_events = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stdout"]
        stderr_events = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stderr"]
        self.assertEqual("".join(frame.get("text", "") for frame in stdout_events), "PROXY_DENIED\n")
        self.assertEqual("".join(frame.get("text", "") for frame in stderr_events), "")
        history_tool = self._history_tool(observation, call["id"])
        provider_tool = next(message for message in observation["providerRequests"][1]["body"]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call["id"])
        self.assertEqual(completions[0]["content"], history_tool["content"])
        self.assertEqual(provider_tool["content"], history_tool["content"])
        self.assertEqual(self._assistant_continuation(observation), "NET_DONE")
        self.assertEqual(observation["providerResponses"][1][0]["choices"][0]["delta"]["content"], "NET_DONE")

    def test_redirect_to_denied_destination_is_followed_and_blocked(self):
        denied = CountingHTTPServer((ENDPOINT_HOST, 0))
        self._start_owned_server(denied, "redirect-denied")
        allowed_port = self.upstream.server_address[1]
        denied_port = denied.server_address[1]
        self.assertNotEqual(allowed_port, denied_port)
        initial_url = f"http://{ENDPOINT_HOST}:{allowed_port}/start"
        denied_url = f"http://{ENDPOINT_HOST}:{denied_port}/final"
        self.upstream.redirect_to = denied_url
        policy = self._policy("redirect-deny", port=allowed_port)
        witness_path = self.project / ("redirect-witness-" + uuid.uuid4().hex + ".json")
        command = self._redirect_probe_command(allowed_port, denied_port, witness_path)
        public_evidence = {
            "allowedPort": allowed_port,
            "deniedPort": denied_port,
            "initialURL": initial_url,
            "deniedURL": denied_url,
            "witnessPath": str(witness_path),
            "sourceBefore": self._listener_snapshot(self.upstream),
            "deniedBefore": self._listener_snapshot(denied),
        }
        observation = self._run_agent_case("redirect-deny", policy, command, public_evidence=public_evidence, assert_calls=False)
        observation["commandWitness"] = json.loads(witness_path.read_text(encoding="utf-8")) if witness_path.exists() else None
        observation["sourceFinal"] = self._listener_snapshot(self.upstream)
        observation["deniedFinal"] = self._listener_snapshot(denied)
        self._save()

        self.assertTrue(all(call["ok"] for call in observation["calls"]), observation["calls"])
        self.assertEqual(observation["profile"]["allow"], [{"host": ENDPOINT_HOST, "ports": [allowed_port], "private": True}])
        self.assertEqual(len(observation["providerRequests"]), 2)
        self.assertEqual(len(observation["providerResponses"]), 2)
        self.assertEqual(observation["sourceBefore"], {"accepts": 0, "requests": []})
        self.assertEqual(observation["sourceFinal"]["accepts"], 1)
        self.assertEqual(len(observation["sourceFinal"]["requests"]), 1)
        source_request = observation["sourceFinal"]["requests"][0]
        self.assertEqual((source_request["method"], source_request["path"], source_request["status"], source_request["location"], source_request["contentLength"]), ("GET", "/start", 302, denied_url, "0"))
        self.assertEqual(observation["deniedFinal"], {"accepts": 0, "requests": []})
        witness = observation["commandWitness"]
        self.assertIsNotNone(witness)
        self.assertEqual(witness["stage"], "request_refused")
        self.assertRegex(witness["namespace"], r"^net:\[\d+\]$")
        self.assertNotEqual(witness["namespace"], observation["transportCapture"]["testNamespace"])
        self.assertEqual(witness["redirects"], [{"status": 302, "method": "GET", "from": initial_url, "location": denied_url, "contentLength": "0", "to": denied_url}])
        self.assertEqual(witness["attempted"], [{"method": "GET", "url": initial_url}, {"method": "GET", "url": denied_url}])
        self.assertIn(witness["causeClass"], ("http.client.RemoteDisconnected", "builtins.ConnectionResetError"))
        self.assertTrue(witness["errorReason"])
        self.assertTrue(witness["causeReason"])
        self.assertTrue(witness["refusal"])
        call = self._shell_call(observation)
        self.assertEqual(call["id"], self.provider.call_id)
        self.assertEqual(call["function"]["name"], "shell")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"command": command, "timeout": 5000})
        first_response_call = observation["providerResponses"][0][0]["choices"][0]["delta"]["tool_calls"][0]
        self.assertEqual(first_response_call["id"], call["id"])
        self.assertEqual(first_response_call["function"]["name"], call["function"]["name"])
        self.assertEqual(json.loads(first_response_call["function"]["arguments"]), json.loads(call["function"]["arguments"]))
        expected_stdout = json.dumps({"redirects": 1, "attempted": [initial_url, denied_url], "denied": True}, separators=(",", ":")) + "\n"
        result = self._tool_result(observation)
        self.assertEqual(result, {"stdout": expected_stdout, "stderr": "", "exit": 0, "signal": None, "timedOut": False, "cancelled": False, "truncated": False})
        completions = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.completed" and entry["frame"].get("callID") == call["id"]]
        self.assertEqual(len(completions), 1)
        self.assertEqual(json.loads(completions[0]["content"]), result)
        stdout_events = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stdout"]
        stderr_events = [entry["frame"] for entry in observation["events"] if entry.get("frame", {}).get("event") == "tool.output" and entry["frame"].get("callID") == call["id"] and entry["frame"].get("stream") == "stderr"]
        self.assertEqual("".join(frame.get("text", "") for frame in stdout_events), expected_stdout)
        self.assertEqual("".join(frame.get("text", "") for frame in stderr_events), "")
        history_tool = self._history_tool(observation, call["id"])
        provider_tool = next(message for message in observation["providerRequests"][1]["body"]["messages"] if message.get("role") == "tool" and message.get("tool_call_id") == call["id"])
        self.assertEqual(completions[0]["content"], history_tool["content"])
        self.assertEqual(provider_tool["content"], history_tool["content"])
        self.assertEqual(self._assistant_continuation(observation), "NET_DONE")
        self.assertEqual(observation["providerResponses"][1][0]["choices"][0]["delta"]["content"], "NET_DONE")

    def _invalid_profiles_reject_before_ready(self):
        base = self._policy("invalid-base")
        malformed = self.artifacts / ("malformed-" + uuid.uuid4().hex + ".json")
        malformed.write_text("{broken", encoding="utf-8")
        cases = [("malformed", malformed, ()), ("incompatible-mode", base, ("--tool-policy", "read"))]
        with self.provider.lock:
            provider_start = len(self.provider.requests)
        for name, policy, extra in cases:
            argv = self._argv(self.artifacts / f"{name}-{uuid.uuid4().hex}.db", policy, extra)
            completed = subprocess.run(argv, cwd=self.project, capture_output=True, text=True, timeout=70, check=False)
            observed = {"name": name, "argv": argv, "exitCode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr, "readySeen": "event:ready" in completed.stdout or '"event":"ready"' in completed.stdout, "providerRequests": []}
            with self.provider.lock:
                observed["providerRequests"] = list(self.provider.requests[provider_start:])
            self.manifest["cases"].append({"expected": {"exitCode": 2, "error": "INVALID_ARGUMENTS", "readySeen": False}, "observed": observed})
            self._save()
            self.assertEqual(completed.returncode, 2, observed)
            self.assertIn("INVALID_ARGUMENTS", completed.stdout + completed.stderr, observed)
            self.assertFalse(observed["readySeen"], observed)
            self.assertEqual(observed["providerRequests"], [], observed)

    def _shell_result(self, observation):
        return self._tool_result(observation)

    def _tool_result(self, observation):
        call = self._shell_call(observation)
        if call is None:
            return None
        tool = self._history_tool(observation, call["id"])
        return json.loads(tool.get("content", "{}")) if tool else None

    def _shell_call(self, observation):
        messages = observation["history"].get("result", {}).get("messages", [])
        for message in reversed(messages):
            for call in message.get("tool_calls", []):
                if call.get("function", {}).get("name") == "shell":
                    return call
        return None

    def _history_tool(self, observation, call_id):
        return next((message for message in reversed(observation["history"].get("result", {}).get("messages", [])) if message.get("role") == "tool" and message.get("tool_call_id") == call_id), None)

    def _assistant_continuation(self, observation):
        for message in reversed(observation["history"].get("result", {}).get("messages", [])):
            if message.get("role") == "assistant" and message.get("content") == "NET_DONE":
                return message["content"]
        return None

    def _tool_error_code(self, observation):
        for entry in reversed(observation["events"]):
            frame = entry.get("frame", {})
            if frame.get("event") == "tool.completed" and isinstance(frame.get("output"), dict):
                return frame["output"].get("code")
        value = self._tool_result(observation)
        return value.get("code") if value else None

    def _has_event(self, observation, name):
        return any(entry.get("frame", {}).get("event") == name for entry in observation["events"])

if __name__ == "__main__":
    unittest.main()
