"""Public worktree conflict checks in an isolated temporary Git fixture."""

import base64
import hashlib
import http.server
import json
import os
import queue
import stat
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


SOURCE_HEAD_BYTES = b"A\n"
KEEP_BYTES = b"keep tree control\n"
STAGED_BYTES = b"staged\n"
WORKING_BYTES = b"working\n"
PARTIAL_IDS = ("task", "task-2")
FULL_IDS = ("task", "task-2", "task-3", "task-4", "task-5", "task-6", "task-7", "task-8",
            "task-9", "task-10")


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
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        with self.server.lock:
            self.server.requests.append(body)
        self.send_error(500)


class WorktreeConflictTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-worktree-conflict-")
        self.area = Path(self.temp.name).resolve()
        self.server = None
        self.reader = None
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
        self.model.shutdown()
        self.model.server_close()
        self.model_thread.join(timeout=3)
        self.temp.cleanup()

    def required_path(self, name):
        value = os.environ.get(name)
        self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return Path(value)

    def environment(self, profile):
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

    def write_file(self, path, body):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        path.chmod(0o644)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644, "fixture file mode was not 0644")

    def create_fixture(self):
        root = self.area / "fixture"
        source = root / "SOURCE"
        keep = root / "KEEP"
        partial = root / "PARTIAL"
        full = root / "FULL"
        invalid = root / "INVALID"
        control = root / "control"
        home, tmp = control / "home", control / "tmp"
        xdg_config, xdg_data = control / "xdg-config", control / "xdg-data"
        xdg_cache, xdg_state = control / "xdg-cache", control / "xdg-state"
        for path in (source, partial, full, invalid, control, home, tmp,
                     xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)
        self.env = self.environment({"home": home, "tmp": tmp, "xdg_config": xdg_config,
                                     "xdg_data": xdg_data, "xdg_cache": xdg_cache,
                                     "xdg_state": xdg_state})
        initialized = subprocess.run(["git", "init", "-b", "main", str(source)], cwd=self.area,
                                     env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize isolated SOURCE repository")
        self.write_file(source / "sample.txt", SOURCE_HEAD_BYTES)
        self.git(source, "add", "sample.txt")
        self.git(source, "commit", "-m", "A")
        source_head = self.git(source, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        self.write_file(source / "sample.txt", STAGED_BYTES)
        self.git(source, "add", "sample.txt")
        self.write_file(source / "sample.txt", WORKING_BYTES)
        self.assertEqual(self.git(source, "status", "--short").stdout, b"MM sample.txt\n",
                         "SOURCE did not have the requested staged+working conflict")
        self.git(source, "worktree", "add", "--detach", str(keep), "HEAD")
        self.write_file(keep / "keep.txt", KEEP_BYTES)

        controls = {}
        for name in PARTIAL_IDS:
            controls[partial / name / "control.txt"] = ("partial-" + name + "\n").encode()
        for name in FULL_IDS:
            controls[full / name / "control.txt"] = ("full-" + name + "\n").encode()
        for path, body in controls.items():
            self.write_file(path, body)
        self.assertEqual(self.git(source, "remote").stdout, b"", "fixture unexpectedly has a Git remote")
        return {
            "root": root, "source": source, "keep": keep, "partial": partial, "full": full,
            "invalid": invalid, "control": control, "home": home, "tmp": tmp,
            "xdg_config": xdg_config, "xdg_data": xdg_data, "xdg_cache": xdg_cache,
            "xdg_state": xdg_state, "source_head": source_head, "controls": controls,
        }

    def start_server(self, profile):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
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
        self.basic = "Basic " + base64.b64encode(("opencode:" + self.token).encode("ascii")).decode("ascii")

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

    def inventory(self, project_id):
        path = "/api/worktree?" + urllib.parse.urlencode({"projectID": project_id})
        value = self.get_json(path)
        self.assertTrue(isinstance(value, list), "public worktree inventory was not a list")
        return value

    def index_inventory(self, value):
        indexed = {item.get("directory"): item for item in value if isinstance(item, dict)}
        self.assertEqual(len(indexed), len(value), "public inventory contained invalid or duplicate records")
        return indexed

    def post_worktree(self, project_id, directory, name, branch):
        body = {"projectID": project_id, "from": str(self.profile["source"]),
                "directory": str(directory), "name": name, "branch": branch}
        return self.request("POST", "/api/worktree", body=body)

    def git_dir(self, repository):
        output = self.git(repository, "rev-parse", "--absolute-git-dir").stdout.decode("utf-8").strip()
        return Path(output)

    def git(self, repository, *args, check=True):
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(repository), *args],
            cwd=repository, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if check:
            self.assertEqual(result.returncode, 0, "isolated Git command failed")
        return result

    def git_worktrees(self, source):
        lines = self.git(source, "worktree", "list", "--porcelain").stdout.decode("utf-8").splitlines()
        return {line[len("worktree "):] for line in lines if line.startswith("worktree ")}

    def git_snapshot(self, repository, paths):
        symbolic = self.git(repository, "symbolic-ref", "--quiet", "HEAD", check=False)
        index = self.git_dir(repository) / "index"
        self.assertTrue(index.is_file(), "Git index was missing")
        files = {relative: hashlib.sha256((repository / relative).read_bytes()).hexdigest()
                 if (repository / relative).is_file() else None for relative in paths}
        return {
            "head": self.git(repository, "rev-parse", "HEAD").stdout.decode("ascii").strip(),
            "refs": self.git(repository, "for-each-ref", "--format=%(refname)%00%(objectname)").stdout,
            "symbolic_head": (symbolic.returncode, symbolic.stdout),
            "index": index.read_bytes(),
            "status": self.git(repository, "status", "--porcelain=v2", "--untracked-files=all").stdout,
            "files": files,
        }

    def snapshots(self, profile, owned=None):
        result = {
            "source": self.git_snapshot(profile["source"], ("sample.txt",)),
            "keep": self.git_snapshot(profile["keep"], ("sample.txt", "keep.txt")),
        }
        if owned is not None and owned.is_dir():
            result["owned"] = self.git_snapshot(owned, ("sample.txt",))
        return result

    def assert_snapshots(self, expected, profile, owned=None, label=""):
        self.assertEqual(expected, self.snapshots(profile, owned),
                         "SOURCE/KEEP/OWNED Git state changed " + label)

    def filesystem_state(self, profile):
        result = {}
        for directory in (profile["partial"], profile["full"], profile["invalid"]):
            for path in sorted(directory.rglob("*")):
                relative = path.relative_to(profile["root"]).as_posix()
                if path.is_file():
                    result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
                elif path.is_dir():
                    result[relative + "/"] = None
        return result

    def assert_error(self, status, response, expected, label):
        self.assertEqual(status, 400, label + " did not return HTTP 400")

        def exact_equal(left, right):
            if type(left) is not type(right):
                return False
            if isinstance(left, dict):
                return set(left) == set(right) and all(exact_equal(left[key], right[key]) for key in left)
            if isinstance(left, list):
                return len(left) == len(right) and all(exact_equal(a, b) for a, b in zip(left, right))
            return left == right

        self.assertTrue(exact_equal(expected, response), label + " error JSON mismatch")

    def assert_owned_gitfile(self, owned, expected_hash=None):
        path = owned / ".git"
        self.assertTrue(path.is_file() and not path.is_symlink(), "linked checkout .git was not an ordinary file")
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if expected_hash is not None:
            self.assertEqual(actual_hash, expected_hash, "linked checkout .git file changed")
        return actual_hash

    def capture_bridge_profiles(self, profile):
        profiles = [path for path in profile["tmp"].iterdir()
                    if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(profiles, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in profiles),
                        "bridge profile was not an ordinary directory")
        return profiles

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
            if not current and all(not path.exists() for path in profiles):
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after Native close")

    def test_conflict_suffix_and_failed_creations_are_non_destructive(self):
        profile = self.create_fixture()
        self.profile = profile
        source, keep = profile["source"], profile["keep"]
        self.assertEqual((source / "sample.txt").read_bytes(), WORKING_BYTES)
        self.assertEqual(self.git(source, "show", ":sample.txt").stdout, STAGED_BYTES)
        self.assertEqual(self.git(source, "show", "HEAD:sample.txt").stdout, SOURCE_HEAD_BYTES)
        self.assertEqual(self.git(source, "status", "--short").stdout, b"MM sample.txt\n")
        self.assertEqual((keep / "keep.txt").read_bytes(), KEEP_BYTES)
        self.assertEqual(self.git(keep, "symbolic-ref", "--quiet", "HEAD", check=False).returncode, 1,
                         "KEEP was not detached")
        self.assertEqual(self.git(keep, "rev-parse", "HEAD").stdout.decode().strip(), profile["source_head"])

        initial = self.snapshots(profile)
        initial_controls = self.filesystem_state(profile)
        self.assertEqual(set(initial_controls), {
            "PARTIAL/task/", "PARTIAL/task/control.txt", "PARTIAL/task-2/", "PARTIAL/task-2/control.txt",
            "FULL/task/", "FULL/task/control.txt", "FULL/task-2/", "FULL/task-2/control.txt",
            "FULL/task-3/", "FULL/task-3/control.txt", "FULL/task-4/", "FULL/task-4/control.txt",
            "FULL/task-5/", "FULL/task-5/control.txt", "FULL/task-6/", "FULL/task-6/control.txt",
            "FULL/task-7/", "FULL/task-7/control.txt", "FULL/task-8/", "FULL/task-8/control.txt",
            "FULL/task-9/", "FULL/task-9/control.txt", "FULL/task-10/", "FULL/task-10/control.txt",
        })
        self.start_server(profile)
        try:
            location = self.get_json("/api/location?" + self.location_query(source))
            project = location.get("project")
            self.assertTrue(isinstance(project, dict), "location project was not an object")
            self.assertEqual(location.get("directory"), str(source))
            self.assertEqual(project.get("directory"), str(source))
            project_id = project.get("id")
            self.assertTrue(isinstance(project_id, str) and project_id)
            initial_inventory = self.inventory(project_id)
            self.assertEqual(initial_inventory, [{"directory": str(source)}])

            before = self.snapshots(profile)
            status, _raw, created = self.post_worktree(project_id, profile["partial"], "task", "main")
            self.assertEqual(status, 200, "worktree conflict suffix creation failed")
            owned = profile["partial"] / "task-3"
            self.assertEqual(created, {"directory": str(owned)})
            self.assertEqual(self.git(owned, "rev-parse", "HEAD").stdout.decode().strip(),
                             profile["source_head"], "created tree HEAD did not match A")
            self.assertEqual(self.git(owned, "symbolic-ref", "--quiet", "HEAD", check=False).returncode, 1,
                             "created tree was not detached")
            self.assertEqual(self.git(owned, "status", "--porcelain=v2", "--untracked-files=all").stdout,
                             b"", "created tree was not clean")
            self.assertEqual((owned / "sample.txt").read_bytes(), SOURCE_HEAD_BYTES)
            owned_gitfile_hash = self.assert_owned_gitfile(owned)
            expected_inventory = {
                str(source): {"directory": str(source)},
                str(owned): {"directory": str(owned), "strategy": "git"},
            }
            inventory = self.index_inventory(self.inventory(project_id))
            self.assertEqual(inventory, expected_inventory)
            expected_git_worktrees = {str(source), str(keep), str(owned)}
            self.assertEqual(self.git_worktrees(source), expected_git_worktrees)
            self.assert_snapshots(before, profile, label="after successful partial creation")
            success_controls = self.filesystem_state(profile)
            self.assertEqual(set(success_controls), set(initial_controls) | {
                "PARTIAL/task-3/", "PARTIAL/task-3/.git", "PARTIAL/task-3/sample.txt",
            }, "partial suffix creation changed occupied paths unexpectedly")
            for path, digest in initial_controls.items():
                self.assertEqual(success_controls.get(path), digest,
                                 "preexisting occupied path or control file changed: " + path)
            self.assertEqual(success_controls["PARTIAL/task-3/sample.txt"],
                             hashlib.sha256(SOURCE_HEAD_BYTES).hexdigest())
            self.assertEqual(success_controls["PARTIAL/task-3/.git"], owned_gitfile_hash)
            owned_baseline = self.git_snapshot(owned, ("sample.txt",))

            full_target = profile["full"] / "task-10"
            cases = (
                ("FULL", profile["full"], "task", "main",
                 {"_tag": "WorktreeError", "name": "WorktreeError",
                  "data": {"message": "Worktree destination already exists: " + str(full_target),
                           "forceRequired": None}}),
                ("INVALID", profile["invalid"], "missing", "missing-fixture-ref",
                 {"_tag": "WorktreeError", "name": "WorktreeError",
                  "data": {"message": "fatal: invalid reference: missing-fixture-ref",
                           "forceRequired": False}}),
                ("INVALID", profile["invalid"], "option", "--no-checkout",
                 {"_tag": "WorktreeError", "name": "WorktreeError",
                  "data": {"message": "fatal: invalid reference: --no-checkout", "forceRequired": False}}),
            )
            for label, directory, name, branch, expected in cases:
                before_sources = self.snapshots(profile, owned)
                before_controls = self.filesystem_state(profile)
                self.assertEqual(before_controls, success_controls,
                                 "filesystem changed before a conflict request")
                before_inventory = self.index_inventory(self.inventory(project_id))
                status, _raw, body = self.post_worktree(project_id, directory, name, branch)
                self.assert_error(status, body, expected, label + " conflict")
                self.assert_snapshots(before_sources, profile, owned, "after " + label + " conflict")
                self.assertEqual(self.git_snapshot(owned, ("sample.txt",)), owned_baseline,
                                 "successful tree changed after a rejected request")
                self.assert_owned_gitfile(owned, owned_gitfile_hash)
                self.assertEqual(self.filesystem_state(profile), before_controls,
                                 "occupied paths changed after " + label + " conflict")
                self.assertEqual(self.index_inventory(self.inventory(project_id)), before_inventory,
                                 "inventory changed after " + label + " conflict")
                self.assertEqual(self.git_worktrees(source), expected_git_worktrees,
                                 "Git worktree registrations changed after " + label + " conflict")
                self.assertFalse((profile["full"] / "task-11").exists())
                self.assertFalse((profile["invalid"] / "missing").exists())
                self.assertFalse((profile["invalid"] / "option").exists())

            self.assertEqual(self.model.requests, [], "loopback provider received a model request")
            self.assertIsNone(self.server.poll(), "server exited before close")
        except BaseException:
            raise
        else:
            self.assertIsNone(self.server.poll(), "server exited before the successful Native close sequence")
            self.close_server(profile)

        self.assert_snapshots(initial, profile, label="after server close")
        self.assertEqual(self.git_snapshot(owned, ("sample.txt",)), owned_baseline,
                         "successful tree changed after server shutdown")
        self.assert_owned_gitfile(owned, owned_gitfile_hash)
        self.assertEqual(self.filesystem_state(profile), success_controls,
                         "occupied paths changed after server shutdown")
        self.assertTrue(owned.is_dir(), "successful tree was removed after server shutdown")
        self.assertEqual(self.git_worktrees(source), expected_git_worktrees)
        self.assertEqual(self.model.requests, [], "loopback provider received a model request")


if __name__ == "__main__":
    unittest.main()
