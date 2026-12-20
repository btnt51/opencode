"""Public HTTP/CLI checks for Claude Agent model discovery and generation."""

import base64
import json
import os
import queue
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

TOKEN = "RustClaudeAgentTestToken0123456789"
MESSAGES = (
    "Claude Code is not installed. Install it, then run `claude auth login`.",
    "Claude Agent SDK isn't installed. Install @anthropic-ai/claude-agent-sdk to use Claude Agent.",
    "Claude Code is not logged in. Run `claude auth login` in a terminal.",
)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def http(url, method="GET", body=None):
    raw = None if body is None else json.dumps(body).encode()
    auth = base64.b64encode(f"opencode:{TOKEN}".encode()).decode()
    req = urllib.request.Request(url, data=raw, method=method, headers={
        "Authorization": f"Basic {auth}", "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            data = response.read()
            return response.status, json.loads(data) if data else None
    except urllib.error.HTTPError as error:
        data = error.read()
        return error.code, json.loads(data) if data else None


def make_claude(temp):
    path = temp / "claude-test-shim.py"
    path.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
base = Path(__file__).parent
selected = "default"
with (base / "claude-calls.jsonl").open("a") as log:
    keys = ["ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "API_TIMEOUT_MS",
            "CLAUDE_STREAM_IDLE_TIMEOUT_MS", "ANTHROPIC_CUSTOM_HEADERS", "CLAUDE_CODE_EXTRA_BODY"]
    log.write(json.dumps({"argv":sys.argv[1:],"env":{key:os.environ[key]
        for key in keys if key in os.environ}}) + "\\n"); log.flush()
for line in sys.stdin:
    try: value = json.loads(line)
    except json.JSONDecodeError: continue
    if value.get("type") == "user":
        text = json.dumps(value)
        answer = ("SECOND_ANSWER" if "UNIQUE2" in text else
                  "SONNET_ANSWER" if "DISABLED_SONNET" in text else
                  "OWN_ANSWER" if "UNIQUE" in text else "LILAC-HERON-TEST")
        split = 7
        assistant_usage = {"input_tokens":2,"cache_creation_input_tokens":588,"cache_read_input_tokens":0,
          "cache_creation":{"ephemeral_5m_input_tokens":0,"ephemeral_1h_input_tokens":588},
          "output_tokens":4,"service_tier":"standard","inference_geo":"global","speed":"standard"}
        result_usage = {"input_tokens":2,"cache_creation_input_tokens":588,"cache_read_input_tokens":0,
          "output_tokens":141,"output_tokens_details":{"thinking_tokens":131},
          "server_tool_use":{"web_search_requests":0,"web_fetch_requests":0},"service_tier":"standard",
          "cache_creation":{"ephemeral_1h_input_tokens":588,"ephemeral_5m_input_tokens":0},
          "inference_geo":"global","iterations":[],"speed":"standard","fallback_credit":None}
        session_id = "15c0088e-f9e7-4175-9cfb-e929bdcabad6"
        message_id = "msg_011Cg6z6pkGheXAYfKh9H8vK"
        generation_model = "claude-sonnet-5-5" if "DISABLED_SONNET" in text else "claude-haiku-5-5"
        events = [
          {"type":"stream_event","event":{"type":"message_start","message":{
           "model":generation_model,"id":message_id,"type":"message","role":"assistant","content":[],
           "container":None,"stop_reason":None,"stop_sequence":None,"stop_details":None,
           "usage":assistant_usage,"input_transformations":[],"diagnostics":None,"context_management":None}},
           "session_id":session_id,"parent_tool_use_id":None,"uuid":"3cb4d690-fe95-4f2e-b4c4-56805e80810c",
           "api_message_id":message_id},
          {"type":"stream_event","event":{"type":"content_block_stop","index":0},
           "session_id":session_id,"parent_tool_use_id":None,"uuid":"2834c6fa-aab8-47c2-9ff1-8b21b70a6b40",
           "api_message_id":message_id},
          {"type":"stream_event","event":{"type":"content_block_start","index":1,
           "content_block":{"type":"text","text":""}},"session_id":session_id,"parent_tool_use_id":None,
           "uuid":"1d06a9e3-0fb2-406d-a6f4-d5e4ac7c9f39","api_message_id":message_id},
          {"type":"stream_event","event":{"type":"content_block_delta","index":1,
           "delta":{"type":"text_delta","text":answer[:split]}},"session_id":session_id,
           "parent_tool_use_id":None,"uuid":"43e4367d-9955-4bc7-b9ee-776c5923d387","api_message_id":message_id},
          {"type":"stream_event","event":{"type":"content_block_delta","index":1,
           "delta":{"type":"text_delta","text":answer[split:]}},"session_id":session_id,
           "parent_tool_use_id":None,"uuid":"be8362b6-6e7a-45c6-83c5-4d372465f7e6","api_message_id":message_id},
          {"type":"assistant","message":{"model":generation_model,"id":message_id,
           "type":"message","role":"assistant","content":[{"type":"text","text":answer}],
           "container":None,"stop_reason":None,"stop_sequence":None,"stop_details":None,
           "usage":assistant_usage,"input_transformations":[],"diagnostics":None,"context_management":None},
           "parent_tool_use_id":None,"session_id":session_id,"uuid":"1d7741e8-479f-4dc9-a4d8-10c1e531b4ff",
           "timestamp":"2026-10-17T02:01:40.270Z","request_id":"req_011Cg6z6pDGpxCgpFQF9WUHU"},
          {"type":"stream_event","event":{"type":"content_block_stop","index":1},"session_id":session_id,
           "parent_tool_use_id":None,"uuid":"9761aefc-b160-461c-86cb-4c833c00e008","api_message_id":message_id},
          {"type":"stream_event","event":{"type":"message_delta","delta":{"stop_reason":"end_turn",
           "stop_sequence":None,"stop_details":None,"container":None},"usage":result_usage,
           "context_management":{"applied_edits":[]}},"session_id":session_id,"parent_tool_use_id":None,
           "uuid":"c340569d-cf84-4f0f-b3bb-8234f35e335c","api_message_id":message_id},
          {"type":"stream_event","event":{"type":"message_stop"},"session_id":session_id,
           "parent_tool_use_id":None,"uuid":"4a6b6e20-4306-4d1b-8573-eed961cc5989","api_message_id":message_id},
          {"duration_api_ms":2260,"stop_reason":"end_turn","session_id":session_id,"total_cost_usd":0.0003222,
           "usage":result_usage,"modelUsage":{"claude-haiku-5-5":{"inputTokens":1211,"outputTokens":167,
           "cacheReadInputTokens":0,"cacheCreationInputTokens":588,"webSearchRequests":0,"costUSD":0.0003222,
           "contextWindow":1000000,"maxOutputTokens":128000,"thinkingTokens":131,"canonicalModel":"claude-haiku-5-5",
           "provider":"firstParty","costBasis":"list"}},"permission_denials":[],"terminal_reason":"completed",
           "fast_mode_state":"off","fast_mode_disabled_reason":"sdk_opt_in_required",
           "subagent_stats":{"spawned":0,"requested":{"background":0,"foreground":0,"unset":0},
           "started_in_background":0,"max_depth":0,"spawned_by_subagents":0,"completed":0,"failed":0,
           "killed":{"parent":0,"user":0,"system":0},"refused":{"depth_limit":0,"concurrency_limit":0,
           "budget":0},"by_type":{}},"safety_stops":0,"is_error":False,"num_turns":1,"subtype":"success",
           "api_error_status":None,"result":answer,"duration_ms":1500,
           "uuid":"d7d7684c-4e6f-45db-90db-98d4aa844b14","ttft_ms":1479,"type":"result","ttft_stream_ms":854,
           "time_to_request_ms":100,"first_content_frame_ms":854,
           "user_message_uuid":"25451682-de7c-4229-a46e-518dc22d239e",
           "user_message_uuids":["25451682-de7c-4229-a46e-518dc22d239e"],
           "request_sent_wall_ms":1792202498888,"first_request_input_tokens":590,"queued_turn_count":0,
           "result_index":0}]
        for event in events: print(json.dumps(event), flush=True)
        continue
    if value.get("type") != "control_request": continue
    request = value.get("request", {})
    subtype = request.get("subtype")
    phase = json.loads((base / "claude-state.json").read_text()).get("phase", 1)
    if subtype == "initialize":
        models = [
          {"value":"default","resolvedModel":"claude-opus-5-5","displayName":"Default",
           "supportsEffort":True,"supportedEffortLevels":["low","medium","high"]},
          {"value":"sonnet","resolvedModel":"claude-sonnet-5-5","displayName":"Sonnet",
           "supportsEffort":True,"supportedEffortLevels":["low","medium","high"]},
          {"value":"haiku","resolvedModel":"claude-haiku-5-5","displayName":"Haiku",
           "supportsEffort":True,"supportedEffortLevels":["low","medium","high"]}]
        if phase >= 2: models.append({"value":"new-model","resolvedModel":"claude-new","displayName":"New model"})
        state_data = json.loads((base / "claude-state.json").read_text())
        response = {"claude_code_version":"2.1.302" if phase == 1 else "2.1.256",
                    "account":state_data.get("account", {"email":"fixture@example.invalid"}),"models":models}
        if state_data.get("logged_out"):
            response["account"] = {"tokenSource":"none"}
    elif subtype == "get_context_usage":
        response = ({"rawMaxTokens":200000} if phase >= 2 and "new-model" in json.dumps(selected)
                    else {} if phase >= 2 else {"rawMaxTokens":1000000})
    else:
        response = {}
    if subtype == "set_model":
        selected = request.get("model", request.get("model_name", "default"))
        if isinstance(selected, dict): selected = selected.get("id", selected.get("model", "default"))
    print(json.dumps({"type":"control_response","response":{"subtype":"success",
          "request_id":value.get("request_id"),"response":response}}), flush=True)
''')
    path.chmod(0o755)
    (temp / "claude-state.json").write_text('{"phase":1}')
    return path


def start_server(temp, host, config=None, claude=None, reuse=False, path=None, config_content=None):
    root = temp / "root"
    if not reuse:
        root.mkdir()
    for name in ("home", "xdg", "data", "tmp"):
        (temp / name).mkdir(exist_ok=True)
    env = os.environ.copy()
    env.update({"HOME": str(temp / "home"), "XDG_CONFIG_HOME": str(temp / "xdg"),
                "XDG_DATA_HOME": str(temp / "data"), "TMPDIR": str(temp / "tmp"),
                "OPENCODE_RUST_HTTP_TOKEN": TOKEN})
    if path is not None:
        env["PATH"] = str(path)
    if config:
        env["OPENCODE_CONFIG"] = str(config)
    else:
        env.pop("OPENCODE_CONFIG", None)
    if config_content is not None:
        env["OPENCODE_CONFIG_CONTENT"] = config_content
    else:
        env.pop("OPENCODE_CONFIG_CONTENT", None)
    if claude:
        env["OPENCODE_CLAUDE_PATH"] = str(claude)
    else:
        env.pop("OPENCODE_CLAUDE_PATH", None)
    port = free_port()
    process = subprocess.Popen([
        os.environ["OPENCODE_RUST_BIN"], "serve", "--db", str(temp / "server.db"),
        "--directory", str(root), "--base-url", f"http://127.0.0.1:{port}/v1",
        "--model", "fixture-default", "--bun", os.environ["OPENCODE_BUN"],
        "--host", host, "--port", "0", "--tool-policy", "none", "--timeout-ms", "15000",
        "--max-steps", "1", "--tui-compat", "on"], env=env, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, bufsize=1)
    lines = queue.Queue()
    def collect():
        for line in process.stdout:
            lines.put(line)
        lines.put(None)
    threading.Thread(target=collect, daemon=True).start()
    deadline = time.monotonic() + 70
    try:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError("candidate exited before ready JSON")
            try:
                line = lines.get(timeout=min(0.2, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if not line:
                raise AssertionError("stdout reached EOF before ready JSON")
            item = json.loads(line)
            if item.get("event") == "ready":
                return process, item["url"].rstrip("/"), root
        raise AssertionError("ready JSON was not emitted within 70 seconds")
    except BaseException:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stdout.close()
        raise


def close_server(process, url):
    if process.poll() is not None:
        process.stdout.close()
        if process.returncode != 0:
            raise AssertionError(f"candidate exited with status {process.returncode}")
        return
    req = urllib.request.Request(url + "/experimental/m2/command",
        data=b'{"id":"close","op":"close"}', method="POST",
        headers={"Authorization":f"Bearer {TOKEN}","Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            observed = response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        observed = error.code, None
    if observed != (200, {"id":"close","ok":True,"result":None}):
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        process.stdout.close()
        raise AssertionError(f"close returned unexpected response {observed}")
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill(); process.wait()
        process.stdout.close()
        raise AssertionError("candidate did not exit within 10 seconds after close")
    process.stdout.close()
    if process.returncode != 0:
        raise AssertionError(f"candidate exited with status {process.returncode}")


def claude_models(snapshot):
    return [item for item in snapshot.get("data", []) if item.get("providerID") == "claude-agent"]


def shim_calls(directory):
    path = directory / "claude-calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def wait_models(url, ids):
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        status, response = http(url + "/api/model")
        if status == 200 and response:
            found = claude_models(response)
            if ids.issubset({model.get("id") for model in found}):
                return found
        time.sleep(0.2)
    raise AssertionError(f"models {sorted(ids)} were not discovered within 70 seconds")


def wait_custom_haiku(url):
    expected_settings = {"baseURL":"http://127.0.0.1:19099/model","authToken":"fixture-token",
                         "headerTimeout":60000,"chunkTimeout":600000}
    expected_headers = {"x-team":"core","x-model":"haiku"}
    expected_body = {"metadata":{"user_id":"fixture"}}
    expected_variants = [
        {"id":"low","settings":{"effort":"low"}},
        {"id":"medium","settings":{"effort":"medium"}},
        {"id":"high","settings":{"effort":"high"}},
    ]
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        status, response = http(url + "/api/model")
        if status == 200 and response:
            found = claude_models(response)
            haiku = next((model for model in found if model.get("id") == "haiku"), None)
            if haiku:
                headers = {key.lower():value for key, value in haiku.get("headers", {}).items()}
                if (haiku.get("limit", {}).get("context") == 1000000
                        and haiku.get("capabilities") == {"tools":True,"input":["text","image","pdf"],"output":["text"]}
                        and haiku.get("variants") == expected_variants
                        and haiku.get("settings") == expected_settings
                        and headers == expected_headers
                        and haiku.get("body") == expected_body):
                    return found
        time.sleep(0.2)
    raise AssertionError("configured haiku settings and discovered model fields did not appear together")


def wait_integration(url):
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        status, result = http(url + "/api/integration/claude-agent")
        if status == 200 and result and result.get("data", {}).get("id"):
            return result
        time.sleep(0.2)
    raise AssertionError("integration data.id did not become available within 70 seconds")


def connect(url):
    status, _ = http(url + "/api/integration/claude-agent/connect/external", "POST",
                     {"methodID":"claude-login"})
    if status != 204:
        raise AssertionError(f"external connect returned HTTP {status}")


def wait_needs_auth(url, expected):
    deadline = time.monotonic() + 70
    actual = None
    while time.monotonic() < deadline:
        status, result = http(url + "/api/integration/claude-agent")
        if status == 200 and result:
            connections = result.get("data", {}).get("connections", [])
            if connections:
                actual = connections[0].get("status", {})
                if actual.get("status") == "needs_auth":
                    message = actual.get("message")
                    if message != expected:
                        safe_actual = json.dumps(actual).replace(TOKEN, "[redacted]")
                        raise AssertionError(f"expected needs_auth message {expected!r}; got {safe_actual}")
                    return result
        time.sleep(0.2)
    safe_actual = json.dumps(actual).replace(TOKEN, "[redacted]")
    raise AssertionError(f"needs_auth status was not observed within 70 seconds; last public status: {safe_actual}")


class ClaudeAgentModels(unittest.TestCase):
    def setUp(self):
        for key in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"):
            self.assertTrue(os.environ.get(key), f"coordinator did not supply {key}")
        self.temp = tempfile.TemporaryDirectory(prefix="claude-agent-models-")
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.claude = make_claude(self.dir)
        self.process = None
        self.addCleanup(self._close)

    def _close(self):
        if self.process:
            close_server(self.process, self.url)

    def launch(self, host=None, config=None, claude=True, path=None, reuse=False, config_content=None):
        executable = self.claude if claude else None
        self.process, self.url, self.root = start_server(
            self.dir, host or os.environ["OPENCODE_BRIDGE_HOST"], config, executable, reuse, path,
            config_content)

    def test_cm02_ready_and_auth(self):
        self.launch()
        status, body = http(self.url + "/api/model")
        self.assertEqual(status, 200)
        self.assertEqual(body.get("location", {}).get("directory"), str(self.root))
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(self.url + "/api/model", timeout=5)
        self.assertEqual(error.exception.code, 401)

    def test_local_shim_protocol(self):
        inputs = [
            {"type":"control_request","request_id":"r-init","request":{"subtype":"initialize"}},
            {"type":"control_request","request_id":"r-set","request":{"subtype":"set_model","model":"sonnet"}},
            {"type":"control_request","request_id":"r-context","request":{"subtype":"get_context_usage"}},
            {"type":"user","message":{"content":"LILAC-HERON"}},
        ]
        result = subprocess.run([str(self.claude)], input="".join(json.dumps(x)+"\n" for x in inputs),
                                text=True, capture_output=True, timeout=5, check=True)
        output = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([x.get("response", {}).get("request_id") for x in output[:3]],
                         ["r-init", "r-set", "r-context"])
        initialize = output[0]["response"]["response"]
        self.assertEqual(initialize.get("claude_code_version"), "2.1.302")
        self.assertTrue({"default", "sonnet", "haiku"}.issubset(
            {item["value"] for item in initialize.get("models", [])}))
        self.assertEqual(output[1]["response"]["subtype"], "success")
        self.assertEqual(output[2]["response"]["response"].get("rawMaxTokens"), 1000000)
        utility = output[3:]
        self.assertEqual(utility[0]["event"]["type"], "message_start")
        message_id = utility[0]["event"]["message"]["id"]
        self.assertEqual(utility[0]["api_message_id"], message_id)
        self.assertEqual(utility[0]["event"]["message"]["usage"]["input_tokens"], 2)
        self.assertEqual([x.get("type") for x in output[3:]], [
            "stream_event", "stream_event", "stream_event", "stream_event", "stream_event", "assistant",
            "stream_event", "stream_event", "stream_event", "result"])
        deltas = [x["event"]["delta"]["text"] for x in output[3:]
                  if x.get("type") == "stream_event" and x.get("event", {}).get("type") == "content_block_delta"]
        assistant_text = output[8]["message"]["content"][0]["text"]
        self.assertEqual("".join(deltas), "LILAC-HERON-TEST")
        self.assertEqual(assistant_text, "LILAC-HERON-TEST")
        self.assertEqual(output[-1].get("result"), assistant_text)
        self.assertEqual(output[-1].get("subtype"), "success")

    def test_cm03_discovery_context_reconnect_and_restart(self):
        self.launch()
        self.assertEqual(claude_models(http(self.url + "/api/model")[1]), [])
        call_log = self.dir / "claude-calls.jsonl"
        self.assertFalse(call_log.exists())
        wait_integration(self.url)
        connect(self.url)
        first = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            status, item = http(self.url + "/api/model")
            self.assertEqual(status, 200)
            if claude_models(item):
                first = item; break
            time.sleep(0.2)
        self.assertIsNotNone(first)
        entries = claude_models(first)
        self.assertEqual(first.get("location", {}).get("directory"), str(self.root))
        self.assertEqual({m.get("id") for m in entries}, {"sonnet", "haiku"})
        sonnet = next(m for m in entries if m.get("id") == "sonnet")
        haiku = next(m for m in entries if m.get("id") == "haiku")
        self.assertEqual(sonnet.get("id"), "sonnet")
        self.assertEqual(haiku.get("id"), "haiku")
        self.assertEqual(sonnet.get("name"), "Sonnet")
        self.assertEqual(haiku.get("name"), "Haiku")
        for model in entries:
            self.assertEqual(model.get("modelID"), model.get("id"))
            self.assertEqual(model.get("time", {}).get("released"), 0)
            self.assertEqual(model.get("status"), "active")
            self.assertTrue(model.get("enabled"))
            self.assertEqual(model.get("limit"), {"context":1000000,"output":0})
            self.assertEqual(model.get("capabilities"), {"tools":True,"input":["text","image","pdf"],"output":["text"]})
            self.assertEqual(model.get("cost"), [])
            self.assertEqual(model.get("variants"), [
                {"id":"low","settings":{"effort":"low"}},
                {"id":"medium","settings":{"effort":"medium"}},
                {"id":"high","settings":{"effort":"high"}},
            ])
        self.assertEqual(haiku.get("family"), "claude-haiku")
        snapshot_again = http(self.url + "/api/model")[1]
        self.assertEqual(snapshot_again, first)

        (self.dir / "claude-state.json").write_text('{"phase":2}')
        connect(self.url)
        expanded = None
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            status, item = http(self.url + "/api/model")
            self.assertEqual(status, 200)
            if any(m.get("id") == "new-model" for m in claude_models(item)):
                expanded = item; break
            time.sleep(0.2)
        self.assertIsNotNone(expanded)
        expanded_models = claude_models(expanded)
        old = next(m for m in expanded_models if m.get("id") == "sonnet")
        new = next(m for m in expanded_models if m.get("id") == "new-model")
        self.assertEqual(old.get("limit", {}).get("context"), 1000000)
        self.assertEqual(new.get("limit", {}).get("context"), 200000)
        calls = (self.dir / "claude-calls.jsonl").read_text().splitlines()
        close_server(self.process, self.url)
        self.process, self.url, self.root = start_server(
            self.dir, os.environ["OPENCODE_BRIDGE_HOST"], claude=self.claude, reuse=True)
        after = http(self.url + "/api/model")[1]
        self.assertEqual(claude_models(after), expanded_models)
        self.assertEqual((self.dir / "claude-calls.jsonl").read_text().splitlines(), calls)

    def test_cm04_wire_model_and_local_answer(self):
        config = self.dir / "external-config.json"
        config.write_text(json.dumps({"providers":{"claude-agent":{
            "package":"aisdk:@opencode/claude-agent",
            "models":{"alias":{"modelID":"wire-model"}}}}}))
        self.launch(config=config)
        wait_integration(self.url)
        connect(self.url)
        status, result = http(self.url + "/api/experimental/generate/text", "POST", {
            "prompt":"UNIQUE", "model":{"providerID":"claude-agent","id":"alias"}})
        self.assertEqual(status, 200)
        self.assertEqual(result, {"data":{"text":"OWN_ANSWER"}})
        invocations = [call["argv"] for call in shim_calls(self.dir)]
        self.assertTrue(any("--model=wire-model" in argv or
                            any(argv[i] == "--model" and argv[i + 1] == "wire-model"
                                for i in range(len(argv) - 1)) for argv in invocations))

    def test_cm04_second_alias_wire_model_and_answer(self):
        config = self.dir / "external-config-second.json"
        config.write_text(json.dumps({"providers":{"claude-agent":{
            "package":"aisdk:@opencode/claude-agent",
            "models":{"alias-two":{"modelID":"wire-model-two"}}}}}))
        self.launch(config=config)
        wait_integration(self.url)
        connect(self.url)
        status, result = http(self.url + "/api/experimental/generate/text", "POST", {
            "prompt":"UNIQUE2", "model":{"providerID":"claude-agent","id":"alias-two"}})
        self.assertEqual(status, 200)
        self.assertEqual(result, {"data":{"text":"SECOND_ANSWER"}})
        invocations = [call["argv"] for call in shim_calls(self.dir)]
        self.assertTrue(any("--model=wire-model-two" in argv or
                            any(argv[i] == "--model" and argv[i + 1] == "wire-model-two"
                                for i in range(len(argv) - 1)) for argv in invocations))

    def test_cm03_custom_settings_disabled_model_and_explicit_sonnet(self):
        config = self.dir / "custom-provider-config.json"
        config.write_text(json.dumps({"providers":{"claude-agent":{
            "package":"aisdk:@opencode/claude-agent",
            "settings":{"baseURL":"http://127.0.0.1:19099/provider","authToken":"fixture-token",
                        "headerTimeout":60000,"chunkTimeout":600000},
            "headers":{"X-Team":"core"},"body":{"metadata":{"user_id":"fixture"}},
            "models":{"haiku":{"settings":{"baseURL":"http://127.0.0.1:19099/model"},
                                "headers":{"X-Model":"haiku"}},"sonnet":{"disabled":True}}}}}))
        self.launch(config=config)
        wait_integration(self.url)
        connect(self.url)
        models = wait_custom_haiku(self.url)
        self.assertEqual({model.get("id") for model in models}, {"haiku"})
        haiku = models[0]
        self.assertEqual(haiku.get("modelID"), haiku.get("id"))
        self.assertEqual(haiku.get("name"), "Haiku")
        self.assertEqual(haiku.get("limit"), {"context":1000000,"output":0})
        self.assertEqual(haiku.get("capabilities"), {"tools":True,"input":["text","image","pdf"],"output":["text"]})
        self.assertEqual(haiku.get("variants"), [
            {"id":"low","settings":{"effort":"low"}},
            {"id":"medium","settings":{"effort":"medium"}},
            {"id":"high","settings":{"effort":"high"}},
        ])
        self.assertEqual(haiku.get("settings"), {
            "baseURL":"http://127.0.0.1:19099/model","authToken":"fixture-token",
            "headerTimeout":60000,"chunkTimeout":600000,
        })
        self.assertEqual({key.lower():value for key, value in haiku.get("headers", {}).items()},
                         {"x-team":"core","x-model":"haiku"})
        self.assertEqual(haiku.get("body"), {"metadata":{"user_id":"fixture"}})
        status, response = http(self.url + "/api/experimental/generate/text", "POST", {
            "prompt":"DISABLED_SONNET", "model":{"providerID":"claude-agent","id":"sonnet"}})
        self.assertEqual(status, 200)
        self.assertEqual(response, {"data":{"text":"SONNET_ANSWER"}})

    def test_cm04_custom_base_url_child_environment(self):
        config = self.dir / "custom-environment-config.json"
        config.write_text(json.dumps({"providers":{"claude-agent":{
            "package":"aisdk:@opencode/claude-agent",
            "settings":{"baseURL":"http://127.0.0.1:19099/provider","authToken":"fixture-token",
                        "headerTimeout":60000,"chunkTimeout":600000},
            "headers":{"X-Team":"core"},"body":{"metadata":{"user_id":"fixture"}},
            "models":{"haiku":{"settings":{"baseURL":"http://127.0.0.1:19099/model"},
                                "headers":{"X-Model":"haiku"}}}}}}))
        self.launch(config=config)
        wait_integration(self.url)
        connect(self.url)
        wait_custom_haiku(self.url)
        status, response = http(self.url + "/api/experimental/generate/text", "POST", {
            "prompt":"UNIQUE", "model":{"providerID":"claude-agent","id":"haiku"}})
        self.assertEqual(status, 200)
        self.assertEqual(response, {"data":{"text":"OWN_ANSWER"}})
        calls = shim_calls(self.dir)
        discovery = next(call["env"] for call in calls
                         if call.get("env", {}).get("ANTHROPIC_BASE_URL", "").endswith("/provider"))
        self.assertEqual(discovery.get("ANTHROPIC_BASE_URL"), "http://127.0.0.1:19099/provider")
        self.assertEqual(discovery.get("ANTHROPIC_AUTH_TOKEN"), "fixture-token")
        self.assertEqual(discovery.get("API_TIMEOUT_MS"), "60000")
        self.assertEqual(discovery.get("CLAUDE_STREAM_IDLE_TIMEOUT_MS"), "600000")
        self.assertEqual(discovery.get("ANTHROPIC_CUSTOM_HEADERS"), "X-Team: core")
        self.assertEqual(json.loads(discovery.get("CLAUDE_CODE_EXTRA_BODY", "{}")),
                         {"metadata":{"user_id":"fixture"}})
        generation = next(call["env"] for call in calls
                          if call.get("env", {}).get("ANTHROPIC_BASE_URL", "").endswith("/model"))
        self.assertEqual(generation.get("ANTHROPIC_BASE_URL"), "http://127.0.0.1:19099/model")
        self.assertEqual(generation.get("ANTHROPIC_AUTH_TOKEN"), "fixture-token")
        self.assertEqual(generation.get("API_TIMEOUT_MS"), "60000")
        self.assertEqual(generation.get("CLAUDE_STREAM_IDLE_TIMEOUT_MS"), "600000")
        self.assertEqual(generation.get("ANTHROPIC_CUSTOM_HEADERS"), "X-Team: core\nX-Model: haiku")
        self.assertEqual(json.loads(generation.get("CLAUDE_CODE_EXTRA_BODY", "{}")),
                         {"metadata":{"user_id":"fixture"}})

    def assert_cost(self, account, expected, custom_base_url=False):
        (self.dir / "claude-state.json").write_text(json.dumps({"phase":1,"account":account}))
        config = None
        if custom_base_url:
            config = self.dir / "priced-custom-base-config.json"
            config.write_text(json.dumps({"providers":{"claude-agent":{
                "package":"aisdk:@opencode/claude-agent",
                "settings":{"baseURL":"http://127.0.0.1:19099/provider"}}}}))
        self.launch(config=config)
        wait_integration(self.url)
        connect(self.url)
        models = wait_models(self.url, {"sonnet"})
        sonnet = next(model for model in models if model.get("id") == "sonnet")
        self.assertEqual(sonnet.get("cost"), expected)

    def test_cm04_cost_first_party_api_key(self):
        self.assert_cost({"apiProvider":"firstParty","apiKeySource":"ANTHROPIC_API_KEY"},
                         [{"input":2,"output":10,"cache":{"read":0.1,"write":2.5}}])

    def test_cm04_cost_vertex(self):
        self.assert_cost({"apiProvider":"vertex"},
                         [{"input":2,"output":10,"cache":{"read":0.1,"write":2.5}}])

    def test_cm04_cost_subscription(self):
        self.assert_cost({"apiProvider":"firstParty"}, [])

    def test_cm04_cost_custom_base_url(self):
        self.assert_cost({"apiProvider":"firstParty","apiKeySource":"ANTHROPIC_API_KEY"}, [], True)

    def test_cm04_unknown_model_returns_exact_404_without_launch(self):
        self.launch()
        wait_integration(self.url)
        connect(self.url)
        wait_models(self.url, {"sonnet"})
        calls = shim_calls(self.dir)
        status, response = http(self.url + "/api/experimental/generate/text", "POST", {
            "prompt":"UNKNOWN_SELECTION",
            "model":{"providerID":"claude-agent","id":"fixture-missing-model"}})
        self.assertEqual(status, 404)
        self.assertEqual(response, {"_tag":"ModelNotFoundError","providerID":"claude-agent",
            "modelID":"fixture-missing-model","message":"Model not found: claude-agent/fixture-missing-model"})
        self.assertEqual(shim_calls(self.dir), calls)

    def test_cm04_connect_policy_denies_before_any_launch(self):
        policy = json.dumps({"policies":[{"action":"integration.connect","resource":"claude-agent",
                                          "effect":"deny"}]})
        self.launch(config_content=policy)
        wait_integration(self.url)
        direct_status, direct = http(self.url + "/api/integration/claude-agent")
        self.assertEqual(direct_status, 200)
        methods = direct.get("data", {}).get("methods")
        self.assertIsInstance(methods, list)
        self.assertIn("claude-login", [method.get("id") for method in methods])
        list_status, integrations = http(self.url + "/api/integration")
        self.assertEqual(list_status, 200)
        integration_ids = integrations.get("data")
        self.assertIsInstance(integration_ids, list)
        self.assertNotIn("claude-agent", [item.get("id") for item in integration_ids])
        status, response = http(self.url + "/api/integration/claude-agent/connect/external", "POST",
                                {"methodID":"claude-login"})
        self.assertEqual(status, 400)
        self.assertEqual(response, {"kind":"integration_policy",
            "message":"Blocked by configuration policy: connecting claude-agent is not allowed"})
        after_status, after = http(self.url + "/api/integration/claude-agent")
        self.assertEqual(after_status, 200)
        self.assertEqual(after.get("data", {}).get("connections"), [])
        self.assertFalse((self.dir / "claude-calls.jsonl").exists())

    def assert_needs_auth(self, case):
        host, config, claude, path = os.environ["OPENCODE_BRIDGE_HOST"], None, True, None
        if case == 0:
            no_cli = self.dir / "empty-path"; no_cli.mkdir()
            self.assertIsNone(shutil.which("claude", path=str(no_cli)))
            claude, path = False, no_cli
        elif case == 1:
            host = os.environ["OPENCODE_TEST_HOST_NO_SDK"]
        elif case == 2:
            (self.dir / "claude-state.json").write_text('{"phase":1,"logged_out":true}')
        self.launch(host=host, config=config, claude=claude, path=path)
        wait_integration(self.url)
        connect(self.url)
        result = wait_needs_auth(self.url, MESSAGES[case])
        connections = result.get("data", {}).get("connections", [])
        self.assertTrue(connections)
        self.assertTrue(all(c.get("status", {}).get("status") == "needs_auth" for c in connections))
        self.assertEqual(connections[0].get("status", {}).get("message"), MESSAGES[case])
        self.assertNotIn(TOKEN, json.dumps(result))

    def test_cm05_missing_cli(self):
        self.assert_needs_auth(0)

    def test_cm05_missing_sdk(self):
        self.assert_needs_auth(1)

    def test_cm05_logged_out(self):
        self.assert_needs_auth(2)


if __name__ == "__main__":
    unittest.main()
