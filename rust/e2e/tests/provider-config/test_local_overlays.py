"""Black-box coverage for the public local configuration overlay contract."""

import base64
import json
import os
from contextlib import contextmanager
import selectors
import subprocess
import tempfile
import time
import unittest
import urllib.parse
import urllib.request
from pathlib import Path


class LocalOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="provider-config-")
        cls.addClassCleanup(cls.cleanup)
        cls.root = Path(cls.temp.name)
        cls.token = "A" * 32
        cls.processes = []
        cls.snapshots = {}
        missing = [key for key in ("OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST") if not os.environ.get(key)]
        if missing:
            raise RuntimeError("missing test operation variables: " + ", ".join(missing))

        cls.full = cls.profile("full", 8)
        cls.full_process, cls.full_url = cls.start(cls.full)

    @classmethod
    def cleanup(cls):
        try:
            for process in getattr(cls, "processes", []):
                cls.stop(process)
            for path, content in getattr(cls, "snapshots", {}).items():
                if not path.exists() or path.read_bytes() != content:
                    raise AssertionError("configuration file changed or disappeared: " + str(path))
        finally:
            for process in getattr(cls, "processes", []):
                if process.stdout:
                    process.stdout.close()
            temp = getattr(cls, "temp", None)
            if temp:
                temp.cleanup()

    @classmethod
    def profile(cls, label, last_source):
        root = cls.root / label
        project = root / "workspace" / "parent" / "project"
        project.mkdir(parents=True)
        config_dir = root / "global-config"
        config_dir.mkdir()
        paths = [
            config_dir / "opencode.json",
            root / "explicit.json",
            project.parent.parent / "opencode.json",
            project.parent.parent / "opencode.jsonc",
            project / "opencode.json",
            project / "opencode.jsonc",
            project.parent / ".opencode" / "opencode.json",
            project / ".opencode" / "opencode.json",
        ]
        for index, path in enumerate(paths):
            if index > last_source:
                continue
            if path.suffix == ".jsonc":
                serialized = json.dumps(cls.document(index))
                if index == 3:
                    serialized = serialized.replace('"custom": [1]', '"custom": [1,]')
                if index == 5:
                    serialized = serialized.replace('"custom": {"key": 1}', '"custom": {"key":1,}')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{/* JSONC source comment */" + serialized[1:-1] + ",}", encoding="utf-8")
            else:
                cls.write_json(path, cls.document(index))
        if last_source == 8:
            truncated = project.parent.parent / ".opencode" / "opencode.jsonc"
            truncated.parent.mkdir(parents=True, exist_ok=True)
            truncated.write_text('{ "providers": ', encoding="utf-8")
            parent_bad = project.parent / ".opencode" / "opencode.jsonc"
            parent_bad.parent.mkdir(parents=True, exist_ok=True)
            parent_bad.write_text('{"providers":{"fixture":{"settings":{"custom":[,],"arrayPoison":true}}}}', encoding="utf-8")
            project_bad = project / ".opencode" / "opencode.jsonc"
            project_bad.write_text('{"providers":{"fixture":{"settings":{"custom":{,},"objectPoison":true}}}}', encoding="utf-8")

        env = os.environ.copy()
        env["OPENCODE_CONFIG_DIR"] = str(config_dir)
        env["OPENCODE_RUST_HTTP_TOKEN"] = cls.token
        if last_source >= 1:
            env["OPENCODE_CONFIG"] = str(paths[1])
        else:
            env.pop("OPENCODE_CONFIG", None)
        if last_source == 8:
            env["OPENCODE_CONFIG_CONTENT"] = json.dumps({"providers": {"fixture": cls.document(8)["providers"]["fixture"]}})
        else:
            env.pop("OPENCODE_CONFIG_CONTENT", None)

        data_file = root / "db.sqlite"
        for path in root.rglob("*"):
            if path.is_file() and path != data_file:
                cls.snapshots[path] = path.read_bytes()
        return {"root": root, "project": project, "config_dir": config_dir, "data": data_file, "env": env, "paths": paths, "last": last_source}

    @staticmethod
    def document(index):
        package = "@opencode/ai/providers/openai/responses" if index % 2 == 0 else "@opencode/ai/providers/openai/chat"
        provider_headers = {
            "X-Source" if index == 0 else "x-source": str(index),
            "X-Only-" + str(index): str(index),
            "X-Model-Source": "provider-" + str(index),
        }
        model_headers = {"x-model-source": str(index), "X-Model-Only-" + str(index): str(index)}
        if index == 0:
            provider = {
                "name": "Source-0", "package": package,
                "settings": {"nested": {"a": 1, "b": 1}, "items": [1], "object": {"old": True}, "custom": [1]},
                "body": {"nested": {"a": 1, "b": 1}}, "headers": provider_headers,
                "models": {"alias": {"modelID": "wire-model", "limit": {"context": 4096}, "headers": model_headers}},
            }
        else:
            provider = {
                "name": "Source-" + str(index), "package": package,
                "settings": {"nested": {"b": 2}, "items": [], "object": {}, "flag": False, "count": 0, "nullable": None},
                "body": {"nested": {"b": 2}}, "headers": provider_headers,
                "models": {"alias": {
                    "settings": {"nested": {"b": 3}}, "body": {"nested": {"b": 3}}, "headers": model_headers,
                }},
            }
        providers = {"fixture": provider}
        if index == 0 or index == 3:
            provider["settings"]["custom"] = [1]
        if index == 1:
            provider["settings"]["custom"] = {"key": 1}
            providers["other"] = {"name": "Other", "package": "@opencode/ai/providers/openai/chat", "settings": {}}
        if index == 5:
            provider["settings"]["custom"] = {"key": 1}
        return {"providers": providers}

    @staticmethod
    def write_json(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    @classmethod
    def custom_profile(cls, label, document, inline=None, explicit=None):
        root = cls.root / label
        project = root / "workspace" / "project"
        project.mkdir(parents=True)
        config_dir = root / "global-config"
        config_dir.mkdir()
        config_path = config_dir / "opencode.json"
        cls.write_json(config_path, document)
        env = os.environ.copy()
        env["OPENCODE_CONFIG_DIR"] = str(config_dir)
        env["OPENCODE_RUST_HTTP_TOKEN"] = cls.token
        if explicit is None:
            env.pop("OPENCODE_CONFIG", None)
        else:
            explicit_path = root / "explicit.json"
            cls.write_json(explicit_path, explicit)
            env["OPENCODE_CONFIG"] = str(explicit_path)
            cls.snapshots[explicit_path] = explicit_path.read_bytes()
        if inline is None:
            env.pop("OPENCODE_CONFIG_CONTENT", None)
        else:
            env["OPENCODE_CONFIG_CONTENT"] = json.dumps(inline)
        cls.snapshots[config_path] = config_path.read_bytes()
        return {"root": root, "project": project, "config_dir": config_dir, "data": root / "db.sqlite", "env": env, "config_path": config_path}

    @classmethod
    def start(cls, profile):
        env = profile["env"]
        process = subprocess.Popen(
            [
                env["OPENCODE_RUST_BIN"], "serve",
                "--db", str(profile["data"]), "--directory", str(profile["project"]),
                "--base-url", "http://127.0.0.1", "--model", "fixture",
                "--bun", env["OPENCODE_BUN"], "--host", env["OPENCODE_BRIDGE_HOST"],
                "--port", "0", "--tool-policy", "none", "--timeout-ms", "15000",
                "--max-steps", "1", "--tui-compat", "on",
            ], cwd=profile["root"], env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        cls.processes.append(process)
        try:
            deadline = time.monotonic() + 30
            pending = b""
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("service exited before ready")
                    if not selector.select(timeout=min(0.25, deadline - time.monotonic())):
                        continue
                    pending += os.read(process.stdout.fileno(), 4096)
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        try:
                            event = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if event.get("event") == "ready" and event.get("url"):
                            url = event["url"].rstrip("/")
                            if urllib.parse.urlparse(url).hostname not in ("127.0.0.1", "localhost", "::1"):
                                raise RuntimeError("service ready URL is not loopback")
                            return process, url
            raise RuntimeError("service did not emit a ready event within 30 seconds")
        except BaseException:
            cls.stop(process)
            if process.stdout:
                process.stdout.close()
            raise

    @staticmethod
    def stop(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def get(self, url, path):
        credential = base64.b64encode(("opencode:" + self.token).encode("utf-8")).decode("ascii")
        request = urllib.request.Request(url + path, headers={"Authorization": "Basic " + credential})
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read())

    @contextmanager
    def running(self, profile):
        process, url = self.start(profile)
        try:
            yield url
        finally:
            self.stop(process)
            if process.stdout:
                process.stdout.close()

    def assert_overlay(self, profile, url, last):
        provider_result = self.get(url, "/api/provider/fixture")
        model_result = self.get(url, "/api/model")
        self.assertEqual(provider_result["location"]["directory"], str(profile["project"]))
        self.assertEqual(model_result["location"]["directory"], str(profile["project"]))
        provider = provider_result["data"]
        self.assertEqual(provider["name"], "Source-" + str(last))
        self.assertEqual(provider["package"], self.document(last)["providers"]["fixture"]["package"])
        self.assertEqual(provider["activation"], "enabled")
        self.assertEqual(provider["settings"], {
            "nested": {"a": 1, "b": 1 if last == 0 else 2},
            "items": [1] if last == 0 else [],
            "object": {"old": True},
            "custom": [1] if last in (0, 3, 4) else {"key": 1},
            **({} if last == 0 else {"flag": False, "count": 0, "nullable": None}),
        })
        self.assertEqual(provider["body"], {"nested": {"a": 1, "b": 1 if last == 0 else 2}})
        provider_headers = {
            "x-source": str(last),
            **{"X-Only-" + str(i): str(i) for i in range(last + 1)},
            "X-Model-Source": "provider-" + str(last),
        }
        if last == 0:
            provider_headers = {"X-Source": "0", "X-Only-0": "0", "X-Model-Source": "provider-0"}
        self.assertEqual(provider["headers"], provider_headers)

        models = model_result["data"]
        alias = next(model for model in models if model["id"] == "alias")
        expected_b = 1 if last == 0 else 3
        expected_package = provider["package"]
        self.assertEqual(alias["id"], "alias")
        self.assertEqual(alias["providerID"], "fixture")
        self.assertEqual(alias["modelID"], "wire-model")
        self.assertEqual(alias["name"], "alias")
        self.assertEqual(alias["package"], expected_package)
        self.assertEqual(alias["enabled"], True)
        self.assertEqual(alias["status"], "active")
        self.assertEqual(alias["variants"], [])
        self.assertEqual(alias["time"], {"released": 0})
        self.assertEqual(alias["cost"], [])
        self.assertEqual(alias["limit"], {"context": 4096, "output": 32000})
        self.assertEqual(alias["capabilities"], {"tools": True, "input": ["text", "image"], "output": ["text"]})
        self.assertEqual(alias["settings"], {**provider["settings"], "nested": {"a": 1, "b": expected_b}})
        self.assertEqual(alias["body"], {"nested": {"a": 1, "b": expected_b}})
        model_headers = {key: value for key, value in provider_headers.items() if key.lower() != "x-model-source"}
        model_headers.update({"x-model-source": str(last), **{"X-Model-Only-" + str(i): str(i) for i in range(last + 1)}})
        self.assertEqual(alias["headers"], model_headers)
        return provider_result, model_result

    def test_priority_chain_and_public_overlay_results(self):
        config = self.get(self.full_url, "/api/config")
        docs = [item for item in config if item.get("type") == "document"]
        expected_paths = [
            self.full["paths"][0], self.full["paths"][1], self.full["paths"][2], self.full["paths"][3],
            self.full["paths"][4], self.full["paths"][5], self.full["paths"][6], self.full["paths"][7],
        ]
        self.assertEqual([item.get("path") for item in docs if item.get("path")], [str(path) for path in expected_paths])
        self.assertTrue(all(isinstance(item.get("info"), dict) for item in docs))
        docs_by_path = {item.get("path"): item for item in docs if item.get("path")}
        self.assertEqual(set(docs_by_path), {str(path) for path in expected_paths})
        repeated_docs = self.get(self.full_url, "/api/config")
        repeated_by_path = {item.get("path"): item for item in repeated_docs if item.get("type") == "document" and item.get("path")}
        for path in expected_paths:
            item = docs_by_path[str(path)]
            info_fixture = item["info"]["providers"]["fixture"]
            source_index = expected_paths.index(path)
            source_fixture = self.document(source_index)["providers"]["fixture"]
            for key, value in source_fixture.items():
                self.assertEqual(info_fixture[key], value)
            self.assertEqual(item["info"], repeated_by_path[str(path)]["info"])
        self.assertEqual(len([item for item in docs if "path" not in item]), 1)
        inline_info = next(item["info"] for item in docs if "path" not in item)
        inline_fixture = inline_info["providers"]["fixture"]
        inline_source = self.document(8)["providers"]["fixture"]
        for key, value in inline_source.items():
            self.assertEqual(inline_fixture[key], value)
        repeated_inline = next(item["info"] for item in repeated_docs if item.get("type") == "document" and "path" not in item)
        self.assertEqual(inline_info, repeated_inline)
        invalid_paths = [
            self.full["project"].parent.parent / ".opencode" / "opencode.jsonc",
            self.full["project"].parent / ".opencode" / "opencode.jsonc",
            self.full["project"] / ".opencode" / "opencode.jsonc",
        ]
        for path in invalid_paths:
            self.assertNotIn(str(path), [item.get("path") for item in docs])
        sequence = [(item.get("type"), item.get("path")) for item in config if item.get("type") in ("document", "directory")]
        expected = [
            ("document", str(expected_paths[0])), ("directory", str(self.full["config_dir"])),
            ("document", str(expected_paths[1])), ("document", str(expected_paths[2])),
            ("document", str(expected_paths[3])), ("document", str(expected_paths[4])),
            ("document", str(expected_paths[5])),
            ("directory", str(self.full["project"].parent.parent / ".opencode")),
            ("document", str(expected_paths[6])),
            ("directory", str(self.full["project"].parent / ".opencode")),
            ("document", str(expected_paths[7])), ("directory", str(self.full["project"] / ".opencode")),
            ("document", None),
        ]
        self.assertEqual(sequence[:len(expected)], expected)
        self.assertTrue(all(Path(item["path"]).is_absolute() for item in config if item.get("type") == "directory"))
        provider_after_invalid_jsonc = self.get(self.full_url, "/api/provider/fixture")["data"]
        self.assertEqual(provider_after_invalid_jsonc["settings"]["custom"], {"key": 1})
        self.assertNotIn("arrayPoison", provider_after_invalid_jsonc["settings"])
        self.assertNotIn("objectPoison", provider_after_invalid_jsonc["settings"])

        provider_list = self.get(self.full_url, "/api/provider")
        self.assertIsInstance(provider_list.get("location"), dict)
        self.assertIsInstance(provider_list.get("data"), list)
        self.assertIn("other", [item.get("id") for item in provider_list["data"]])
        first = self.assert_overlay(self.full, self.full_url, 8)
        self.assertEqual(self.assert_overlay(self.full, self.full_url, 8), first)

        # Each successively longer source chain is a separate process/config snapshot.
        for last in range(8):
            profile = self.profile("prefix-" + str(last), last)
            with self.running(profile) as url:
                self.assert_overlay(profile, url, last)

    def test_settings_filtering_for_provider_and_model(self):
        provider_settings = {
            "timeout": 100, "headerTimeout": False, "chunkTimeout": 200, "transport": "http",
            "tls": {"cert": "fixture-cert", "key": "fixture-key", "passphrase": "fixture-pass"},
            "compaction": {"type": "summary"}, "cache": {"ttl": "5m"}, "encoding": "gzip", "custom": {"a": 1},
        }
        model_settings = {
            "timeout": 200, "headerTimeout": 100, "chunkTimeout": False, "transport": "websocket",
            "tls": {"cert": "model-cert", "key": "model-key"}, "encoding": "none", "custom": {"b": 2},
        }
        document = {"providers": {"fixture": {
            "name": "Fixture", "package": "@opencode/ai/providers/openai/chat", "settings": provider_settings,
            "models": {"alias": {"modelID": "wire-model", "settings": model_settings}},
        }}}
        profile = self.custom_profile("settings-filter", document)
        with self.running(profile) as url:
            provider = self.get(url, "/api/provider/fixture")["data"]
            model = next(item for item in self.get(url, "/api/model")["data"] if item.get("id") == "alias")
            for key, value in provider_settings.items():
                self.assertEqual(provider["settings"][key], value)
            self.assertEqual(model["settings"], {
                "compaction": {"type": "summary"}, "cache": {"ttl": "5m"},
                "encoding": "none", "custom": {"a": 1, "b": 2},
            })
            for key in ("timeout", "headerTimeout", "chunkTimeout", "transport", "tls"):
                self.assertNotIn(key, model["settings"])

    def test_provider_and_model_base_urls(self):
        document = {"providers": {"fixture": {
            "name": "Fixture", "package": "@opencode/ai/providers/openai/chat",
            "settings": {"baseURL": "http://127.0.0.1:19001/v1"},
            "models": {"inherited": {}, "explicit": {"settings": {"baseURL": "http://127.0.0.1:19002/v1"}}},
        }}}
        profile = self.custom_profile("base-url", document)
        with self.running(profile) as url:
            provider = self.get(url, "/api/provider/fixture")["data"]
            models = {item.get("id"): item for item in self.get(url, "/api/model")["data"]}
            self.assertEqual(provider["settings"]["baseURL"], "http://127.0.0.1:19001/v1")
            self.assertEqual(models["inherited"]["settings"]["baseURL"], "http://127.0.0.1:19001/v1")
            self.assertEqual(models["explicit"]["settings"]["baseURL"], "http://127.0.0.1:19002/v1")

    def test_canonical_provider_alias_with_and_without_models(self):
        early = {"providers": {"source": {
            "name": "Source", "package": "@opencode/ai/providers/openai/chat",
            "settings": {"custom": "early"}, "models": {"base": {}},
        }}}
        late = {"providers": {"source": {"settings": {"custom": "late"}}}}
        for with_model in (False, True):
            alias = {"canonical": "source", "name": "Alias"}
            if with_model:
                alias["models"] = {"base": {}}
            explicit = {"providers": {"alias": alias}}
            profile = self.custom_profile(
                "alias-model" if with_model else "alias-no-model", early, inline=late, explicit=explicit,
            )
            with self.running(profile) as url:
                source = self.get(url, "/api/provider/source")["data"]
                provider = self.get(url, "/api/provider/alias")["data"]
                self.assertEqual(source["settings"]["custom"], "late")
                self.assertEqual(provider["canonical"], "source")
                self.assertEqual(provider["name"], "Alias")
                self.assertEqual(provider["package"], "@opencode/ai/providers/openai/chat")
                self.assertEqual(provider["settings"]["custom"], "early")
                models = self.get(url, "/api/model")["data"]
                alias_models = [item for item in models if item.get("providerID") == "alias"]
                if with_model:
                    base = next(item for item in alias_models if item.get("id") == "base")
                    self.assertEqual(base["providerID"], "alias")
                    self.assertEqual(base["settings"]["custom"], "early")
                else:
                    self.assertEqual(alias_models, [])

    def test_package_normalization_and_legacy_settings_fields(self):
        cases = {
            "preserved": ("@opencode/ai/providers/openai/chat", "@opencode/ai/providers/openai/chat"),
            "legacy-scope": ("@opencode-ai/ai/providers/openai/chat", "@opencode/ai/providers/openai/chat"),
            "sdk": ("@ai-sdk/openai", "@opencode/ai/providers/openai"),
            "sdk-scheme": ("aisdk:@ai-sdk/openai", "@opencode/ai/providers/openai"),
        }
        for label, (source_package, normalized_package) in cases.items():
            fixture = {
                "name": "Fixture", "package": source_package,
                "settings": {
                    "custom": 7,
                    "headers": {"X-Legacy": "yes", "X-Shared": "legacy"},
                    "extraBody": {"nested": {"a": 1, "b": 1}},
                },
                "headers": {"x-shared": "explicit"},
                "body": {"nested": {"b": 2}},
                "models": {"alias": {}},
            }
            profile = self.custom_profile("package-" + label, {"providers": {"fixture": fixture}})
            with self.running(profile) as url:
                configs = self.get(url, "/api/config")
                config_doc = next(item for item in configs if item.get("type") == "document" and item.get("path") == str(profile["config_path"]))
                stored_fixture = config_doc["info"]["providers"]["fixture"]
                self.assertEqual(stored_fixture["package"], source_package)
                self.assertEqual(stored_fixture["settings"]["headers"], fixture["settings"]["headers"])
                self.assertEqual(stored_fixture["settings"]["extraBody"], fixture["settings"]["extraBody"])

                provider = self.get(url, "/api/provider/fixture")["data"]
                model = next(item for item in self.get(url, "/api/model")["data"] if item.get("id") == "alias")
                for result in (provider, model):
                    self.assertEqual(result["package"], normalized_package)
                    self.assertEqual(result["settings"]["custom"], 7)
                    self.assertNotIn("headers", result["settings"])
                    self.assertNotIn("extraBody", result["settings"])
                    self.assertEqual(result["headers"], {"X-Legacy": "yes", "x-shared": "explicit"})
                    self.assertEqual(result["body"], {"nested": {"a": 1, "b": 2}})
                self.assertEqual(self.get(url, "/api/provider/fixture")["data"], provider)
                self.assertEqual(next(item for item in self.get(url, "/api/model")["data"] if item.get("id") == "alias"), model)

    def test_model_header_and_body_overlay_precedence(self):
        fixture = {
            "package": "@opencode/ai/providers/openai/chat",
            "headers": {"X-Shared": "provider", "X-Provider": "yes"},
            "body": {"nested": {"provider": 1, "shared": "provider"}},
            "models": {
                "alias": {
                    "settings": {
                        "headers": {"X-Shared": "mapped", "X-Mapped": "yes"},
                        "extraBody": {"nested": {"mapped": 1, "shared": "mapped"}},
                    },
                    "headers": {"x-shared": "explicit"},
                    "body": {"nested": {"explicit": 1, "shared": "explicit"}},
                },
                "inherited": {
                    "settings": {
                        "headers": {"X-Shared": "mapped", "X-Mapped": "yes"},
                        "extraBody": {"nested": {"mapped": 1, "shared": "mapped"}},
                    },
                },
            },
        }
        profile = self.custom_profile("model-options", {"providers": {"fixture": fixture}})
        with self.running(profile) as url:
            config = self.get(url, "/api/config")
            info_fixture = next(item["info"]["providers"]["fixture"] for item in config if item.get("type") == "document")
            self.assertEqual(info_fixture, fixture)

            provider = self.get(url, "/api/provider/fixture")["data"]
            self.assertEqual(provider["headers"], fixture["headers"])
            self.assertEqual(provider["body"], fixture["body"])
            models = {item.get("id"): item for item in self.get(url, "/api/model")["data"]}
            alias = models["alias"]
            self.assertEqual(alias["headers"], {"X-Provider": "yes", "X-Mapped": "yes", "x-shared": "explicit"})
            self.assertEqual(alias["body"], {"nested": {"provider": 1, "mapped": 1, "explicit": 1, "shared": "explicit"}})
            inherited = models["inherited"]
            self.assertEqual(inherited["headers"], {"X-Provider": "yes", "X-Mapped": "yes", "X-Shared": "mapped"})
            self.assertEqual(inherited["body"], {"nested": {"provider": 1, "mapped": 1, "shared": "mapped"}})
            for model in (alias, inherited):
                self.assertNotIn("headers", model["settings"])
                self.assertNotIn("extraBody", model["settings"])


if __name__ == "__main__":
    unittest.main()
