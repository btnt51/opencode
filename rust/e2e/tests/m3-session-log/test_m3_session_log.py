"""Black-box checks for the public experimental Session log API."""

import base64
import importlib.util
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
TUI_TEST = HERE.parents[1] / "test_tui_mvp.py"
SPEC = importlib.util.spec_from_file_location("m3_session_log_tui_helper", TUI_TEST)
TUI = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TUI)
CLIENT_DRIVER = HERE / "client_log_driver.ts"


class CleanupApp(TUI.App):
    def _ready(self):
        try:
            return super()._ready()
        except BaseException:
            try:
                if self.process.poll() is None:
                    self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=2)
            except Exception:
                pass
            try:
                if self.process.stdout is not None:
                    self.process.stdout.close()
            except Exception:
                pass
            raise


class LogStream:
    def __init__(self, base, session_id, after=None, follow=True):
        query = {"follow": "true" if follow else "false"}
        if after is not None:
            query["after"] = str(after)
        path = f"/api/experimental/session/{session_id}/log?{urlencode(query)}"
        token = base64.b64encode(("opencode:" + TUI.TOKEN).encode()).decode()
        request = Request(base + path, headers={
            "Authorization": "Basic " + token,
            "Accept": "text/event-stream",
        })
        self.response = urlopen(request, timeout=8)
        self.items = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        data = []
        try:
            for line in self.response:
                if line in (b"\n", b"\r\n"):
                    if data:
                        try:
                            self.items.put(json.loads(b"".join(data)))
                        except (ValueError, UnicodeDecodeError):
                            self.items.put(AssertionError("log endpoint returned invalid SSE JSON"))
                        data = []
                    continue
                if line.startswith(b"data:"):
                    data.append(line[5:].strip())
                    data.append(b"\n")
        except Exception as error:
            if not self.closed:
                self.items.put(error)
        finally:
            if data:
                try:
                    self.items.put(json.loads(b"".join(data)))
                except (ValueError, UnicodeDecodeError):
                    self.items.put(AssertionError("log endpoint returned invalid SSE JSON"))
            self.items.put(None)

    @property
    def closed(self):
        return self.response is None

    def next(self, timeout=8):
        try:
            value = self.items.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError("log stream did not produce the expected public event in time")
        if value is None:
            raise AssertionError("log stream ended before the expected public event")
        if isinstance(value, Exception):
            raise AssertionError("log stream failed while reading public SSE")
        return value

    def close(self):
        if self.response is None:
            return
        response = self.response
        self.response = None
        response.close()
        self.thread.join(timeout=2)
        if self.thread.is_alive():
            raise AssertionError("log stream reader did not stop within 2 seconds")


class M3SessionLog(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="m3-session-log-")
        self.addCleanup(self.cleanup_temp)
        self.root = Path(self.temp.name)
        self.provider = TUI.Provider()
        self.addCleanup(self.cleanup_provider)
        self.app = None
        self.app = CleanupApp(self, provider=self.provider, root=self.root)
        self.addCleanup(self.cleanup_app)

    def cleanup_app(self):
        if self.app is not None:
            self.app.close()
            self.app = None

    def cleanup_provider(self):
        if self.provider is not None:
            self.provider.close()
            self.provider = None

    def cleanup_temp(self):
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None

    def event(self, session_id, text):
        item_id = "log-" + text
        status, _ = self.app.call("POST", f"/api/session/{session_id}/prompt", {
            "id": item_id, "text": text, "delivery": "queue", "resume": False,
        })
        self.assertEqual(status, 200)
        return item_id

    def cancel(self, session_id, item_id):
        self.assertEqual(self.app.call("DELETE", f"/api/session/{session_id}/inbox/{item_id}")[0], 204)

    def finite(self, session_id, after=None):
        stream = LogStream(self.app.base, session_id, after=after, follow=False)
        items = []
        deadline = time.monotonic() + 8
        try:
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                try:
                    value = stream.items.get(timeout=max(0.01, remaining))
                except queue.Empty:
                    self.fail("finite session log did not complete within 8 seconds")
                if value is None:
                    return items
                if isinstance(value, Exception):
                    self.fail("finite session log failed while reading public SSE")
                items.append(value)
            self.fail("finite session log exceeded its bounded deadline")
        finally:
            stream.close()

    def client_log(self, session_id, after=None, follow=False):
        env = os.environ.copy()
        env["OPENCODE_RUST_HTTP_TOKEN"] = TUI.TOKEN
        command = [os.environ["OPENCODE_BUN"], "--no-env-file", str(CLIENT_DRIVER),
                   self.app.base, session_id, "" if after is None else str(after), str(follow).lower()]
        result = subprocess.run(command, cwd=HERE.parents[2], env=env, capture_output=True,
                                text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, "public SDK log driver failed")
        try:
            items = json.loads(result.stdout)
        except (ValueError, UnicodeDecodeError):
            self.fail("public SDK log driver did not return JSON")
        self.assertIsInstance(items, list)
        return items

    def split(self, items, session_id):
        events = [item for item in items if item.get("type") != "log.synced"]
        markers = [item for item in items if item.get("type") == "log.synced"]
        self.assertEqual(len(markers), 1)
        self.assertEqual(markers[0].get("aggregateID"), session_id)
        for event in events:
            self.assertEqual(event.get("durable", {}).get("aggregateID"), session_id)
            self.assertIsInstance(event.get("durable", {}).get("seq"), int)
            self.assertIsInstance(event.get("id"), str)
        seqs = [event["durable"]["seq"] for event in events]
        self.assertEqual(seqs, sorted(seqs))
        return events, markers[0]

    def record_receipts(self, items):
        path = os.environ.get("OPENCODE_M3_LOG_RECEIPTS")
        if not path:
            return
        receipt_path = Path(path)
        self.assertTrue(receipt_path.is_absolute(), "receipt path must be absolute")
        with receipt_path.open("a", encoding="utf-8") as receipts:
            for item in items:
                if item.get("type") == "log.synced":
                    row = {"type": "log.synced", "aggregateID": item.get("aggregateID"), "seq": item.get("seq")}
                else:
                    row = {"type": item.get("type"), "id": item.get("id"),
                           "seq": item.get("durable", {}).get("seq")}
                receipts.write(json.dumps(row, separators=(",", ":")) + "\n")

    def test_finite_cursor_watermark_and_reopen(self):
        session_id = self.app.create()["id"]
        first_id = self.event(session_id, "first")
        self.cancel(session_id, first_id)
        full = self.finite(session_id)
        self.record_receipts(full)
        events, marker = self.split(full, session_id)
        self.assertEqual([(event["type"], event["data"].get("inboxID")) for event in events], [
            ("session.inbox.enqueued", first_id),
            ("session.inbox.cancelled", first_id),
        ])
        seqs = [event["durable"]["seq"] for event in events]
        observed = seqs[0]
        self.assertIsInstance(marker.get("seq"), int)
        self.assertGreaterEqual(marker["seq"], seqs[-1])

        suffix, suffix_marker = self.split(self.finite(session_id, after=observed), session_id)
        self.record_receipts([*suffix, suffix_marker])
        self.assertEqual(suffix, [event for event in events if event["durable"]["seq"] > observed])
        self.assertEqual(suffix_marker.get("seq"), marker.get("seq"))
        at_end, at_end_marker = self.split(self.finite(session_id, after=marker.get("seq", seqs[-1])), session_id)
        self.assertEqual(at_end, [])
        self.assertEqual(at_end_marker.get("seq"), marker.get("seq"))
        beyond, beyond_marker = self.split(self.finite(session_id, after=marker["seq"] + 100), session_id)
        self.assertEqual(beyond, [])
        self.assertEqual(beyond_marker.get("seq"), marker.get("seq"))

        self.app.stop()
        self.app = CleanupApp(self, provider=self.provider, root=self.root)
        reopened, reopened_marker = self.split(self.finite(session_id), session_id)
        self.assertEqual(reopened, events)
        self.assertEqual(reopened_marker, marker)
        self.assertEqual(self.provider.requests, [])

    def test_empty_profile_and_invalid_cursors(self):
        session_id = self.app.create()["id"]
        empty, marker = self.split(self.finite(session_id), session_id)
        self.record_receipts([*empty, marker])
        self.assertEqual(empty, [])
        self.assertNotIn("seq", marker)
        empty_after, empty_after_marker = self.split(self.finite(session_id, after=0), session_id)
        self.assertEqual(empty_after, [])
        self.assertNotIn("seq", empty_after_marker)

        path = f"/api/experimental/session/{session_id}/log"
        for cursor in ("-1", "1.5"):
            status, _ = self.app.call("GET", path + "?after=" + cursor)
            self.assertEqual(status, 400)
        status, _ = self.app.call("GET", "/api/experimental/session/unknown-session/log")
        self.assertEqual(status, 404)
        self.assertEqual(self.provider.requests, [])

    def test_follow_close_reconnect_and_session_isolation(self):
        session_a = self.app.create()["id"]
        session_b = self.app.create()["id"]
        a_item = self.event(session_a, "a-before-follow")
        self.cancel(session_a, a_item)
        b_item = self.event(session_b, "b-only")
        self.cancel(session_b, b_item)
        a_initial, _ = self.split(self.finite(session_a), session_a)
        b_initial, _ = self.split(self.finite(session_b), session_b)
        self.assertEqual([(event["type"], event["data"].get("inboxID")) for event in a_initial], [
            ("session.inbox.enqueued", a_item),
            ("session.inbox.cancelled", a_item),
        ])
        self.assertEqual([(event["type"], event["data"].get("inboxID")) for event in b_initial], [
            ("session.inbox.enqueued", b_item),
            ("session.inbox.cancelled", b_item),
        ])

        live = LogStream(self.app.base, session_a, follow=True)
        received = []
        try:
            first = live.next()
            self.assertNotEqual(first.get("type"), "log.synced")
            received.append(first)
            next_id = self.event(session_a, "a-after-follow")
            marker_seen = False
            while not marker_seen or not any(item.get("data", {}).get("inboxID") == next_id for item in received):
                item = live.next()
                received.append(item)
                marker_seen = marker_seen or item.get("type") == "log.synced"
            self.record_receipts(received)
            replayed_before_admission = [item for item in received if item.get("type") != "log.synced"]
            self.assertEqual([*replayed_before_admission], self.split(self.finite(session_a), session_a)[0])
            live_item = next(item for item in replayed_before_admission
                             if item.get("data", {}).get("inboxID") == next_id)
            self.assertTrue(any(item.get("type") == "log.synced" for item in received))
            self.assertEqual(live_item.get("durable", {}).get("aggregateID"), session_a)
            self.assertEqual(live_item.get("data", {}).get("inboxID"), next_id)
            live.close()
        finally:
            live.close()

        self.cancel(session_a, next_id)
        reconnect = LogStream(self.app.base, session_a, after=live_item["durable"]["seq"], follow=True)
        try:
            replayed = []
            while True:
                candidate = reconnect.next()
                if candidate.get("type") == "log.synced":
                    marker = candidate
                    break
                replayed.append(candidate)
            self.record_receipts([*replayed, marker])
            self.assertEqual(marker.get("aggregateID"), session_a)
            self.assertEqual(len(replayed), 1)
            self.assertEqual(replayed[0].get("type"), "session.inbox.cancelled")
            self.assertEqual(replayed[0].get("data", {}).get("inboxID"), next_id)
            self.assertNotEqual(replayed[0].get("id"), live_item.get("id"))

            extra_id = self.event(session_a, "a-after-reconnect")
            live_after_reconnect = reconnect.next()
            self.record_receipts([live_after_reconnect])
            self.assertEqual(live_after_reconnect.get("type"), "session.inbox.enqueued")
            self.assertEqual(live_after_reconnect.get("data", {}).get("inboxID"), extra_id)
            self.assertNotEqual(live_after_reconnect.get("id"), live_item.get("id"))
        finally:
            reconnect.close()

        self.cancel(session_a, extra_id)
        latest_a, _ = self.split(self.finite(session_a), session_a)
        latest_b, _ = self.split(self.finite(session_b), session_b)
        self.assertTrue(all(event["durable"]["aggregateID"] == session_a for event in latest_a))
        self.assertEqual(latest_b, b_initial)
        self.assertEqual(self.provider.requests, [])

    def test_sdk_client_reads_complete_log_with_delivered_user_event(self):
        session_id = self.app.create()["id"]
        item_id = "log-real-user-delivery"
        watch = self.app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            status, _ = self.app.call("POST", f"/api/session/{session_id}/prompt", {
                "id": item_id, "text": "deliver through the public runner", "resume": True,
            })
            self.assertEqual(status, 200)
            completed = watch.collect(
                lambda event: event.get("type") == "session.execution.succeeded"
                and event.get("data", {}).get("sessionID") == session_id,
                timeout=12,
            )
            self.assertTrue(any(event.get("type") == "session.execution.succeeded"
                                and event.get("data", {}).get("sessionID") == session_id
                                for event in completed))
        finally:
            watch.close()

        self.assertTrue(self.provider.completed.wait(timeout=3), "controlled provider did not complete")
        active_status, active = self.app.call("GET", "/api/session/active")
        self.assertEqual(active_status, 200)
        self.assertIsInstance(active.get("data"), dict)
        self.assertNotIn(session_id, active["data"])

        raw = self.finite(session_id)
        self.record_receipts(raw)
        raw_events, _ = self.split(raw, session_id)
        self.assertEqual([event["type"] for event in raw_events], [
            "session.inbox.enqueued",
            "session.inbox.delivered",
        ])
        delivered = next(event for event in raw_events if event["type"] == "session.inbox.delivered")
        self.assertEqual(delivered.get("data"), {"sessionID": session_id, "inboxID": item_id})
        self.assertEqual(len(self.provider.requests), 1)

        sdk_full = self.client_log(session_id)
        self.record_receipts(sdk_full)
        self.assertEqual(sdk_full, raw)
        enqueue_seq = raw_events[0]["durable"]["seq"]
        sdk_suffix = self.client_log(session_id, after=enqueue_seq)
        raw_suffix = self.finite(session_id, after=enqueue_seq)
        self.record_receipts(sdk_suffix)
        self.assertEqual(sdk_suffix, raw_suffix)
        suffix_events, _ = self.split(sdk_suffix, session_id)
        self.assertEqual(suffix_events, [delivered])

        final, _ = self.split(self.finite(session_id), session_id)
        self.assertEqual(final, raw_events)
        self.assertEqual(len(self.provider.requests), 1)

    def test_many_real_facts_preserve_payloads_and_cursor_suffix(self):
        session_id = self.app.create()["id"]
        item_id = "log-reused-user-item"
        admissions = []
        for generation in range(40):
            if generation == 19:
                note_piece = 'quote " plus Unicode: Привет ☕ '
                note = note_piece * ((340 * 1024) // len(note_piece.encode("utf-8")))
            else:
                note = f"generation-{generation}"
            payload = {"text": f"payload-{generation}", "metadata": {"generation": generation, "note": note}}
            request_body = {"id": item_id, **payload, "delivery": "queue", "resume": False}
            wire_size = len(json.dumps(request_body, ensure_ascii=False).encode("utf-8"))
            if generation == 19:
                self.assertGreaterEqual(wire_size, 300 * 1024)
                self.assertLessEqual(wire_size, 400 * 1024)
                self.assertLess(wire_size, 1024 * 1024)
            status, admitted = self.app.call("POST", f"/api/session/{session_id}/prompt", request_body)
            self.assertEqual(status, 200)
            self.assertEqual(admitted.get("data", {}).get("id"), item_id)
            self.assertEqual(admitted.get("data", {}).get("payload"), payload)
            admissions.append(payload)
            self.cancel(session_id, item_id)

        full = self.finite(session_id)
        self.record_receipts(full)
        events, marker = self.split(full, session_id)
        self.assertEqual(len(events), 80)
        self.assertEqual([event["type"] for event in events],
                         [kind for _ in admissions for kind in ("session.inbox.enqueued", "session.inbox.cancelled")])
        enqueued = events[::2]
        cancelled = events[1::2]
        self.assertEqual([event["data"].get("inboxID") for event in enqueued], [item_id] * 40)
        self.assertEqual([event["data"] for event in cancelled], [
            {"sessionID": session_id, "inboxID": item_id} for _ in range(40)
        ])
        self.assertEqual([event["data"].get("item", {}).get("payload") for event in enqueued], admissions)
        self.assertTrue(all(event["data"].get("item") == {
            "type": "user", "payload": payload, "delivery": "queue",
        } for event, payload in zip(enqueued, admissions)))
        self.assertEqual(len({event["id"] for event in events}), len(events))
        self.assertIsInstance(marker.get("seq"), int)
        self.assertGreaterEqual(marker["seq"], events[-1]["durable"]["seq"])

        sdk_full = self.client_log(session_id)
        self.record_receipts(sdk_full)
        self.assertEqual(sdk_full, full)

        cursor = events[56]["durable"]["seq"]
        suffix, suffix_marker = self.split(self.finite(session_id, after=cursor), session_id)
        self.record_receipts([*suffix, suffix_marker])
        self.assertEqual(suffix, [event for event in events if event["durable"]["seq"] > cursor])
        self.assertEqual(suffix_marker, marker)
        self.assertEqual(self.client_log(session_id, after=cursor), [*suffix, suffix_marker])
        self.assertEqual(self.provider.requests, [])

    def test_log_reads_leave_volatile_stream_and_durable_history_unchanged(self):
        session_id = self.app.create()["id"]
        watch = self.app.watch()
        try:
            watch.collect(lambda event: event.get("type") == "server.connected", timeout=3)
            item_id = self.event(session_id, "volatile-check")
            volatile = watch.collect(lambda event: event.get("type") == "session.inbox.enqueued", timeout=5)
            self.assertTrue(any(event.get("data", {}).get("inboxID") == item_id for event in volatile))
        finally:
            watch.close()
        before, _ = self.split(self.finite(session_id), session_id)
        request_count = len(self.provider.requests)
        self.finite(session_id)
        self.finite(session_id, after=before[-1]["durable"]["seq"])
        after, _ = self.split(self.finite(session_id), session_id)
        self.assertEqual(after, before)
        self.assertEqual(len(self.provider.requests), request_count)


if __name__ == "__main__":
    unittest.main()
