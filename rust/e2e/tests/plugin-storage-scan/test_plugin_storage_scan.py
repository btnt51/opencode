"""Public Agent checks for ordered storage scans and empty cursors."""

import base64
import hashlib
import http.server
import json
import os
import queue
import selectors
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from urllib.request import Request, urlopen


PREFIX = "scan:%_:/雪/"
MARKER = Path("/sandbox/markers/storage-scan.jsonl")
FIXTURE_HASHES = {
    "promise_seed.ts": "1591737f900439317fb9057d5b1c3f5190c13ebc821d552677e566531e66a7c3",
    "promise_update.ts": "04a864b6f2d73ef28834f1be480dbbf50fa1696fb425ceb20569aeba21d61e79",
    "effect_remove.ts": "898e15fb865e04f5c27d85fda617c476583aacbc910005861a6ee5c88f6d8364",
    "effect_other.ts": "786b6e32bdfee94843dd32fd57cb66cb5f51069a29b544da41db912b103f3bed",
}
PROVIDER_RESPONSE = (
    'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}\n\n'
    'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
    'data: [DONE]\n\n'
)


class ModelState:
    def __init__(self):
        self.lock = threading.Lock()
        self.count = 0
        self.paths = []


def model_handler(state):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            with state.lock:
                state.count += 1
                state.paths.append(self.path)
            payload = PROVIDER_RESPONSE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            return

    return Handler


class AgentJsonl:
    def __init__(self, process):
        self.process = process
        self.chunks = queue.Queue()
        self.buffer = bytearray()
        self.responses = {}
        self.events = []
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        while True:
            chunk = self.process.stdout.read1(4096)
            if not chunk:
                self.chunks.put(None)
                return
            self.chunks.put(chunk)

    def next_record(self, deadline):
        while time.monotonic() < deadline:
            newline = self.buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.buffer[:newline])
                del self.buffer[:newline + 1]
                try:
                    return json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise AssertionError("Agent emitted a non-JSONL record") from None
            try:
                chunk = self.chunks.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if chunk is None:
                raise AssertionError("Agent stdout closed before expected JSONL records")
            self.buffer.extend(chunk)
        raise AssertionError("Agent JSONL response deadline elapsed")

    def cache(self, record):
        if isinstance(record, dict) and "id" in record:
            self.responses[record["id"]] = record
        elif isinstance(record, dict) and "event" in record:
            self.events.append(record)

    def wait_ready(self, timeout=70):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = self.next_record(deadline)
            if record.get("event") == "ready":
                return record
            self.cache(record)
        raise AssertionError("Agent ready event not received within 70 seconds")

    def wait_response(self, request_id, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if request_id in self.responses:
                return self.responses.pop(request_id)
            self.cache(self.next_record(deadline))
        raise AssertionError("Agent response deadline elapsed")

    def wait_execution(self, session_id, item_id, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for index, event in enumerate(self.events):
                if (event.get("event") == "execution.completed" and event.get("sessionID") == session_id
                        and event.get("itemID") == item_id):
                    return self.events.pop(index)
            self.cache(self.next_record(deadline))
        raise AssertionError("execution.completed event not received")

    def send(self, body, request_id, timeout=30):
        self.process.stdin.write(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        response = self.wait_response(request_id, timeout)
        if response.get("id") != request_id or response.get("ok") is not True:
            raise AssertionError("Agent command acknowledgement mismatch")
        return response


class StorageScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-storage-scan-")
        self.profile = Path(self.temp.name).resolve()
        self.fixture_sources = [
            Path(__file__).resolve().parent / "promise_seed.ts",
            Path(__file__).resolve().parent / "promise_update.ts",
            Path(__file__).resolve().parent / "effect_remove.ts",
            Path(__file__).resolve().parent / "effect_other.ts",
        ]
        self.fixture_bytes = {path: path.read_bytes() for path in self.fixture_sources}
        self.fixture_hashes = {}
        for path, data in self.fixture_bytes.items():
            expected_hash = FIXTURE_HASHES[path.name]
            if hashlib.sha256(data).hexdigest() != expected_hash:
                self.fail("storage scan fixture SHA-256 mismatch: " + path.name)
            self.fixture_hashes[path] = expected_hash
        self.marker_path = Path("/sandbox/markers/storage-scan.jsonl")
        self.assertTrue(self.marker_path.parent.is_dir(), "coordinator marker directory is unavailable")
        self.assertFalse(self.marker_path.exists(), "storage scan marker must be absent before Agent start")
        self.model_state = ModelState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), model_handler(self.model_state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None
        self.jsonl = None

    def tearDown(self):
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
                self.process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=3)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        if self.marker_path.exists():
            self.marker_path.unlink()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(self.json_types_equal(expected[key], actual[key]) for key in expected)
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(self.json_types_equal(a, b) for a, b in zip(expected, actual))
        return expected == actual

    def start_agent(self):
        home, xdg_config, xdg_data, xdg_cache, tmp = [self.profile / name for name in
                                                       ("home", "xdg-config", "xdg-data", "xdg-cache", "tmp")]
        workspace = self.profile / "workspace"
        for path in (home, xdg_config, xdg_data, xdg_cache, tmp, workspace):
            path.mkdir(parents=True, exist_ok=True)
        db = self.profile / ("m5-storage-scan-" + uuid.uuid4().hex + ".sqlite")
        plugin_root = os.environ.get("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = os.environ.get("OPENCODE_TEST_EFFECT_ROOT")
        for name, value in (("OPENCODE_TEST_PLUGIN_ROOT", plugin_root), ("OPENCODE_TEST_EFFECT_ROOT", effect_root)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        binary = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "TMPDIR": str(tmp),
        }
        base_url = "http://127.0.0.1:" + str(self.provider.server_address[1])
        self.process = subprocess.Popen(
            [binary, "agent", "--db", str(db), "--directory", str(workspace), "--base-url", base_url,
             "--model", "fixture-unused", "--bun", bun, "--host", host],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.jsonl = AgentJsonl(self.process)
        ready = self.jsonl.wait_ready()
        self.assertEqual(ready, {"event": "ready", "protocol": "m2a/2"})
        return {"workspace": workspace, "tmp": tmp, "db": db, "plugin_root": Path(plugin_root),
                "effect_root": Path(effect_root), "bun": bun}

    def plugin_copy(self, server, name, source):
        source_path = Path(__file__).resolve().parent / source
        before = source_path.read_bytes()
        self.assertEqual(hashlib.sha256(before).hexdigest(), self.fixture_hashes[source_path], "pinned fixture changed")
        plugin_dir = self.profile / "plugins" / name
        plugin_dir.mkdir(parents=True)
        target = plugin_dir / source
        shutil.copyfile(source_path, target)
        node_modules = plugin_dir / "node_modules"
        namespace = node_modules / "@opencode"
        namespace.mkdir(parents=True)
        (namespace / "plugin").symlink_to(server["plugin_root"], target_is_directory=True)
        (node_modules / "effect").symlink_to(server["effect_root"], target_is_directory=True)
        self.assertEqual(target.read_bytes(), before, "temporary plugin copy changed during setup")
        return target, source_path, before

    def send_activation(self, server, phase, session_id, item_id, mode, plugin_path):
        create_id = phase * 2 + 1
        prompt_id = create_id + 1
        create = self.jsonl.send({
            "id": create_id,
            "op": "session.create",
            "sessionID": session_id,
            "plugins": {"mode": mode, "paths": [str(plugin_path)]},
        }, create_id)
        self.assertTrue(self.json_types_equal(create["result"], {"sessionID": session_id}), "session.create result mismatch")
        prompt = self.jsonl.send({
            "id": prompt_id,
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "storage scan phase " + str(phase),
        }, prompt_id)
        self.assertTrue(self.json_types_equal(prompt["result"], {"sessionID": session_id, "itemID": item_id}),
                        "session.prompt result mismatch")
        event = self.jsonl.wait_execution(session_id, item_id)
        self.assertEqual(event.get("sessionID"), session_id)
        self.assertEqual(event.get("itemID"), item_id)

    def assert_marker_prefix(self, expected_rows, count):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.marker_path.is_file():
                try:
                    rows = [json.loads(line) for line in self.marker_path.read_text(encoding="utf-8").splitlines()]
                except (UnicodeDecodeError, json.JSONDecodeError):
                    time.sleep(0.05)
                    continue
                if len(rows) >= count:
                    self.assertEqual(len(rows), count, "unexpected storage marker row count")
                    self.assertTrue(self.json_types_equal(expected_rows[:count], rows), "storage scan marker row mismatch")
                    return
            time.sleep(0.05)
        self.fail("expected storage scan marker row did not appear")

    def close_agent(self, server):
        self.assertIsNone(self.process.poll(), "Agent exited before close")
        child_pids = self.descendants(self.process.pid)
        profiles = self.bridge_profiles(server["tmp"])
        self.assertTrue(profiles, "no real bridge profile was observed")
        deadline = time.monotonic() + 10
        close_id = 99
        self.process.stdin.write(json.dumps({"id": close_id, "op": "close"}).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        response = self.jsonl.wait_response(close_id, timeout=max(0.1, deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(response, {"id": close_id, "ok": True, "result": None}), "Agent close response mismatch")
        self.assertLessEqual(time.monotonic(), deadline, "Agent close response arrived after deadline")
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.children_gone(child_pids, deadline)
        while time.monotonic() < deadline:
            if not self.bridge_profiles(server["tmp"]) and all(not path.exists() for path in profiles):
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge profiles remained after Agent close")

    def bridge_profiles(self, tmp):
        paths = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile is a symlink")
                self.assertTrue(path.is_dir(), "bridge profile is not an ordinary directory")
                paths.append(path)
        return paths

    def descendants(self, root_pid):
        parents = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdigit():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
                parents[int(entry.name)] = int(fields[1])
            except (OSError, ValueError, IndexError):
                continue
        result = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in result}
            result.update(children)
            frontier = children
        return result

    def children_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            alive = set()
            for pid in pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        alive.add(pid)
                except FileNotFoundError:
                    pass
                except (OSError, ValueError, IndexError):
                    try:
                        os.kill(pid, 0)
                        alive.add(pid)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        alive.add(pid)
            if not alive:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("Agent child process remained after close")

    def expected_entry(self, key, value):
        return {"key": key, "value": value}

    def expected_scan(self, entries, next_key=None, has_next=False):
        result = {"entries": entries}
        if has_next:
            result["next"] = next_key
        return result

    def expected_limit_entries(self, start, count):
        return [self.expected_entry("limits/" + str(index).zfill(4), "limits/" + str(index).zfill(4))
                for index in range(start, start + count)]

    def expected_pages(self, entries, limit):
        pages = []
        for offset in range(0, len(entries), limit):
            page = entries[offset:offset + limit]
            more = offset + len(page) < len(entries)
            pages.append(self.expected_scan(page, page[-1]["key"] if more else None, more))
        return pages

    def expected_limits(self):
        entries = self.expected_limit_entries(0, 1001)
        return {
            "default": self.expected_scan(entries[:100], "limits/0099", True),
            "nan": self.expected_scan(entries[:100], "limits/0099", True),
            "tenThousand": self.expected_scan(entries[:1000], "limits/0999", True),
            "infinity": self.expected_scan(entries[:1000], "limits/0999", True),
            "fraction": self.expected_scan(entries[:2], "limits/0001", True),
            "zero": self.expected_scan(entries[:1], "limits/0000", True),
            "negative": self.expected_scan(entries[:1], "limits/0000", True),
            "negativeInfinity": self.expected_scan(entries[:1], "limits/0000", True),
            "pages": self.expected_pages(entries, 100),
        }

    def expected_shared_values(self, beta):
        values = {
            "": {"empty": True},
            "!": {"nonempty": True},
            PREFIX + "alpha": {"order": 1},
            PREFIX + "beta": beta,
            PREFIX + "éclair": {"order": 3},
            "scan:other": {"outside": True},
            "scan:XX:/雪/decoy": {"outside": True},
        }
        values.update({"limits/" + str(index).zfill(4): "limits/" + str(index).zfill(4)
                       for index in range(1001)})
        return [self.expected_entry(key, values[key]) for key in sorted(values)]

    def expected_empty_cursor(self):
        return {
            "emptyFirst": self.expected_scan([self.expected_entry("", {"empty": True})], "", True),
            "emptyNext": self.expected_scan([self.expected_entry("!", {"nonempty": True})], "!", True),
        }

    def expected_rows(self):
        alpha = self.expected_entry(PREFIX + "alpha", {"order": 1})
        beta_null = self.expected_entry(PREFIX + "beta", None)
        beta_updated = self.expected_entry(PREFIX + "beta", {"updated": True})
        éclair = self.expected_entry(PREFIX + "éclair", {"order": 3})
        shared = [alpha, beta_null, éclair]
        shared_updated = [alpha, beta_updated, éclair]
        after_remove = [alpha, éclair]
        all_removed_beta = [item for item in self.expected_shared_values({"updated": True})
                            if item["key"] != PREFIX + "beta"]
        return [
            {
                "phase": "promise-seed",
                "prefix": {
                    "first": self.expected_scan(shared[:2], beta_null["key"], True),
                    "firstAgain": self.expected_scan(shared[:2], beta_null["key"], True),
                    "second": self.expected_scan([éclair]),
                    "afterLast": self.expected_scan([]),
                    "missing": self.expected_scan([]),
                    "three": self.expected_scan(shared),
                    "literal": self.expected_scan([]),
                    **self.expected_empty_cursor(),
                },
                "limits": self.expected_limits(),
            },
            {
                "phase": "promise-update",
                "before": self.expected_scan(shared),
                "after": self.expected_scan(shared_updated),
                **self.expected_empty_cursor(),
                "all": self.expected_pages(self.expected_shared_values({"updated": True}), 1000),
            },
            {
                "phase": "effect-remove",
                "beforeRemove": self.expected_scan(shared_updated),
                "beforeRemoveAgain": self.expected_scan(shared_updated),
                **self.expected_empty_cursor(),
                "limits": self.expected_limits(),
                "afterRemove": self.expected_scan(after_remove),
                "emptyAfterRemove": self.expected_pages(all_removed_beta, 1000),
            },
            {"phase": "effect-other", "empty": self.expected_scan([])},
        ]

    def test_agent_storage_scan_pagination_across_promise_and_effect(self):
        server = self.start_agent()
        expected = self.expected_rows()
        source_files = list(self.fixture_bytes)
        copy_records = []
        try:
            fixtures = (
                ("promise_seed.ts", "promise", "s1", "i1"),
                ("promise_update.ts", "promise", "s2", "i2"),
                ("effect_remove.ts", "effect", "s3", "i3"),
                ("effect_other.ts", "effect", "s4", "i4"),
            )
            for phase, (fixture, mode, session_id, item_id) in enumerate(fixtures):
                plugin_path, source_path, source_bytes = self.plugin_copy(server, "phase-" + str(phase + 1), fixture)
                copy_records.append((plugin_path, source_path, source_bytes))
                self.send_activation(server, phase, session_id, item_id, mode, plugin_path)
                self.assert_marker_prefix(expected, phase + 1)

            with self.model_state.lock:
                self.assertEqual(self.model_state.count, 4)
                self.assertEqual(self.model_state.paths, ["/chat/completions"] * 4)
            self.assertEqual(self.marker_path.read_text(encoding="utf-8").count("\n"), 4)
            profiles = []
            for path in server["tmp"].iterdir():
                if path.name.startswith("opencode-rust-bridge-"):
                    self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                    self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                    profiles.append(path)
            self.assertTrue(profiles, "no actual bridge profiles were observed")
            for source_path in source_files:
                if source_path.read_bytes() != self.fixture_bytes[source_path]:
                    self.fail("storage plugin fixture changed: " + source_path.name)
            for plugin_path, source_path, source_bytes in copy_records:
                if plugin_path.read_bytes() != source_bytes:
                    self.fail("temporary plugin copy changed: " + plugin_path.name)
                if source_path.read_bytes() != source_bytes:
                    self.fail("plugin source fixture changed: " + source_path.name)

            self.close_agent(server)
            self.assert_marker_prefix(expected, 4)
            for source_path in source_files:
                if source_path.read_bytes() != self.fixture_bytes[source_path]:
                    self.fail("storage plugin fixture changed after close: " + source_path.name)
            for plugin_path, source_path, source_bytes in copy_records:
                if plugin_path.read_bytes() != source_bytes:
                    self.fail("temporary plugin copy changed after close: " + plugin_path.name)
                if source_path.read_bytes() != source_bytes:
                    self.fail("plugin source fixture changed after close: " + source_path.name)
            self.marker_path.unlink()
        finally:
            if self.process is not None and self.process.poll() is None:
                try:
                    self.close_agent(server)
                except Exception:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                        self.process.wait(timeout=2)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        try:
                            os.killpg(self.process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        self.process.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
