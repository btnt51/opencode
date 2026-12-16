"""Public HTTP checks for creating Git worktrees through OpenCode."""

import base64
import hashlib
import http.server
import json
import os
import queue
import selectors
import signal
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


class ModelHandler(http.server.BaseHTTPRequestHandler):
    requests_seen = 0

    def do_POST(self):
        type(self).requests_seen += 1
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_error(404)

    def log_message(self, format, *args):
        return


class EventStream:
    def __init__(self, response):
        self.response = response
        self.events = queue.Queue()
        self.pending = []
        self.error = None
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        event_name = "message"
        data_lines = []
        try:
            for raw_line in self.response:
                line = raw_line.decode("utf-8").rstrip("\r\n")
                if not line:
                    if data_lines or event_name != "message":
                        payload = "\n".join(data_lines)
                        if payload:
                            payload = json.loads(payload)
                        else:
                            payload = None
                        self.events.put((event_name, payload))
                    event_name = "message"
                    data_lines = []
                    continue
                if line.startswith(":"):
                    continue
                field, separator, value = line.partition(":")
                if not separator:
                    value = ""
                elif value.startswith(" "):
                    value = value[1:]
                if field == "event":
                    event_name = value
                elif field == "data":
                    data_lines.append(value)
        except Exception as error:
            self.error = error
            self.events.put(("__error__", error))
        finally:
            self.events.put(("__eof__", None))

    def wait(self, name, predicate, timeout=10):
        for index, event in enumerate(self.pending):
            if (event[0] == name or (isinstance(event[1], dict) and event[1].get("type") == name)) and predicate(event[1]):
                return self.pending.pop(index)[1]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                event_name, payload = self.events.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty:
                break
            if event_name == "__error__":
                raise AssertionError("SSE stream produced an invalid event") from payload
            if event_name == "__eof__":
                break
            if (event_name == name or (isinstance(payload, dict) and payload.get("type") == name)) and predicate(payload):
                return payload
            self.pending.append((event_name, payload))
        raise AssertionError("timed out waiting for SSE event " + name)

    def close(self):
        self.response.close()
        self.thread.join(timeout=3)


class WorktreeCreateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-worktree-create-")
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.tmp = self.root / "tmp"
        self.repo = self.root / "repo"
        self.parent = self.root / "parent"
        self.home.mkdir()
        self.tmp.mkdir()
        self.assertTrue(self.parent.parent.is_dir())
        self.assertFalse(self.parent.exists())
        self.process = None
        self.model_server = None
        self.model_thread = None
        self.stdout_selector = None
        self.stdout_bytes = bytearray()
        self.created_paths = []
        self.processes = []

    def tearDown(self):
        for process in self.processes:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=3)
        for path in self.created_paths:
            self.remove_owned_worktree(path)
        if self.stdout_selector is not None:
            self.stdout_selector.close()
        for process in self.processes:
            if process.stdin:
                process.stdin.close()
            if process.stdout:
                process.stdout.close()
        if self.model_server is not None:
            self.model_server.shutdown()
            self.model_server.server_close()
        if self.model_thread is not None:
            self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def git(self, *args, cwd=None, check=True):
        result = subprocess.run(["git", *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                text=True, check=False)
        if check and result.returncode != 0:
            self.fail("public Git command failed")
        return result

    def create_repository(self):
        result = subprocess.run(["git", "-c", "init.defaultBranch=main", "init", str(self.repo)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        self.assertEqual(result.returncode, 0, "could not initialize synthetic repository")
        self.git("-C", str(self.repo), "checkout", "--quiet", "-b", "main")
        (self.repo / "sample.txt").write_text("A\n", encoding="utf-8")
        self.git("-C", str(self.repo), "add", "sample.txt")
        self.git("-C", str(self.repo), "-c", "user.name=Worktree Test", "-c", "user.email=worktree-test@example.invalid",
                 "commit", "--quiet", "-m", "A")
        self.sha_a = self.git("-C", str(self.repo), "rev-parse", "HEAD").stdout.strip()
        self.git("-C", str(self.repo), "branch", "baseline-a", self.sha_a)
        (self.repo / "sample.txt").write_text("B\n", encoding="utf-8")
        self.git("-C", str(self.repo), "add", "sample.txt")
        self.git("-C", str(self.repo), "-c", "user.name=Worktree Test", "-c", "user.email=worktree-test@example.invalid",
                 "commit", "--quiet", "-m", "B")
        self.sha_b = self.git("-C", str(self.repo), "rev-parse", "HEAD").stdout.strip()
        self.original_head = self.git("-C", str(self.repo), "symbolic-ref", "--short", "HEAD").stdout.strip()
        self.original_refs = self.git("-C", str(self.repo), "show-ref").stdout
        self.assertEqual(self.original_head, "main")
        self.assertEqual(self.git("-C", str(self.repo), "remote", "-v").stdout, "")
        self.assertEqual(self.git("-C", str(self.repo), "status", "--porcelain").stdout, "")
        self.assertFalse(self.parent.exists(), "worktree parent must be absent before first POST")
        self.assertEqual((self.repo / "sample.txt").read_text(encoding="utf-8"), "B\n")

    def create_other_repository(self, path):
        result = subprocess.run(["git", "-c", "init.defaultBranch=main", "init", str(path)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        self.assertEqual(result.returncode, 0, "could not initialize second synthetic repository")
        (path / "other.txt").write_text(path.name + " project\n", encoding="utf-8")
        self.git("-C", str(path), "add", "other.txt")
        self.git("-C", str(path), "-c", "user.name=Worktree Test", "-c", "user.email=worktree-test@example.invalid",
                 "commit", "--quiet", "-m", path.name + " project")
        return self.git("-C", str(path), "rev-parse", "HEAD").stdout.strip()

    def runtime(self):
        env = os.environ.copy()
        binary = env.get("OPENCODE_RUST_BIN")
        bun = env.get("OPENCODE_BUN")
        host = env.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        child_env = {
            "PATH": env.get("PATH", ""),
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TMPDIR": str(self.tmp),
            "OPENCODE_RUST_HTTP_TOKEN": uuid.uuid4().hex,
        }
        return binary, bun, host, child_env

    def start_model_server(self):
        self.model_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        self.model_server.daemon_threads = True
        ModelHandler.requests_seen = 0
        self.model_thread = threading.Thread(target=self.model_server.serve_forever, daemon=True)
        self.model_thread.start()
        return "http://127.0.0.1:" + str(self.model_server.server_address[1])

    def ready_event(self, timeout=70):
        if self.stdout_selector is not None:
            self.stdout_selector.close()
            self.stdout_selector = None
        self.stdout_bytes = bytearray()
        self.stdout_selector = selectors.DefaultSelector()
        self.stdout_selector.register(self.process.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.stdout_selector.select(max(0, deadline - time.monotonic())):
                break
            self.stdout_bytes.extend(os.read(self.process.stdout.fileno(), 4096))
            newline = self.stdout_bytes.find(b"\n")
            if newline >= 0:
                line = bytes(self.stdout_bytes[:newline])
                del self.stdout_bytes[:newline + 1]
                try:
                    return json.loads(line)
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self.fail("serve emitted a non-JSON ready line")
        self.fail("serve ready event not received within 70 seconds")

    def start_serve(self, binary, repo, db_file, profile_root):
        home = profile_root / "home"
        tmp = profile_root / "tmp"
        home.mkdir(parents=True, exist_ok=True)
        tmp.mkdir(parents=True, exist_ok=True)
        binary_env = os.environ.get("OPENCODE_RUST_BIN")
        bun = os.environ.get("OPENCODE_BUN")
        host = os.environ.get("OPENCODE_BRIDGE_HOST")
        self.assertTrue(binary and Path(binary).is_absolute(), "serve binary must be absolute")
        self.assertTrue(bun and Path(bun).is_absolute(), "OPENCODE_BUN must be absolute")
        self.assertTrue(host and Path(host).is_absolute(), "OPENCODE_BRIDGE_HOST must be absolute")
        token = uuid.uuid4().hex
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
            "OPENCODE_RUST_HTTP_TOKEN": token,
        }
        process = subprocess.Popen(
            [binary, "serve", "--db", str(db_file), "--directory", str(repo), "--base-url", self.model_url,
             "--model", "fixture-unused", "--bun", bun, "--host", host, "--port", "0",
             "--timeout-ms", "15000", "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"],
            cwd=repo, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.processes.append(process)
        self.process = process
        ready = self.ready_event()
        self.assertEqual(ready.get("event"), "ready")
        self.assertTrue(ready.get("url"))
        return {"process": process, "url": ready["url"].rstrip("/"), "token": token}

    def get_json(self, base, path, token, accept=None):
        headers = {"Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")}
        if accept:
            headers["Accept"] = accept
        request = urllib.request.Request(base + path, headers=headers)
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read())

    def open_events(self, base, token):
        headers = {
            "Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii"),
            "Accept": "text/event-stream",
        }
        request = urllib.request.Request(base + "/api/event", headers=headers)
        response = urllib.request.urlopen(request, timeout=10)
        if response.status != 200 or not response.headers.get("Content-Type", "").lower().startswith("text/event-stream"):
            response.close()
            self.fail("event endpoint did not return a text/event-stream response")
        return EventStream(response)

    def session_create(self, base, token, session_id, repo):
        return self.post_json(base, "/api/session", token, {
            "id": session_id, "title": "Worktree identity", "location": {"directory": str(repo)},
        })

    def session_by_id(self, base, token, session_id):
        value = self.get_json(base, "/api/session/" + urllib.parse.quote(session_id, safe=""), token)
        return value["data"] if isinstance(value, dict) and "data" in value else value

    def sessions(self, base, token, project_id=None):
        path = "/api/session"
        if project_id is not None:
            path += "?" + urllib.parse.urlencode({"project": project_id})
        value = self.get_json(base, path, token)
        return value["data"]

    def assert_session(self, session, session_id, project_id, repo):
        self.assertEqual(session["id"], session_id)
        self.assertEqual(session["projectID"], project_id)
        self.assertEqual(session["title"], "Worktree identity")
        self.assertEqual(session["location"]["directory"], str(repo))

    def assert_session_visible(self, base, token, session_id, project_id, repo, other_project_id):
        self.assert_session(self.session_by_id(base, token, session_id), session_id, project_id, repo)
        all_sessions = self.sessions(base, token)
        self.assertEqual(sum(item.get("id") == session_id for item in all_sessions), 1)
        self.assert_session(next(item for item in all_sessions if item.get("id") == session_id), session_id, project_id, repo)
        project_sessions = self.sessions(base, token, project_id)
        self.assertEqual(sum(item.get("id") == session_id for item in project_sessions), 1)
        self.assert_session(next(item for item in project_sessions if item.get("id") == session_id), session_id, project_id, repo)
        self.assertEqual(self.sessions(base, token, other_project_id), [])

    def post_json(self, base, path, token, body):
        request = urllib.request.Request(base + path, data=json.dumps(body).encode("utf-8"), method="POST",
                                         headers={"Authorization": "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii"),
                                                  "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read())

    def close_server(self, session):
        deadline = time.monotonic() + 10
        child_pids = self.descendants(session["process"].pid)
        body = json.dumps({"id": "close", "op": "close"}).encode("utf-8")
        request = urllib.request.Request(session["url"] + "/experimental/m2/command", data=body, method="POST",
                                         headers={"Authorization": "Bearer " + session["token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        self.wait_closed(session["process"], child_pids, deadline)

    def request(self, base, path, token, body=None, method=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        authorization = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")
        headers = {"Authorization": authorization}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read())

    def read_location(self, base, token):
        return self.read_project(base, token, self.repo, self.sha_a)

    def read_project(self, base, token, repo, expected_id):
        query = urllib.parse.urlencode({"location[directory]": str(repo)})
        value = self.request(base, "/api/location?" + query, token)
        self.assertEqual(set(value), {"directory", "project"})
        self.assertEqual(value["directory"], str(repo))
        self.assertEqual(value["project"], {"id": expected_id, "directory": str(repo), "canonical": str(repo)})
        return value["project"]["id"]

    def worktrees(self, base, token, project_id):
        query = urllib.parse.urlencode({"projectID": project_id})
        value = self.request(base, "/api/worktree?" + query, token)
        self.assertIsInstance(value, list)
        return value

    def api_create(self, base, token, body):
        return self.request(base, "/api/worktree", token, body=body, method="POST")

    def common_git_dir(self, path):
        result = self.git("-C", str(path), "rev-parse", "--git-common-dir")
        common = Path(result.stdout.strip())
        if not common.is_absolute():
            common = path / common
        return common.resolve()

    def worktree_entries(self):
        output = self.git("-C", str(self.repo), "worktree", "list", "--porcelain").stdout
        result = {}
        for block in output.strip().split("\n\n"):
            values = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
            result[values["worktree"]] = values.get("HEAD")
        return result

    def assert_detached_clean_worktree(self, path, expected_head, expected_content, common_dir):
        self.assertTrue(path.is_dir())
        self.assertEqual(self.git("-C", str(path), "rev-parse", "HEAD").stdout.strip(), expected_head)
        symbolic = self.git("-C", str(path), "symbolic-ref", "--quiet", "HEAD", check=False)
        self.assertEqual(symbolic.returncode, 1, "worktree HEAD must be detached")
        self.assertEqual((path / "sample.txt").read_text(encoding="utf-8"), expected_content)
        self.assertEqual(self.git("-C", str(path), "status", "--porcelain", "--untracked-files=all").stdout, "")
        self.assertEqual(self.common_git_dir(path), common_dir)

    def remove_owned_worktree(self, path):
        if not path.exists():
            return
        try:
            if self.common_git_dir(path) != self.common_git_dir(self.repo):
                return
            self.git("-C", str(self.repo), "worktree", "remove", "--force", str(path), check=False)
        except (AssertionError, OSError):
            return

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

    def wait_closed(self, process, child_pids, deadline):
        self.assertEqual(process.wait(timeout=max(0, deadline - time.monotonic())), 0)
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
        self.fail("child process remained after server close")

    def drain_stdout_to_eof(self, deadline):
        eof = False
        while time.monotonic() < deadline:
            if not self.stdout_selector.select(max(0, deadline - time.monotonic())):
                break
            chunk = os.read(self.process.stdout.fileno(), 4096)
            if not chunk:
                eof = True
                break
            self.stdout_bytes.extend(chunk)
        self.assertTrue(eof, "serve stdout did not reach EOF within close deadline")

    def test_create_explicit_and_default_head_worktrees_over_http(self):
        self.create_repository()
        original_refs = self.original_refs
        binary, bun, host, env = self.runtime()
        self.model_url = self.start_model_server()
        db_file = self.root / "worktree.sqlite"
        session = self.start_serve(binary, self.repo, db_file, self.root / "current-profile")
        server_url = session["url"]
        token = session["token"]
        try:
            project_id = self.read_location(server_url, token)
            self.assertEqual(project_id, self.sha_a)
            other_repo = self.root / "other-project"
            other_project_id = self.create_other_repository(other_repo)
            self.assertNotEqual(other_project_id, project_id)

            events = self.open_events(server_url, token)
            try:
                events.wait("server.connected", lambda payload: isinstance(payload, dict) and payload.get("type") == "server.connected")
                created = self.session_create(server_url, token, "ses_wt_identity", self.repo)
                created_data = created["data"]
                self.assertEqual(created_data["id"], "ses_wt_identity")
                self.assertEqual(created_data["projectID"], project_id)
                self.assertEqual(created_data["location"]["directory"], str(self.repo))
                event = events.wait("session.created", lambda payload: payload.get("type") == "session.created"
                                    and payload.get("data", {}).get("sessionID") == "ses_wt_identity")
                self.assertEqual(event["data"]["projectID"], project_id)
                self.assertEqual(event["data"]["location"]["directory"], str(self.repo))
            finally:
                events.close()
            self.assert_session_visible(server_url, token, "ses_wt_identity", project_id, self.repo, other_project_id)

            initial = self.worktrees(server_url, token, project_id)
            self.assertEqual(initial, [{"directory": str(self.repo)}])

            selected_a = (self.parent / "selected-a").resolve()
            default_head = (self.parent / "default-head").resolve()
            self.assertFalse(self.parent.exists(), "PARENT must be absent before first POST")
            self.created_paths.append(selected_a)
            first = self.api_create(server_url, token, {
                "projectID": project_id, "from": str(self.repo), "directory": str(self.parent),
                "name": "selected-a", "branch": "baseline-a",
            })
            self.assertEqual(first, {"directory": str(selected_a)})
            self.assertTrue(self.parent.is_dir())
            self.assertTrue(selected_a.is_dir())
            self.assertFalse(default_head.exists(), "default-head must be absent before the second POST")
            self.assertEqual([path.name for path in self.parent.iterdir()], ["selected-a"])
            self.created_paths.append(default_head)
            second = self.api_create(server_url, token, {
                "projectID": project_id, "directory": str(self.parent), "name": "default-head",
            })
            self.assertEqual(second, {"directory": str(default_head)})
            self.assertTrue(default_head.is_dir())

            common_dir = self.common_git_dir(self.repo)
            self.assert_detached_clean_worktree(selected_a, self.sha_a, "A\n", common_dir)
            self.assert_detached_clean_worktree(default_head, self.sha_b, "B\n", common_dir)
            entries = self.worktree_entries()
            self.assertEqual(entries, {str(self.repo): self.sha_b, str(selected_a): self.sha_a, str(default_head): self.sha_b})
            self.assertEqual(self.git("-C", str(self.repo), "rev-parse", "HEAD").stdout.strip(), self.sha_b)
            self.assertEqual(self.git("-C", str(self.repo), "symbolic-ref", "--short", "HEAD").stdout.strip(), "main")
            self.assertEqual(self.git("-C", str(self.repo), "show-ref").stdout, original_refs)
            self.assertEqual(self.git("-C", str(self.repo), "remote", "-v").stdout, "")
            self.assertEqual(self.git("-C", str(self.repo), "status", "--porcelain", "--untracked-files=all").stdout, "")
            listed = self.worktrees(server_url, token, project_id)
            self.assertEqual(len(listed), 3)
            listed_by_path = {item["directory"]: item for item in listed}
            self.assertEqual(set(listed_by_path), {str(self.repo), str(selected_a), str(default_head)})
            self.assertEqual(listed_by_path[str(self.repo)], {"directory": str(self.repo)})
            for path in (selected_a, default_head):
                self.assertEqual(listed_by_path[str(path)], {"directory": str(path), "strategy": "git"})
            self.assert_session_visible(server_url, token, "ses_wt_identity", project_id, self.repo, other_project_id)

            child_pids = self.descendants(self.process.pid)
            deadline = time.monotonic() + 10
            body = json.dumps({"id": "close", "op": "close"}).encode("utf-8")
            request = urllib.request.Request(server_url + "/experimental/m2/command", data=body, method="POST",
                                             headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
            self.wait_closed(self.process, child_pids, deadline)
            self.drain_stdout_to_eof(deadline)
            self.assertEqual(ModelHandler.requests_seen, 0, "worktree test unexpectedly contacted the model fixture")
        finally:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=3)

    def test_session_created_by_previous_binary_survives_reopen(self):
        previous = os.environ.get("OPENCODE_PREVIOUS_RUST_BIN")
        self.assertTrue(previous and Path(previous).is_absolute(), "absolute OPENCODE_PREVIOUS_RUST_BIN is required")
        self.assertEqual(hashlib.sha256(Path(previous).read_bytes()).hexdigest(),
                         "f79efbc287728a0eb675b82983dca5a9c8b2effd72b7d775c3ac000e25241e60")
        binary, _, _, _ = self.runtime()
        legacy_repo = self.root / "legacy-repo"
        expected_project_id = self.create_other_repository(legacy_repo)
        filter_repo = self.root / "filter-project"
        filter_project_id = self.create_other_repository(filter_repo)
        self.assertNotEqual(filter_project_id, expected_project_id)
        self.model_url = self.start_model_server()
        db_file = self.root / "legacy.sqlite"
        prior = self.start_serve(previous, legacy_repo, db_file, self.root / "previous-profile")
        created = self.session_create(prior["url"], prior["token"], "ses_wt_legacy", legacy_repo)
        self.assertEqual(created["data"]["id"], "ses_wt_legacy")
        legacy_session = self.session_by_id(prior["url"], prior["token"], "ses_wt_legacy")
        self.assertEqual(legacy_session["id"], "ses_wt_legacy")
        self.assertEqual(legacy_session["title"], "Worktree identity")
        self.assertEqual(legacy_session["location"]["directory"], str(legacy_repo))
        self.close_server(prior)

        current = self.start_serve(binary, legacy_repo, db_file, self.root / "reopened-profile")
        try:
            project_id = self.read_project(current["url"], current["token"], legacy_repo, expected_project_id)
            self.assertEqual(project_id, expected_project_id)
            self.assert_session_visible(current["url"], current["token"], "ses_wt_legacy", project_id,
                                        legacy_repo, filter_project_id)
        finally:
            if current["process"].poll() is None:
                self.close_server(current)


if __name__ == "__main__":
    unittest.main()
