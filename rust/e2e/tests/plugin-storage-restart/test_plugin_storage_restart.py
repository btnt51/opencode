"""Public restart persistence checks for Promise and Effect storage plugins."""

import hashlib
import http.server
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from test_plugin_storage_scan import AgentJsonl, ModelState, model_handler


MARKER = Path("/sandbox/markers/storage-restart.jsonl")
FIXTURE_HASHES = {
    "promise_a.ts": "39b9b1c914b0d621f8803190574940ee30006d13332e2f30db09783ec061b626",
    "promise_b.ts": "477c6e67d66506f0d4b34f84ed43a036f27f8d192a87591545ebefb5fc8d00c9",
    "promise_c.ts": "89d792711056e009e00a98d87832b6bb1916d17b2717e2a73cd40f7a52e6ae4d",
    "effect_a.ts": "c2acf6aa2038453d30589a9a279c4cbb51aea4086d2232344c76e05b7065d2ff",
    "effect_b.ts": "9a0b4bab2ab4d29a53ed008af8093b22333cf55da416398c327f23f58efe0d09",
    "effect_c.ts": "ee91386dcc285f69aa2936247abaf57af64ae482d19e519b6b92f74125a71902",
}
class StorageRestartTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-storage-restart-")
        self.root = Path(self.temp.name).resolve()
        self.fixture_sources = {name: Path(__file__).resolve().parent / name for name in FIXTURE_HASHES}
        self.fixture_bytes = {name: path.read_bytes() for name, path in self.fixture_sources.items()}
        for name, payload in self.fixture_bytes.items():
            if hashlib.sha256(payload).hexdigest() != FIXTURE_HASHES[name]:
                self.fail("storage restart fixture SHA-256 mismatch: " + name)
        self.assertTrue(MARKER.parent.is_dir(), "coordinator marker directory is unavailable")
        self.assertFalse(MARKER.exists(), "storage restart marker must be absent before Agent start")
        self.model_state = ModelState()
        self.provider = http.server.ThreadingHTTPServer(("127.0.0.1", 0), model_handler(self.model_state))
        self.provider.daemon_threads = True
        self.provider_thread = threading.Thread(target=self.provider.serve_forever, daemon=True)
        self.provider_thread.start()
        self.process = None
        self.jsonl = None
        self.shared_databases = {}
        self.workspaces = {}
        self.loaded_plugins = {"promise": [], "effect": []}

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
        self.provider.shutdown()
        self.provider.server_close()
        self.provider_thread.join(timeout=3)
        if MARKER.exists():
            MARKER.unlink()
        self.temp.cleanup()

    def json_types_equal(self, expected, actual):
        if type(expected) is not type(actual):
            return False
        if isinstance(expected, dict):
            return set(expected) == set(actual) and all(self.json_types_equal(expected[key], actual[key]) for key in expected)
        if isinstance(expected, list):
            return len(expected) == len(actual) and all(self.json_types_equal(a, b) for a, b in zip(expected, actual))
        return expected == actual

    def present(self, value):
        return {"present": False} if value is None else {"present": True, "value": value}

    def expected_rows(self):
        saved = {"value": "saved"}
        return [
            {"cycle": "promise", "phase": "A", "before": {"present": False},
             "setResult": {"returned": "void"}, "after": {"present": True, "value": saved}},
            {"cycle": "promise", "phase": "B", "before": {"present": True, "value": saved},
             "removeResult": {"returned": "void"}, "after": {"present": False}},
            {"cycle": "promise", "phase": "C", "after": {"present": False}},
            {"cycle": "effect", "phase": "A", "before": {"present": False},
             "setResult": {"returned": "void"}, "after": {"present": True, "value": saved}},
            {"cycle": "effect", "phase": "B", "before": {"present": True, "value": saved},
             "removeResult": {"returned": "void"}, "after": {"present": False}},
            {"cycle": "effect", "phase": "C", "after": {"present": False}},
        ]

    def marker_rows(self, expected_count):
        rows = [json.loads(line) for line in MARKER.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), expected_count, "storage restart marker row count mismatch")
        expected = self.expected_rows()[:expected_count]
        self.assertTrue(self.json_types_equal(rows, expected), "storage restart results differ from public contract")
        return rows

    def start_phase(self, cycle, phase, fixture_name):
        phase_root = self.root / (cycle + "-" + phase)
        home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp = [phase_root / name for name in
            ("home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "tmp")]
        for path in (home, xdg_config, xdg_data, xdg_cache, xdg_state, tmp):
            path.mkdir(parents=True, exist_ok=True)
        plugin_source = self.fixture_sources[fixture_name]
        source_bytes = self.fixture_bytes[fixture_name]
        self.assertEqual(hashlib.sha256(source_bytes).hexdigest(), FIXTURE_HASHES[fixture_name])
        plugin_dir = self.root / "loaded-plugins" / cycle / phase
        plugin_dir.mkdir(parents=True)
        plugin_copy = plugin_dir / fixture_name
        shutil.copyfile(plugin_source, plugin_copy)
        node_modules = plugin_dir / "node_modules"
        namespace = node_modules / "@opencode"
        namespace.mkdir(parents=True)
        plugin_root = os.environ.get("OPENCODE_TEST_PLUGIN_ROOT")
        effect_root = os.environ.get("OPENCODE_TEST_EFFECT_ROOT")
        for name, value in (("OPENCODE_TEST_PLUGIN_ROOT", plugin_root), ("OPENCODE_TEST_EFFECT_ROOT", effect_root)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        (namespace / "plugin").symlink_to(plugin_root, target_is_directory=True)
        (node_modules / "effect").symlink_to(effect_root, target_is_directory=True)
        if plugin_copy.read_bytes() != source_bytes:
            self.fail("temporary plugin copy changed before Agent start: " + fixture_name)
        self.loaded_plugins[cycle].append({
            "name": fixture_name,
            "source": plugin_source,
            "source_bytes": source_bytes,
            "plugin_path": plugin_copy,
            "dependencies": [namespace / "plugin", node_modules / "effect"],
        })

        workspace = self.workspaces[cycle]
        database = self.shared_databases[cycle]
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
            "XDG_STATE_HOME": str(xdg_state),
            "TMPDIR": str(tmp),
        }
        base_url = "http://127.0.0.1:" + str(self.provider.server_address[1])
        self.process = subprocess.Popen(
            [binary, "agent", "--db", str(database), "--directory", str(workspace), "--base-url", base_url,
             "--model", "fixture-unused", "--bun", bun, "--host", host],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.jsonl = AgentJsonl(self.process)
        ready = self.jsonl.wait_ready()
        self.assertTrue(self.json_types_equal(ready, {"event": "ready", "protocol": "m2a/2"}), "Agent ready event mismatch")
        return {"cycle": cycle, "phase": phase, "root": phase_root, "tmp": tmp,
                "workspace": workspace, "database": database, "plugin_path": plugin_copy,
                "source": plugin_source, "source_bytes": source_bytes,
                "session_id": cycle + "-" + phase, "item_id": cycle + "-item-" + phase,
                "mode": "promise" if cycle == "promise" else "effect"}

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

    def bridge_profiles(self, tmp):
        paths = []
        for path in tmp.iterdir():
            if path.name.startswith("opencode-rust-bridge-"):
                self.assertFalse(path.is_symlink(), "bridge profile must not be a symlink")
                self.assertTrue(path.is_dir(), "bridge profile must be an ordinary directory")
                paths.append(path)
        return paths

    def wait_gone(self, pids, deadline):
        while time.monotonic() < deadline:
            active = set()
            for pid in pids:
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
        self.fail("Agent child processes remained after close")

    def run_phase(self, cycle, phase, fixture_name, marker_index):
        profile = self.start_phase(cycle, phase, fixture_name)
        closed = False
        try:
            create_id, prompt_id = 1, 2
            created = self.jsonl.send({
                "id": create_id,
                "op": "session.create",
                "sessionID": profile["session_id"],
                "plugins": {"mode": profile["mode"], "paths": [str(profile["plugin_path"])]},
            }, create_id)
            self.assertTrue(self.json_types_equal(created.get("result"), {"sessionID": profile["session_id"]}),
                            "session.create result mismatch")
            prompted = self.jsonl.send({
                "id": prompt_id,
                "op": "session.prompt",
                "sessionID": profile["session_id"],
                "itemID": profile["item_id"],
                "text": "storage restart",
            }, prompt_id)
            self.assertTrue(self.json_types_equal(prompted.get("result"), {
                "sessionID": profile["session_id"], "itemID": profile["item_id"],
            }), "session.prompt result mismatch")
            event = self.jsonl.wait_execution(profile["session_id"], profile["item_id"])
            self.assertEqual(event.get("sessionID"), profile["session_id"])
            self.assertEqual(event.get("itemID"), profile["item_id"])
            self.assertEqual(event.get("steps"), 1)
            rows = self.marker_rows(marker_index)
            self.assertEqual(rows[-1]["cycle"], cycle)
            self.assertEqual(rows[-1]["phase"], phase)
            if profile["plugin_path"].read_bytes() != profile["source_bytes"]:
                self.fail("temporary plugin copy changed during phase: " + fixture_name)
            if profile["source"].read_bytes() != profile["source_bytes"]:
                self.fail("plugin source fixture changed during phase: " + fixture_name)
            self.close_phase(profile)
            closed = True
            if profile["plugin_path"].read_bytes() != profile["source_bytes"]:
                self.fail("temporary plugin copy changed after close: " + fixture_name)
            if profile["source"].read_bytes() != profile["source_bytes"]:
                self.fail("plugin source fixture changed after close: " + fixture_name)
            for name in ("home", "xdg-config", "xdg-data", "xdg-cache", "xdg-state", "tmp"):
                shutil.rmtree(profile["root"] / name)
            if self.process.stdin is not None:
                self.process.stdin.close()
            self.jsonl.thread.join(timeout=2)
            self.assertFalse(self.jsonl.thread.is_alive(), "Agent stdout reader did not stop after close")
            for stream in (self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()
            self.process = None
            self.jsonl = None
        finally:
            if not closed and self.process is not None and self.process.poll() is None:
                try:
                    self.close_phase(profile)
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

    def close_phase(self, profile):
        self.assertIsNone(self.process.poll(), "Agent exited before close")
        child_pids = self.descendants(self.process.pid)
        profiles = self.bridge_profiles(profile["tmp"])
        self.assertTrue(profiles, "no bridge profile was observed for this phase")
        start = time.monotonic()
        agent_deadline = start + 10
        bridge_deadline = start + 5
        response = self.jsonl.send({"id": "close", "op": "close"}, "close", timeout=max(0.1, agent_deadline - time.monotonic()))
        self.assertLessEqual(time.monotonic(), agent_deadline, "close response arrived after deadline")
        self.assertLessEqual(time.monotonic(), bridge_deadline, "bridge close/profile deadline elapsed before cleanup")
        self.assertTrue(self.json_types_equal(response, {"id": "close", "ok": True, "result": None}),
                        "Agent close response mismatch")
        while time.monotonic() < bridge_deadline:
            if not self.bridge_profiles(profile["tmp"]) and all(not path.exists() for path in profiles):
                break
            time.sleep(min(0.05, max(0, bridge_deadline - time.monotonic())))
        self.assertTrue(not self.bridge_profiles(profile["tmp"]) and all(not path.exists() for path in profiles),
                        "bridge profile remained after close")
        self.assertEqual(self.process.wait(timeout=max(0, agent_deadline - time.monotonic())), 0)
        self.wait_gone(child_pids, agent_deadline)

    def test_promise_then_effect_storage_survives_full_agent_restarts(self):
        self.assertFalse(MARKER.exists(), "storage restart marker must be absent before run")
        self.workspaces = {
            "promise": self.root / "workspace-promise",
            "effect": self.root / "workspace-effect",
        }
        for workspace in self.workspaces.values():
            workspace.mkdir()
        self.shared_databases = {
            "promise": self.root / ("m5-storage-restart-promise-" + uuid.uuid4().hex + ".sqlite"),
            "effect": self.root / ("m5-storage-restart-effect-" + uuid.uuid4().hex + ".sqlite"),
        }
        phases = [
            ("promise", "A", "promise_a.ts"),
            ("promise", "B", "promise_b.ts"),
            ("promise", "C", "promise_c.ts"),
            ("effect", "A", "effect_a.ts"),
            ("effect", "B", "effect_b.ts"),
            ("effect", "C", "effect_c.ts"),
        ]
        for index, (cycle, phase, fixture_name) in enumerate(phases, start=1):
            self.run_phase(cycle, phase, fixture_name, index)
            if phase == "C":
                for loaded in self.loaded_plugins[cycle]:
                    if loaded["plugin_path"].read_bytes() != loaded["source_bytes"]:
                        self.fail("loaded plugin copy changed before cycle completion: " + loaded["name"])
                    if loaded["source"].read_bytes() != loaded["source_bytes"]:
                        self.fail("plugin source fixture changed before cycle completion: " + loaded["name"])
                    for dependency in loaded["dependencies"]:
                        self.assertTrue(dependency.is_symlink(), "loaded plugin dependency link disappeared")
                shutil.rmtree(self.root / "loaded-plugins" / cycle)

        rows = [json.loads(line) for line in MARKER.read_text(encoding="utf-8").splitlines()]
        expected_rows = self.expected_rows()
        self.assertTrue(self.json_types_equal(rows, expected_rows), "final storage restart marker sequence mismatch")
        with self.model_state.lock:
            self.assertEqual(self.model_state.count, 6)
            self.assertEqual(self.model_state.paths, ["/chat/completions"] * 6)
        for name, source in self.fixture_sources.items():
            payload = source.read_bytes()
            if hashlib.sha256(payload).hexdigest() != FIXTURE_HASHES[name]:
                self.fail("storage restart fixture changed: " + name)
        for db in self.shared_databases.values():
            self.assertTrue(db.is_file(), "shared database disappeared before C completion")
        for workspace in self.workspaces.values():
            self.assertTrue(workspace.is_dir(), "shared workspace disappeared before C completion")
        MARKER.unlink()


if __name__ == "__main__":
    unittest.main()
