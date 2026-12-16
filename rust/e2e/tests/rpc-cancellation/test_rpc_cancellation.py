"""Public cancellation checks for RPC calls while disposing a plugin instance."""

import hashlib
import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path


PROMISE_SHA256 = "9df4f49ecc4c2faebebb2f68c956cc7b9d16abc1769deeed1db821bdfa85b46e"
M1C_PROMISE_SHA256 = "fd63e70801a1f4577cc87c14a2e74182d44e21488d9a27db080a4a3ded3b41ea"
M1C_EFFECT_SHA256 = "a32ebc8bda25a72763191c4e4a777a7ac34a753d76cf3a1d58d6b914c3583110"
EFFECT_CANCEL_SHA256 = "202e1ed17e4aea579008a4f3580ae897a9659aba1edc0648bf9fa1d9e611c3a4"
INPUT = {"case": "cancel", "value": 23}


class JsonlBridge:
    def __init__(self, process):
        self.process = process
        self.chunks = queue.Queue()
        self.buffer = bytearray()
        self.records = []
        self.thread = threading.Thread(target=self.read_stdout, daemon=True)
        self.thread.start()

    def read_stdout(self):
        while True:
            chunk = self.process.stdout.read1(4096)
            if not chunk:
                self.chunks.put(None)
                return
            self.chunks.put(chunk)

    def record(self, timeout):
        deadline = time.monotonic() + timeout
        while True:
            newline = self.buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.buffer[:newline])
                del self.buffer[:newline + 1]
                try:
                    result = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise AssertionError("bridge emitted a non-JSONL record") from None
                self.records.append(result)
                return result
            try:
                remaining = deadline - time.monotonic()
                chunk = self.chunks.get_nowait() if remaining <= 0 else self.chunks.get(timeout=min(0.1, remaining))
            except queue.Empty:
                if remaining <= 0:
                    raise AssertionError("bridge JSONL response deadline elapsed") from None
                continue
            if chunk is None:
                if self.buffer:
                    raise AssertionError("bridge stdout ended with an incomplete JSONL record")
                return None
            self.buffer.extend(chunk)
        raise AssertionError("bridge JSONL response deadline elapsed")

    def send(self, value, timeout=60):
        self.process.stdin.write(json.dumps(value, separators=(",", ":")).encode("utf-8") + b"\n")
        self.process.stdin.flush()
        return self.record(timeout)

    def send_without_waiting(self, value):
        self.process.stdin.write(json.dumps(value, separators=(",", ":")).encode("utf-8") + b"\n")
        self.process.stdin.flush()

    def assert_quiet(self, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                chunk = self.chunks.get(timeout=min(0.1, max(0, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if chunk is None:
                raise AssertionError("bridge stdout reached EOF before close")
            self.buffer.extend(chunk)
            if b"\n" in self.buffer or self.buffer:
                raise AssertionError("unexpected stdout output while held RPC should be quiet")


class RpcCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-rpc-cancellation-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.jsonl = None
        self.copies = []
        fixtures = [
            (self.required_path("OPENCODE_TEST_RPC_CANCEL_PROMISE"), PROMISE_SHA256),
            (self.required_path("OPENCODE_TEST_M1C_PROMISE"), M1C_PROMISE_SHA256),
            (self.required_path("OPENCODE_TEST_M1C_EFFECT"), M1C_EFFECT_SHA256),
            (Path(__file__).resolve().parent / "effect_cancel.ts", EFFECT_CANCEL_SHA256),
        ]
        for source, expected_hash in fixtures:
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected_hash,
                             "fixture SHA-256 mismatch before bridge launch")

    def tearDown(self):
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
        if self.jsonl is not None:
            self.jsonl.thread.join(timeout=2)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(
                self.json_types_equal(expected[key], actual[key]) for key in expected
            )
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(
                self.json_types_equal(left, right) for left, right in zip(expected, actual)
            )
        return expected == actual

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def copy_fixture(self, phase_root, name, source, expected_hash):
        source_bytes = source.read_bytes()
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), expected_hash, "fixture SHA-256 mismatch")
        plugin_dir = phase_root / "plugins" / name
        plugin_dir.mkdir(parents=True, exist_ok=True)
        target = plugin_dir / (name + ".ts")
        target.write_bytes(source_bytes)
        node_modules = plugin_dir / "node_modules"
        namespace = node_modules / "@opencode"
        namespace.mkdir(parents=True, exist_ok=True)
        (namespace / "plugin").symlink_to(self.required_path("OPENCODE_TEST_PLUGIN_ROOT"), target_is_directory=True)
        (node_modules / "effect").symlink_to(self.required_path("OPENCODE_TEST_EFFECT_ROOT"), target_is_directory=True)
        self.assertEqual(target.read_bytes(), source_bytes, "fixture copy changed during setup")
        self.copies.append((source, target, source_bytes, expected_hash))
        return target

    def check_copies(self):
        for source, target, expected, expected_hash in self.copies:
            self.assertEqual(hashlib.sha256(expected).hexdigest(), expected_hash)
            self.assertEqual(source.read_bytes(), expected, "fixture source changed during run")
            self.assertEqual(target.read_bytes(), expected, "fixture copy changed during run")

    def open_instance(self, mode, directory, plugin, request_id):
        response = self.jsonl.send({
            "id": request_id,
            "op": "instance.open",
            "mode": mode,
            "directory": str(directory),
            "plugins": [str(plugin)],
        })
        self.assertTrue(isinstance(response, dict) and response.get("id") == request_id and response.get("ok") is True,
                        "instance.open acknowledgement mismatch")
        result = response.get("result")
        self.assertTrue(isinstance(result, dict), "instance.open result is missing")
        instance = result.get("instance")
        self.assertTrue(isinstance(instance, str) and instance, "instance.open returned an empty instance")
        return instance

    def call(self, request_id, instance, rpc_id, method, value, timeout=60):
        response = self.jsonl.send({
            "id": request_id,
            "op": "rpc.call",
            "instance": instance,
            "rpcID": rpc_id,
            "method": method,
            "input": value,
        }, timeout)
        return response

    def assert_roundtrip(self, response, request_id, value, revision):
        self.assertTrue(self.json_types_equal(response, {
            "id": request_id,
            "ok": True,
            "result": {"revision": revision, "value": value},
        }), "control roundtrip result mismatch")

    def wait_json_file(self, path, expected, deadline):
        while time.monotonic() < deadline:
            if path.is_file():
                try:
                    actual = json.loads(path.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    time.sleep(0.02)
                    continue
                if self.json_types_equal(actual, expected):
                    return path.read_bytes()
                self.fail("cancellation marker contents mismatch: " + path.name)
            time.sleep(0.02)
        self.fail("cancellation marker did not appear before deadline: " + path.name)

    def wait_text_file(self, path, expected, deadline):
        while time.monotonic() < deadline:
            if path.is_file():
                content = path.read_text(encoding="utf-8")
                if content == expected:
                    return path.read_bytes()
                self.fail("cancellation cleanup marker contents mismatch: " + path.name)
            time.sleep(0.02)
        self.fail("cancellation cleanup marker did not appear before deadline: " + path.name)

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
        found = set()
        frontier = {root_pid}
        while frontier:
            children = {pid for pid, parent in parents.items() if parent in frontier and pid not in found}
            found.update(children)
            frontier = children
        return found

    def profiles(self, tmp):
        found = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                found.append(path)
        return found

    def children_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge child processes remained after close")

    def run_mode(self, mode, fixture_source, fixture_sha, m1c_var, m1c_sha, rpc_id, started_name,
                 terminal_name, cleanup_name=None):
        phase_root = self.root / mode
        workspace, tmp, home, xdg_config, xdg_data, xdg_cache = [
            phase_root / name for name in ("workspace", "tmp", "home", "xdg-config", "xdg-data", "xdg-cache")
        ]
        for directory in (workspace, tmp, home, xdg_config, xdg_data, xdg_cache):
            directory.mkdir(parents=True, exist_ok=True)
        cancellable_source = fixture_source if isinstance(fixture_source, Path) else self.required_path(fixture_source)
        m1c_source = self.required_path(m1c_var)
        cancellable = self.copy_fixture(phase_root, "cancellable", cancellable_source, fixture_sha)
        m1c = self.copy_fixture(phase_root, "m1c", m1c_source, m1c_sha)
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg_config),
            "XDG_DATA_HOME": str(xdg_data),
            "XDG_CACHE_HOME": str(xdg_cache),
            "TMPDIR": str(tmp),
        }
        self.process = subprocess.Popen(
            [str(binary), "bridge", "--bun", str(bun), "--host", str(host)],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.jsonl = JsonlBridge(self.process)

        target = self.open_instance(mode, workspace, cancellable, "open-target")
        control = self.open_instance(mode, workspace, m1c, "open-control")
        control_rpc = "fixture.m1c" if mode == "promise" else "fixture.m1c.effect"
        before = {"key": "probe", "value": {"phase": "before"}}
        self.assert_roundtrip(self.call("control-before", control, control_rpc, "roundtrip", before),
                              "control-before", {"phase": "before"}, 1)

        started = workspace / started_name
        terminal = workspace / terminal_name
        cleanup = workspace / cleanup_name if cleanup_name else None
        for marker in (started, terminal, cleanup):
            if marker is not None:
                self.assertFalse(marker.exists(), "cancellation marker unexpectedly exists before start")

        self.jsonl.send_without_waiting({
            "id": "held",
            "op": "rpc.call",
            "instance": target,
            "rpcID": rpc_id,
            "method": "hold",
            "input": INPUT,
            "timeoutMs": 45000,
        })
        start_deadline = time.monotonic() + 3
        started_expected = {"input": INPUT, "signalAborted": False} if mode == "promise" else INPUT
        started_bytes = self.wait_json_file(started, started_expected, start_deadline)
        self.jsonl.assert_quiet(0.1)
        self.assertFalse(terminal.exists(), "terminal marker appeared before dispose")
        if cleanup is not None:
            self.assertFalse(cleanup.exists(), "cleanup marker appeared before dispose")

        cancel_deadline = time.monotonic() + 5
        self.jsonl.send_without_waiting({"id": "dispose", "op": "instance.dispose", "instance": target})
        held_response = self.jsonl.record(max(0.05, cancel_deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(held_response, {
            "id": "held", "ok": False,
            "error": {"code": "CALL_CANCELLED", "message": "Call cancelled"},
        }), "held RPC response did not match cancellation contract")
        dispose_response = self.jsonl.record(max(0.05, cancel_deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(dispose_response, {"id": "dispose", "ok": True, "result": None}),
                        "dispose response did not follow held cancellation")
        self.assertLessEqual(time.monotonic(), cancel_deadline, "cancellation responses exceeded deadline")

        marker_bytes = self.wait_json_file(terminal, {
            "outcome": "aborted" if mode == "promise" else "interrupted",
            **({"signalAborted": True} if mode == "promise" else {}),
            "input": INPUT,
        }, cancel_deadline)
        cleanup_bytes = self.wait_text_file(cleanup, "done", cancel_deadline) if cleanup is not None else None

        after = {"key": "probe", "value": {"phase": "after"}}
        self.assert_roundtrip(self.call("control-after", control, control_rpc, "roundtrip", after, timeout=5),
                              "control-after", {"phase": "after"}, 2)
        held_ids = [record.get("id") for record in self.jsonl.records if isinstance(record, dict)]
        self.assertEqual(held_ids.count("held"), 1, "held RPC did not receive exactly one response")
        self.jsonl.assert_quiet(0.7)
        self.assertEqual(started.read_bytes(), started_bytes, "start marker changed after dispose")
        self.assertEqual(terminal.read_bytes(), marker_bytes, "terminal marker changed after dispose")
        if cleanup is not None:
            self.assertEqual(cleanup.read_bytes(), cleanup_bytes, "cleanup marker changed after dispose")

        child_pids = self.descendants(self.process.pid)
        profiles = self.profiles(tmp)
        self.assertTrue(profiles, "no bridge profile was observed before close")
        close_deadline = time.monotonic() + 5
        self.jsonl.send_without_waiting({"id": "close", "op": "close"})
        close_response = self.jsonl.record(max(0.05, close_deadline - time.monotonic()))
        self.assertTrue(self.json_types_equal(close_response, {"id": "close", "ok": True, "result": None}),
                        "bridge close response mismatch")
        self.assertLessEqual(time.monotonic(), close_deadline, "close response exceeded deadline")
        self.assertEqual(self.process.wait(timeout=max(0, close_deadline - time.monotonic())), 0)
        self.children_gone(child_pids, close_deadline)
        while time.monotonic() < close_deadline:
            if not self.profiles(tmp) and all(not profile.exists() for profile in profiles):
                break
            time.sleep(min(0.05, max(0, close_deadline - time.monotonic())))
        self.assertTrue(not self.profiles(tmp) and all(not profile.exists() for profile in profiles),
                        "bridge profile remained after close")
        self.assertIsNone(self.jsonl.record(max(0, close_deadline - time.monotonic())),
                          "unexpected stdout record after close response")
        self.assertEqual(started.read_bytes(), started_bytes, "start marker changed before EOF")
        self.assertEqual(terminal.read_bytes(), marker_bytes, "terminal marker changed before EOF")
        if cleanup is not None:
            self.assertEqual(cleanup.read_bytes(), cleanup_bytes, "cleanup marker changed before EOF")
        self.process.stdin.close()
        self.jsonl.thread.join(timeout=2)
        self.assertFalse(self.jsonl.thread.is_alive(), "bridge stdout reader did not stop")
        self.process.stdout.close()
        self.check_copies()

    def test_dispose_cancels_pending_rpc_without_breaking_control_instance(self):
        self.run_mode(
            "promise", "OPENCODE_TEST_RPC_CANCEL_PROMISE", PROMISE_SHA256,
            "OPENCODE_TEST_M1C_PROMISE", M1C_PROMISE_SHA256,
            "fixture.rpc.disconnect", "disconnect-started.json", "disconnect-terminal.json",
            "disconnect-cleanup-marker",
        )
        self.process = None
        self.jsonl = None
        self.run_mode(
            "effect", Path(__file__).resolve().parent / "effect_cancel.ts", EFFECT_CANCEL_SHA256,
            "OPENCODE_TEST_M1C_EFFECT", M1C_EFFECT_SHA256,
            "fixture.rpc.cancel.effect", "cancel-effect-started.json", "cancel-effect-terminal.json",
        )


if __name__ == "__main__":
    unittest.main()
