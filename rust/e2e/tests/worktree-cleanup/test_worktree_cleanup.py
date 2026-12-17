"""Public worktree deletion checks with isolated Git state."""

import base64
import hashlib
import http.server
import json
import os
import queue
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from pathlib import Path


SAMPLE_BYTES = b"A\n"
KEEP_BYTES = b"independent keep tree\n"
PARENT_BYTES = b"parent control\n"


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        return

    def do_POST(self):
        request = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        with self.server.lock:
            self.server.requests.append(request)
        self.send_error(500)


class WorktreeCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-worktree-cleanup-")
        self.area = Path(self.temp.name).resolve()
        self.server = None
        self.reader = None
        self.waiter = None
        self.stdout = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        if self.server is not None and self.server.poll() is None:
            self.server.terminate()
            try:
                self.server.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.server.kill()
                self.server.wait(timeout=3)
        if self.server is not None:
            for stream in (self.server.stdin, self.server.stdout, self.server.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        if self.reader is not None:
            self.reader.join(timeout=2)
        if self.waiter is not None and self.waiter.poll() is None:
            self.waiter.terminate()
            try:
                self.waiter.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.waiter.kill()
                self.waiter.wait(timeout=3)
        if self.waiter is not None:
            for stream in (self.waiter.stdin, self.waiter.stdout, self.waiter.stderr):
                if stream is not None and not stream.closed:
                    stream.close()
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def git_env(self, profile):
        return {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_PAGER": "cat",
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }

    def git(self, repository, *args, check=True):
        command = ["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(repository), *args]
        result = subprocess.run(command, cwd=repository, env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False)
        if check:
            self.assertEqual(result.returncode, 0, "isolated Git command failed")
        return result

    def write_file(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        path.chmod(0o644)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644, "fixture file mode was not 0644")

    def create_fixture(self):
        root = self.area / "fixture"
        source = root / "SOURCE"
        keep = root / "KEEP"
        parent = root / "PARENT"
        control = root / "control"
        home = control / "home"
        tmp = control / "tmp"
        xdg_config = control / "xdg-config"
        xdg_data = control / "xdg-data"
        xdg_cache = control / "xdg-cache"
        xdg_state = control / "xdg-state"
        for path in (source, parent, control, home, tmp, xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)
        parent_control = parent / "control.txt"
        self.write_file(parent_control, PARENT_BYTES)
        self.env = self.git_env({"home": home, "tmp": tmp, "xdg_config": xdg_config,
                                 "xdg_data": xdg_data, "xdg_cache": xdg_cache,
                                 "xdg_state": xdg_state})
        initialized = subprocess.run(["git", "init", "-b", "main", str(source)], cwd=self.area,
                                     env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize isolated SOURCE repository")
        self.write_file(source / "sample.txt", SAMPLE_BYTES)
        self.git(source, "add", "sample.txt")
        self.git(source, "commit", "-m", "initial")
        source_head = self.git(source, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        self.git(source, "worktree", "add", "--detach", str(keep), "HEAD")
        self.write_file(keep / "other.txt", KEEP_BYTES)
        self.assertEqual(self.git(source, "remote").stdout, b"", "fixture unexpectedly has a Git remote")
        return {"root": root, "source": source, "keep": keep, "parent": parent,
                "owned": parent / "owned", "parent_control": parent_control, "control": control,
                "home": home, "tmp": tmp, "xdg_config": xdg_config, "xdg_data": xdg_data,
                "xdg_cache": xdg_cache, "xdg_state": xdg_state, "source_head": source_head}

    def start_waiter(self, profile):
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(profile["home"]),
               "TMPDIR": str(profile["tmp"])}
        self.waiter = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"],
                                       cwd=profile["root"], env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.assertIsNone(self.waiter.poll(), "control waiter exited during startup")

    def start_server(self, profile):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.env.update({"OPENCODE_RUST_HTTP_TOKEN": token})
        command = [
            str(binary), "serve", "--db", str(profile["control"] / "sessions.sqlite"),
            "--directory", str(profile["source"]), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-unused", "--bun", str(bun), "--host", str(host),
            "--port", "0", "--timeout-ms", "15000", "--max-steps", "1",
            "--tool-policy", "none", "--tui-compat", "on",
        ]
        self.server = subprocess.Popen(command, cwd=profile["source"], env=self.env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 70
        ready = None
        while time.monotonic() < deadline:
            try:
                event = self.stdout.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("server ready event exceeded 70 seconds") from error
            if event is None:
                self.fail("server exited before ready")
            if event.get("event") == "ready":
                ready = event
                break
        self.assertTrue(isinstance(ready, dict) and isinstance(ready.get("url"), str),
                        "server ready URL was missing")
        parsed = urllib.parse.urlsplit(ready["url"])
        self.assertEqual(parsed.scheme, "http")
        self.assertEqual(parsed.hostname, "127.0.0.1", "server URL was not loopback")
        self.base_url = ready["url"].rstrip("/")
        self.token = token
        self.basic = "Basic " + base64.b64encode(("opencode:" + token).encode("ascii")).decode("ascii")

    def read_output(self):
        try:
            for line in self.server.stdout:
                try:
                    self.stdout.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stdout.put({"event": "non-json-output"})
        finally:
            self.stdout.put(None)

    def request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                parsed = json.loads(raw) if raw else None
                return response.status, raw, parsed
        except urllib.error.HTTPError as error:
            raw = error.read()
            parsed = json.loads(raw) if raw else None
            return error.code, raw, parsed

    def location_query(self, directory):
        return urllib.parse.urlencode({"location[directory]": str(directory)})

    def get_json(self, path):
        status, _raw, parsed = self.request("GET", path)
        self.assertEqual(status, 200, "public read API request failed")
        return parsed

    def project_id(self, response, source):
        self.assertEqual(response.get("directory"), str(source), "location directory did not match SOURCE")
        project = response.get("project")
        self.assertTrue(isinstance(project, dict), "location project was not an object")
        self.assertEqual(project.get("directory"), str(source))
        project_id = project.get("id")
        self.assertTrue(isinstance(project_id, str) and project_id, "location project.id was missing")
        return project_id

    def worktree_list(self, project_id):
        query = urllib.parse.urlencode({"projectID": project_id})
        value = self.get_json("/api/worktree?" + query)
        self.assertTrue(isinstance(value, list), "public worktree list was not an array")
        return value

    def assert_inventory(self, project_id, expected):
        value = self.worktree_list(project_id)
        indexed = {item.get("directory"): item for item in value if isinstance(item, dict)}
        self.assertEqual(len(indexed), len(value), "public worktree list had duplicate or invalid entries")
        self.assertEqual(indexed, expected, "public worktree inventory changed")

    def request_worktree(self, method, project_id, directory, body):
        request_body = {"projectID": project_id, "directory": str(directory), **body}
        return self.request(method, "/api/worktree", body=request_body)

    def git_worktrees(self, source):
        output = self.git(source, "worktree", "list", "--porcelain").stdout.decode("utf-8")
        return {line.removeprefix("worktree ") for line in output.splitlines()
                if line.startswith("worktree ")}

    def git_snapshot(self, repository, paths):
        git_dir = Path(self.git(repository, "rev-parse", "--absolute-git-dir").stdout.decode().strip())
        index_path = git_dir / "index"
        self.assertTrue(index_path.is_file(), "Git index was missing")
        refs = self.git(repository, "for-each-ref", "--format=%(refname)%00%(objectname)").stdout
        head = self.git(repository, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        status = self.git(repository, "status", "--porcelain=v2", "--untracked-files=all").stdout
        files = {}
        for relative in paths:
            path = repository / relative
            files[relative] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        return {"head": head, "refs": refs, "index": index_path.read_bytes(), "status": status,
                "files": files}

    def repository_snapshots(self, profile):
        return {
            "source": self.git_snapshot(profile["source"], ("sample.txt",)),
            "keep": self.git_snapshot(profile["keep"], ("sample.txt", "other.txt")),
        }

    def assert_repositories_unchanged(self, expected, profile, label):
        self.assertEqual(expected, self.repository_snapshots(profile),
                         "SOURCE/KEEP Git snapshots changed " + label)

    def assert_survivors(self, profile):
        self.assertTrue(profile["source"].is_dir(), "SOURCE was removed")
        self.assertTrue(profile["keep"].is_dir(), "KEEP was removed")
        self.assertTrue(profile["parent"].is_dir(), "PARENT was removed")
        self.assertEqual(profile["parent_control"].read_bytes(), PARENT_BYTES,
                         "PARENT control file changed")
        self.assertIsNone(self.waiter.poll(), "independent control waiter exited unexpectedly")

    def capture_bridge_profiles(self, profile):
        paths = [path for path in profile["tmp"].iterdir()
                 if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in paths),
                        "captured bridge profile was not an ordinary directory")
        return paths

    def close_server(self, profile):
        profiles = self.capture_bridge_profiles(profile)
        started = time.monotonic()
        deadline = started + 10
        request = urllib.request.Request(
            self.base_url + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "Native close deadline expired before process exit")
        self.assertEqual(self.server.wait(timeout=remaining), 0, "server exit code mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "server output reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if all(not path.exists() for path in profiles) and not current:
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("captured bridge profile remained after Native close")

    def test_selected_worktree_can_be_deleted_without_touching_other_trees(self):
        profile = self.create_fixture()
        self.start_waiter(profile)
        self.assertEqual(profile["source"].joinpath("sample.txt").read_bytes(), SAMPLE_BYTES)
        self.assertEqual(profile["keep"].joinpath("other.txt").read_bytes(), KEEP_BYTES)
        self.assertFalse(profile["owned"].exists())
        initial = self.repository_snapshots(profile)
        initial_worktrees = self.git_worktrees(profile["source"])
        self.assertEqual(initial_worktrees, {str(profile["source"]), str(profile["keep"])})

        self.start_server(profile)
        location = self.get_json("/api/location?" + self.location_query(profile["source"]))
        project_id = self.project_id(location, profile["source"])
        created_status, _raw, created = self.request("POST", "/api/worktree", {
            "projectID": project_id,
            "from": str(profile["source"]),
            "directory": str(profile["parent"]),
            "name": "owned",
        })
        self.assertEqual(created_status, 200, "public worktree creation failed")
        self.assertEqual(created, {"directory": str(profile["owned"])})
        self.assertTrue(profile["owned"].is_dir(), "OWNED worktree directory was not created")
        self.assertEqual(self.git(profile["owned"], "rev-parse", "HEAD").stdout.decode().strip(),
                         profile["source_head"], "OWNED HEAD differed from SOURCE")
        self.assertEqual(self.git(profile["owned"], "symbolic-ref", "--quiet", "HEAD", check=False).returncode, 1,
                         "OWNED was not detached")
        self.assertEqual(self.git(profile["owned"], "status", "--porcelain=v2", "--untracked-files=all").stdout,
                         b"", "OWNED worktree was not clean")
        self.assertEqual((profile["owned"] / "sample.txt").read_bytes(), SAMPLE_BYTES)
        self.assert_repositories_unchanged(initial, profile, "after public creation")
        self.assert_survivors(profile)

        public = self.worktree_list(project_id)
        paths = {item.get("directory"): item for item in public}
        self.assertEqual(set(paths), {str(profile["source"]), str(profile["owned"])})
        self.assertEqual(paths[str(profile["source"])], {"directory": str(profile["source"])})
        self.assertEqual(paths[str(profile["owned"])],
                         {"directory": str(profile["owned"]), "strategy": "git"})
        self.assertNotIn(str(profile["keep"]), paths)
        self.assertEqual(self.git_worktrees(profile["source"]),
                         {str(profile["source"]), str(profile["keep"]), str(profile["owned"])})

        registered_inventory = {
            str(profile["source"]): {"directory": str(profile["source"])},
            str(profile["owned"]): {"directory": str(profile["owned"]), "strategy": "git"},
        }
        registered_git_paths = {str(profile["source"]), str(profile["keep"]), str(profile["owned"])}

        for protected in (profile["source"], profile["keep"]):
            before = self.repository_snapshots(profile)
            status, _raw, body = self.request_worktree(
                "DELETE", project_id, protected, {"force": False},
            )
            self.assertEqual(status, 400, "protected worktree deletion did not return 400")
            expected = {
                "_tag": "WorktreeError",
                "name": "WorktreeError",
                "data": {"message": "Invalid worktree directory: " + str(protected),
                         "forceRequired": None},
            }
            self.assertEqual(body, expected, "protected worktree deletion error body mismatch")
            self.assert_repositories_unchanged(before, profile, "after protected delete refusal")
            self.assert_survivors(profile)
            self.assertTrue(profile["owned"].is_dir(), "protected delete removed OWNED")
            self.assertEqual(self.git_worktrees(profile["source"]), registered_git_paths,
                             "protected delete changed Git worktree registration")
            self.assert_inventory(project_id, registered_inventory)

        before = self.repository_snapshots(profile)
        status, _raw, body = self.request_worktree("DELETE", project_id, profile["owned"], {})
        self.assertEqual(status, 400, "OWNED deletion without force did not return 400")
        self.assertEqual(body, {
            "_tag": "InvalidRequestError",
            "message": 'Missing key\n  at ["force"]',
            "kind": "Payload",
        }, "OWNED missing-force error body mismatch")
        self.assert_repositories_unchanged(before, profile, "after non-force delete refusal")
        self.assertTrue(profile["owned"].is_dir(), "non-force delete removed OWNED")
        self.assert_survivors(profile)
        self.assertEqual(self.git_worktrees(profile["source"]), registered_git_paths,
                         "missing-force refusal changed Git worktree registration")
        self.assert_inventory(project_id, registered_inventory)

        before = self.repository_snapshots(profile)
        status, raw, _body = self.request_worktree(
            "DELETE", project_id, profile["owned"], {"force": False},
        )
        self.assertEqual(status, 204, "OWNED deletion did not return 204")
        self.assertEqual(raw, b"", "204 worktree deletion returned a body")
        self.assertFalse(profile["owned"].exists(), "OWNED directory remained after deletion")
        self.assert_repositories_unchanged(before, profile, "after successful OWNED deletion")
        self.assertTrue(profile["parent"].is_dir())
        self.assertTrue(profile["source"].is_dir())
        self.assertTrue(profile["keep"].is_dir())
        self.assertEqual(profile["parent_control"].read_bytes(), PARENT_BYTES)
        self.assertEqual(self.git_worktrees(profile["source"]),
                         {str(profile["source"]), str(profile["keep"])})
        self.assertEqual(self.worktree_list(project_id), [{"directory": str(profile["source"])}])
        self.assertIsNone(self.server.poll(), "server exited before successful post-delete GET")
        self.assertEqual(self.model.requests, [], "loopback provider received a model request")

        self.close_server(profile)
        self.assert_repositories_unchanged(initial, profile, "after server shutdown")
        self.assert_survivors(profile)
        self.assertEqual(self.model.requests, [], "loopback provider received a model request")


if __name__ == "__main__":
    unittest.main()
