"""Public VCS callback behavior against isolated temporary Git worktrees."""

import base64
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import unittest
from pathlib import Path


CASES_SHA256 = "3872717290d3a07439c232d21221c4e9df300f406b61818a51fde4ba288ad63c"
PLUGIN_SHA256 = "197baba10891f00c57e010200ea6e19325e4cfcd5d69e2d39d076056b4cc8c5d"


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


class HeldModelServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = []
        self.request_event = threading.Event()
        super().__init__(("127.0.0.1", 0), HeldModelHandler)


class HeldModelHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_args):
        return

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        with self.server.lock:
            self.server.requests.append((self.path, body))
            self.server.request_event.set()
        payload = (
            'data: {"choices":[{"index":0,"delta":{"content":"HELD_COMPLETE"},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
            "data: [DONE]\n\n"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class VcsCallbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-vcs-callback-")
        self.root = Path(self.temp.name).resolve()
        self.process = None
        self.reader = None
        self.stdout = None
        self.model = ModelServer()
        self.model_thread = threading.Thread(target=self.model.serve_forever, daemon=True)
        self.model_thread.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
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

    def isolated_env(self, profile):
        return {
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
            "HOME": str(profile["home"]),
            "XDG_CONFIG_HOME": str(profile["xdg_config"]),
            "XDG_DATA_HOME": str(profile["xdg_data"]),
            "XDG_CACHE_HOME": str(profile["xdg_cache"]),
            "XDG_STATE_HOME": str(profile["xdg_state"]),
            "TMPDIR": str(profile["tmp"]),
        }

    def profile(self):
        source = self.root / "SOURCE"
        parent = self.root / "PARENT"
        control = self.root / "control"
        values = {
            "source": source,
            "parent": parent,
            "selected": parent / "selected-a",
            "control": control,
            "home": control / "home",
            "tmp": control / "tmp",
            "xdg_config": control / "xdg-config",
            "xdg_data": control / "xdg-data",
            "xdg_cache": control / "xdg-cache",
            "xdg_state": control / "xdg-state",
        }
        for key in ("source", "control", "home", "tmp", "xdg_config", "xdg_data", "xdg_cache", "xdg_state"):
            values[key].mkdir(parents=True, exist_ok=True)
        return values

    def git(self, cwd, *args, check=True):
        command = ["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(cwd), *args]
        result = subprocess.run(command, cwd=self.root, env=self.git_env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=False)
        if check:
            self.assertEqual(result.returncode, 0, "isolated Git command failed")
        return result

    def create_repositories(self, profile):
        self.git_env = self.isolated_env(profile)
        initialized = subprocess.run(["git", "init", "-b", "main", str(profile["source"])],
                                     cwd=self.root, env=self.git_env, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, check=False)
        self.assertEqual(initialized.returncode, 0, "could not initialize isolated SOURCE repository")
        sample = profile["source"] / "sample.txt"
        sample.write_text("A\n", encoding="utf-8", newline="")
        self.git(profile["source"], "add", "sample.txt")
        self.git(profile["source"], "commit", "-m", "A")
        commit_a = self.git(profile["source"], "rev-parse", "HEAD").stdout.decode("ascii").strip()
        sample.write_text("B\n", encoding="utf-8", newline="")
        self.git(profile["source"], "add", "sample.txt")
        self.git(profile["source"], "commit", "-m", "B")
        self.assertEqual(self.git(profile["source"], "remote").stdout, b"",
                         "fixture SOURCE unexpectedly has a Git remote")
        return commit_a

    def load_cases(self):
        path = self.required_path("OPENCODE_TEST_VCS_CASES")
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), CASES_SHA256,
                         "public VCS callback fixture SHA-256 mismatch")
        fixture = json.loads(raw)
        self.assertEqual(fixture.get("version"), "2.3.2")
        self.assertEqual(fixture.get("plugin_sha256"), PLUGIN_SHA256)
        self.assertEqual(len(fixture.get("cases", [])), 4, "public fixture must contain four calls")
        return fixture

    def install_plugin(self):
        source = self.required_path("OPENCODE_TEST_VCS_PLUGIN")
        raw = source.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PLUGIN_SHA256,
                         "public VCS callback plugin SHA-256 mismatch")
        destination = self.root / "callback-plugin.ts"
        shutil.copyfile(source, destination)
        copied = destination.read_bytes()
        self.assertEqual(hashlib.sha256(copied).hexdigest(), PLUGIN_SHA256,
                         "copied public plugin SHA-256 mismatch")
        modules = self.root / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        (modules / "@opencode" / "plugin").symlink_to(
            self.required_path("OPENCODE_TEST_PLUGIN_ROOT").resolve(), target_is_directory=True,
        )
        (modules / "effect").symlink_to(
            self.required_path("OPENCODE_TEST_EFFECT_ROOT").resolve(), target_is_directory=True,
        )
        return destination

    def install_held_model_fixture(self, profile, session_id, entered_path, release_path):
        source = Path(__file__).with_name("held_model_request.ts")
        template = source.read_bytes()
        payload = template.replace(b"@@SESSION_ID@@", session_id.encode("utf-8"))
        payload = payload.replace(b"@@ENTERED_PATH@@", json.dumps(str(entered_path))[1:-1].encode("utf-8"))
        payload = payload.replace(b"@@RELEASE_PATH@@", json.dumps(str(release_path))[1:-1].encode("utf-8"))
        self.assertNotIn(b"@@", payload, "held-model fixture contains an unresolved path marker")
        plugin_dir = profile["control"] / "held-effect"
        plugin_dir.mkdir(parents=True, exist_ok=True)
        destination = plugin_dir / "held_model_request.ts"
        destination.write_bytes(payload)
        loaded_bytes = destination.read_bytes()
        loaded_sha = hashlib.sha256(loaded_bytes).hexdigest()
        self.assertEqual(loaded_bytes, payload, "held-model fixture changed during staging")
        modules = plugin_dir / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        (modules / "@opencode" / "plugin").symlink_to(
            self.required_path("OPENCODE_TEST_PLUGIN_ROOT").resolve(), target_is_directory=True,
        )
        (modules / "effect").symlink_to(
            self.required_path("OPENCODE_TEST_EFFECT_ROOT").resolve(), target_is_directory=True,
        )
        return destination, loaded_bytes, loaded_sha

    def m2_command(self, body, timeout=10):
        request = urllib.request.Request(
            self.base_url + "/experimental/m2/command",
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            self.assertEqual(response.status, 200)
            value = json.loads(response.read())
        self.assertEqual(value.get("id"), body["id"])
        self.assertIs(value.get("ok"), True)
        self.assertIn("result", value)
        return value["result"]

    def start_product(self, profile, plugin, model_url=None, extra_args=()):
        binary = self.required_path("OPENCODE_RUST_BIN")
        bun = self.required_path("OPENCODE_BUN")
        host = self.required_path("OPENCODE_BRIDGE_HOST")
        self.token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
        self.env = self.isolated_env(profile)
        self.env["OPENCODE_RUST_HTTP_TOKEN"] = self.token
        self.base_url = None
        command = [
            str(binary), "serve", "--port", "0", "--db", str(profile["control"] / "sessions.sqlite"),
            "--directory", str(profile["source"]), "--base-url",
            model_url or "http://127.0.0.1:" + str(self.model.server_address[1]) + "/v1",
            "--model", "fixture-unused", "--bun", str(bun), "--host", str(host),
            "--tui-compat", "on", "--tool-policy", "none", "--max-steps", "1",
            "--timeout-ms", "15000", "--plugin-mode", "effect", "--plugin", str(plugin),
        ] + list(extra_args)
        self.process = subprocess.Popen(command, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, bufsize=1)
        import queue
        self.stdout = queue.Queue()
        self.reader = threading.Thread(target=self.read_output, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            try:
                item = self.stdout.get(timeout=max(0.01, deadline - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError("serve ready event exceeded 70 seconds") from error
            if item is None:
                self.fail("server exited before ready")
            if item.get("event") == "ready":
                ready_url = item.get("url")
                self.assertTrue(isinstance(ready_url, str), "server ready URL was missing")
                parsed = urllib.parse.urlsplit(ready_url)
                self.assertEqual(parsed.scheme, "http")
                self.assertEqual(parsed.hostname, "127.0.0.1", "server URL was not loopback")
                self.base_url = ready_url.rstrip("/")
                self.basic = "Basic " + base64.b64encode(
                    ("opencode:" + self.token).encode("ascii")
                ).decode("ascii")
                return
        self.fail("server did not emit ready within 70 seconds")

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
                return response.status, raw, self.parse_json(raw)
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, raw, self.parse_json(raw)

    def parse_json(self, raw):
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    def location_query(self, directory):
        return urllib.parse.urlencode({"location[directory]": str(directory)})

    def wait_vcs_provider(self, expected, directory, source, selected):
        expected_response = self.replace_markers(
            expected, {"SOURCE": str(source), "SELECTED": str(selected)},
        )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            before_git = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
            before_markers = {"source": self.marker_lines(source)[0],
                              "selected": self.marker_lines(selected)[0]}
            remaining = deadline - time.monotonic()
            status, _raw, actual = self.request(
                "GET", "/api/vcs?" + self.location_query(directory), timeout=min(2, remaining),
            )
            after_git = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
            after_markers = {"source": self.marker_lines(source)[0],
                             "selected": self.marker_lines(selected)[0]}
            self.assertEqual(before_git, after_git, "VCS provider read changed Git state")
            self.assertEqual(before_markers, after_markers, "VCS provider read changed callback markers")
            actual_data = actual.get("data") if isinstance(actual, dict) else None
            expected_data = expected_response.get("data")
            if status == 200 and isinstance(actual_data, dict) and isinstance(expected_data, dict) \
                    and actual_data.get("provider") == expected_data.get("provider"):
                self.assertTrue(self.json_types_equal(expected_response, actual),
                                "public VCS provider response mismatch")
                return
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        self.fail("expected VCS provider was not available within 10 seconds")

    def project_id(self, response):
        candidates = [response]
        if isinstance(response, dict):
            candidates.extend((response.get("data"), response.get("location")))
        for candidate in candidates:
            if isinstance(candidate, dict) and isinstance(candidate.get("project"), dict):
                value = candidate["project"].get("id")
                if isinstance(value, str) and value:
                    return value
        self.fail("public location response did not contain project.id")

    def replace_markers(self, value, mapping):
        if isinstance(value, str):
            for marker, actual in mapping.items():
                value = value.replace(marker, actual)
            return value
        if isinstance(value, list):
            return [self.replace_markers(item, mapping) for item in value]
        if isinstance(value, dict):
            return {key: self.replace_markers(item, mapping) for key, item in value.items()}
        return value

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

    def snapshot(self, repository):
        refs = self.git(repository, "for-each-ref", "--format=%(refname)%00%(objectname)").stdout
        head = self.git(repository, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        git_dir = Path(self.git(repository, "rev-parse", "--absolute-git-dir").stdout.decode().strip())
        index = git_dir / "index"
        self.assertTrue(index.is_file(), "repository index was missing")
        files = {}
        for path in repository.rglob("*"):
            relative = path.relative_to(repository)
            if not path.is_file() or ".git" in relative.parts or relative == Path("callback.jsonl"):
                continue
            files[str(relative)] = path.read_bytes()
        return {"head": head, "refs": refs, "index": index.read_bytes(), "files": files}

    def marker_lines(self, directory):
        marker = directory / "callback.jsonl"
        if not marker.exists():
            return None, []
        raw = marker.read_bytes()
        self.assertTrue(raw.endswith(b"\n"), "callback marker must contain newline-delimited records")
        lines = raw.decode("utf-8").splitlines()
        parsed = [json.loads(line) for line in lines]
        return raw, parsed

    def diff_url(self, directory, query):
        values = {"location[directory]": str(directory)}
        values.update(query)
        return "/api/vcs/diff?" + urllib.parse.urlencode(values, doseq=True)

    def close_product(self, profile):
        bridge_profiles = [path for path in profile["tmp"].iterdir()
                           if path.name.startswith("opencode-rust-bridge-")]
        self.assertTrue(bridge_profiles, "no bridge profile existed before M2 close")
        self.assertTrue(all(path.is_dir() and not path.is_symlink() for path in bridge_profiles),
                        "bridge profile was not an ordinary directory")
        deadline = time.monotonic() + 10
        close_request = urllib.request.Request(
            self.base_url + "/experimental/m2/command",
            data=json.dumps({"id": "close", "op": "close"}).encode("utf-8"),
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(close_request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        remaining = deadline - time.monotonic()
        self.assertGreater(remaining, 0, "M2 close deadline expired before product exit")
        self.assertEqual(self.process.wait(timeout=remaining), 0, "server exit code mismatch")
        self.reader.join(timeout=max(0, deadline - time.monotonic()))
        self.assertFalse(self.reader.is_alive(), "server stdout reader did not reach EOF")
        while time.monotonic() < deadline:
            current = [path for path in profile["tmp"].iterdir()
                       if path.name.startswith("opencode-rust-bridge-")]
            if not current and all(not path.exists() for path in bridge_profiles):
                self.assertLessEqual(time.monotonic() - (deadline - 10), 10)
                return
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        self.fail("bridge profile remained after M2 close")

    def test_public_callback_vcs_queries_are_exact_and_read_only(self):
        fixture = self.load_cases()
        profile = self.profile()
        source = profile["source"]
        commit_a = self.create_repositories(profile)
        plugin = self.install_plugin()
        self.start_product(profile, plugin)
        status, _raw, location = self.request("GET", "/api/location?" + self.location_query(source))
        self.assertEqual(status, 200, "public location lookup failed")
        project_id = self.project_id(location)
        status, _raw, created = self.request("POST", "/api/worktree", {
            "projectID": project_id,
            "from": str(source),
            "directory": str(profile["parent"]),
            "name": "selected-a",
            "branch": commit_a,
        })
        self.assertEqual(status, 200, "public worktree creation failed")
        selected = profile["selected"]
        self.assertEqual(created, {"directory": str(selected)}, "worktree response mismatch")
        self.assertTrue(selected.is_dir(), "selected worktree was not created")
        self.assertEqual(self.git(selected, "rev-parse", "HEAD").stdout.decode("ascii").strip(), commit_a,
                         "selected worktree did not start at commit A")
        detached = self.git(selected, "symbolic-ref", "--quiet", "HEAD", check=False)
        self.assertEqual(detached.returncode, 1, "selected worktree HEAD was not detached")

        mapping = {"SOURCE": str(source), "SELECTED": str(selected), "SHA_A": commit_a}
        for expected_provider in fixture["providers"]:
            directory = mapping[expected_provider["location"]["directory"]]
            self.wait_vcs_provider(expected_provider, directory, source, selected)

        self.assertEqual(self.model.requests, [], "VCS callback profile contacted the model endpoint")
        for record in fixture["cases"]:
            location_key = record["location"]
            directory = source if location_key == "source" else selected
            other = selected if location_key == "source" else source
            before_snapshot = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
            before_bytes, before_rows = self.marker_lines(directory)
            other_bytes, _other_rows = self.marker_lines(other)
            self.assertEqual(len(before_rows), record["before"],
                             "fixture marker baseline mismatch for " + record["case"])
            query = self.replace_markers(record["query"], mapping)
            status, _raw, actual = self.request("GET", self.diff_url(directory, query))
            self.assertEqual(status, record["http"], "VCS diff status mismatch for " + record["case"])
            expected = self.replace_markers(record["body"], mapping)
            self.assertTrue(self.json_types_equal(expected, actual),
                            "complete VCS diff body mismatch for " + record["case"])

            after_bytes, after_rows = self.marker_lines(directory)
            expected_calls = self.replace_markers(record["calls"], mapping)
            if expected_calls:
                self.assertEqual(len(expected_calls), 1, "public call fixture must contain one call")
                self.assertEqual(len(after_rows), len(before_rows) + 1,
                                 "successful query did not append exactly one row")
                if before_bytes is not None:
                    self.assertTrue(after_bytes.startswith(before_bytes),
                                    "successful query changed previous callback bytes")
                self.assertTrue(self.json_types_equal(after_rows[:len(before_rows)], before_rows),
                                "prior callback rows changed for " + record["case"])
                self.assertTrue(self.json_types_equal(after_rows[len(before_rows):], expected_calls),
                                "callback row mismatch for " + record["case"])
            else:
                self.assertEqual(after_bytes, before_bytes,
                                 "invalid query changed callback marker for " + record["case"])
                self.assertTrue(self.json_types_equal(after_rows, before_rows))

            other_after_bytes, _other_after_rows = self.marker_lines(other)
            if record["other_unchanged"]:
                self.assertEqual(other_after_bytes, other_bytes,
                                 "query changed the other callback marker for " + record["case"])
            if record["prior_unchanged"]:
                self.assertTrue(self.json_types_equal(after_rows[:len(before_rows)], before_rows),
                                "query changed prior rows for " + record["case"])
            after_snapshot = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
            self.assertEqual(before_snapshot, after_snapshot,
                             "VCS callback query changed tracked Git state for " + record["case"])

        unrelated = self.root / "unregistered"
        unrelated.mkdir()
        self.assertNotEqual(unrelated, source)
        self.assertNotEqual(unrelated, selected)
        self.assertFalse((unrelated / "callback.jsonl").exists(),
                         "unregistered location unexpectedly had a callback marker")
        before_native = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
        source_marker_before, _ = self.marker_lines(source)
        selected_marker_before, _ = self.marker_lines(selected)
        invalid_query = self.replace_markers(fixture["cases"][2]["query"], mapping)
        status, _raw, _body = self.request("GET", self.diff_url(unrelated, invalid_query))
        self.assertEqual(status, 400, "unregistered location did not return HTTP 400")
        self.assertFalse((unrelated / "callback.jsonl").exists(),
                         "unregistered location created a callback marker")
        self.assertEqual(self.marker_lines(source)[0], source_marker_before,
                         "unregistered location changed SOURCE marker")
        self.assertEqual(self.marker_lines(selected)[0], selected_marker_before,
                         "unregistered location changed SELECTED marker")
        self.assertEqual(before_native, {"source": self.snapshot(source), "selected": self.snapshot(selected)},
                         "unregistered location changed registered Git state")
        with self.model.lock:
            self.assertEqual(self.model.requests, [], "VCS callback requests contacted the model endpoint")
        self.assertIsNone(self.process.poll(), "service exited before normal M2 close")

        before_close = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
        markers_before_close = {"source": self.marker_lines(source)[0],
                                "selected": self.marker_lines(selected)[0]}
        self.close_product(profile)
        after_close = {"source": self.snapshot(source), "selected": self.snapshot(selected)}
        markers_after_close = {"source": self.marker_lines(source)[0],
                               "selected": self.marker_lines(selected)[0]}
        self.assertEqual(before_close, after_close, "normal close changed Git or source files")
        self.assertEqual(markers_before_close, markers_after_close, "normal close changed callback markers")

    def test_native_git_reads_complete_while_primary_model_hook_is_held(self):
        profile = self.profile()
        source = profile["source"]
        self.create_repositories(profile)
        (source / "sample.txt").write_text("working change\n", encoding="utf-8", newline="")
        session_id = "vcs-held-" + uuid.uuid4().hex
        item_id = "prompt-" + uuid.uuid4().hex
        entered_path = profile["control"] / "entered.marker"
        release_path = profile["control"] / "release.marker"
        self.assertFalse(entered_path.exists())
        self.assertFalse(release_path.exists())
        plugin, loaded_plugin_bytes, loaded_plugin_sha = self.install_held_model_fixture(
            profile, session_id, entered_path, release_path,
        )
        model = HeldModelServer()
        model_thread = threading.Thread(target=model.serve_forever, daemon=True)
        model_thread.start()
        self.addCleanup(model.server_close)
        self.addCleanup(lambda: model_thread.join(timeout=3))
        self.addCleanup(model.shutdown)

        instruction_config = profile["control"] / "empty-instructions"
        instruction_config.mkdir()
        self.assertEqual(list(instruction_config.iterdir()), [])
        self.start_product(
            profile,
            plugin,
            model_url="http://127.0.0.1:" + str(model.server_address[1]) + "/v1",
            extra_args=("--step-accounting", "logical", "--instructions", "v2",
                        "--instruction-config", str(instruction_config)),
        )
        selected = profile["selected"]

        def capture_read_state():
            return {
                "git": self.snapshot(source),
                "markers": {"source": self.marker_lines(source)[0],
                            "selected": self.marker_lines(selected)[0]},
            }

        def read_without_mutation(path, timeout):
            before = capture_read_state()
            response = self.request("GET", path, timeout=timeout)
            after = capture_read_state()
            self.assertEqual(before, after, "native Git read changed Git state or callback markers")
            return response

        source_query = self.location_query(source)

        def wait_for_baseline(path, predicate):
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                result = read_without_mutation(path, min(2, remaining))
                status, _raw, value = result
                if status == 200 and predicate(value):
                    return result
                time.sleep(min(0.1, max(0, deadline - time.monotonic())))
            self.fail("native Git baseline read was not ready within 10 seconds")

        provider_result = wait_for_baseline(
            "/api/vcs?" + source_query,
            lambda value: isinstance(value, dict)
            and isinstance(value.get("data"), dict)
            and value["data"].get("provider") == "git",
        )
        diff_path = "/api/vcs/diff?" + urllib.parse.urlencode({
            "location[directory]": str(source), "mode": "working",
        })

        def has_text_diff(value):
            if not isinstance(value, dict) or not isinstance(value.get("data"), list):
                return False
            return any(isinstance(row, dict) and isinstance(row.get("patch"), str) and row["patch"]
                       for row in value["data"])

        diff_result = wait_for_baseline(diff_path, has_text_diff)
        baseline_results = (provider_result, diff_result)

        status, _raw, created = self.request("POST", "/api/session", {
            "id": session_id,
            "title": "held VCS independence",
            "location": {"directory": str(source)},
        })
        self.assertEqual(status, 200, "public session creation failed")
        self.assertEqual(created.get("data", {}).get("id"), session_id)
        prompt = self.m2_command({
            "id": "prompt",
            "op": "session.prompt",
            "sessionID": session_id,
            "itemID": item_id,
            "text": "HOLD_NATIVE_MODEL_REQUEST",
        })
        self.assertEqual(prompt.get("sessionID"), session_id)
        self.assertEqual(prompt.get("itemID"), item_id)

        entered_deadline = time.monotonic() + 10
        while time.monotonic() < entered_deadline and not entered_path.exists():
            self.assertIsNone(self.process.poll(), "service exited before held model hook entered")
            time.sleep(0.02)
        self.assertTrue(entered_path.is_file(), "model hook did not create its entered marker")
        self.assertEqual(entered_path.read_bytes(), b"entered")
        self.assertFalse(release_path.exists(), "release marker existed before Git reads")
        with model.lock:
            self.assertEqual(model.requests, [], "model provider received a request before release")

        initial_git = capture_read_state()
        entered_before_reads = entered_path.read_bytes()
        self.assertFalse(release_path.exists())
        with model.lock:
            self.assertEqual(model.requests, [], "model provider received a request while hook was held")

        held_results = (
            read_without_mutation("/api/vcs?" + source_query, 10),
            read_without_mutation(diff_path, 10),
        )
        self.assertEqual(entered_path.read_bytes(), entered_before_reads,
                         "held model hook left its entered state")
        self.assertFalse(release_path.exists(), "Git reads released the held model hook")
        with model.lock:
            self.assertEqual(model.requests, [], "model provider received a request before release")
        self.assertEqual(initial_git, capture_read_state(), "held Git reads changed source repository state")

        for baseline, held in zip(baseline_results, held_results):
            self.assertEqual(held[0], 200, "Git read did not return HTTP 200 while model hook was held")
            self.assertEqual(held[0], baseline[0], "Git read status changed while model hook was held")
            self.assertEqual(held[1], baseline[1], "Git response changed while model hook was held")

        release_path.write_bytes(b"release")
        self.assertTrue(model.request_event.wait(timeout=10), "loopback model did not receive the released request")
        with model.lock:
            self.assertEqual(len(model.requests), 1, "expected exactly one model request after release")
            self.assertEqual(model.requests[0][0], "/v1/chat/completions")
        self.assertEqual(self.m2_command({
            "id": "await-idle",
            "op": "session.awaitIdle",
            "sessionID": session_id,
        }, timeout=30), None)
        history = self.m2_command({
            "id": "history",
            "op": "session.history",
            "sessionID": session_id,
        })
        self.assertEqual(history.get("sessionID"), session_id)
        self.assertEqual(history.get("inbox"), [])
        execution = history.get("lastExecution")
        self.assertIsInstance(execution, dict)
        self.assertEqual(execution.get("itemID"), item_id)
        self.assertEqual(execution.get("status"), "completed")

        before_close = capture_read_state()
        self.assertIsNone(self.process.poll(), "service exited before normal M2 close")
        self.close_product(profile)
        self.assertEqual(before_close, capture_read_state(), "normal close changed Git state or callback markers")
        self.assertEqual(plugin.read_bytes(), loaded_plugin_bytes,
                         "loaded Effect fixture bytes changed during the test")
        self.assertEqual(hashlib.sha256(plugin.read_bytes()).hexdigest(), loaded_plugin_sha,
                         "loaded Effect fixture SHA-256 changed during the test")


if __name__ == "__main__":
    unittest.main()
