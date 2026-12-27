import base64
from contextlib import suppress
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import queue
import secrets
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.parse import urlencode, urlsplit

from driver import Bridge, settings
from finalizer_markers import assert_single_marker, wait_for_single_marker


ROOT, RUST_BIN, BUN, HOST = settings()
PLUGIN = Path(__file__).with_name("a51.ts").resolve()


class AgentContextA51(unittest.TestCase):
    def test_scoped_replacement_over_bridge(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a51-") as temp:
            workspace = Path(temp).resolve()
            marker = workspace / "a51-marker"
            with Bridge(RUST_BIN, BUN, HOST, ROOT) as bridge:
                instance = bridge.call(
                    "instance.open", timeout=70, directory=str(workspace), mode="effect", plugins=[str(PLUGIN)],
                )["instance"]

                def rpc(method):
                    return bridge.call(
                        "rpc.call", instance=instance, rpcID="fixture.agent-context.a51",
                        method=method, input={}, timeoutMs=10000,
                    )

                self.check_scope(workspace, rpc)
                bridge.dispose(instance)
                wait_for_single_marker(marker)
                assert_single_marker(self, marker)
                bridge.close()
                assert_single_marker(self, marker)
                assert_single_marker(self, workspace / "a51-scope-marker")
                self.assertFalse((workspace / "a51-executed").exists())

    def test_scoped_replacement_over_http(self):
        with tempfile.TemporaryDirectory(prefix="agent-context-a51-serve-") as temp:
            root = Path(temp).resolve()
            workspace = root / "workspace"
            workspace.mkdir()
            token = secrets.token_hex(24)
            config = root / "config.json"
            config.write_text("{}")
            env = {
                "PATH": os.environ.get("PATH", ""),
                "OPENCODE_CONFIG": str(config),
                "OPENCODE_RUST_HTTP_TOKEN": token,
            }
            for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR"):
                (root / key).mkdir()
                env[key] = str(root / key)

            with socket.socket() as unused:
                unused.bind(("127.0.0.1", 0))
                command = [
                    str(RUST_BIN), "serve", "--port", "0", "--db", str(root / "test.db"),
                    "--directory", str(workspace), "--base-url", f"http://127.0.0.1:{unused.getsockname()[1]}",
                    "--model", "fixture-unused", "--bun", str(BUN), "--host", str(HOST),
                    "--tui-compat", "on", "--tool-policy", "none", "--max-steps", "1",
                    "--plugin-mode", "effect", "--plugin", str(PLUGIN),
                ]
                process = subprocess.Popen(
                    command, cwd=workspace, env=env, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                )
                try:
                    self.check_server(process, workspace, token)
                except BaseException:
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                    raise
                finally:
                    process.stdout.close()
                    process.stderr.close()

    def check_server(self, process, workspace, token):
        ready = queue.Queue()

        def drain(stream):
            for line in stream:
                if stream is process.stdout:
                    with suppress(ValueError):
                        event = json.loads(line)
                        if isinstance(event, dict) and event.get("event") == "ready":
                            ready.put(event.get("url"))
            if stream is process.stdout:
                ready.put(None)

        readers = [threading.Thread(target=drain, args=(stream,), daemon=True)
                   for stream in (process.stdout, process.stderr)]
        for reader in readers:
            reader.start()
        url = ready.get(timeout=70)
        self.assertIsInstance(url, str, "server exited before ready")
        parsed = urlsplit(url)
        self.assertEqual((parsed.scheme, parsed.hostname), ("http", "127.0.0.1"))
        self.assertTrue(parsed.port)
        basic = "Basic " + base64.b64encode(f"opencode:{token}".encode()).decode()
        query = urlencode({"location[directory]": str(workspace)})

        def post(path, body, auth, timeout=10):
            connection = HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
            try:
                connection.request("POST", path, json.dumps(body), {
                    "Authorization": auth, "Content-Type": "application/json",
                })
                response = connection.getresponse()
                return response.status, response.read()
            finally:
                connection.close()

        def rpc(method):
            deadline = time.monotonic() + 10
            while True:
                remaining = deadline - time.monotonic()
                self.assertGreater(remaining, 0, method)
                status, raw = post(
                    f"/api/rpc/fixture.agent-context.a51/{method}?{query}", {"input": {}}, basic, remaining,
                )
                self.assertLessEqual(time.monotonic(), deadline, method)
                if method == "baseline" and status == 400 and json.loads(raw).get("type") == "rpc.unavailable":
                    time.sleep(min(0.05, max(0, deadline - time.monotonic())))
                    continue
                self.assertEqual(status, 200, method)
                return json.loads(raw)["output"]

        self.check_scope(workspace, rpc)
        status, _ = post("/experimental/m2/command", {"id": "close", "op": "close"}, "Bearer " + token)
        self.assertEqual(status, 200)
        self.assertEqual(process.wait(timeout=10), 0)
        for reader in readers:
            reader.join(timeout=5)
            self.assertFalse(reader.is_alive(), "server output did not reach EOF")
        assert_single_marker(self, workspace / "a51-marker")
        assert_single_marker(self, workspace / "a51-scope-marker")
        self.assertFalse((workspace / "a51-executed").exists())

    def check_scope(self, workspace, rpc):
        def invoke(method):
            result = rpc(method)
            self.assertFalse((workspace / "a51-marker").exists())
            self.assertFalse((workspace / "a51-executed").exists())
            return result

        baseline = invoke("baseline")
        self.assertEqual(baseline["location"]["directory"], str(workspace))
        names = {"a51-x", "a51-y"}
        self.assertTrue(names.isdisjoint(entry["name"] for entry in baseline["data"]))

        def check_catalog(method, description):
            catalog = invoke(method)
            self.assertEqual(catalog["location"], baseline["location"])
            self.assertEqual(
                [entry for entry in catalog["data"] if entry["name"] not in names], baseline["data"],
            )
            self.assertEqual(
                [entry for entry in catalog["data"] if entry["name"] in names],
                [{"name": "a51-x", "description": description}, {"name": "a51-y", "description": "other"}],
            )

        check_catalog("before", "first")
        check_catalog("inside", "second")
        check_catalog("read", "first")
        checks = invoke("checks")
        self.assertIs(checks["scopeFinalized"], True)
        assert_single_marker(self, workspace / "a51-scope-marker")
        for key in ("x", "y", "replacement"):
            self.assertTrue(checks[key])
            self.assertTrue(all(result is True for result in checks[key]))
        self.assertIs(invoke("reload"), True)
        check_catalog("read", "first")
        replay = invoke("checks")
        for key in ("x", "y"):
            self.assertEqual(replay[key], [*checks[key], True])
        self.assertEqual(replay["replacement"], checks["replacement"])
