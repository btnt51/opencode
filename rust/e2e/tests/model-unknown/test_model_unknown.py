"""Public model routing and unknown-model behavior checks."""

import hashlib
import importlib
import json
import os
import queue
import threading
import time
import urllib.parse
import urllib.request
import uuid
import unittest
from pathlib import Path


FIXTURE_SHA256 = "a4073dbad023a5326614f22c867ddfbebaecf8cfd732e02773764deb4c8a47ee"


class EventStream:
    def __init__(self, base_url, authorization, root):
        query = urllib.parse.urlencode({"location[directory]": str(root)})
        request = urllib.request.Request(
            base_url + "/api/event?" + query,
            headers={"Authorization": authorization, "Accept": "text/event-stream"},
        )
        self.response = urllib.request.urlopen(request, timeout=60)
        if self.response.status != 200 or "text/event-stream" not in self.response.headers.get("Content-Type", ""):
            self.response.close()
            raise AssertionError("event stream did not open with the documented response")
        self.events = queue.Queue()
        self.stream_error = False
        self.error_lock = threading.Lock()
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        data_lines = []
        frame_event = None
        try:
            for raw in self.response:
                line = raw.decode("utf-8", errors="strict").rstrip("\r\n")
                if not line:
                    if data_lines:
                        payload = "\n".join(data_lines)
                        try:
                            parsed = json.loads(payload)
                            self.events.put({"event": frame_event, "payload": parsed})
                        except json.JSONDecodeError:
                            self.mark_error()
                            self.events.put({"invalid": True})
                        data_lines = []
                        frame_event = None
                    continue
                if line.startswith(":"):
                    continue
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
                elif line.startswith("event:"):
                    frame_event = line[6:].strip()
            if data_lines:
                self.events.put({"event": frame_event, "payload": json.loads("\n".join(data_lines))})
        except Exception:
            self.mark_error()
            self.events.put({"invalid": True})
        finally:
            self.events.put(None)

    def mark_error(self):
        with self.error_lock:
            self.stream_error = True

    def next_terminal(self, expected_type, timeout=35):
        terminal_types = {"session.execution.succeeded", "session.execution.failed"}
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                remaining = deadline - time.monotonic()
                event = self.events.get(timeout=max(0.01, remaining))
            except queue.Empty as error:
                raise AssertionError("expected terminal event was not observed") from error
            if event is None:
                raise AssertionError("event stream ended before the expected terminal event")
            if not isinstance(event, dict):
                continue
            if event.get("invalid"):
                raise AssertionError("event stream contained an invalid frame")
            payload = event.get("payload")
            actual_type = payload.get("type") if isinstance(payload, dict) else event.get("event")
            if actual_type in terminal_types and actual_type != expected_type:
                raise AssertionError("opposite terminal event was observed")
            if actual_type == expected_type and isinstance(payload, dict):
                return event
        raise AssertionError("expected terminal event exceeded the execution window")

    def close_after_product(self):
        self.thread.join(timeout=10)
        if self.thread.is_alive():
            raise AssertionError("event stream did not reach EOF after product close")
        with self.error_lock:
            if self.stream_error:
                raise AssertionError("event stream failed before EOF")
        self.response.close()


def close_stream_after_product(driver, event_stream):
    cleanup_error = None
    process = None
    try:
        product = getattr(driver, "current_product", None)
        if product:
            process = product["process"]
            if process.poll() is None:
                driver.close_product(product)
    except Exception as error:
        cleanup_error = error
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except Exception:
                process.kill()
                process.wait(timeout=3)
        event_stream.response.close()
        event_stream.thread.join(timeout=2)
    if cleanup_error:
        raise cleanup_error


class ModelUnknownTests(unittest.TestCase):
    def test_unknown_models_and_recovery(self):
        driver_module = importlib.import_module("test_model_selection")
        driver = driver_module.ModelSelectionTests("test_default_agent_explicit_and_switch")
        driver.setUp()
        self.addCleanup(driver.tearDown)

        fixture_path = Path(os.environ["OPENCODE_TEST_UNKNOWN"])
        self.assertTrue(fixture_path.is_absolute(), "public fixture path must be absolute")
        raw_fixture = fixture_path.read_bytes()
        self.assertEqual(hashlib.sha256(raw_fixture).hexdigest(), FIXTURE_SHA256,
                         "public unknown-model fixture SHA-256 mismatch")
        fixture = json.loads(raw_fixture)
        self.assertEqual(fixture.get("version"), "2.3.2", "public fixture version mismatch")
        self.assertEqual(len(fixture.get("cases", [])), 4, "public case count mismatch")
        self.assertEqual(len(fixture.get("direct", [])), 7, "public direct-call count mismatch")

        profile = driver.profile("unknown-model")
        root_file = profile["root"] / "opencode.json"
        root_file.write_text("{}", encoding="utf-8")
        class CountingReceiver(driver_module.Receiver):
            def __init__(self, label, status=200):
                self.accept_count = 0
                super().__init__(label, status=status)

            def get_request(self):
                request = super().get_request()
                with self.lock:
                    self.accept_count += 1
                return request

        receivers = {label: CountingReceiver(label) for label in ("A", "B", "decoy")}
        for receiver in receivers.values():
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            driver.receivers.append((receiver, thread))
        driver.current_receivers = receivers
        expected_requests = fixture["requests"]
        response_texts = [request["response"] for request in expected_requests] + ["RESULT_EXTRA"]
        receivers["A"].configure(response_texts)
        receivers["B"].configure([])
        receivers["decoy"].configure([])

        config = json.loads(json.dumps(fixture["config"]))
        config["providers"]["fixture-a"]["settings"]["baseURL"] = receivers["A"].url
        config["providers"]["fixture-b"]["settings"]["baseURL"] = receivers["B"].url
        config_path = driver.write_external_config(profile, config)
        tracked = {path: path.read_bytes() for path in (root_file, config_path)}
        driver.current_receivers = receivers
        driver.current_profile = profile
        driver.start_product(profile, config_path)

        event_stream = EventStream(driver.base_url, driver.basic, profile["root"])
        self.addCleanup(close_stream_after_product, driver, event_stream)

        driver.wait_receivers_registered(
            profile,
            {("fixture-a", "alias-a"), ("fixture-b", "alias-b")},
            set(fixture["config"]["agents"]) - {"title"},
        )
        location = driver.location_query(profile["root"])
        models_before = driver.response_data(driver.get_json("/api/model?" + location))
        default_before = driver.response_data(driver.get_json("/api/model/default?" + location))

        control_id = "unknown-control-" + uuid.uuid4().hex
        control_body = {
            "id": control_id,
            "title": "unknown-control",
            "agent": "fixture-default",
            "location": {"directory": str(profile["root"])},
            "model": {"providerID": "fixture-a", "id": "alias-a"},
        }
        status, _raw, created = driver.request("POST", "/api/session?" + location, control_body)
        self.assertEqual(status, 200, "control Session creation status")
        self.assertEqual(driver.response_data(created).get("id"), control_id,
                         "control Session ID mismatch")
        control_session_path = "/api/session/" + urllib.parse.quote(control_id, safe="") + "?" + location
        control_messages_path = "/api/session/" + urllib.parse.quote(control_id, safe="") \
            + "/message?order=asc&limit=100&" + location
        control_inbox_path = "/api/session/" + urllib.parse.quote(control_id, safe="") \
            + "/inbox?" + location
        control_before = {
            "session": driver.response_data(driver.get_json(control_session_path)),
            "messages": driver.response_data(driver.get_json(control_messages_path)),
            "inbox": driver.response_data(driver.get_json(control_inbox_path)),
        }

        for direct in fixture["direct"]:
            before_counts = {name: driver.receiver_count(receiver) for name, receiver in receivers.items()}
            before_accepts = {name: receiver.accept_count for name, receiver in receivers.items()}
            request_path = direct["path"]
            if direct["method"] == "GET" and request_path.startswith("/api/provider/"):
                request_path += "?" + location
            status, _raw, response = driver.request(direct["method"], request_path,
                                                   direct.get("input"), timeout=10)
            self.assertEqual(status, direct["status"], "direct call status for " + direct["path"])
            expected_response = driver.replace_markers(direct["response"], {"URL_A": receivers["A"].url,
                                                                               "URL_B": receivers["B"].url})
            if direct["path"] == "/api/provider/fixture-a":
                expected_response = {"location": {"directory": str(profile["root"])}, "data": expected_response}
            if direct["path"] == "/api/experimental/generate/text" and direct["status"] == 200:
                expected_response = {"data": expected_response}
            driver.safe_compare(expected_response, response, "direct", direct["path"])
            if direct["status"] == 404 or direct["path"] == "/api/provider/fixture-a":
                for name, receiver in receivers.items():
                    self.assertEqual(driver.receiver_count(receiver), before_counts[name],
                                     "unknown stateless request reached receiver " + name)
                    self.assertEqual(receiver.accept_count, before_accepts[name],
                                     "unknown stateless request opened TCP to receiver " + name)

        control_after_direct = {
            "session": driver.response_data(driver.get_json(control_session_path)),
            "messages": driver.response_data(driver.get_json(control_messages_path)),
            "inbox": driver.response_data(driver.get_json(control_inbox_path)),
        }
        driver.safe_compare(control_before, control_after_direct, "direct", "control-session")
        self.assertEqual(driver.receiver_count(receivers["A"]), 1,
                         "positive direct generate did not produce exactly one A request")
        self.assertEqual(driver.receiver_count(receivers["B"]), 0, "direct calls reached receiver B")
        self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "direct calls reached CLI decoy")
        self.assertEqual(receivers["A"].accept_count, 1, "direct generate TCP accept count")
        self.assertEqual(receivers["B"].accept_count, 0, "direct calls opened TCP to receiver B")
        self.assertEqual(receivers["decoy"].accept_count, 0, "direct calls opened TCP to CLI decoy")
        self.assertEqual(receivers["A"].requests[0]["path"], "/v1/chat/completions",
                         "direct generate endpoint mismatch")
        self.assertTrue(receivers["A"].requests[0]["completed"].is_set(),
                        "direct generate request did not complete")
        driver.safe_compare(self.expected_model_request(expected_requests[0]),
                            self.model_request_projection(receivers["A"].requests[0]),
                            "direct", "model-request")

        for index, case in enumerate(fixture["cases"]):
            session_id = "unknown-session-" + str(index) + "-" + uuid.uuid4().hex
            model = case["model"] if case["mode"] == "create" else {
                "providerID": "fixture-a", "id": "alias-a"}
            body = {"id": session_id, "title": case["name"], "agent": "fixture-default",
                    "location": {"directory": str(profile["root"])}, "model": model}
            status, _raw, created = driver.request("POST", "/api/session?" + location, body)
            self.assertEqual(status, case["status"], case["name"] + " creation status")
            self.assertEqual(driver.response_data(created).get("id"), session_id,
                             case["name"] + " creation ID")
            if case["mode"] == "switch":
                self.run_phase(driver, event_stream, profile, case, session_id, "initial", location)
                self.switch_model(driver, profile, session_id, location, case["model"], case["name"] + " select")

            selected_history = self.assert_selected(driver, profile, case, session_id, location)
            before_failure_session = self.session_snapshot(driver, session_id, location)
            self.assertTrue("tokens" in before_failure_session and "cost" in before_failure_session,
                            case["name"] + " session tokens/cost fields missing before failure")
            before_counts = {name: driver.receiver_count(receiver) for name, receiver in receivers.items()}
            self.run_phase(driver, event_stream, profile, case, session_id, "failure", location,
                           selected_history=selected_history)
            for name, receiver in receivers.items():
                self.assertEqual(driver.receiver_count(receiver), before_counts[name],
                                 case["name"] + " failed prompt reached receiver " + name)
            after_failure_session = self.session_snapshot(driver, session_id, location)
            for field in ("tokens", "cost"):
                self.assertTrue(field in after_failure_session,
                                case["name"] + " session " + field + " field missing after failure")
                driver.safe_compare(before_failure_session[field], after_failure_session[field],
                                    case["name"], "session." + field)

            self.switch_model(driver, profile, session_id, location,
                              {"providerID": "fixture-a", "id": "alias-a"}, case["name"] + " recover")
            self.run_phase(driver, event_stream, profile, case, session_id, "recovered", location)

        self.assertEqual(driver.receiver_count(receivers["A"]), len(expected_requests),
                         "primary receiver A request total")
        self.assertEqual(driver.receiver_count(receivers["B"]), 0, "primary scenario reached receiver B")
        self.assertEqual(driver.receiver_count(receivers["decoy"]), 0, "primary scenario reached CLI decoy")
        self.assertEqual(receivers["A"].accept_count, len(expected_requests), "primary A TCP accept count")
        self.assertEqual(receivers["B"].accept_count, 0, "primary scenario opened TCP to B")
        self.assertEqual(receivers["decoy"].accept_count, 0, "primary scenario opened TCP to decoy")
        with receivers["A"].lock:
            records = list(receivers["A"].requests)
        self.assertEqual(len(records), len(expected_requests), "receiver A journal length")
        for index, (expected, record) in enumerate(zip(expected_requests, records)):
            self.assertEqual(record["path"], expected["path"], "request path at index " + str(index))
            self.assertTrue(record["completed"].is_set(), "request completion at index " + str(index))
            driver.safe_compare(self.expected_model_request(expected), self.model_request_projection(record),
                                "request-" + str(index), "model-request")

        extra_body = {"prompt": "EXTRA_UNIQUE_SELECTION",
                      "model": {"providerID": "fixture-a", "id": "alias-a"}}
        status, _raw, extra_response = driver.request("POST", "/api/experimental/generate/text", extra_body)
        self.assertEqual(status, 200, "additional stateless generation status")
        driver.safe_compare({"data": {"text": "RESULT_EXTRA"}}, extra_response,
                            "extra-generate", "response")
        self.assertEqual(driver.receiver_count(receivers["A"]), len(expected_requests) + 1,
                         "additional generation A request count")
        self.assertEqual(receivers["A"].accept_count, len(expected_requests) + 1,
                         "additional generation A TCP accept count")
        extra_record = receivers["A"].requests[-1]
        self.assertTrue(extra_record["completed"].is_set(), "additional generation did not complete")
        self.assertTrue(any(message.get("role") == "user" and message.get("content") == "EXTRA_UNIQUE_SELECTION"
                             for message in extra_record["body"].get("messages", [])),
                        "additional generation prompt was not sent")
        driver.safe_compare(control_before, {
            "session": driver.response_data(driver.get_json(control_session_path)),
            "messages": driver.response_data(driver.get_json(control_messages_path)),
            "inbox": driver.response_data(driver.get_json(control_inbox_path)),
        }, "extra-generate", "control-session")
        driver.safe_compare(models_before, driver.response_data(driver.get_json("/api/model?" + location)),
                            "final", "model-catalog")
        driver.safe_compare(default_before,
                            driver.response_data(driver.get_json("/api/model/default?" + location)),
                            "final", "default-model")
        for path, content in tracked.items():
            self.assertEqual(path.read_bytes(), content, "input file changed: " + str(path))

        driver.close_product(driver.current_product)
        event_stream.close_after_product()
        self.assertEqual(driver.current_product["process"].returncode, 0, "product exit status")
        for path, content in tracked.items():
            self.assertEqual(path.read_bytes(), content, "input file changed after close: " + str(path))
        self.assertEqual({name: driver.receiver_count(receiver) for name, receiver in receivers.items()},
                         {"A": len(expected_requests) + 1, "B": 0, "decoy": 0},
                         "receiver totals after close")
        self.assertEqual({name: receiver.accept_count for name, receiver in receivers.items()},
                         {"A": len(expected_requests) + 1, "B": 0, "decoy": 0},
                         "receiver TCP accepts after close")

    def model_request_projection(self, record):
        body = record.get("body", {})
        messages = [message for message in body.get("messages", []) if message.get("role") != "system"]
        return {"path": record["path"], "model": body.get("model"), "stream": body.get("stream"),
                "messages": [{"role": message.get("role"), "content": message.get("content")}
                             for message in messages]}

    def expected_model_request(self, expected):
        return {key: expected[key] for key in ("path", "model", "stream", "messages")}

    def session_snapshot(self, driver, session_id, location):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "?" + location
        status, _raw, response = driver.request("GET", path)
        self.assertEqual(status, 200, "Session GET status")
        return driver.response_data(response)

    def assert_selected(self, driver, profile, case, session_id, location):
        expected = case["selected"]
        session = self.session_snapshot(driver, session_id, location)
        for field, value in expected["session"].items():
            driver.safe_compare(value, session.get(field), case["name"], "selected.session." + field)
        messages_path = "/api/session/" + urllib.parse.quote(session_id, safe="") \
            + "/message?order=asc&limit=100&" + location
        history = driver.response_data(driver.get_json(messages_path))
        driver.safe_compare(expected["messages"], self.project_history(history, case["name"]),
                            case["name"], "selected.messages")
        active = driver.response_data(driver.get_json("/api/session/active?" + location))
        driver.safe_compare(expected["active"], active, case["name"], "selected.active")
        inbox_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/inbox?" + location
        inbox = driver.response_data(driver.get_json(inbox_path))
        driver.safe_compare(expected["inbox"], inbox, case["name"], "selected.inbox")
        return history

    def project_history(self, history, case_name):
        self.assertIsInstance(history, list, case_name + " V2 history shape")
        fields = ("type", "text", "model", "previous", "agent", "content", "finish", "error", "outcome")
        return [{key: entry[key] for key in fields if key in entry} for entry in history]

    def run_phase(self, driver, event_stream, profile, case, session_id, phase, location,
                  selected_history=None):
        data = case[phase]
        item_id = "item-" + uuid.uuid4().hex
        prompt_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/prompt?" + location
        status, _raw, response = driver.request(
            "POST", prompt_path, {"id": item_id, "text": data["text"], "resume": True}, timeout=10)
        self.assertEqual(status, data["status"], case["name"] + " " + phase + " prompt status")
        self.assertEqual(driver.response_data(response).get("id"), item_id,
                         case["name"] + " " + phase + " prompt ID")
        event_type = data["terminal"]["type"]
        terminal_frame = event_stream.next_terminal(event_type, timeout=35)
        expected_terminal = json.loads(json.dumps(data["terminal"]))
        expected_terminal["data"]["sessionID"] = session_id
        terminal_payload = terminal_frame["payload"]
        driver.safe_compare(expected_terminal["type"], terminal_payload.get("type"),
                            case["name"] + " " + phase, "terminal-event.type")
        driver.safe_compare(expected_terminal["data"], terminal_payload.get("data"),
                            case["name"] + " " + phase, "terminal-event.data")
        if terminal_frame.get("event") is not None:
            driver.safe_compare(event_type, terminal_frame["event"],
                                case["name"] + " " + phase, "terminal-event.event")
        deadline = time.monotonic() + 35
        driver.wait_idle(profile, session_id, deadline)
        messages_path = "/api/session/" + urllib.parse.quote(session_id, safe="") \
            + "/message?order=asc&limit=100&" + location
        history = driver.response_data(driver.get_json(messages_path))
        expected_messages = data.get("messages")
        if expected_messages is not None:
            expected_messages = json.loads(json.dumps(expected_messages))
            driver.safe_compare(expected_messages, self.project_history(history, case["name"]),
                                case["name"] + " " + phase, "V2-history")
        if phase == "failure":
            projected_history = self.project_history(history, case["name"])
            projected_selected = self.project_history(selected_history or [], case["name"])
            self.assertGreaterEqual(len(projected_history), len(projected_selected),
                                    case["name"] + " failure history lost selected records")
            driver.safe_compare(projected_selected, projected_history[:len(projected_selected)],
                                case["name"] + " failure", "selected-history-prefix")
            self.assertFalse(any(entry.get("type") == "assistant"
                                 for entry in projected_history[len(projected_selected):]),
                             case["name"] + " failure appended assistant")
        if "session" in data:
            session = self.session_snapshot(driver, session_id, location)
            for field, value in data["session"].items():
                driver.safe_compare(value, session.get(field), case["name"], phase + ".session." + field)
        if "active" in data:
            active = driver.response_data(driver.get_json("/api/session/active?" + location))
            driver.safe_compare(data["active"], active, case["name"], phase + ".active")
        if "inbox" in data:
            inbox_path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/inbox?" + location
            inbox = driver.response_data(driver.get_json(inbox_path))
            driver.safe_compare(data["inbox"], inbox, case["name"], phase + ".inbox")
        return history

    def switch_model(self, driver, profile, session_id, location, model, label):
        path = "/api/session/" + urllib.parse.quote(session_id, safe="") + "/model?" + location
        status, raw, _response = driver.request("POST", path, {"model": model}, timeout=10)
        self.assertEqual(status, 204, label + " model switch status")
        self.assertEqual(raw, b"", label + " model switch body")
