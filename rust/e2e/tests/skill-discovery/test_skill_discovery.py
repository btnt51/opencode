"""Public HTTP checks for initial skill and command discovery."""

import base64
import contextlib
import hashlib
import http.server
import json
import os
import selectors
import signal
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
from pathlib import Path


MANAGED_DIR = Path("/etc/opencode")
BROWSER_FIXTURE_SHA256 = "4d5eaff3777cf2fc19c83097e4a1889077320410b2a7162094b31e13f171d0f8"
BROWSER_CONTENT_SHA256 = "9d7315546d3dabf13eb0f81d1ee5635814dd6735523a06ca53cf7f7a61498f8a"


class ModelHandler(http.server.BaseHTTPRequestHandler):
    requests_seen = 0

    def do_POST(self):
        type(self).requests_seen += 1
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_error(404)

    def log_message(self, format, *args):
        return


class SkillUrlHandler(http.server.BaseHTTPRequestHandler):
    requests_seen = []

    def do_GET(self):
        type(self).requests_seen.append(self.path)
        if self.path == "/catalog/index.json":
            payload = json.dumps({"skills": [{"name": "url-one", "files": ["SKILL.md"]}]}).encode("utf-8")
            content_type = "application/json"
        elif self.path == "/catalog/url-one/SKILL.md":
            payload = b"---\nname: URL Display\ndescription: URL_DESC\n---\nURL_BODY\n"
            content_type = "text/markdown"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        return


class SkillDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="opencode-skill-discovery-")
        self.root = Path(self.temp.name)
        self.processes = []
        self.model_servers = []
        self.managed_files = []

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
            if process.stdout:
                process.stdout.close()
        for server, thread in self.model_servers:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
        for path in self.managed_files:
            path.unlink(missing_ok=True)
        self.temp.cleanup()

    def runtime(self):
        env = os.environ.copy()
        binary = env.get("OPENCODE_RUST_BIN")
        bun = env.get("OPENCODE_BUN")
        host = env.get("OPENCODE_BRIDGE_HOST")
        for name, value in (("OPENCODE_RUST_BIN", binary), ("OPENCODE_BUN", bun), ("OPENCODE_BRIDGE_HOST", host)):
            self.assertTrue(value and Path(value).is_absolute(), "absolute " + name + " is required")
        return binary, bun, host

    def profile(self, name, xdg=True):
        root = self.root / name
        home = root / "home"
        project = root / "project"
        tmp = root / "tmp"
        config = root / "xdg"
        for path in (home, project, tmp, config):
            path.mkdir(parents=True, exist_ok=True)
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "OPENCODE_TEST_HOME": str(home),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "TMPDIR": str(tmp),
            "OPENCODE_RUST_HTTP_TOKEN": uuid.uuid4().hex,
        }
        if xdg:
            env["XDG_CONFIG_HOME"] = str(config)
        return {"root": root, "home": home, "project": project, "tmp": tmp, "xdg": config, "env": env}

    @contextlib.contextmanager
    def managed_source(self, env, documents=None, include_managed_skills=True):
        managed_value = os.environ.get("OPENCODE_TEST_MANAGED_DIR")
        if managed_value != str(MANAGED_DIR):
            raise AssertionError("OPENCODE_TEST_MANAGED_DIR must name the isolated /etc/opencode mount")
        self.assertEqual(env.get("OPENCODE_TEST_MANAGED_DIR"), str(MANAGED_DIR))
        self.assertTrue(MANAGED_DIR.is_dir(), "isolated managed directory is unavailable")
        documents = documents or {"opencode.json": "{}\n"}
        managed_paths = [MANAGED_DIR / name for name in documents]
        self.assertTrue(all(name in {"opencode.json", "opencode.jsonc"} for name in documents), "invalid managed fixture filename")
        self.assertFalse(any((MANAGED_DIR / name).exists() for name in ("opencode.json", "opencode.jsonc")),
                         "managed fixture filenames are already occupied")
        managed_skill_files = [MANAGED_DIR / "skill" / "collision" / "SKILL.md",
                               MANAGED_DIR / "skills" / "collision" / "SKILL.md"] if include_managed_skills else []
        if include_managed_skills:
            self.assertFalse(any(path.exists() or path.parent.exists() for path in managed_skill_files),
                             "managed skill fixture paths are already occupied")
        created_directories = []
        try:
            for path, content in zip(managed_paths, documents.values()):
                self.managed_files.append(path)
                path.write_text(content, encoding="utf-8")
            for path, label in zip(managed_skill_files, ("managed-skill", "managed-skills")):
                parents = [path.parent.parent, path.parent]
                for directory in parents:
                    if not directory.exists():
                        directory.mkdir()
                        created_directories.append(directory)
                self.managed_files.append(path)
                path.write_text("---\nname: Name-" + label + "\ndescription: DESC-" + label + "\n---\nMANAGED\n", encoding="utf-8")
            yield
        finally:
            owned_paths = [*managed_paths, *managed_skill_files]
            for path in owned_paths:
                path.unlink(missing_ok=True)
                if path in self.managed_files:
                    self.managed_files.remove(path)
            for directory in reversed(created_directories):
                try:
                    directory.rmdir()
                except OSError:
                    pass

    def read_ready(self, process, timeout=70):
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        buffer = bytearray()
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    break
                buffer.extend(chunk)
                if b"\n" in buffer:
                    line, _, rest = buffer.partition(b"\n")
                    self.ready_tail = rest
                    try:
                        return json.loads(line)
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        self.fail("serve emitted a non-JSON ready line")
        finally:
            selector.close()
        self.fail("serve ready event was not received within 70 seconds")

    @contextlib.contextmanager
    def serve(self, profile, extra_env=None, unset_env=(), managed_documents=None,
              include_managed_skills=True):
        binary, bun, host = self.runtime()
        ModelHandler.requests_seen = 0
        model_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        model_server.daemon_threads = True
        model_thread = threading.Thread(target=model_server.serve_forever, daemon=True)
        model_thread.start()
        self.model_servers.append((model_server, model_thread))
        env = dict(profile["env"])
        env["OPENCODE_TEST_MANAGED_DIR"] = str(MANAGED_DIR)
        for name in unset_env:
            env.pop(name, None)
        env.update(extra_env or {})
        db_file = profile["root"] / ("m5-storage-" + uuid.uuid4().hex + ".sqlite")
        with self.managed_source(env, documents=managed_documents,
                                 include_managed_skills=include_managed_skills):
            process = subprocess.Popen(
                [binary, "serve", "--db", str(db_file), "--directory", str(profile["project"]),
                 "--base-url", "http://127.0.0.1:" + str(model_server.server_address[1]),
                 "--model", "fixture-unused", "--bun", bun, "--host", host, "--port", "0",
                 "--timeout-ms", "15000", "--max-steps", "1", "--tool-policy", "none", "--tui-compat", "on"],
                cwd=profile["project"], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
            self.processes.append(process)
            session = None
            try:
                ready = self.read_ready(process)
                self.assertEqual(ready.get("event"), "ready")
                self.assertTrue(ready.get("url"), "ready event must provide server URL")
                session = {"url": ready["url"].rstrip("/"), "token": env["OPENCODE_RUST_HTTP_TOKEN"], "process": process}
                yield session
            finally:
                active_error = sys.exc_info()[0] is not None
                if session is not None and process.poll() is None:
                    try:
                        self.close_serve(session)
                    except Exception:
                        if not active_error:
                            raise
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=3)

    def close_serve(self, session):
        deadline = time.monotonic() + 10
        body = json.dumps({"id": "close", "op": "close"}).encode("utf-8")
        request = urllib.request.Request(session["url"] + "/experimental/m2/command", data=body, method="POST",
                                         headers={"Authorization": "Bearer " + session["token"], "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=max(0.1, deadline - time.monotonic())) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"id": "close", "ok": True, "result": None})
        self.assertEqual(session["process"].wait(timeout=max(0, deadline - time.monotonic())), 0)
        self.assertEqual(ModelHandler.requests_seen, 0, "test unexpectedly contacted the local model endpoint")

    def get_catalog(self, session, project, kind, timeout=10):
        query = urllib.parse.urlencode({"location[directory]": str(project)})
        request = urllib.request.Request(session["url"] + "/api/" + kind + "?" + query,
                                         headers={"Authorization": "Basic " + base64.b64encode(
                                             ("opencode:" + session["token"]).encode("ascii")).decode("ascii")})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            self.assertEqual(response.status, 200)
            value = json.loads(response.read())
        self.assertEqual(value["location"]["directory"], str(project))
        self.assertIsInstance(value["data"], list)
        return value["data"]

    def write_skill(self, root, directory, description=None, body="BODY\n", name=None, disable_model=False):
        target = root / directory / "SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        front = []
        if name is not None:
            front.append("name: " + name)
        if description is not None:
            front.append("description: " + description)
        if disable_model:
            front.append("disable-model-invocation: true")
        target.write_text("---\n" + "\n".join(front) + "\n---\n" + body, encoding="utf-8")
        return target.resolve()

    def document_skill_root(self, base, label):
        root = base / ("source-" + label)
        self.write_skill(root, "collision", "DESC-" + label, "BODY-" + label + "\n", name="Name-" + label + "-collision")
        self.write_skill(root, "z-" + label, "UNIQUE-" + label, "UNIQUE-" + label + "\n", name="Name-" + label + "-unique")
        return root.resolve()

    def write_skill_document(self, path, skill_paths, jsonc=False):
        value = json.dumps({"skills": [str(item) for item in skill_paths]}, ensure_ascii=False, separators=(",", ":"))
        path.parent.mkdir(parents=True, exist_ok=True)
        if jsonc:
            value = "{\n// public JSONC fixture\n" + value[1:]
        path.write_text(value + "\n", encoding="utf-8")
        return path.resolve()

    def write_source(self, root, source_name, collision_description):
        collision = self.write_skill(root, "collision", collision_description, "COLLISION\n", name="Name-" + source_name + "-collision")
        unique_id = "z-" + source_name
        unique = self.write_skill(root, unique_id, "DESC-" + source_name, "BODY-" + source_name + "\n", name="Name-" + source_name + "-unique")
        return collision, (unique_id, unique)

    def skills(self, session, project):
        data = self.get_catalog(session, project, "skill")
        self.assertEqual([item.get("id") for item in data[:3]], ["opencode", "report", "browser"],
                         "built-in skill prefix changed")
        return data

    def browser_fixture(self):
        value = os.environ.get("OPENCODE_TEST_BROWSER_SKILL")
        self.assertTrue(value and Path(value).is_absolute(), "absolute OPENCODE_TEST_BROWSER_SKILL is required")
        raw = Path(value).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), BROWSER_FIXTURE_SHA256,
                         "public browser skill fixture SHA-256 mismatch")
        fixture = json.loads(raw)
        self.assertTrue(isinstance(fixture, dict), "public browser skill fixture is not an object")
        self.assertEqual(set(fixture), {"id", "name", "description", "path", "content"},
                         "public browser skill fixture fields mismatch")
        self.assertEqual(fixture.get("id"), "browser")
        self.assertEqual(fixture.get("path"), "skill://browser/SKILL.md")
        content = fixture.get("content")
        self.assertTrue(isinstance(content, str), "public browser skill content is not text")
        self.assertEqual(hashlib.sha256(content.encode("utf-8")).hexdigest(), BROWSER_CONTENT_SHA256,
                         "public browser skill content SHA-256 mismatch")
        return fixture

    def test_builtin_browser_matches_public_fixture(self):
        fixture = self.browser_fixture()
        profile = self.profile("builtin-browser")
        with self.serve(profile, include_managed_skills=False) as session:
            data = self.skills(session, profile["project"])
            self.assertEqual([item.get("id") for item in data], ["opencode", "report", "browser"])
            self.assertEqual(data[2], fixture, "complete built-in browser skill differs from public fixture")

    def test_skill_source_order_and_duplicate_id_precedence(self):
        profile = self.profile("order")
        project = profile["project"]
        tree = profile["root"] / "project-tree"
        far = tree
        near = far / "near"
        project = near / "project"
        project.mkdir(parents=True)
        profile["project"] = project
        config_dir = profile["root"] / "explicit-config"
        config_dir.mkdir()
        extra_env = {"OPENCODE_CONFIG_DIR": str(config_dir)}
        source_specs = [
            ("claude-home", profile["home"] / ".claude" / "skills"),
            ("claude-far", far / ".claude" / "skills"),
            ("claude-near", near / ".claude" / "skills"),
            ("claude-project", project / ".claude" / "skills"),
            ("agents-home", profile["home"] / ".agents" / "skills"),
            ("agents-far", far / ".agents" / "skills"),
            ("agents-near", near / ".agents" / "skills"),
            ("agents-project", project / ".agents" / "skills"),
        ]
        all_ids = ["opencode", "report", "browser"]
        seen = set(all_ids)
        for label, root in source_specs:
            collision, unique = self.write_source(root, label, "DESC-" + label)
            for value in ("collision", unique[0]):
                if value not in seen:
                    all_ids.append(value)
                    seen.add(value)
        catalog_roots = [("config", config_dir)] + [("opencode-" + label, directory / ".opencode")
                                                     for label, directory in (("far", far), ("near", near), ("project", project))]
        for label, base in catalog_roots:
            for plural in ("skill", "skills"):
                root = base / plural
                collision, unique = self.write_source(root, label + "-" + plural,
                                                      "DESC-" + label + "-" + plural)
                for value in ("collision", unique[0]):
                    if value not in seen:
                        all_ids.append(value)
                        seen.add(value)

        with self.serve(profile, extra_env=extra_env) as session:
            data = self.skills(session, project)
            ids = [item["id"] for item in data]
            self.assertEqual(data[0]["path"], "skill://opencode/SKILL.md")
            self.assertEqual(data[0]["name"], "OpenCode")
            self.assertEqual(data[1]["path"], "skill://report/SKILL.md")
            self.assertEqual(data[1]["name"], "Report")
            self.assertEqual(ids, all_ids)
            self.assertEqual(len(ids), len(set(ids)))
            winner = next(item for item in data if item["id"] == "collision")
            self.assertEqual(winner["description"], "DESC-managed-skills")
            self.assertEqual(winner["name"], "Name-managed-skills")
            self.assertEqual(winner["path"], str(MANAGED_DIR / "skills" / "collision" / "SKILL.md"))
            self.assertEqual(winner["content"], "MANAGED\n")

    def test_skill_file_metadata_depth_and_exclusions(self):
        profile = self.profile("files")
        project = profile["project"]
        catalog = project / ".opencode" / "skills"
        example = self.write_skill(catalog, "example", "FROM_SOURCE", "BODY\n", name="Display", disable_model=True)
        no_name = self.write_skill(catalog, "no-name", None, "NO DESCRIPTION\n")
        depth_six_root = catalog
        for level in range(1, 7):
            depth_six_root = depth_six_root / ("a" + str(level))
        depth_six = self.write_skill(depth_six_root.parent, depth_six_root.name, "DEPTH6", "DEPTH6\n")
        depth_seven_root = catalog
        for level in range(1, 8):
            depth_seven_root = depth_seven_root / ("b" + str(level))
        depth_seven = self.write_skill(depth_seven_root.parent, depth_seven_root.name, "DEPTH7", "DEPTH7\n")
        stop = self.write_skill(catalog, "stop", "STOP", "STOP\n")
        self.write_skill(catalog / "stop", "child", "CHILD", "CHILD\n")
        root_files = []
        for filename in ("b.md", "a.md"):
            path = catalog / filename
            path.write_text("---\ndescription: " + filename + "\n---\n" + filename.upper() + "\n", encoding="utf-8")
            root_files.append(path.resolve())
        excluded_paths = [
            catalog / ".hidden" / "SKILL.md",
            catalog / "node_modules" / "ignored" / "SKILL.md",
            catalog / "venv" / "ignored" / "SKILL.md",
            catalog / "__pycache__" / "ignored" / "SKILL.md",
        ]
        for path in excluded_paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("---\ndescription: IGNORED\n---\nIGNORED\n", encoding="utf-8")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(profile["root"] / "config")}) as session:
            data = self.skills(session, project)
            items = {item["id"]: item for item in data}
            self.assertTrue({"opencode", "report", "example", "no-name", "stop", "a6", "a", "b"}.issubset(items))
            self.assertFalse({"child", "b7", ".hidden", "ignored"} & set(items))
            self.assertEqual(items["example"]["name"], "Display")
            self.assertEqual(items["example"]["description"], "FROM_SOURCE")
            self.assertEqual(items["example"]["content"], "BODY\n")
            self.assertIs(items["example"]["autoinvoke"], False)
            self.assertEqual(items["example"]["path"], str(example))
            self.assertEqual(items["no-name"]["name"], "no-name")
            self.assertEqual(items["no-name"]["content"], "NO DESCRIPTION\n")
            self.assertNotIn("description", items["no-name"])
            source_paths = {str(path) for path in [example, no_name, stop, depth_six, depth_seven, *root_files]}
            returned_paths = [item["path"] for item in data if item.get("path") in source_paths]
            self.assertEqual(returned_paths, sorted(source_paths - {str(depth_seven)}))

    def test_markdown_commands_and_yaml_descriptions(self):
        profile = self.profile("commands")
        project = profile["project"]
        command_files = {
            "alpha": project / ".opencode" / "command" / "alpha.md",
            "zeta": project / ".opencode" / "command" / "zeta.md",
            "nested/bar": project / ".opencode" / "commands" / "nested" / "bar.md",
            "zero": project / ".opencode" / "commands" / "zero.md",
        }
        for name, path in command_files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("---\ndescription: DESC-" + name + "\n---\nBODY\n", encoding="utf-8")
        with self.serve(profile) as session:
            data = self.get_catalog(session, project, "command")
            names = [item["name"] for item in data]
            self.assertEqual(names, ["init", "review", "goal", "alpha", "zeta", "nested/bar", "zero"])
            self.assertEqual([item.get("description") for item in data[:3]], [
                "guided AGENTS.md setup",
                "review changes [commit|branch|pr], defaults to uncommitted",
                "keep working until an objective is met [pause|resume|clear]",
            ])
            for item in data[3:]:
                self.assertEqual(item["description"], "DESC-" + item["name"])

    def test_document_skill_order_replacement_and_command_key_order(self):
        profile = self.profile("documents")
        tree = profile["root"] / "source-tree"
        far = tree
        near = far / "near"
        project = near / "project"
        project.mkdir(parents=True)
        profile["project"] = project

        config_dir = profile["root"] / "explicit-config"
        config_dir.mkdir()
        config_json = self.document_skill_root(profile["root"] / "document-skills", "config-json")
        config_jsonc = self.document_skill_root(profile["root"] / "document-skills", "config-jsonc")
        config_file = self.document_skill_root(profile["root"] / "document-skills", "config-file")
        config_content = self.document_skill_root(profile["root"] / "document-skills", "config-content")
        direct = {}
        catalogs = {}
        for label, directory in (("far", far), ("near", near), ("project", project)):
            for extension in ("json", "jsonc"):
                direct[label + "-" + extension] = self.document_skill_root(profile["root"] / "document-skills", "direct-" + label + "-" + extension)
                catalogs[label + "-" + extension] = self.document_skill_root(profile["root"] / "document-skills", "opencode-" + label + "-" + extension)
        managed_json = self.document_skill_root(profile["root"] / "document-skills", "managed-json")
        managed_jsonc = self.document_skill_root(profile["root"] / "document-skills", "managed-jsonc")

        self.write_skill_document(config_dir / "opencode.json", [config_json])
        self.write_skill_document(config_dir / "opencode.jsonc", [config_jsonc], jsonc=True)
        config_file_path = profile["root"] / "explicit-document.json"
        self.write_skill_document(config_file_path, [config_file])
        for label, directory in (("far", far), ("near", near), ("project", project)):
            self.write_skill_document(directory / "opencode.json", [direct[label + "-json"]])
            self.write_skill_document(directory / "opencode.jsonc", [direct[label + "-jsonc"]], jsonc=True)
            catalog = directory / ".opencode"
            self.write_skill_document(catalog / "opencode.json", [catalogs[label + "-json"]])
            self.write_skill_document(catalog / "opencode.jsonc", [catalogs[label + "-jsonc"]], jsonc=True)

        content = {
            "skills": [str(config_content)],
            "commands": {
                "z-doc": {"template": "Z_BODY", "description": "Z_DESC"},
                "a-doc": {"template": "A_BODY", "description": "A_DESC"},
            },
        }
        managed_docs = {
            "opencode.json": json.dumps({"skills": [str(managed_json)]}, ensure_ascii=False) + "\n",
            "opencode.jsonc": "{\n// managed JSONC fixture\n  \"skills\": [" + json.dumps(str(managed_jsonc)) + "]\n}\n",
        }
        labels = ["config-json", "config-jsonc", "config-file"]
        labels += ["direct-" + label + "-" + extension for label in ("far", "near", "project") for extension in ("json", "jsonc")]
        labels += ["opencode-" + label + "-" + extension for label in ("far", "near", "project") for extension in ("json", "jsonc")]
        labels += ["config-content", "managed-json", "managed-jsonc"]
        expected_ids = ["opencode", "report", "browser", "collision"] + ["z-" + label for label in labels]

        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(config_dir),
                                             "OPENCODE_CONFIG": str(config_file_path),
                                             "OPENCODE_CONFIG_CONTENT": json.dumps(content, ensure_ascii=False)},
                       managed_documents=managed_docs) as session:
            data = self.skills(session, project)
            self.assertEqual([item["id"] for item in data], expected_ids)
            self.assertEqual(len([item for item in data if item["id"] == "collision"]), 1)
            winner = next(item for item in data if item["id"] == "collision")
            self.assertEqual(winner["name"], "Name-managed-jsonc-collision")
            self.assertEqual(winner["description"], "DESC-managed-jsonc")
            self.assertEqual(winner["path"], str(managed_jsonc / "collision" / "SKILL.md"))
            commands = self.get_catalog(session, project, "command")
            self.assertEqual([item["name"] for item in commands], ["init", "review", "goal", "z-doc", "a-doc"])
            self.assertEqual([item.get("description") for item in commands[:3]], [
                "guided AGENTS.md setup",
                "review changes [commit|branch|pr], defaults to uncommitted",
                "keep working until an objective is met [pause|resume|clear]",
            ])
            self.assertEqual([item["description"] for item in commands[3:]], ["Z_DESC", "A_DESC"])
            self.assertTrue(all("template" not in item for item in commands))

    def test_native_json_commands_are_replaced_without_moving_ids(self):
        profile = self.profile("native-command-explicit")
        config_dir = profile["root"] / "global-config"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(json.dumps({
            "commands": {
                "collision": {"template": "GLOBAL", "description": "GLOBAL"},
                "after": {"template": "AFTER", "description": "AFTER"},
            },
        }), encoding="utf-8")
        explicit = profile["root"] / "explicit.json"
        explicit.write_text(json.dumps({"commands": {"collision": {"template": "EXPLICIT", "description": "EXPLICIT"}}}),
                            encoding="utf-8")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(config_dir), "OPENCODE_CONFIG": str(explicit)}) as session:
            commands = self.get_catalog(session, profile["project"], "command")
            self.assertEqual([item["name"] for item in commands], ["init", "review", "goal", "collision", "after"])
            self.assertEqual([item["description"] for item in commands[3:]], ["EXPLICIT", "AFTER"])
            self.assertTrue(all("template" not in item for item in commands))

        profile = self.profile("native-command-file")
        config_dir = profile["root"] / "global-config"
        config_dir.mkdir()
        (config_dir / "opencode.json").write_text(json.dumps({
            "commands": {
                "collision": {"template": "GLOBAL", "description": "GLOBAL"},
                "after": {"template": "AFTER", "description": "AFTER"},
            },
        }), encoding="utf-8")
        command_file = profile["project"] / ".opencode" / "commands" / "collision.md"
        command_file.parent.mkdir(parents=True)
        command_file.write_text("---\ndescription: FILE\n---\nFILE\n", encoding="utf-8")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(config_dir)}) as session:
            commands = self.get_catalog(session, profile["project"], "command")
            self.assertEqual([item["name"] for item in commands], ["init", "review", "goal", "collision", "after"])
            self.assertEqual([item["description"] for item in commands[3:]], ["FILE", "AFTER"])
            self.assertTrue(all("template" not in item for item in commands))

    def test_document_skill_paths_remote_cache_and_repeat_source(self):
        profile = self.profile("skill-paths")
        project = profile["project"]
        team = self.write_skill(profile["project"], "team-skills/collision", "RELATIVE", "RELATIVE\n", name="Relative")
        shared = self.write_skill(profile["home"], "shared-skills/collision", "HOME", "HOME\n", name="Home")
        absolute_root = profile["root"] / "company-skills"
        absolute = self.write_skill(absolute_root, "collision", "ABSOLUTE", "ABSOLUTE\n", name="Absolute")
        remote_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SkillUrlHandler)
        remote_server.daemon_threads = True
        remote_thread = threading.Thread(target=remote_server.serve_forever, daemon=True)
        remote_thread.start()
        self.model_servers.append((remote_server, remote_thread))
        SkillUrlHandler.requests_seen = []
        remote_url = "http://127.0.0.1:" + str(remote_server.server_address[1]) + "/catalog/"
        content = {"skills": ["./team-skills", "~/shared-skills", str(absolute_root), remote_url, "./team-skills"]}
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_CONTENT": json.dumps(content, ensure_ascii=False)}) as session:
            deadline = time.monotonic() + 10
            data = []
            expected_ids = ["opencode", "report", "browser", "collision", "url-one"]
            while time.monotonic() < deadline:
                remaining = deadline - time.monotonic()
                data = self.get_catalog(session, project, "skill", timeout=max(0.1, remaining))
                if [item["id"] for item in data] == expected_ids:
                    break
                time.sleep(min(0.1, max(0, deadline - time.monotonic())))
            self.assertEqual([item["id"] for item in data], expected_ids,
                             "full expected skill catalog including url-one was not ready within 10 seconds")
            release = next(item for item in data if item["id"] == "collision")
            self.assertEqual(release["name"], "Absolute")
            self.assertEqual(release["description"], "ABSOLUTE")
            self.assertEqual(release["path"], str(absolute))
            remote = next(item for item in data if item["id"] == "url-one")
            self.assertEqual(remote["name"], "URL Display")
            self.assertEqual(remote["description"], "URL_DESC")
            self.assertEqual(remote["content"], "URL_BODY\n")
            self.assertTrue(Path(remote["path"]).is_absolute())
            self.assertTrue(Path(remote["path"]).exists())
            self.assertEqual({"/catalog/index.json", "/catalog/url-one/SKILL.md"}, set(SkillUrlHandler.requests_seen))

    def test_builtin_browser_can_be_disabled(self):
        profile = self.profile("browser-disabled")
        config = profile["root"] / "explicit.json"
        config.write_text(json.dumps({"plugins": ["-opencode.browser"]}), encoding="utf-8")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG": str(config)},
                        include_managed_skills=False) as session:
            data = self.get_catalog(session, profile["project"], "skill")
            ids = [item.get("id") for item in data]
            self.assertEqual(ids, ["opencode", "report"], "disabled browser altered remaining clean catalog")
            self.assertNotIn("browser", ids)

    def test_user_browser_replaces_builtin(self):
        profile = self.profile("browser-replacement")
        config_dir = profile["root"] / "config"
        path = self.write_skill(config_dir, "skills/browser", "Browser replacement fixture",
                                "USER_BROWSER\n", name="User browser")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(config_dir)},
                        include_managed_skills=False) as session:
            data = self.skills(session, profile["project"])
            ids = [item.get("id") for item in data]
            self.assertEqual(ids, ["opencode", "report", "browser"],
                             "user browser replacement changed catalog order or multiplicity")
            browser = [item for item in data if item.get("id") == "browser"]
            self.assertEqual(len(browser), 1)
            self.assertEqual(browser[0].get("name"), "User browser")
            self.assertEqual(browser[0].get("description"), "Browser replacement fixture")
            self.assertEqual(browser[0].get("path"), str(path))
            self.assertEqual(browser[0].get("content"), "USER_BROWSER\n")

    def test_config_directory_fallbacks(self):
        profile = self.profile("xdg-fallback")
        xdg_root = profile["xdg"] / "opencode" / "skill"
        home_root = profile["home"] / ".config" / "opencode" / "skill"
        self.write_skill(xdg_root, "xdg-choice", "XDG", "XDG\n")
        self.write_skill(home_root, "home-decoy", "HOME", "HOME\n")
        with self.serve(profile) as session:
            ids = {item["id"] for item in self.skills(session, profile["project"])}
            self.assertIn("xdg-choice", ids)
            self.assertNotIn("home-decoy", ids)

        profile = self.profile("home-fallback", xdg=False)
        home_root = profile["home"] / ".config" / "opencode" / "skill"
        self.write_skill(home_root, "home-choice", "HOME", "HOME\n")
        with self.serve(profile, unset_env=("XDG_CONFIG_HOME",)) as session:
            ids = {item["id"] for item in self.skills(session, profile["project"])}
            self.assertIn("home-choice", ids)

        profile = self.profile("explicit-config")
        explicit_root = profile["root"] / "explicit-config" / "skill"
        xdg_root = profile["xdg"] / "opencode" / "skill"
        self.write_skill(explicit_root, "explicit-choice", "EXPLICIT", "EXPLICIT\n")
        self.write_skill(xdg_root, "xdg-decoy", "XDG", "XDG\n")
        with self.serve(profile, extra_env={"OPENCODE_CONFIG_DIR": str(explicit_root.parent)}) as session:
            ids = {item["id"] for item in self.skills(session, profile["project"])}
            self.assertIn("explicit-choice", ids)
            self.assertNotIn("xdg-decoy", ids)

    def test_disable_options_keep_other_source_classes(self):
        cases = (
            ("claude-main", {"OPENCODE_DISABLE_CLAUDE_CODE": "1"}, True, False),
            ("claude-skills", {"OPENCODE_DISABLE_CLAUDE_CODE_SKILLS": "1"}, True, False),
            ("claude-prompt", {"OPENCODE_DISABLE_CLAUDE_CODE_PROMPT": "1"}, False, False),
            ("project-primary-zero-fallback-one", {"OPENCODE_CONFIG_PROJECT_DISABLE": "0", "OPENCODE_DISABLE_PROJECT_CONFIG": "1"}, False, False),
            ("project-primary-one-fallback-zero", {"OPENCODE_CONFIG_PROJECT_DISABLE": "1", "OPENCODE_DISABLE_PROJECT_CONFIG": "0"}, False, True),
            ("project-primary-true-fallback-zero", {"OPENCODE_CONFIG_PROJECT_DISABLE": "TrUe", "OPENCODE_DISABLE_PROJECT_CONFIG": "0"}, False, True),
            ("project-default", {}, False, False),
            ("project-primary-one-alone", {"OPENCODE_CONFIG_PROJECT_DISABLE": "1"}, False, True),
            ("project-fallback-one-alone", {"OPENCODE_DISABLE_PROJECT_CONFIG": "1"}, False, True),
            ("project-fallback-true", {"OPENCODE_DISABLE_PROJECT_CONFIG": "TRUE"}, False, True),
        )
        for profile_name, option_env, disable_claude, disable_project in cases:
            profile = self.profile("option-" + profile_name)
            self.write_skill(profile["home"] / ".claude" / "skills", "claude-option", "CLAUDE", "CLAUDE\n")
            self.write_skill(profile["home"] / ".agents" / "skills", "agent-option", "AGENT", "AGENT\n")
            config_dir = profile["root"] / "global-config"
            self.write_skill(config_dir / "skill", "global-option", "GLOBAL", "GLOBAL\n")
            self.write_skill(profile["project"] / ".opencode" / "skills", "project-option", "PROJECT", "PROJECT\n")
            extra_env = {"OPENCODE_CONFIG_DIR": str(config_dir), **option_env}
            with self.subTest(profile=profile_name), self.serve(profile, extra_env=extra_env) as session:
                ids = {item["id"] for item in self.skills(session, profile["project"])}
                self.assertEqual("claude-option" in ids, not disable_claude)
                self.assertIn("agent-option", ids)
                self.assertIn("global-option", ids)
                self.assertEqual("project-option" in ids, not disable_project)


if __name__ == "__main__":
    unittest.main()
