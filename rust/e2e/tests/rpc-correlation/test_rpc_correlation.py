"""Public JSONL correlation checks for the two M1c plugin fixtures."""

import hashlib
import json
import os
import selectors
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


PLUGIN_HASHES = {
    "OPENCODE_TEST_M1C_PROMISE": "fd63e70801a1f4577cc87c14a2e74182d44e21488d9a27db080a4a3ded3b41ea",
    "OPENCODE_TEST_M1C_EFFECT": "a32ebc8bda25a72763191c4e4a777a7ac34a753d76cf3a1d58d6b914c3583110",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RpcCorrelationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-rpc-correlation-")
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.tmp = self.root / "tmp"
        self.workspace = self.root / "workspace"
        self.home.mkdir()
        self.tmp.mkdir()
        self.workspace.mkdir()
        self.process = None
        self.selector = None
        self.raw_buffer = bytearray()
        self.messages = []
        self.consumed_ids = []

    def tearDown(self):
        if self.process is not None:
            if self.process.poll() is None:
                try:
                    os.killpg(self.process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(self.process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    self.process.wait(timeout=3)
            if self.process.stdin:
                self.process.stdin.close()
            if self.process.stdout:
                self.process.stdout.close()
        if self.selector is not None:
            self.selector.close()
        self.temp.cleanup()

    def runtime(self):
        env = os.environ.copy()
        values = [env.get("OPENCODE_RUST_BIN"), env.get("OPENCODE_BUN"), env.get("OPENCODE_BRIDGE_HOST")]
        for name, value in zip(("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"), values):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        plugins = {}
        for name, digest in PLUGIN_HASHES.items():
            value = env.get(name)
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " path is required")
            path = Path(value)
            self.assertTrue(path.is_file(), "public plugin input file is unavailable")
            self.assertEqual(sha256(path), digest, "public plugin SHA-256 mismatch")
            plugins[name] = (path, digest)
        child_env = {
            "PATH": env.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TMPDIR": str(self.tmp),
        }
        return values[0], values[1], values[2], plugins, child_env

    def verify_plugin_hashes(self, plugins):
        for path, digest in plugins.values():
            self.assertTrue(path.is_file(), "public plugin input file disappeared")
            self.assertEqual(sha256(path), digest, "public plugin changed during test")

    def begin_jsonl(self):
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)

    def next_message(self, deadline):
        while time.monotonic() < deadline:
            newline = self.raw_buffer.find(b"\n")
            if newline >= 0:
                line = bytes(self.raw_buffer[:newline])
                del self.raw_buffer[:newline + 1]
                if not line.strip():
                    continue
                try:
                    return json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("bridge emitted a non-JSONL line")
            remaining = max(0, deadline - time.monotonic())
            if not self.selector.select(remaining):
                break
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                break
            self.raw_buffer.extend(chunk)
        self.fail("timed out waiting for a complete JSONL line")

    def message(self, predicate, timeout, description):
        deadline = time.monotonic() + timeout
        for index, value in enumerate(self.messages):
            if predicate(value):
                return self.messages.pop(index)
        while time.monotonic() < deadline:
            value = self.next_message(deadline)
            if predicate(value):
                return value
            self.messages.append(value)
        self.fail("timed out waiting for " + description)

    def response(self, request_id, timeout):
        response = self.message(lambda value: isinstance(value, dict) and value.get("id") == request_id,
                                timeout, "response ID " + str(request_id))
        self.assertNotIn(request_id, self.consumed_ids, "duplicate response ID")
        self.consumed_ids.append(request_id)
        return response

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

    def wait_closed(self, profiles, child_pids, deadline):
        self.assertEqual(self.process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        while time.monotonic() < deadline and any(path.exists() for path in profiles):
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertFalse(any(path.exists() for path in profiles), "bridge profile remains after close")
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
                try:
                    state = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0]
                    if state != "Z":
                        active.add(pid)
                except FileNotFoundError:
                    pass
                except (OSError, ValueError, IndexError):
                    try:
                        os.kill(pid, 0)
                        active.add(pid)
                    except ProcessLookupError:
                        pass
                    except PermissionError:
                        active.add(pid)
            if not active:
                return
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.fail("bridge child process remains after close")

    def drain_to_eof(self, deadline):
        eof = False
        while time.monotonic() < deadline:
            if not self.selector.select(max(0, deadline - time.monotonic())):
                break
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                eof = True
                break
            self.raw_buffer.extend(chunk)
            while b"\n" in self.raw_buffer:
                newline = self.raw_buffer.find(b"\n")
                line = bytes(self.raw_buffer[:newline])
                del self.raw_buffer[:newline + 1]
                if not line.strip():
                    continue
                try:
                    self.messages.append(json.loads(line))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("bridge emitted a non-JSONL line before stdout EOF")
        self.assertTrue(eof, "stdout did not reach EOF within close deadline")
        self.assertEqual(self.raw_buffer, b"", "incomplete JSONL tail after stdout EOF")

    def test_promise_and_effect_rpc_responses_remain_correlated(self):
        binary, bun, host, plugins, env = self.runtime()
        command = [binary, "bridge", "--bun", bun, "--host", host]
        self.process = subprocess.Popen(command, cwd=self.workspace, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        self.begin_jsonl()
        try:
            for request_id, mode, plugin_var in (
                ("open-p", "promise", "OPENCODE_TEST_M1C_PROMISE"),
                ("open-e", "effect", "OPENCODE_TEST_M1C_EFFECT"),
            ):
                request = {"id": request_id, "op": "instance.open", "mode": mode,
                           "directory": str(self.workspace), "plugins": [str(plugins[plugin_var][0])]}
                self.process.stdin.write((json.dumps(request) + "\n").encode("utf-8"))
                self.process.stdin.flush()
                response = self.response(request_id, 60)
                self.assertEqual(set(response), {"id", "ok", "result"})
                self.assertIs(response["ok"], True)
                self.assertEqual(response["id"], request_id)
                self.assertIsInstance(response["result"], dict)
                self.assertEqual(set(response["result"]), {"instance"})
                self.assertIsInstance(response["result"].get("instance"), str)
                self.assertTrue(response["result"]["instance"])
                if mode == "promise":
                    promise_handle = response["result"]["instance"]
                else:
                    effect_handle = response["result"]["instance"]
            self.assertNotEqual(promise_handle, effect_handle)

            calls = (
                ("promise-1", promise_handle, "fixture.m1c", {"correlation": "P1"}, 1),
                (101, effect_handle, "fixture.m1c.effect", {"correlation": "E1"}, 1),
                ("promise-2", promise_handle, "fixture.m1c", {"correlation": "P2"}, 2),
            )
            for request_id, handle, rpc_id, value, revision in calls:
                request = {"id": request_id, "op": "rpc.call", "instance": handle, "rpcID": rpc_id,
                           "method": "roundtrip", "input": {"key": "a", "value": value}, "timeoutMs": 5000}
                self.process.stdin.write((json.dumps(request) + "\n").encode("utf-8"))
                self.process.stdin.flush()
                response = self.response(request_id, 10)
                self.assertEqual(response, {"id": request_id, "ok": True,
                                            "result": {"revision": revision, "value": value}})
            self.verify_plugin_hashes(plugins)
            profiles = sorted(path for path in self.tmp.glob("opencode-rust-bridge-*") if path.is_dir() and not path.is_symlink())
            self.assertTrue(profiles, "no bridge profile was observed before close")
            child_pids = self.descendants(self.process.pid)
            close_deadline = time.monotonic() + 5
            self.process.stdin.write((json.dumps({"id": "close", "op": "close"}) + "\n").encode("utf-8"))
            self.process.stdin.flush()
            self.assertEqual(self.response("close", max(0, close_deadline - time.monotonic())),
                             {"id": "close", "ok": True, "result": None})
            self.assertEqual(self.consumed_ids, ["open-p", "open-e", "promise-1", 101, "promise-2", "close"])
            self.wait_closed(profiles, child_pids, close_deadline)
            self.drain_to_eof(close_deadline)
            all_messages = [*self.messages]
            for request_id in ("open-p", "open-e", "promise-1", 101, "promise-2", "close"):
                self.assertEqual(sum(isinstance(item, dict) and item.get("id") == request_id for item in all_messages), 0,
                                 "unconsumed or repeated response remains after close")
            self.verify_plugin_hashes(plugins)
        finally:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
