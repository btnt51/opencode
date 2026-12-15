"""E5-052-RELAY: public cancellation and owned Linux resource observations."""

import json
import os
from pathlib import Path
import shlex
import socketserver
import stat
import tempfile
import threading
import time
import unittest
import uuid

from test_shell_network_policy import Agent, FixtureProvider, ENDPOINT_HOST, env_path


def process_identity(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return {"pid": pid, "starttime": int(fields[19]), "state": fields[0], "processGroup": int(fields[2])}
    except (FileNotFoundError, ProcessLookupError):
        return None


def descendants(pid):
    result = []
    pending = [pid]
    seen = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        identity = process_identity(current)
        if identity is None:
            continue
        result.append(identity)
        try:
            children = Path(f"/proc/{current}/task/{current}/children").read_text().split()
        except (FileNotFoundError, ProcessLookupError):
            children = []
        pending.extend(int(child) for child in children)
    return result


def same_process(identity):
    current = process_identity(identity["pid"])
    return current is not None and current["starttime"] == identity["starttime"]


def wait_for(predicate, deadline, label):
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.02)
    raise AssertionError("deadline waiting for " + label)


class RelayHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(20)
        with self.server.lock:
            self.server.observed["acceptCount"] = self.server.observed.get("acceptCount", 0) + 1
            self.server.observed["acceptedAt"] = time.monotonic()
        try:
            data = self.rfile.readline(64)
            with self.server.lock:
                self.server.observed["received"] = data.decode("ascii")
            if data != b"RELAY_PING\n":
                return
            self.wfile.write(b"RELAY_PONG\n")
            self.wfile.flush()
            with self.server.lock:
                self.server.observed["pongAt"] = time.monotonic()
            data = self.rfile.read(1)
            with self.server.lock:
                self.server.observed["endAt"] = time.monotonic()
                self.server.observed["end"] = "eof" if data == b"" else "unexpected-data"
        except (OSError, TimeoutError) as error:
            with self.server.lock:
                self.server.observed["endAt"] = time.monotonic()
                self.server.observed["end"] = type(error).__name__
        finally:
            self.server.ended.set()


class RelayListener(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        super().__init__((ENDPOINT_HOST, 0), RelayHandler)
        self.lock = threading.Lock()
        self.observed = {}
        self.ended = threading.Event()


def relay_command(port):
    code = f"""import os, socket, urllib.parse
proxy = urllib.parse.urlsplit(os.environ["HTTP_PROXY"])
sock = socket.create_connection((proxy.hostname, proxy.port), timeout=20)
sock.settimeout(20)
stream = sock.makefile("rb")
sock.sendall(b"CONNECT {ENDPOINT_HOST}:{port} HTTP/1.1\\r\\nHost: {ENDPOINT_HOST}:{port}\\r\\n\\r\\n")
status = stream.readline()
assert status.split()[1] == b"200", status
while True:
    line = stream.readline()
    if not line:
        raise RuntimeError("proxy closed before CONNECT headers")
    if line == b"\\r\\n":
        break
sock.sendall(b"RELAY_PING\\n")
assert stream.readline() == b"RELAY_PONG\\n"
print("RELAY_READY", flush=True)
stream.read(1)
"""
    return "/usr/bin/python3 -c " + shlex.quote(code) + " & child=$!; wait \"$child\""


class ShellNetworkRelayCloseTests(unittest.TestCase):
    def test_relay_interrupt_cleanup(self):
        artifacts = env_path("ROOT_NETWORK_ARTIFACT_DIR")
        artifacts.mkdir(parents=True, exist_ok=True)
        project_parent = env_path("ROOT_NETWORK_PROJECT_DIR")
        rust_bin = str(env_path("ROOT_NETWORK_RUST_BIN"))
        bun = str(env_path("ROOT_NETWORK_BUN"))
        host = os.environ["ROOT_NETWORK_HOST"]
        evidence = {"contract": "E5-052-RELAY", "cleanup": None}
        with tempfile.TemporaryDirectory(prefix="relay-close-", dir=os.environ["TMPDIR"]) as temporary, \
             tempfile.TemporaryDirectory(prefix="relay-close-", dir=project_parent) as project_temp:
            root = Path(temporary).resolve()
            project = Path(project_temp).resolve()
            broker_tmp = root / "tmp"
            broker_tmp.mkdir()
            listener = RelayListener()
            provider = FixtureProvider()
            listener_thread = threading.Thread(target=listener.serve_forever, daemon=True)
            provider_thread = threading.Thread(target=provider.serve_forever, daemon=True)
            listener_thread.start()
            provider_thread.start()
            agent = None
            try:
                port = listener.server_address[1]
                policy = root / "policy.json"
                policy.write_text(json.dumps({"allow": [{"host": ENDPOINT_HOST, "ports": [port], "private": True}]}))
                provider.call_id = "relay-call-" + uuid.uuid4().hex[:8]
                provider.call_arguments = {"command": relay_command(port), "timeout": 20000}
                argv = [
                    rust_bin, "agent", "--db", str(root / "owned.sqlite"), "--directory", str(project),
                    "--base-url", f"http://127.0.0.1:{provider.server_port}/v1", "--model", "local-shell-network",
                    "--bun", bun, "--host", host, "--step-accounting", "logical",
                    "--restart-recovery", "managed", "--tool-policy", "shell",
                    "--shell-network-policy", str(policy), "--max-steps", "4", "--timeout-ms", "20000",
                ]
                evidence["profile"] = json.loads(policy.read_text())
                evidence["command"] = provider.call_arguments["command"]
                agent = Agent(argv, artifacts, "relay-close-" + uuid.uuid4().hex[:8])
                previous_tmp = os.environ.get("TMPDIR")
                try:
                    os.environ["TMPDIR"] = str(broker_tmp)
                    agent.start()
                finally:
                    if previous_tmp is None:
                        os.environ.pop("TMPDIR", None)
                    else:
                        os.environ["TMPDIR"] = previous_tmp
                session = "relay-close-" + uuid.uuid4().hex[:8]
                evidence["sessionID"] = session
                evidence["create"] = agent.send("session.create", sessionID=session)
                evidence["prompt"] = agent.send("session.prompt", sessionID=session,
                                                itemID="relay-start", text="RELAY", resume=True)

                def ready_event():
                    return next((entry["frame"] for entry in list(agent.events)
                                 if entry["frame"].get("event") == "tool.output"
                                 and entry["frame"].get("sessionID") == session
                                 and entry["frame"].get("callID") == provider.call_id
                                 and entry["frame"].get("stream") == "stdout"
                                 and "RELAY_READY" in entry["frame"].get("text", "")), None)

                evidence["readyOutput"] = wait_for(ready_event, time.monotonic() + 15, "relay output")
                self.assertTrue(listener.ended.wait(0.02) is False, "upstream ended before cancellation")
                started = [entry["frame"] for entry in list(agent.events)
                           if entry["frame"].get("event") == "tool.started"
                           and entry["frame"].get("sessionID") == session
                           and entry["frame"].get("callID") == provider.call_id]
                evidence["started"] = started
                self.assertEqual(len(started), 1)
                self.assertEqual(started[0]["name"], "shell")
                identities = descendants(started[0]["pid"])
                evidence["processesBefore"] = identities
                self.assertGreaterEqual(len(identities), 2, "shell and child must be observable")

                def broker_sockets():
                    return [str(path) for directory in broker_tmp.glob("opencode-network-*")
                            for path in directory.rglob("broker.sock")
                            if stat.S_ISSOCK(path.stat().st_mode)]

                sockets = wait_for(broker_sockets, time.monotonic() + 2, "owned broker socket")
                evidence["brokerSocketsBefore"] = sockets
                with listener.lock:
                    evidence["upstreamBeforeCancel"] = dict(listener.observed)
                    evidence["cancelAt"] = time.monotonic()
                self.assertEqual(evidence["upstreamBeforeCancel"].get("received"), "RELAY_PING\n")
                self.assertEqual(evidence["upstreamBeforeCancel"].get("acceptCount"), 1)
                self.assertIn("pongAt", evidence["upstreamBeforeCancel"])
                self.assertNotIn("endAt", evidence["upstreamBeforeCancel"])
                evidence["interrupt"] = agent.send("session.interrupt", sessionID=session, awaitSettlement=True,
                                                   _deadline=evidence["cancelAt"] + 5)
                evidence["interruptAt"] = time.monotonic()
                cleanup_deadline = evidence["interruptAt"] + 5
                wait_for(listener.ended.is_set, cleanup_deadline, "upstream EOF")
                wait_for(lambda: not any(same_process(identity) for identity in identities),
                         cleanup_deadline, "owned process exit")
                wait_for(lambda: not any(Path(path).exists() or Path(path).parent.exists() for path in sockets),
                         cleanup_deadline, "broker removal")
                evidence["releasedAt"] = time.monotonic()
                evidence["processesAfter"] = [identity for identity in identities if same_process(identity)]
                evidence["brokerDirectoriesAfter"] = [str(path) for path in broker_tmp.glob("opencode-network-*")]
                with listener.lock:
                    evidence["upstreamAfterCancel"] = dict(listener.observed)

                def correlated_event(name):
                    return next((entry["frame"] for entry in list(agent.events)
                                 if entry["frame"].get("event") == name
                                 and entry["frame"].get("sessionID") == session
                                 and entry["frame"].get("itemID") == "relay-start"
                                 and (name != "tool.completed" or entry["frame"].get("callID") == provider.call_id)), None)

                evidence["cancelledTool"] = wait_for(lambda: correlated_event("tool.completed"),
                                                      time.monotonic() + 5, "cancelled shell completion")
                evidence["interruptedEvent"] = wait_for(lambda: correlated_event("execution.interrupted"),
                                                         time.monotonic() + 5, "user interruption")
                evidence["historyAfterCancel"] = agent.send("session.history", sessionID=session,
                                                            _deadline=time.monotonic() + 5)
                evidence["nextPrompt"] = agent.send("session.prompt", sessionID=session, itemID="relay-next",
                                                   text="NEXT", resume=True)
                evidence["idle"] = agent.send("session.awaitIdle", sessionID=session,
                                               _deadline=time.monotonic() + 15)
                evidence["history"] = agent.send("session.history", sessionID=session)
                evidence["providerRequests"] = list(provider.requests)
                evidence["events"] = list(agent.events)
            finally:
                if agent is not None:
                    evidence["cleanup"] = agent.close()
                with listener.lock:
                    evidence["upstreamBeforeStop"] = dict(listener.observed)
                evidence["listenerStopAt"] = time.monotonic()
                listener.shutdown()
                listener.server_close()
                listener_thread.join(5)
                provider.shutdown()
                provider.server_close()
                provider_thread.join(5)
                evidence["serversStopped"] = not listener_thread.is_alive() and not provider_thread.is_alive()
                (artifacts / "shell-network-relay-close-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")

            self.assertTrue(evidence["create"]["ok"])
            self.assertTrue(evidence["prompt"]["ok"])
            self.assertTrue(evidence["interrupt"]["ok"])
            self.assertTrue(evidence["interrupt"]["result"]["interrupted"])
            self.assertEqual(evidence["cancelledTool"]["name"], "shell")
            cancelled = json.loads(evidence["cancelledTool"]["content"])
            self.assertTrue(cancelled["cancelled"])
            self.assertFalse(cancelled["timedOut"])
            self.assertEqual(evidence["interruptedEvent"]["reason"], "user")
            last_execution = evidence["historyAfterCancel"]["result"]["lastExecution"]
            self.assertEqual(last_execution["itemID"], "relay-start")
            self.assertEqual(last_execution["status"], "interrupted")
            self.assertEqual(last_execution["reason"], "user")
            tool_messages = [message for message in evidence["historyAfterCancel"]["result"]["messages"]
                             if message.get("role") == "tool" and message.get("tool_call_id") == provider.call_id]
            self.assertEqual(len(tool_messages), 1)
            self.assertLessEqual(evidence["interruptAt"] - evidence["cancelAt"], 5)
            self.assertLessEqual(evidence["releasedAt"] - evidence["interruptAt"], 5)
            upstream = evidence["upstreamAfterCancel"]
            self.assertEqual(upstream["end"], "eof")
            self.assertGreaterEqual(upstream["endAt"], evidence["cancelAt"])
            self.assertLess(upstream["endAt"], evidence["listenerStopAt"])
            self.assertEqual(evidence["processesAfter"], [])
            self.assertEqual(evidence["brokerDirectoriesAfter"], [])
            self.assertTrue(evidence["nextPrompt"]["ok"])
            self.assertTrue(evidence["idle"]["ok"])
            self.assertTrue(evidence["history"]["ok"])
            self.assertEqual(len(evidence["providerRequests"]), 2)
            self.assertTrue(any(message.get("role") == "assistant" and message.get("content") == "NEXT_DONE"
                                for message in evidence["history"]["result"]["messages"]))
            self.assertEqual(evidence["history"]["result"]["lastExecution"]["status"], "completed")
            self.assertEqual(evidence["history"]["result"]["lastExecution"]["itemID"], "relay-next")
            self.assertTrue(evidence["cleanup"]["reply"]["ok"])
            self.assertEqual(evidence["cleanup"]["exit"], 0)
            self.assertIsNone(evidence["cleanup"]["fallback"])
            self.assertFalse(evidence["cleanup"]["errors"])
            self.assertTrue(all(evidence["cleanup"][key] for key in ("reaped", "readerStopped", "stdinClosed", "stdoutClosed")))
            self.assertTrue(evidence["serversStopped"])


if __name__ == "__main__":
    unittest.main()
