"""Public HTTP Git and CLI checks for result 6-010."""

import hashlib
import http.server
import json
import os
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path


GIT_TARGET = "git+http://127.0.0.1:49377/plugin.git#842e59aa907f9f3df28562388e1c80b351d598c9"
COMMIT_B = "3419ffc7c33fe2872e355c08082ca3eb7dc46f35"
GIT_JSON = Path("/sandbox/markers/git.json")
PACKAGE_HASHES = {
    "package.json": "be12c002e4b4c63c6848a3bf0d8fded43a52f55efbc592164debf8de27bcd4f5",
    "server.js": "7c358d9f569ca2bbd04705190afb51bde096cdcadb4f7718dcd6051d513d7ea5",
}
B_SERVER_HASH = "9be837870c79237911a16c38737932dc0bfcca7e219c345f75c86fd9ffe104ba"
INVALID_TARGETS = {
    "branch": "git+http://127.0.0.1:49377/plugin.git#moving",
    "short": "git+http://127.0.0.1:49377/plugin.git#842e59a",
    "query": "git+http://127.0.0.1:49377/plugin.git?fixture=1#842e59aa907f9f3df28562388e1c80b351d598c9",
    "credentials": "git+http://fixture:synthetic@127.0.0.1:49377/plugin.git#842e59aa907f9f3df28562388e1c80b351d598c9",
}


class GitHttpHandler(http.server.BaseHTTPRequestHandler):
    repository_root = ""
    requests_seen = []

    def handle_git_http(self):
        type(self).requests_seen.append((self.command, self.path))
        path_info, _, query = self.path.partition("?")
        if not path_info.startswith("/plugin.git/"):
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", "0"))) if self.command == "POST" else b""
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": "/nonexistent",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_CONFIG_GLOBAL": "/dev/null",
        }
        env.update({
            "GIT_PROJECT_ROOT": type(self).repository_root,
            "GIT_HTTP_EXPORT_ALL": "1",
            "PATH_INFO": path_info,
            "REQUEST_METHOD": self.command,
            "QUERY_STRING": query,
            "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            "CONTENT_LENGTH": str(len(body)),
            "REMOTE_USER": "",
            "REMOTE_ADDR": "127.0.0.1",
            "SERVER_PROTOCOL": "HTTP/1.1",
            "HTTP_HOST": self.headers.get("Host", "127.0.0.1:49377"),
        })
        try:
            response = subprocess.run(["git", "http-backend"], input=body, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, env=env, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            self.send_error(502)
            return
        headers, separator, payload = response.stdout.partition(b"\r\n\r\n")
        if not separator:
            headers, separator, payload = response.stdout.partition(b"\n\n")
        status = 200
        output_headers = []
        for line in headers.decode("latin-1").splitlines():
            if line.lower().startswith("status:"):
                try:
                    status = int(line.split()[1])
                except (ValueError, IndexError):
                    status = 500
            elif ":" in line:
                name, value = line.split(":", 1)
                output_headers.append((name.strip(), value.strip()))
        self.send_response(status)
        for name, value in output_headers:
            if name.lower() not in {"connection", "transfer-encoding", "content-length"}:
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.handle_git_http()

    def do_POST(self):
        self.handle_git_http()

    def log_message(self, format, *args):
        return


class GitPluginTargetTests(unittest.TestCase):
    def setUp(self):
        repository = os.environ.get("OPENCODE_TEST_GIT_REPOSITORY")
        self.assertTrue(repository and Path(repository).is_absolute(), "absolute bare Git repository path is required")
        self.repository = Path(repository)
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-git-plugin-")
        self.root = Path(self.temp.name)
        self.processes = []
        self.owned_marker = False

    def tearDown(self):
        for process in self.processes:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if process.poll() is None:
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
        if self.owned_marker:
            GIT_JSON.unlink(missing_ok=True)
        self.temp.cleanup()

    def runtime(self):
        env = os.environ.copy()
        values = [env.get("OPENCODE_RUST_BIN"), env.get("OPENCODE_BUN"), env.get("OPENCODE_BRIDGE_HOST")]
        for name, value in zip(("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"), values):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return values[0], values[1], values[2]

    def environment(self, name):
        home = self.root / (name + "-home")
        tmp = self.root / (name + "-tmp")
        workspace = self.root / (name + "-workspace")
        home.mkdir()
        tmp.mkdir()
        workspace.mkdir()
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
            "OPENCODE_TEST_PLUGIN_MARKER": str(GIT_JSON),
        }
        return env, home, tmp, workspace

    def start_server(self):
        self.assertTrue(self.repository.is_dir(), "bare Git repository input is unavailable")
        repository_root = self.root / "http-root"
        repository_root.mkdir()
        (repository_root / "plugin.git").symlink_to(self.repository, target_is_directory=True)
        GitHttpHandler.repository_root = str(repository_root)
        GitHttpHandler.requests_seen = []
        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 49377), GitHttpHandler)
        except OSError:
            self.fail("isolated loopback Git HTTP port is unavailable")
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def verify_public_moving_ref(self, server):
        with urllib.request.urlopen("http://127.0.0.1:49377/plugin.git/info/refs?service=git-upload-pack", timeout=10) as response:
            payload = response.read()
        self.assertIn((COMMIT_B + " refs/heads/moving").encode("ascii"), payload)
        GitHttpHandler.requests_seen = []

    def read_jsonl(self, process, timeout):
        import selectors

        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                line = process.stdout.readline()
                if not line:
                    break
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        finally:
            selector.close()
        self.fail("timed out waiting for public JSONL response")

    def profiles(self, tmp):
        return [path for path in tmp.glob("opencode-rust-bridge-*") if path.is_dir() and not path.is_symlink()]

    def installed_pair(self, profiles):
        self.assertTrue(profiles, "bridge profile was not observed")
        found = {name: [] for name in PACKAGE_HASHES}
        for profile in profiles:
            for name in found:
                for path in profile.rglob(name):
                    if path.is_symlink() or not path.is_file():
                        continue
                    if hashlib.sha256(path.read_bytes()).hexdigest() == PACKAGE_HASHES[name]:
                        found[name].append(path)
        for name in found:
            self.assertTrue(found[name], "expected version A file missing: " + name)
        self.assertTrue({path.parent for path in found["package.json"]} & {path.parent for path in found["server.js"]}, "version A files are not colocated")
        self.assertFalse(any(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == B_SERVER_HASH
                             for profile in profiles for path in profile.rglob("*")), "moving branch version B was installed instead of commit A")

    def installed_hash_present(self, root):
        expected = set(PACKAGE_HASHES.values()) | {B_SERVER_HASH}
        return any(path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() in expected
                   for path in root.rglob("*"))

    def wait_for_git_marker(self, deadline):
        expected = {"id": "fixture.remote.git", "revision": "a", "options": {}}
        while time.monotonic() < deadline:
            try:
                if json.loads(GIT_JSON.read_text(encoding="utf-8")) == expected:
                    return
            except (OSError, json.JSONDecodeError):
                pass
            time.sleep(0.05)
        self.fail("expected Git plugin marker did not appear")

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

    def close_check(self, process, profiles, child_pids, deadline):
        self.assertEqual(process.wait(timeout=max(0, deadline - time.monotonic())), 0)
        while time.monotonic() < deadline and any(path.exists() for path in profiles):
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        self.assertFalse(any(path.exists() for path in profiles), "bridge profile root remains after close")
        while time.monotonic() < deadline:
            active = set()
            for pid in child_pids:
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
        self.fail("child process remained after close")

    def test_bridge_installs_full_commit_from_local_http_repository(self):
        binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("bridge-valid")
        server = self.start_server()
        self.verify_public_moving_ref(server)
        self.assertFalse(GIT_JSON.exists(), "git marker must be absent before open")
        self.owned_marker = True
        process = subprocess.Popen([binary, "bridge", "--bun", bun, "--host", host], cwd=workspace,
                                   env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
        self.processes.append(process)
        try:
            process.stdin.write(json.dumps({"id": 1, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [GIT_TARGET]}) + "\n")
            process.stdin.flush()
            deadline = time.monotonic() + 60
            self.assertEqual(self.read_jsonl(process, max(0, deadline - time.monotonic())), {"id": 1, "ok": True, "result": {"mode": "promise"}})
            self.wait_for_git_marker(deadline)
            request_paths = [path for _, path in GitHttpHandler.requests_seen]
            self.assertTrue(any("/plugin.git/info/refs" in path for path in request_paths), "application did not request Git refs")
            self.assertTrue(any("/plugin.git/git-upload-pack" in path for path in request_paths), "application did not fetch Git objects")
            profile_roots = self.profiles(tmp)
            self.installed_pair(profile_roots)
            child_pids = self.descendants(process.pid)
            close_deadline = time.monotonic() + 5
            process.stdin.write(json.dumps({"id": 2, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, max(0, close_deadline - time.monotonic())), {"id": 2, "ok": True, "result": None})
            self.close_check(process, profile_roots, child_pids, close_deadline)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()

    def test_bridge_rejects_all_invalid_targets(self):
        binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("bridge-invalid")
        self.assertFalse(GIT_JSON.exists(), "git marker must be absent before invalid opens")
        self.owned_marker = True
        process = subprocess.Popen([binary, "bridge", "--bun", bun, "--host", host], cwd=workspace,
                                   env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
        self.processes.append(process)
        try:
            for request_id, (case_name, target) in enumerate(INVALID_TARGETS.items(), 1):
                process.stdin.write(json.dumps({"id": request_id, "op": "open", "mode": "promise", "directory": str(workspace), "plugins": [target]}) + "\n")
                process.stdin.flush()
                response = self.read_jsonl(process, 15)
                self.assertEqual(response.get("id"), request_id, "invalid target response ID mismatch: " + case_name)
                self.assertIs(response.get("ok"), False, "invalid target was accepted: " + case_name)
                self.assertEqual(response.get("error", {}).get("code"), "INVALID_REQUEST", "invalid target error code mismatch: " + case_name)
            process.stdin.write(json.dumps({"id": 5, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, 5), {"id": 5, "ok": True, "result": None})
            self.assertEqual(process.wait(timeout=5), 0)
            self.assertFalse(GIT_JSON.exists(), "invalid targets must not create the marker")
            self.assertFalse(self.installed_hash_present(self.root), "invalid targets must not install a plugin")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()

    def run_invalid_agent(self, case_name):
        binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("agent-invalid-" + case_name)
        self.assertFalse(GIT_JSON.exists(), "git marker must be absent before invalid agent launch")
        self.owned_marker = True
        db_file = self.root / ("invalid-" + case_name + ".sqlite")
        process = subprocess.Popen([binary, "agent", "--db", str(db_file), "--directory", str(workspace),
                                    "--base-url", "http://127.0.0.1:49377", "--model", "fixture-unused",
                                    "--bun", bun, "--host", host, "--plugin-mode", "promise", "--plugin", INVALID_TARGETS[case_name]],
                                   cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, start_new_session=True)
        self.processes.append(process)
        try:
            stdout, stderr = process.communicate(timeout=30)
            self.assertEqual(process.returncode, 2, "invalid agent target did not exit with status 2")
            self.assertIn("error: INVALID_ARGUMENTS", stderr)
            events = []
            for line in stdout.splitlines():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            self.assertFalse(any(isinstance(event, dict) and event.get("event") == "ready" for event in events))
            self.assertFalse(GIT_JSON.exists(), "invalid target must not create the marker")
            self.assertFalse(self.installed_hash_present(self.root), "invalid target must not install a plugin")
        finally:
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

    def test_agent_rejects_branch_target(self):
        self.run_invalid_agent("branch")

    def test_agent_rejects_short_target(self):
        self.run_invalid_agent("short")

    def test_agent_rejects_query_target(self):
        self.run_invalid_agent("query")

    def test_agent_rejects_credentials_target(self):
        self.run_invalid_agent("credentials")

    def test_agent_accepts_full_commit_target_without_installing(self):
        binary, bun, host = self.runtime()
        env, home, tmp, workspace = self.environment("agent-valid")
        db_file = self.root / "agent-valid.sqlite"
        process = subprocess.Popen([binary, "agent", "--db", str(db_file), "--directory", str(workspace),
                                    "--base-url", "http://127.0.0.1:49377", "--model", "fixture-unused",
                                    "--bun", bun, "--host", host, "--plugin-mode", "promise", "--plugin", GIT_TARGET],
                                   cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
        self.processes.append(process)
        try:
            self.assertEqual(self.read_jsonl(process, 70), {"event": "ready", "protocol": "m2a/2"})
            process.stdin.write(json.dumps({"id": 1, "op": "close"}) + "\n")
            process.stdin.flush()
            self.assertEqual(self.read_jsonl(process, 30), {"id": 1, "ok": True, "result": None})
            self.assertEqual(process.wait(timeout=30), 0)
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()


if __name__ == "__main__":
    unittest.main()
