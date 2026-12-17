"""Public Git diff endpoint checks against an isolated temporary repository."""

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


CASES_SHA256 = "b6781d02d9babf55036b543ec913c5b07eb63411f6339da79736eaa553b3f5e9"
EXPECTED_CASE_COUNT = 15
EXTRA_FILE = "a-gd04-independent.txt"
EXTRA_TEXT = "++count\n+++ title\nbody\n"


class ModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        super().__init__(("127.0.0.1", 0), ModelHandler)


class ModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        with self.server.lock:
            self.server.requests.append(body)
        self.send_error(500)


class GitDiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-git-diff-")
        self.area = Path(self.temp.name).resolve()
        self.process = None
        self.reader = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process is not None:
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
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

    def load_cases(self):
        path = self.required_path("OPENCODE_TEST_GIT_DIFF_CASES")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "public Git diff fixture SHA-256 mismatch")
        cases = json.loads(raw)
        self.assertTrue(isinstance(cases, list) and len(cases) == EXPECTED_CASE_COUNT,
                        "public Git diff fixture must contain fifteen records")
        for item in cases:
            self.assertEqual(set(item), {"case", "location", "query", "http", "body"},
                             "public Git diff fixture record fields mismatch")
        return cases

    def isolated_env(self, profile=None):
        env = {
            "PATH": os.environ.get("PATH", ""),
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
        if profile is not None:
            env.update({
                "HOME": str(profile["home"]),
                "XDG_CONFIG_HOME": str(profile["xdg_config"]),
                "XDG_DATA_HOME": str(profile["xdg_data"]),
                "XDG_CACHE_HOME": str(profile["xdg_cache"]),
                "XDG_STATE_HOME": str(profile["xdg_state"]),
                "TMPDIR": str(profile["tmp"]),
            })
        return env

    def git(self, cwd, *args, check=True, env=None):
        command = ["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(cwd), *args]
        result = subprocess.run(command, cwd=cwd, env=env or self.git_env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False)
        if check:
            self.assertEqual(result.returncode, 0, "isolated Git command failed")
        return result

    def create_repositories(self, profile):
        self.git_env = self.isolated_env(profile)
        source = profile["source"]
        initialized = subprocess.run(["git", "init", "-b", "main", str(source)], cwd=self.area,
                                     env=self.git_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize isolated SOURCE repository")
        story = "".join("line-%02d\n" % line for line in range(20))
        self.write_file(source / "story.txt", story.encode("utf-8"))
        self.write_file(source / "obsolete.txt", b"remove one\nremove two\n")
        self.git(source, "add", "story.txt", "obsolete.txt")
        self.git(source, "commit", "-m", "A")
        commit_a = self.git(source, "rev-parse", "HEAD").stdout.decode().strip()
        self.git(source, "branch", "baseline-a")
        self.write_file(source / "main-only.txt", b"only on main\n")
        self.git(source, "add", "main-only.txt")
        self.git(source, "commit", "-m", "C")
        self.assertEqual(self.git(source, "remote").stdout, b"", "fixture unexpectedly has a Git remote")
        return commit_a

    def write_file(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        path.chmod(0o644)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644, "fixture file mode was not 0644")

    def profile(self):
        root = self.area / "profile"
        source = root / "SOURCE"
        parent = root / "PARENT"
        control = root / "control"
        home = control / "home"
        tmp = control / "tmp"
        xdg_config = control / "xdg-config"
        xdg_data = control / "xdg-data"
        xdg_cache = control / "xdg-cache"
        xdg_state = control / "xdg-state"
        for path in (source, control, home, tmp, xdg_config, xdg_data, xdg_cache, xdg_state):
            path.mkdir(parents=True, exist_ok=True)
        return {"root": root, "source": source, "parent": parent, "control": control, "home": home,
                "tmp": tmp, "xdg_config": xdg_config, "xdg_data": xdg_data,
                "xdg_cache": xdg_cache, "xdg_state": xdg_state}

    def start_product(self, profile):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.env = self.isolated_env(profile)
        self.env.update({
            "PATH": os.environ.get("PATH", ""),
            "OPENCODE_RUST_HTTP_TOKEN": self.token,
        })
        command = [
            str(binary), "serve", "--db", str(profile["control"] / "sessions.sqlite"),
            "--directory", str(profile["source"]), "--base-url",
            "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-unused", "--bun", str(bun), "--host", str(host),
            "--port", "0", "--timeout-ms", "15000", "--max-steps", "1",
            "--tool-policy", "none", "--tui-compat", "on",
        ]
        self.process = subprocess.Popen(command, cwd=profile["source"], env=self.env,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 70
        ready = None
        while time.monotonic() < deadline:
            try:
                item = self.stdout.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("serve ready event exceeded 70 seconds") from error
            if item is None:
                self.fail("server exited before ready")
            if item.get("event") == "ready":
                ready = item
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
            for line in self.process.stdout:
                try:
                    self.stdout.put(json.loads(line))
                except json.JSONDecodeError:
                    self.stdout.put({"event": "non-json-output"})
        finally:
            self.stdout.put(None)

    def request(self, method, path, body=None, timeout=10):
        headers = {"Authorization": self.basic}
        payload = None if body is None else json.dumps(body, ensure_ascii=False,
                                                       separators=(",", ":")).encode("utf-8")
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

    def get_json(self, path):
        status, _raw, parsed = self.request("GET", path)
        self.assertEqual(status, 200, "public read API request failed")
        return parsed

    def location_query(self, directory):
        return urllib.parse.urlencode({"location[directory]": str(directory)})

    def project_id_from_location(self, response):
        candidates = [response]
        if isinstance(response, dict):
            candidates.extend((response.get("data"), response.get("location")))
        for candidate in candidates:
            if isinstance(candidate, dict) and isinstance(candidate.get("project"), dict):
                project_id = candidate["project"].get("id")
                if isinstance(project_id, str) and project_id:
                    return project_id
        self.fail("public location response did not contain project.id")

    def check_vcs_provider(self, directory):
        response = self.get_json("/api/vcs?" + self.location_query(directory))
        value = response.get("data", response) if isinstance(response, dict) else response
        self.assertTrue(isinstance(value, dict), "public VCS response was not an object")
        self.assertEqual(value.get("provider"), "git", "public VCS provider was not Git")

    def create_worktree(self, project_id, profile):
        self.assertFalse(profile["parent"].exists(), "worktree PARENT must be absent before POST")
        self.assertTrue(profile["parent"].parent.is_dir(), "parent of PARENT must exist before POST")
        payload = {"projectID": project_id, "from": str(profile["source"]),
                   "directory": str(profile["parent"]), "name": "selected-a", "branch": "baseline-a"}
        status, _raw, response = self.request("POST", "/api/worktree", body=payload)
        self.assertEqual(status, 200, "public worktree creation failed")
        selected = profile["parent"] / "selected-a"
        self.assertEqual(response, {"directory": str(selected)}, "worktree creation response mismatch")
        self.assertTrue(selected.is_dir(), "selected worktree directory was not created")
        return selected

    def git_path(self, repository, *args):
        value = self.git(repository, *args).stdout.decode("utf-8").strip()
        path = Path(value)
        if not path.is_absolute():
            path = repository / path
        return path.resolve()

    def git_snapshot(self, repository, paths):
        refs = self.git(repository, "for-each-ref", "--format=%(refname)%00%(objectname)").stdout
        head = self.git(repository, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        git_dir = self.git_path(repository, "rev-parse", "--absolute-git-dir")
        index_path = git_dir / "index"
        self.assertTrue(index_path.is_file(), "repository index was missing")
        status = self.git(repository, "status", "--porcelain=v2", "--untracked-files=all").stdout
        files = {}
        for relative in paths:
            path = repository / relative
            files[relative] = path.read_bytes() if path.is_file() else None
        return {"head": head, "refs": refs, "index": index_path.read_bytes(), "status": status,
                "files": files}

    def assert_git_snapshot_equal(self, before, after, label):
        self.assertEqual(before, after, "read-only diff changed Git state for " + label)

    def diff_url(self, directory, query):
        params = {"location[directory]": str(directory)}
        params.update(query)
        return "/api/vcs/diff?" + urllib.parse.urlencode(params)

    def expected_body(self, record, source, selected):
        expected = json.loads(json.dumps(record["body"], ensure_ascii=False))
        location = expected.get("location") if isinstance(expected, dict) else None
        if isinstance(location, dict) and "directory" in location:
            mapping = {"$SOURCE": str(source), "$SELECTED": str(selected)}
            marker = location["directory"]
            self.assertIn(marker, mapping, "fixture body has an unknown location marker")
            location["directory"] = mapping[marker]
        return expected

    def compare_diff(self, record, directory, source, selected):
        status, _raw, response = self.request("GET", self.diff_url(directory, record["query"]))
        self.assertEqual(status, record["http"], "Git diff status mismatch for " + record["case"])
        expected = self.expected_body(record, source, selected)
        self.assertTrue(self.json_types_equal(expected, response),
                        "complete Git diff body mismatch for " + record["case"])
        return response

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

    def source_paths(self):
        return ("story.txt", "obsolete.txt", "main-only.txt")

    def selected_paths(self, include_extra=False):
        values = ("story.txt", "obsolete.txt", "main-only.txt", "staged file.txt", "untracked.txt",
                  "new/alpha.txt", "new/beta.txt")
        return values + ((EXTRA_FILE,) if include_extra else ())

    def update_selected_files(self, selected):
        story = "".join("line-%02d\n" % line for line in range(20))
        self.write_file(selected / "story.txt",
                        story.replace("line-10\n", "dirty строка\n").encode("utf-8"))
        (selected / "obsolete.txt").unlink()
        self.write_file(selected / "staged file.txt", b"line in index\n")
        self.git(selected, "add", "staged file.txt")
        self.write_file(selected / "untracked.txt", b"untracked content\n")
        self.write_file(selected / "new" / "alpha.txt", b"alpha\n")
        self.write_file(selected / "new" / "beta.txt", b"beta\nsecond\n")

    def model_request_count(self):
        with self.model.lock:
            return len(self.model.requests)

    def check_worktree_and_queries(self, cases, profile, source, selected, commit_a):
        self.assertEqual(self.git(selected, "rev-parse", "HEAD").stdout.decode().strip(), commit_a,
                         "selected worktree did not start at baseline commit A")
        detached = self.git(selected, "symbolic-ref", "--quiet", "HEAD", check=False)
        self.assertEqual(detached.returncode, 1, "selected worktree HEAD was not detached")

        story = (selected / "story.txt").read_text(encoding="utf-8")
        (selected / "story.txt").write_text(story.replace("line-10\n", "feature commit\n"),
                                             encoding="utf-8", newline="")
        self.git(selected, "add", "story.txt")
        self.git(selected, "commit", "-m", "B")
        merge_base = self.git(selected, "merge-base", "main", "HEAD").stdout.decode().strip()
        self.assertEqual(merge_base, commit_a, "selected commit B did not branch from A")
        self.assertEqual(self.git(selected, "remote").stdout, b"", "selected worktree had an unexpected remote")

        self.check_vcs_provider(source)
        self.check_vcs_provider(selected)
        source_before_clean = self.git_snapshot(source, self.source_paths())
        selected_before_clean = self.git_snapshot(selected, self.selected_paths())
        clean_record = cases[0]
        self.assertEqual(clean_record["case"], "clean")
        self.compare_diff(clean_record, selected, source, selected)
        self.assert_git_snapshot_equal(source_before_clean, self.git_snapshot(source, self.source_paths()),
                                       "SOURCE after clean")
        self.assert_git_snapshot_equal(selected_before_clean, self.git_snapshot(selected, self.selected_paths()),
                                       "SELECTED after clean")

        self.update_selected_files(selected)
        source_baseline = self.git_snapshot(source, self.source_paths())
        selected_baseline = self.git_snapshot(selected, self.selected_paths())
        for record in cases[1:]:
            directory = source if record["location"] == "source" else selected
            self.compare_diff(record, directory, source, selected)
        self.assert_git_snapshot_equal(source_baseline, self.git_snapshot(source, self.source_paths()),
                                       "SOURCE after the fifteen reference reads")
        self.assert_git_snapshot_equal(selected_baseline, self.git_snapshot(selected, self.selected_paths()),
                                       "SELECTED after the fifteen reference reads")
        self.assertEqual(self.model_request_count(), 0, "Git diff endpoint contacted the synthetic model")
        return source_baseline, selected_baseline

    def test_public_git_diff_matrix_and_read_only_state(self):
        cases = self.load_cases()
        profile = self.profile()
        source = profile["source"]
        parent = profile["parent"]
        commit_a = self.create_repositories(profile)
        self.assertFalse(parent.exists(), "PARENT unexpectedly existed before server start")
        self.start_product(profile)
        try:
            location = self.get_json("/api/location?" + self.location_query(source))
            project_id = self.project_id_from_location(location)
            candidates = [location]
            if isinstance(location, dict):
                candidates.extend((location.get("location"), location.get("data")))
                for candidate in tuple(candidates):
                    if isinstance(candidate, dict):
                        candidates.append(candidate.get("location"))
            directories = [candidate.get("directory") for candidate in candidates
                           if isinstance(candidate, dict) and "directory" in candidate]
            self.assertIn(str(source), directories, "public location directory did not match SOURCE")
            selected = self.create_worktree(project_id, profile)
            self.assertTrue(parent.is_dir(), "PARENT was not created by worktree request")
            self.assertEqual(selected.parent, parent)
            source_baseline, selected_baseline = self.check_worktree_and_queries(
                cases, profile, source, selected, commit_a,
            )

            extra_path = selected / EXTRA_FILE
            self.write_file(extra_path, EXTRA_TEXT.encode("utf-8"))
            extra_source_state = self.git_snapshot(source, self.source_paths())
            extra_selected_state = self.git_snapshot(selected, self.selected_paths(include_extra=True))
            independent = self.git(
                selected, "diff", "--no-index", "--patch", "--no-ext-diff", "--no-renames",
                "--unified=0", "--", "/dev/null", EXTRA_FILE, check=False,
            )
            self.assertEqual(independent.returncode, 1, "independent Git diff did not report the added file")
            independent_patch = independent.stdout.decode("utf-8")
            self.assert_git_snapshot_equal(extra_source_state, self.git_snapshot(source, self.source_paths()),
                                           "SOURCE after independent Git diff")
            self.assert_git_snapshot_equal(extra_selected_state,
                                           self.git_snapshot(selected, self.selected_paths(include_extra=True)),
                                           "SELECTED after independent Git diff")

            compact_record = next(record for record in cases if record["case"] == "compact")
            compact_expected = self.expected_body(compact_record, source, selected)
            compact_expected["data"] = [{
                "file": EXTRA_FILE,
                "patch": independent_patch,
                "additions": 3,
                "deletions": 0,
                "status": "added",
            }, *compact_expected["data"]]
            extra_status, _raw, extra_response = self.request(
                "GET", self.diff_url(selected, compact_record["query"]),
            )
            self.assertEqual(extra_status, compact_record["http"])
            self.assertTrue(self.json_types_equal(compact_expected, extra_response),
                            "additional untracked file comparison did not match ordered API output")
            self.assert_git_snapshot_equal(extra_source_state,
                                           self.git_snapshot(source, self.source_paths()),
                                           "SOURCE after additional diff request")
            self.assert_git_snapshot_equal(extra_selected_state,
                                           self.git_snapshot(selected, self.selected_paths(include_extra=True)),
                                           "SELECTED after additional diff request")

            extra_path.unlink()
            deleted_source_state = self.git_snapshot(source, self.source_paths())
            deleted_selected_state = self.git_snapshot(selected, self.selected_paths())
            self.assert_git_snapshot_equal(source_baseline, deleted_source_state,
                                           "SOURCE after removing the independent untracked file")
            self.assert_git_snapshot_equal(selected_baseline, deleted_selected_state,
                                           "SELECTED after removing the independent untracked file")
            status, _raw, restored = self.request("GET", self.diff_url(selected, compact_record["query"]))
            self.assertEqual(status, compact_record["http"])
            self.assertTrue(self.json_types_equal(compact_expected_without_extra(compact_expected), restored),
                            "compact API response did not return to its prior fixture result")
            self.assert_git_snapshot_equal(deleted_source_state,
                                           self.git_snapshot(source, self.source_paths()),
                                           "SOURCE after restored compact read")
            self.assert_git_snapshot_equal(deleted_selected_state,
                                           self.git_snapshot(selected, self.selected_paths()),
                                           "SELECTED after restored compact read")
            self.assertEqual(self.model_request_count(), 0, "Git diff endpoint contacted the synthetic model")
        except BaseException:
            raise
        else:
            self.assertIsNone(self.process.poll(), "server exited before the successful Native close sequence")
            self.close_product(profile)

    def close_product(self, profile):
        profiles = [path for path in profile["tmp"].iterdir()
                    if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(profiles, "no bridge profile existed before Native close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in profiles),
                        "bridge profile was not an ordinary directory")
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
        self.assertGreater(remaining, 0, "close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "server exit code mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "server stdout reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in profiles):
                self.assertLessEqual(time.monotonic() - started, 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after close")


def compact_expected_without_extra(value):
    result = json.loads(json.dumps(value, ensure_ascii=False))
    result["data"] = result["data"][1:]
    return result


if __name__ == "__main__":
    unittest.main()
