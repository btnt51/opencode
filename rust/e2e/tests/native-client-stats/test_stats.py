import base64
import datetime
import http.server
import json
import os
import queue
import secrets
import statistics
import string
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo


USAGE = {
    "prompt_tokens": 10,
    "completion_tokens": 4,
    "total_tokens": 14,
    "prompt_tokens_details": {"cached_tokens": 3, "cache_write_tokens": 1},
    "completion_tokens_details": {"reasoning_tokens": 2},
    "cost": 0.25,
}


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    gate_started = threading.Event()
    gate_release = threading.Event()
    ask_completed = threading.Event()
    ask_requests = 0
    ask_lock = threading.Lock()

    def log_message(self, _format, *args):
        return

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(size))
        messages = request.get("messages", [])
        user_texts = [
            str(message.get("content", ""))
            for message in messages
            if message.get("role") == "user"
        ]
        user_text = user_texts[-1] if user_texts else ""
        scenario = next(
            (tag for tag in ("SUCCESS_SCENARIO", "FAIL_SCENARIO", "ZERO_COST", "NO_USAGE", "NO_COST", "CHILD_SCENARIO", "BLOCKED_STEP", "READ_ASK_SCENARIO") if tag in user_text),
            "ANSWER",
        )
        has_tool_result = any(message.get("role") == "tool" for message in messages)
        if scenario == "READ_ASK_SCENARIO":
            with type(self).ask_lock:
                type(self).ask_requests += 1
        if scenario == "BLOCKED_STEP":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            frame = {"id": "fixture-pending", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"content": "PENDING"}, "finish_reason": None}]}
            self.wfile.write(b"data: " + json.dumps(frame).encode() + b"\n\n")
            self.wfile.flush()
            type(self).gate_started.set()
            type(self).gate_release.wait(timeout=30)
            try:
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            self.close_connection = True
            return
        if scenario in ("SUCCESS_SCENARIO", "FAIL_SCENARIO", "READ_ASK_SCENARIO") and not has_tool_result:
            path = "missing-UNIQUE.txt" if scenario == "FAIL_SCENARIO" else "value.txt"
            tool_id = "read-fail" if scenario == "FAIL_SCENARIO" else "read-ask" if scenario == "READ_ASK_SCENARIO" else "read-ok"
            response = {
                "id": "fixture-tool-call",
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": tool_id,
                                    "type": "function",
                                    "function": {"name": "read", "arguments": json.dumps({"path": path})},
                                }
                            ]
                        },
                        "finish_reason": None,
                    }
                ],
            }
            final = {"id": "fixture-tool-finish", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]}
            self._sse([response, final], USAGE)
            if scenario == "READ_ASK_SCENARIO":
                type(self).ask_completed.set()
            return

        if scenario == "ZERO_COST":
            usage = dict(USAGE, cost=0)
        elif scenario == "NO_COST":
            usage = dict(USAGE)
            usage.pop("cost")
        elif scenario == "NO_USAGE":
            usage = None
        else:
            usage = USAGE
        response = {
            "id": "fixture-answer",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"content": "DONE"}, "finish_reason": None}],
        }
        final = {"id": "fixture-finish", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        self._sse([response, final], usage)

    def _sse(self, frames, usage):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        for frame in frames:
            self.wfile.write(b"data: " + json.dumps(frame).encode() + b"\n\n")
        if usage is not None:
            self.wfile.write(b"data: " + json.dumps({"id": "fixture-usage", "object": "chat.completion.chunk", "choices": [], "usage": usage}).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        self.close_connection = True


class EventSubscription:
    def __init__(self, url, authorization, stop_when=None):
        self.events = queue.Queue()
        self.stop_when = stop_when
        self.stop = threading.Event()
        self.error = None
        self.finished = threading.Event()
        self.request = urllib.request.Request(url, headers={"Authorization": authorization}, method="GET")
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        try:
            with urllib.request.urlopen(self.request, timeout=5) as response:
                for line in response:
                    if self.stop.is_set():
                        break
                    if line.startswith(b":"):
                        continue
                    if not line.startswith(b"data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == b"[DONE]":
                        continue
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    self.events.put(event)
                    if self.stop_when is not None and self.stop_when(event):
                        break
        except Exception as error:
            self.error = error
        finally:
            self.finished.set()

    def wait_for(self, predicate, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                event = self.events.get(timeout=min(1, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if predicate(event):
                return event
        raise AssertionError("expected public event was not observed")

    def close(self):
        self.stop.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            raise AssertionError("event subscription reader did not finish")
        if self.error is not None:
            raise AssertionError("event subscription reader failed") from self.error


class StatsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST")
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            raise unittest.SkipTest("required coordinator-provided CLI environment is unavailable")
        cls.fixture = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        cls.fixture_thread = threading.Thread(target=cls.fixture.serve_forever, daemon=True)
        cls.fixture_thread.start()
        cls.fixture_url = "http://127.0.0.1:%d/v1" % cls.fixture.server_port

    def setUp(self):
        cls = type(self)
        cls.temp = tempfile.TemporaryDirectory(prefix="native-client-stats-")
        cls.root = cls.temp.name
        cls.project = os.path.join(cls.root, "project")
        cls.empty_instructions = os.path.join(cls.root, "empty-instructions")
        cls.home = os.path.join(cls.root, "home")
        for path in (cls.project, cls.empty_instructions, cls.home):
            os.makedirs(path)
        with open(os.path.join(cls.project, "value.txt"), "w", encoding="utf-8") as file:
            file.write("old\n")
        cls.permissions = os.path.join(cls.root, "permissions.json")
        permission_effect = "ask" if self._testMethodName == "test_os10_coding_read_ask_interrupt_after_eof" else "allow"
        with open(cls.permissions, "w", encoding="utf-8") as file:
            json.dump({"projectID": "stats", "agentRules": [{"action": "read", "resource": "*", "effect": permission_effect}]}, file)
        FixtureHandler.gate_started = threading.Event()
        FixtureHandler.gate_release = threading.Event()
        FixtureHandler.ask_completed = threading.Event()
        FixtureHandler.ask_requests = 0

        alphabet = string.ascii_letters + string.digits
        cls.token = "".join(secrets.choice(alphabet) for _ in range(40))
        env = os.environ.copy()
        env.update(
            {
                "OPENCODE_RUST_HTTP_TOKEN": cls.token,
                "OPENCODE_DISABLE_FREE_MODELS": "1",
                "HOME": cls.home,
                "XDG_CONFIG_HOME": os.path.join(cls.home, "config"),
                "XDG_DATA_HOME": os.path.join(cls.home, "data"),
                "XDG_STATE_HOME": os.path.join(cls.home, "state"),
                "XDG_CACHE_HOME": os.path.join(cls.home, "cache"),
                "XDG_RUNTIME_DIR": os.path.join(cls.home, "runtime"),
            }
        )
        for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"):
            os.makedirs(env[key], exist_ok=True)
        cls.env = env
        coding = self._testMethodName in (
            "test_os08_coding_compatibility_and_tool_policy",
            "test_os09_coding_inflight_unfinished_step",
            "test_os10_coding_read_ask_interrupt_after_eof",
        )
        tui_compat = "coding" if coding else "on"
        tool_policy = "coding" if coding else "read"
        cls.command = [
            env["OPENCODE_RUST_BIN"],
            "serve",
            "--port",
            "0",
            "--db",
            os.path.join(cls.root, "state.sqlite"),
            "--directory",
            cls.project,
            "--base-url",
            cls.fixture_url,
            "--model",
            "fixture",
            "--bun",
            env["OPENCODE_BUN"],
            "--host",
            env["OPENCODE_BRIDGE_HOST"],
            "--tui-compat",
            tui_compat,
            "--model-route",
            "openai-chat",
            "--step-accounting",
            "logical",
            "--instructions",
            "v2",
            "--instruction-config",
            cls.empty_instructions,
            "--tool-policy",
            tool_policy,
            "--permission-config",
            cls.permissions,
            "--max-steps",
            "4",
        ]
        cls.basic_auth = "Basic " + base64.b64encode(("opencode:" + cls.token).encode()).decode()
        cls.project_id = None
        cls.root_sessions = []
        cls.initial_stats = None
        cls.main_stats = None
        cls.main_messages = []
        cls.observed_messages = []
        try:
            cls._start_native()
            if self._testMethodName != "test_os10_coding_read_ask_interrupt_after_eof":
                cls._create_main_scenarios()
        except Exception:
            cls._stop_native()
            cls.temp.cleanup()
            raise

    def tearDown(self):
        cls = type(self)
        cls._stop_native()
        cls.temp.cleanup()

    @classmethod
    def tearDownClass(cls):
        cls.fixture.shutdown()
        cls.fixture.server_close()
        cls.fixture_thread.join(timeout=10)

    @classmethod
    def _start_native(cls):
        cls.ready_lines = queue.Queue()
        cls.process = None
        cls.process = subprocess.Popen(
            cls.command,
            cwd=os.getcwd(),
            env=cls.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            start_new_session=True,
        )

        def capture_stdout():
            for line in cls.process.stdout:
                cls.ready_lines.put(line)

        cls.stdout_thread = threading.Thread(target=capture_stdout, daemon=True)
        cls.stdout_thread.start()
        deadline = time.monotonic() + 90
        cls.base_url = None
        while time.monotonic() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError("stats server exited before ready")
            try:
                line = cls.ready_lines.get(timeout=min(1, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("event") == "ready" and isinstance(event.get("url"), str):
                cls.base_url = event["url"].rstrip("/")
                break
        if cls.base_url is None:
            raise RuntimeError("stats server did not emit public ready event")

    @classmethod
    def _stop_native(cls):
        process = getattr(cls, "process", None)
        if process is None:
            return
        if process.poll() is None:
            try:
                request = urllib.request.Request(
                    cls.base_url + "/experimental/m2/command",
                    data=json.dumps({"id": "close", "op": "close"}).encode(),
                    headers={"Authorization": "Bearer " + cls.token, "Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(request, timeout=10).close()
                process.wait(timeout=10)
            except Exception:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
        thread = getattr(cls, "stdout_thread", None)
        if thread is not None:
            thread.join(timeout=10)
        for channel in (process.stdout, process.stderr):
            if channel is not None:
                channel.close()
        cls.process = None

    @classmethod
    def tearDownClass(cls):
        process = getattr(cls, "process", None)
        if process and process.poll() is None:
            try:
                request = urllib.request.Request(
                    cls.base_url + "/experimental/m2/command",
                    data=json.dumps({"id": "close", "op": "close"}).encode(),
                    headers={"Authorization": "Bearer " + cls.token, "Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(request, timeout=10).close()
                process.wait(timeout=10)
            except Exception:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
        fixture = getattr(cls, "fixture", None)
        if fixture:
            fixture.shutdown()
            fixture.server_close()
        temp = getattr(cls, "temp", None)
        if temp:
            temp.cleanup()

    @classmethod
    def _request(cls, method, path, body=None, auth=True, timeout=20):
        headers = {}
        if auth:
            headers["Authorization"] = cls.basic_auth
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            cls.base_url + path,
            data=None if body is None else json.dumps(body).encode(),
            headers=headers,
            method=method,
        )
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        with response:
            return response.status, response.read()

    @classmethod
    def _json(cls, method, path, body=None, auth=True):
        status, content = cls._request(method, path, body, auth)
        if status < 200 or status >= 300:
            raise AssertionError("public HTTP request failed with status %d" % status)
        return status, json.loads(content) if content else None

    @classmethod
    def _create_session(cls):
        status, response = cls._json("POST", "/api/session", {"location": {"directory": cls.project}})
        if status != 200 or not isinstance(response, dict) or not isinstance(response.get("data"), dict):
            raise AssertionError("session creation did not return the documented data object")
        session = response["data"]
        if not isinstance(session.get("id"), str):
            raise AssertionError("created session did not expose its public id")
        if cls.project_id is None and isinstance(session.get("projectID"), str):
            cls.project_id = session["projectID"]
        return session["id"]

    @classmethod
    def _prompt(cls, session_id, text):
        cls._json("POST", "/api/session/%s/prompt" % urllib.parse.quote(session_id), {"text": text, "resume": True})
        status, _ = cls._request("POST", "/api/experimental/session/%s/wait" % urllib.parse.quote(session_id))
        if status != 204:
            raise AssertionError("session wait did not return 204")
        messages = cls._messages(session_id)
        cls.observed_messages.extend(messages)
        return messages

    @classmethod
    def _messages(cls, session_id):
        _, response = cls._json("GET", "/api/session/%s/message?order=asc&limit=200" % urllib.parse.quote(session_id))
        data = response.get("data") if isinstance(response, dict) else None
        if not isinstance(data, list):
            raise AssertionError("message listing did not return public data array")
        return data

    @classmethod
    def _stats(cls, **query):
        params = dict(query)
        if cls.project_id is not None:
            params.setdefault("project", cls.project_id)
        params.setdefault("timezone", "UTC")
        params.setdefault("tools", "detail")
        path = "/api/experimental/session/stats?" + urllib.parse.urlencode(params)
        _, response = cls._json("GET", path)
        if not isinstance(response, dict) or not isinstance(response.get("data"), dict):
            raise AssertionError("stats response did not return documented data object")
        return response["data"]

    @classmethod
    def _create_main_scenarios(cls):
        cls.initial_stats = cls._stats()
        for prompt in ("SUCCESS_SCENARIO: use read on value.txt and answer", "FAIL_SCENARIO: use read on missing file and answer"):
            session_id = cls._create_session()
            cls.root_sessions.append(session_id)
            cls.main_messages.extend(cls._prompt(session_id, prompt))
        cls.main_stats = cls._stats()

    def test_os01_stats_shape_and_optional_queries(self):
        _, response = self._json("GET", "/api/experimental/session/stats")
        response = response["data"]
        self.assertIsInstance(response.get("range"), dict)
        self.assertIn("from", response["range"])
        self.assertIn("to", response["range"])
        for key in ("sessions", "subagents", "prompts", "steps", "cost", "tools", "activeDays", "streak", "activity", "models"):
            self.assertIn(key, response)
        self.assertIsInstance(response["tokens"], dict)
        for key in ("input", "output", "reasoning", "cache"):
            self.assertIn(key, response["tokens"])
        self.assertIsInstance(response["tokens"]["cache"], dict)
        for key in ("read", "write"):
            self.assertIn(key, response["tokens"]["cache"])
        optional_defaults = self._stats()
        for key in ("sessions", "subagents", "prompts", "steps", "tokens", "cost", "activeDays", "streak", "activity", "models"):
            self.assertEqual(optional_defaults[key], response[key])

    def test_os02_os03_usage_tools_and_empty_sessions(self):
        stats = self.main_stats
        self.assertEqual(stats["sessions"], 2)
        self.assertEqual(stats["prompts"], 2)
        self.assertEqual(stats["steps"], 4)
        self.assertEqual(stats["tokens"], {"input": 24, "output": 8, "reasoning": 8, "cache": {"read": 12, "write": 4}})
        self.assertEqual(stats["cost"], 1.0)
        tools = stats["tools"]
        read = next(item for item in tools.get("usage", []) if item.get("name") == "read")
        self.assertEqual({key: read.get(key) for key in ("calls", "succeeded", "failed", "unfinished")}, {"calls": 2, "succeeded": 1, "failed": 1, "unfinished": 0})
        tool_records = [content for message in self.main_messages if message.get("type") == "assistant" for content in message.get("content", []) if content.get("type") == "tool"]
        self.assertEqual(sorted(record.get("state", {}).get("status") for record in tool_records), ["completed", "error"])
        self.assertEqual({record.get("state", {}).get("input", {}).get("path") for record in tool_records}, {"value.txt", "missing-UNIQUE.txt"})

        tools_none = self._stats(tools="none")["tools"]
        self.assertEqual(tools_none, {"mode": "none"})
        tools_summary = self._stats(tools="summary")["tools"]
        self.assertEqual(tools_summary.get("totals"), {"calls": 2, "succeeded": 1, "failed": 1, "unfinished": 0})

        before_empty = self._stats()
        self._create_session()
        child = self._json("POST", "/api/session", {"location": {"directory": self.project}, "parentID": self.root_sessions[0]})[1]["data"]
        self.assertIsInstance(child.get("id"), str)
        after_empty = self._stats()
        for key in ("sessions", "subagents", "prompts", "steps", "tokens", "cost", "activeDays", "streak", "activity", "models"):
            self.assertEqual(after_empty[key], before_empty[key])

        self._prompt(child["id"], "CHILD_SCENARIO: answer this prompt")
        after_child_prompt = self._stats()
        self.assertEqual(after_child_prompt["subagents"], before_empty["subagents"] + 1)
        self.assertEqual(after_child_prompt["steps"], before_empty["steps"] + 1)
        self.assertEqual(after_child_prompt["prompts"], before_empty["prompts"])

    def test_os03_cost_zero_missing_usage_and_missing_cost(self):
        before = self._stats()
        zero_session = self._create_session()
        self._prompt(zero_session, "ZERO_COST: provide a short answer")
        after_zero = self._stats()
        self.assertEqual(after_zero["cost"], before["cost"])
        no_usage_session = self._create_session()
        self._prompt(no_usage_session, "NO_USAGE: provide a short answer")
        after_no_usage = self._stats()
        self.assertEqual(after_no_usage["tokens"], after_zero["tokens"])
        self.assertEqual(after_no_usage["cost"], after_zero["cost"])
        no_cost_session = self._create_session()
        self._prompt(no_cost_session, "NO_COST: provide a short answer")
        after = self._stats()
        self.assertEqual(after["steps"], before["steps"] + 3)
        self.assertEqual(after["tokens"]["input"], before["tokens"]["input"] + 12)
        self.assertEqual(after["tokens"]["output"], before["tokens"]["output"] + 4)
        self.assertEqual(after["tokens"]["reasoning"], before["tokens"]["reasoning"] + 4)
        self.assertEqual(after["tokens"]["cache"], {"read": before["tokens"]["cache"]["read"] + 6, "write": before["tokens"]["cache"]["write"] + 2})

    def test_os04_real_timestamp_ranges_timezone_and_streak(self):
        assistant = [message for message in self.main_messages if message.get("type") == "assistant"]
        self.assertEqual(len(assistant), 4)
        timestamps = [message["time"]["created"] for message in assistant]
        self.assertTrue(all(isinstance(value, (int, float)) for value in timestamps))
        first = min(timestamps)
        last = max(timestamps)
        from_value = first
        to_value = last + 1
        exact = self._stats(**{"from": from_value, "to": to_value})
        self.assertEqual(exact["steps"], 4)
        unique_timestamps = sorted(set(timestamps))
        if len(unique_timestamps) > 1:
            upper_exclusive = self._stats(**{"from": first, "to": unique_timestamps[1]})
            self.assertEqual(upper_exclusive["steps"], sum(1 for value in timestamps if first <= value < unique_timestamps[1]))

        exclude = self._stats(**{"from": first - 1, "to": first})
        self.assertEqual(exclude["steps"], 0)
        default = self._stats()
        self.assertIsInstance(default["range"]["from"], (int, float))
        self.assertIsInstance(default["range"]["to"], (int, float))
        eligible = [
            message["time"]["created"]
            for message in self.observed_messages
            if message.get("type") in ("user", "assistant") and message.get("time", {}).get("created", default["range"]["to"]) < default["range"]["to"]
        ]
        self.assertEqual(default["range"]["from"], min(eligible))

        activity = exact["activity"]
        self.assertEqual(activity, sorted(activity, key=lambda item: item["date"]))
        expected_activity = {}
        for timestamp in timestamps:
            date = datetime.datetime.fromtimestamp(timestamp / 1000, datetime.timezone.utc).date().isoformat()
            expected_activity[date] = expected_activity.get(date, 0) + 1
        self.assertEqual(activity, [{"date": date, "steps": steps} for date, steps in sorted(expected_activity.items())])
        self.assertEqual(exact["activeDays"], len(expected_activity))
        days = [datetime.date.fromisoformat(date) for date in sorted(expected_activity)]
        streak = maximum = 0
        previous = None
        for day in days:
            streak = streak + 1 if previous is not None and (day - previous).days == 1 else 1
            maximum = max(maximum, streak)
            previous = day
        self.assertEqual(exact["streak"], maximum)
        utc_hour = datetime.datetime.fromtimestamp(first / 1000, datetime.timezone.utc).hour
        shifted_timezone = "Pacific/Kiritimati" if utc_hour >= 10 else "Etc/GMT+12"
        shifted = self._stats(**{"from": from_value, "to": to_value, "timezone": shifted_timezone})
        self.assertEqual(shifted["steps"], exact["steps"])
        self.assertEqual(shifted["tokens"], exact["tokens"])
        shifted_expected = {}
        for timestamp in timestamps:
            date = datetime.datetime.fromtimestamp(timestamp / 1000, zoneinfo.ZoneInfo(shifted_timezone)).date().isoformat()
            shifted_expected[date] = shifted_expected.get(date, 0) + 1
        self.assertEqual(shifted["activity"], [{"date": date, "steps": steps} for date, steps in sorted(shifted_expected.items())])
        self.assertNotEqual([item["date"] for item in shifted["activity"]], [item["date"] for item in activity])

        model = next(item for item in exact["models"] if item["model"].get("providerID") == "rust" and item["model"].get("id") == "fixture")
        self.assertEqual(model["steps"], 4)
        self.assertEqual(model["tokens"], {"input": 24, "output": 8, "reasoning": 8, "cache": {"read": 12, "write": 4}})
        self.assertEqual(model["cost"], 1.0)

        read_tool = next(item for item in exact["tools"]["usage"] if item["name"] == "read")
        tool_messages = [content for message in assistant for content in message.get("content", []) if content.get("type") == "tool"]
        durations = [item["time"]["completed"] - item["time"].get("ran", item["time"]["created"]) for item in tool_messages if isinstance(item.get("time", {}).get("completed"), (int, float))]
        if durations:
            self.assertEqual(read_tool.get("durationP50"), statistics.median(durations))
        else:
            self.assertNotIn("durationP50", read_tool)

    def test_os06_unknown_and_real_project_are_read_only(self):
        timestamps = [message["time"]["created"] for message in self.observed_messages if message.get("type") in ("user", "assistant")]
        bounds = {"from": min(timestamps), "to": max(timestamps) + 1}
        before = self._stats(**bounds)
        unknown_path = "/api/experimental/session/stats?project=unknown-project&timezone=UTC&tools=detail"
        _, unknown = self._json("GET", unknown_path)
        self.assertIsInstance(unknown.get("data"), dict)
        self.assertEqual(unknown["data"]["range"]["from"], unknown["data"]["range"]["to"])
        self.assertEqual(unknown["data"]["steps"], 0)
        self.assertEqual(unknown["data"]["sessions"], 0)
        self.assertEqual(unknown["data"]["prompts"], 0)
        self.assertEqual(unknown["data"]["tokens"], {"input": 0, "output": 0, "reasoning": 0, "cache": {"read": 0, "write": 0}})
        after = self._stats(**bounds)
        self.assertEqual(after, before)
        restart_snapshot = after
        self._stop_native()
        self._start_native()
        restarted = self._stats(**bounds)
        self.assertEqual(restarted, restart_snapshot)

    def test_os07_invalid_query_and_authentication(self):
        invalid = (
            {"from": "1", "to": "1"},
            {"from": "2", "to": "1"},
            {"from": "not-a-date"},
            {"timezone": "Not/A_Real_Zone"},
            {"tools": "not-a-mode"},
        )
        for params in invalid:
            path = "/api/experimental/session/stats?" + urllib.parse.urlencode(params)
            status, _ = self._request("GET", path)
            self.assertEqual(status, 400)
        status, _ = self._request("GET", "/api/experimental/session/stats?timezone=UTC&tools=detail", auth=False)
        self.assertEqual(status, 401)

    def test_os08_coding_compatibility_and_tool_policy(self):
        stats = self._stats()
        self.assertEqual(stats["sessions"], 2)
        self.assertEqual(stats["prompts"], 2)
        self.assertEqual(stats["steps"], 4)
        self.assertEqual(stats["tokens"], {"input": 24, "output": 8, "reasoning": 8, "cache": {"read": 12, "write": 4}})
        read = next(item for item in stats["tools"]["usage"] if item.get("name") == "read")
        self.assertEqual({key: read.get(key) for key in ("calls", "succeeded", "failed", "unfinished")}, {"calls": 2, "succeeded": 1, "failed": 1, "unfinished": 0})

    def test_os09_coding_inflight_unfinished_step(self):
        before_default = self._stats()
        bounds = {"from": before_default["range"]["from"], "to": before_default["range"]["to"] + 120000}
        before = self._stats(**bounds)
        session_id = self._create_session()
        subscription = EventSubscription(
            self.base_url + "/api/event",
            self.basic_auth,
            stop_when=lambda event: event.get("type") == "session.step.started" and event.get("data", {}).get("sessionID") == session_id,
        )
        try:
            subscription.wait_for(lambda event: event.get("type") == "server.connected", 20)
            self._json("POST", "/api/session/%s/prompt" % urllib.parse.quote(session_id), {"text": "BLOCKED_STEP: keep provider stream open", "resume": True})
            self.assertTrue(FixtureHandler.gate_started.wait(timeout=20), "local provider did not enter the bounded SSE gate")
            subscription.wait_for(
                lambda event: event.get("type") == "session.step.started" and event.get("data", {}).get("sessionID") == session_id,
                20,
            )
            pending = self._stats(timezone="Europe/Moscow", **bounds)
            self.assertEqual(pending["steps"], before["steps"] + 1)
            self.assertEqual(pending["tokens"], before["tokens"])
            self.assertEqual(pending["cost"], before["cost"])
            status, _ = self._request(
                "POST",
                "/api/experimental/session/%s/interrupt" % urllib.parse.quote(session_id),
                {},
            )
            self.assertEqual(status, 200)
        finally:
            FixtureHandler.gate_release.set()
            subscription.close()

        status, _ = self._request("POST", "/api/experimental/session/%s/wait" % urllib.parse.quote(session_id))
        self.assertEqual(status, 204)
        history = self._messages(session_id)
        self.assertTrue(history)
        self._prompt(session_id, "RECOVERY: give a short answer")
        recovered = self._messages(session_id)
        self.assertTrue(any(message.get("type") == "assistant" and message.get("finish") == "stop" for message in recovered))

    def test_os10_coding_read_ask_interrupt_after_eof(self):
        session_id = self._create_session()
        empty_stats = self._stats()
        bounds = {"from": empty_stats["range"]["from"], "to": empty_stats["range"]["to"] + 120000}
        before = self._stats(**bounds)
        self.assertEqual(before["steps"], 0)
        self._json(
            "POST",
            "/api/session/%s/prompt" % urllib.parse.quote(session_id),
            {"text": "READ_ASK_SCENARIO: request read for value.txt", "resume": True},
        )
        self.assertTrue(FixtureHandler.ask_completed.wait(timeout=20), "local provider did not finish its read tool response")

        permission_path = "/api/session/%s/permission" % urllib.parse.quote(session_id)
        deadline = time.monotonic() + 20
        permission_data = None
        while time.monotonic() < deadline:
            status, body = self._request("GET", permission_path, timeout=5)
            self.assertEqual(status, 200)
            response = json.loads(body)
            permission_data = response.get("data") if isinstance(response, dict) else None
            if isinstance(permission_data, list) and permission_data:
                break
            time.sleep(0.1)
        self.assertIsInstance(permission_data, list)
        self.assertTrue(permission_data)

        status, body = self._request(
            "POST",
            "/api/session/%s/interrupt?resume=false" % urllib.parse.quote(session_id),
            {},
        )
        self.assertEqual(status, 200)
        interrupted = json.loads(body)
        self.assertIsInstance(interrupted, dict)
        self.assertTrue(interrupted.get("interrupted"))
        status, _ = self._request("POST", "/api/experimental/session/%s/wait" % urllib.parse.quote(session_id))
        self.assertEqual(status, 204)

        history = self._messages(session_id)
        tool_records = [
            (message, content)
            for message in history
            if message.get("type") == "assistant"
            for content in message.get("content", [])
            if content.get("type") == "tool" and content.get("name") == "read"
        ]
        self.assertEqual(len(tool_records), 1)
        assistant, tool = tool_records[0]
        self.assertEqual(tool.get("state", {}).get("status"), "error")
        self.assertEqual(tool.get("state", {}).get("error", {}).get("type"), "aborted")
        with FixtureHandler.ask_lock:
            self.assertEqual(FixtureHandler.ask_requests, 1)

        step_time = assistant.get("time", {}).get("created")
        self.assertIsInstance(step_time, (int, float))
        step_bounds = {"from": step_time, "to": step_time + 1}
        stats = self._stats(**step_bounds)
        self.assertEqual(stats["steps"], 1)
        self.assertEqual(stats["tokens"], {"input": 6, "output": 2, "reasoning": 2, "cache": {"read": 3, "write": 1}})
        self.assertEqual(stats["cost"], 0.25)

        self._stop_native()
        self._start_native()
        restarted_stats = self._stats(**step_bounds)
        self.assertEqual(restarted_stats, stats)
        restarted_history = self._messages(session_id)
        restarted_records = [
            (message, content)
            for message in restarted_history
            if message.get("type") == "assistant"
            for content in message.get("content", [])
            if content.get("type") == "tool" and content.get("name") == "read"
        ]
        self.assertEqual(len(restarted_records), 1)
        self.assertEqual(restarted_records[0][0].get("id"), assistant.get("id"))
        self.assertEqual(restarted_records[0][0].get("time"), assistant.get("time"))
        self.assertEqual(restarted_records[0][1].get("id"), tool.get("id"))
        with FixtureHandler.ask_lock:
            self.assertEqual(FixtureHandler.ask_requests, 1)


if __name__ == "__main__":
    unittest.main()
