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

    def public_records(self, url):
        provider_result = self.get(url, "/api/provider")
        model_result = self.get(url, "/api/model")
        self.assertIsInstance(provider_result.get("data"), list)
        self.assertIsInstance(model_result.get("data"), list)
        providers = {item["id"]: item for item in provider_result["data"]}
        models = {(item["providerID"], item["id"]): item for item in model_result["data"]}
        return providers, models

    def config_providers(self, url):
        documents = [item for item in self.get(url, "/api/config") if item.get("type") == "document"]
        return [item["info"]["providers"] for item in documents]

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
        if expected_package == "@opencode/ai/providers/openai/responses":
            expected_variants = [{"id": effort, "settings": {
                "reasoningEffort": effort, "reasoningSummary": "auto",
                "include": ["reasoning.encrypted_content"],
            }} for effort in ("none", "minimal", "low", "medium", "high", "xhigh")]
        else:
            expected_variants = [{"id": effort, "settings": {"reasoningEffort": effort}}
                                 for effort in ("low", "medium", "high")]
        self.assertEqual(alias["variants"], expected_variants)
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

    def test_sdk_package_names_for_ordinary_provider_ids(self):
        sdk = [(name, name) for name in (
            "amazon-bedrock", "anthropic", "cerebras", "cohere", "deepinfra", "google", "google-vertex",
            "groq", "mistral", "openai", "openai-compatible", "togetherai", "xai",
        )]
        sdk.extend([
            ("alibaba", "alibaba/chat"), ("azure", "azure/responses"),
            ("google-vertex/anthropic", "google-vertex/messages"), ("gateway", "vercel-ai-gateway"),
        ])
        packages = []
        for name, target in sdk:
            raw = "@ai-sdk/" + name
            packages.extend([(raw, "@opencode/ai/providers/" + target), ("aisdk:" + raw, "@opencode/ai/providers/" + target)])
        external = [
            ("@openrouter/ai-sdk-provider", "@opencode/ai/providers/openrouter"),
            ("ai-gateway-provider", "@opencode/ai/providers/cloudflare-ai-gateway"),
            ("venice-ai-sdk-provider", "@opencode/ai/providers/venice"),
        ]
        packages.extend(external)
        packages.extend(("aisdk:" + package, target) for package, target in external)
        providers = {}
        expected = {}
        source = {}
        for index, (package, target) in enumerate(packages):
            provider_id = "sdk-" + str(index)
            model_id = "model-" + str(index)
            source[provider_id] = package
            expected[provider_id] = target
            providers[provider_id] = {
                "name": provider_id, "package": package, "settings": {"custom": provider_id},
                "models": {model_id: {"name": model_id, "modelID": "wire-" + provider_id}},
            }
        profile = self.custom_profile("sdk-packages", {"providers": providers})
        with self.running(profile) as url:
            docs = self.config_providers(url)[0]
            actual_providers, actual_models = self.public_records(url)
            for provider_id, input_package in source.items():
                self.assertEqual(docs[provider_id], providers[provider_id])
                self.assertEqual(docs[provider_id]["package"], input_package)
                self.assertEqual(actual_providers[provider_id]["package"], expected[provider_id])
                model_id = "model-" + provider_id.removeprefix("sdk-")
                model = actual_models[(provider_id, model_id)]
                self.assertEqual(model["package"], expected[provider_id])

    def test_provider_id_package_mapping_rules(self):
        triads = {
            **{name: "alibaba" for name in ("alibaba", "alibaba-cn", "alibaba-coding-plan", "alibaba-coding-plan-cn", "alibaba-token-plan", "alibaba-token-plan-cn")},
            **{name: "moonshot" for name in ("kimi-for-coding", "moonshotai", "moonshotai-cn")},
            "meta": "meta",
            **{name: "minimax" for name in ("minimax", "minimax-cn", "minimax-coding-plan", "minimax-cn-coding-plan")},
            "zai-coding-plan": "zai-coding-plan", "zhipuai-coding-plan": "zai-coding-plan",
        }
        providers = {}
        expected = {}

        def add(provider_id, package, output, models=None, settings=None):
            providers[provider_id] = {
                "name": provider_id, "package": package, "models": models or {"default": {"name": "default", "modelID": "wire-" + provider_id}},
                **({"settings": settings} if settings is not None else {}),
            }
            expected[provider_id] = output

        for provider_id, target in triads.items():
            models = {}
            for model_name, package, suffix in (
                ("chat", "@ai-sdk/openai-compatible", "chat"),
                ("messages", "@ai-sdk/anthropic", "messages"),
                ("responses", "@ai-sdk/openai", "responses"),
            ):
                models[model_name] = {"name": model_name, "modelID": "wire-" + model_name, "package": package}
                expected[(provider_id, model_name)] = "@opencode/ai/providers/" + target + "/" + suffix
            add(provider_id, "@ai-sdk/openai-compatible", "@opencode/ai/providers/" + target + "/chat", models)

        simple = {
            "baseten": "baseten", "cohere": "cohere/chat", "cloudflare-workers-ai": "cloudflare-workers-ai",
            "deepseek": "deepseek", "digitalocean": "digitalocean", "fireworks-ai": "fireworks",
            "google-vertex": "google-vertex/chat", "zai": "zai/chat", "zhipuai": "zai/chat",
        }
        for provider_id, target in simple.items():
            models = {"default": {"name": "default", "modelID": "wire-" + provider_id}}
            add(provider_id, "@ai-sdk/openai-compatible", "@opencode/ai/providers/" + target, models)
        providers["google-vertex"]["models"]["mistral"] = {
            "name": "mistral", "modelID": "wire-mistral", "package": "@ai-sdk/mistral",
        }
        expected[("google-vertex", "mistral")] = "@opencode/ai/providers/google-vertex/mistral"

        gateway_models = {}
        for name, package in (
            ("compatible", "@ai-sdk/openai-compatible"), ("anthropic", "@ai-sdk/anthropic"),
            ("openai", "@ai-sdk/openai"), ("legacy", "ai-gateway-provider"),
        ):
            gateway_models[name] = {"name": name, "modelID": "wire-gateway-" + name, "package": package}
            expected[("cloudflare-ai-gateway", name)] = "@opencode/ai/providers/cloudflare-ai-gateway"
        add("cloudflare-ai-gateway", "@ai-sdk/openai-compatible", "@opencode/ai/providers/cloudflare-ai-gateway", gateway_models)

        azure_models = {}
        for name, package in (
            ("sdk", "@ai-sdk/azure"), ("canonical", "@opencode/ai/providers/azure"),
            ("responses", "@opencode/ai/providers/azure/responses"),
        ):
            azure_models[name] = {
                "name": name, "modelID": "wire-azure-" + name, "package": package,
                "settings": {"useCompletionUrls": True},
            }
            expected[("azure", name)] = "@opencode/ai/providers/azure/chat"
        add("azure", "@ai-sdk/azure", "@opencode/ai/providers/azure/chat", azure_models, {"useCompletionUrls": True})

        mantle_forms = (
            ("mantle-sdk-bare", "@ai-sdk/amazon-bedrock/mantle", False),
            ("mantle-sdk-prefixed", "aisdk:@ai-sdk/amazon-bedrock/mantle", True),
            ("mantle-canonical", "@opencode/ai/providers/amazon-bedrock/mantle", True),
            ("mantle-old", "@opencode/ai/providers/amazon-bedrock-mantle", True),
        )
        mantle_normalized = {}
        for provider_id, package, normalized in mantle_forms:
            models = {}
            for name, model_id, suffix in (
                ("anthropic", "anthropic.claude-fixture", "messages"),
                ("harmony", "openai.gpt-oss-fixture", "chat"),
                ("other", "fixture.other", "responses"),
            ):
                models[name] = {"name": name, "modelID": model_id}
                expected[(provider_id, name)] = (
                    "@opencode/ai/providers/amazon-bedrock/mantle/" + suffix if normalized else package
                )
            add(provider_id, package, "@opencode/ai/providers/amazon-bedrock/mantle" if normalized else package,
                models, {"bearerToken": "synthetic", "region": "us-east-1"})
            mantle_normalized[provider_id] = normalized

        for suffix in ("chat", "responses", "interactions", "mistral"):
            provider_id = "vertex-old-" + suffix
            add(provider_id, "@opencode-ai/ai/providers/google-vertex-" + suffix,
                "@opencode/ai/providers/google-vertex/" + suffix)
        add("old-openai", "@opencode-ai/ai/providers/openai/chat", "@opencode/ai/providers/openai/chat")

        profile = self.custom_profile("provider-id-rules", {"providers": providers})
        with self.running(profile) as url:
            docs = self.config_providers(url)[0]
            actual_providers, actual_models = self.public_records(url)
            for provider_id, provider in providers.items():
                self.assertEqual(docs[provider_id], provider)
                self.assertEqual(actual_providers[provider_id]["package"], expected[provider_id])
                if provider_id in mantle_normalized:
                    settings = actual_providers[provider_id]["settings"]
                    if mantle_normalized[provider_id]:
                        self.assertEqual(settings["apiKey"], "synthetic")
                        self.assertNotIn("bearerToken", settings)
                    else:
                        self.assertEqual(settings["bearerToken"], "synthetic")
                    self.assertEqual(settings["region"], "us-east-1")
                for model_id, model_config in provider["models"].items():
                    model = actual_models[(provider_id, model_id)]
                    self.assertEqual(model["package"], expected[(provider_id, model_id)] if (provider_id, model_id) in expected else expected[provider_id])
                    if provider_id in mantle_normalized:
                        if mantle_normalized[provider_id]:
                            self.assertEqual(model["settings"]["apiKey"], "synthetic")
                            self.assertNotIn("bearerToken", model["settings"])
                        else:
                            self.assertEqual(model["settings"]["bearerToken"], "synthetic")
                        self.assertEqual(model["settings"]["region"], "us-east-1")

    def test_unknown_packages_and_openrouter_settings(self):
        unknown = (
            "@fixture/unknown", "aisdk:@fixture/unknown", "@opencode/ai/providers/not-a-builtin",
            "@opencode-ai/ai/providers/not-a-builtin", "aisdk:@opencode/ai/providers/openai/chat",
        )
        providers = {}
        expected = {}
        for index, package in enumerate(unknown):
            provider_id = "unknown-" + str(index)
            providers[provider_id] = {
                "name": provider_id, "package": package,
                "settings": {"custom": index, "headers": {"X-Local": str(index)}, "extraBody": {"nested": {"value": index}}},
                "models": {"alias": {"name": "alias", "modelID": "wire-" + provider_id}},
            }
            expected[provider_id] = package

        providers["fixture-openrouter"] = {
            "name": "OpenRouter fixture", "package": "@openrouter/ai-sdk-provider",
            "settings": {
                "appName": "Provider", "appUrl": "https://provider.fixture.invalid",
                "compatibility": "strict", "useCompletionUrls": True,
            },
            "models": {
                "mapped": {"name": "mapped", "modelID": "wire-mapped", "settings": {
                    "appName": "Model", "appUrl": "https://model.fixture.invalid", "api_keys": {"fixture": "synthetic"}, "compatibility": "strict",
                }},
                "explicit": {"name": "explicit", "modelID": "wire-explicit", "settings": {
                    "appName": "Model", "headers": {"X-OpenRouter-Title": "Settings"},
                }, "headers": {"x-openrouter-title": "Explicit"}},
            },
        }
        providers["fixture-compat"] = {
            "name": "Custom compatibility", "package": "@ai-sdk/openai-compatible", "settings": {"custom": 9},
            "models": {"alias": {"name": "alias", "modelID": "wire-compat"}},
        }
        providers["fixture-no-settings"] = {
            "name": "No settings", "package": "@ai-sdk/openai-compatible",
            "models": {"alias": {"name": "alias", "modelID": "wire-no-settings"}},
        }
        for provider_id in ("fixture-compat", "fixture-no-settings"):
            expected[provider_id] = "@opencode/ai/providers/openai-compatible"

        profile = self.custom_profile("unknown-openrouter", {"providers": providers})
        with self.running(profile) as url:
            docs = self.config_providers(url)[0]
            actual_providers, actual_models = self.public_records(url)
            for provider_id, provider_config in providers.items():
                self.assertEqual(docs[provider_id], provider_config)
            for provider_id, provider_config in providers.items():
                self.assertEqual(docs[provider_id], provider_config)
            for provider_id, package in expected.items():
                self.assertEqual(actual_providers[provider_id]["package"], package)
                if provider_id.startswith("unknown-"):
                    self.assertEqual(actual_providers[provider_id]["settings"]["headers"], {"X-Local": str(int(provider_id.removeprefix("unknown-")))})
                    self.assertEqual(actual_providers[provider_id]["settings"]["extraBody"]["nested"]["value"], int(provider_id.removeprefix("unknown-")))
                    model = actual_models[(provider_id, "alias")]
                    self.assertEqual(model["package"], package)
                    self.assertEqual(model["settings"]["headers"], actual_providers[provider_id]["settings"]["headers"])
                    self.assertEqual(model["settings"]["extraBody"], actual_providers[provider_id]["settings"]["extraBody"])

            router = actual_providers["fixture-openrouter"]
            self.assertEqual(router["headers"], {
                "X-OpenRouter-Title": "Provider", "HTTP-Referer": "https://provider.fixture.invalid",
            })
            self.assertNotIn("appName", router["settings"])
            self.assertNotIn("appUrl", router["settings"])
            self.assertNotIn("useCompletionUrls", router["settings"])
            mapped = actual_models[("fixture-openrouter", "mapped")]
            self.assertEqual(mapped["headers"], {
                "X-OpenRouter-Title": "Model", "HTTP-Referer": "https://model.fixture.invalid",
                "X-Provider-API-Keys": '{"fixture":"synthetic"}',
            })
            self.assertEqual(mapped["settings"], {})
            explicit = actual_models[("fixture-openrouter", "explicit")]
            self.assertEqual(explicit["headers"], {
                "x-openrouter-title": "Explicit", "HTTP-Referer": "https://provider.fixture.invalid",
            })
            self.assertNotIn("compatibility", router["settings"])
            self.assertNotIn("appName", explicit["settings"])
            self.assertNotIn("headers", explicit["settings"])

            compatible = actual_providers["fixture-compat"]
            self.assertEqual(compatible["settings"]["custom"], 9)
            self.assertIn(compatible["settings"]["provider"], ("fixture-compat", compatible.get("canonical")))
            no_settings = actual_providers["fixture-no-settings"]
            self.assertNotIn("settings", no_settings)
            self.assertNotIn("settings", actual_models[("fixture-no-settings", "alias")])

    def test_bedrock_settings_and_reasoning_mappings(self):
        provider_settings = {
            "region": "eu-west-1", "endpoint": "https://provider.${AWS_REGION}.fixture.invalid",
        }
        models = {
            "inherited": {"name": "inherited", "modelID": "fixture.other", "settings": {"region": "us-east-1"}},
            "own-endpoint": {"name": "own-endpoint", "modelID": "fixture.other", "settings": {
                "region": "us-east-1", "endpoint": "https://model.${AWS_REGION}.fixture.invalid",
            }},
            "base-priority": {"name": "base-priority", "modelID": "fixture.other", "settings": {
                "region": "us-east-1", "baseURL": "https://explicit.fixture.invalid", "endpoint": "https://ignored.${AWS_REGION}.fixture.invalid",
            }},
            "credentials": {"name": "credentials", "modelID": "fixture.other", "settings": {
                "region": "ap-south-1", "credentials": {
                    "accessKeyId": "fixture-access", "secretAccessKey": "fixture-secret",
                    "sessionToken": "fixture-session", "region": "us-west-2",
                }, "bearerToken": "fixture-bearer",
            }},
            "direct-credentials": {"name": "direct-credentials", "modelID": "fixture.other", "settings": {
                "region": "ca-central-1", "accessKeyId": "direct-access", "secretAccessKey": "direct-secret", "sessionToken": "direct-session",
            }},
            "incomplete-nested": {"name": "incomplete-nested", "modelID": "fixture.other", "settings": {
                "credentials": {"accessKeyId": "partial-access"}, "credentialProvider": "synthetic-provider",
            }},
            "incomplete-direct": {"name": "incomplete-direct", "modelID": "fixture.other", "settings": {"secretAccessKey": "partial-secret"}},
            "api-key-priority": {"name": "api-key-priority", "modelID": "fixture.other", "settings": {
                "apiKey": "fixture-api-key", "bearerToken": "fixture-bearer",
            }},
            "explicit-package": {"name": "explicit-package", "modelID": "openai.fixture", "package": "@ai-sdk/openai", "settings": {
                "custom": "model-own", "headers": {"X-Model-Explicit": "yes"},
            }},
            "anthropic-enabled": {"name": "anthropic-enabled", "modelID": "anthropic.claude-fixture", "settings": {
                "reasoningConfig": {"type": "enabled", "budgetTokens": 128, "maxReasoningEffort": "high"},
                "additionalModelRequestFields": {"keep": 1, "anthropic_beta": ["base"], "output_config": {"keep": 1}},
                "anthropicBeta": ["extra"], "serviceTier": "priority",
            }},
            "anthropic-adaptive": {"name": "anthropic-adaptive", "modelID": "anthropic.claude-fixture", "settings": {
                "reasoningConfig": {"type": "adaptive", "display": "summarized", "maxReasoningEffort": "high"},
            }},
            "openai-harmony": {"name": "openai-harmony", "modelID": "openai.gpt-oss-fixture", "settings": {
                "reasoningConfig": {"maxReasoningEffort": "high"},
            }},
            "openai-responses": {"name": "openai-responses", "modelID": "openai.gpt-5.6-fixture", "settings": {
                "reasoningConfig": {"maxReasoningEffort": "high"},
            }},
            "other-reasoning": {"name": "other-reasoning", "modelID": "fixture.other", "settings": {
                "reasoningConfig": {"type": "enabled", "budgetTokens": 256, "maxReasoningEffort": "high"},
            }},
            "body-order": {"name": "body-order", "modelID": "anthropic.claude-fixture", "settings": {
                "extraBody": {"extra": 1, "additionalModelRequestFields": {"extra": 1}},
                "additionalModelRequestFields": {"computed": 1, "shared": "computed"},
            }, "body": {"own": 1, "additionalModelRequestFields": {"own": 2, "shared": "own"}}},
            "body-order-no-compute": {"name": "body-order-no-compute", "modelID": "anthropic.claude-fixture", "settings": {
                "extraBody": {"extra": 1},
            }, "body": {"own": 1, "additionalModelRequestFields": {"own": 2}}},
        }
        invalid_output_configs = ("invalid", None, 7, False, ["invalid"])
        for index, value in enumerate(invalid_output_configs):
            models["output-config-invalid-" + str(index)] = {
                "name": "output-config-invalid-" + str(index), "modelID": "anthropic.claude-fixture", "settings": {
                    "additionalModelRequestFields": {"keep": 1, "output_config": value},
                },
            }
        models["output-config-invalid-with-effort"] = {
            "name": "output-config-invalid-with-effort", "modelID": "anthropic.claude-fixture", "settings": {
                "additionalModelRequestFields": {"keep": 1, "output_config": "invalid"},
                "reasoningConfig": {"maxReasoningEffort": "high"},
            },
        }
        models["output-config-object"] = {
            "name": "output-config-object", "modelID": "anthropic.claude-fixture", "settings": {
                "additionalModelRequestFields": {"keep": 1, "output_config": {"format": "text"}},
                "reasoningConfig": {"maxReasoningEffort": "high"},
            },
        }
        providers = {
            "fixture-bedrock": {"name": "Bedrock", "package": "@ai-sdk/amazon-bedrock", "settings": provider_settings, "models": models},
            "fixture-bedrock-base": {"name": "Bedrock base", "package": "@ai-sdk/amazon-bedrock", "settings": {
                "region": "eu-west-1", "baseURL": "https://explicit-base.fixture.invalid", "endpoint": "https://ignored.${AWS_REGION}.fixture.invalid",
            }, "models": {"base": {"name": "base", "modelID": "fixture.other"}}},
            "fixture-mantle": {"name": "Bedrock Mantle", "package": "aisdk:@ai-sdk/amazon-bedrock/mantle", "settings": {}, "models": {
                "mantle-reason": {"name": "mantle-reason", "modelID": "anthropic.claude-fixture", "settings": {
                    "additionalModelRequestFields": {"keep": 1}, "reasoningConfig": {"maxReasoningEffort": "high"},
                    "anthropicBeta": ["extra"], "serviceTier": "priority",
                }},
            }},
        }
        profile = self.custom_profile("bedrock", {"providers": providers})
        with self.running(profile) as url:
            docs = self.config_providers(url)[0]
            actual_providers, actual_models = self.public_records(url)
            for provider_id, provider_config in providers.items():
                self.assertEqual(docs[provider_id], provider_config)
            self.assertEqual(docs["fixture-bedrock"]["package"], "@ai-sdk/amazon-bedrock")
            bedrock = actual_providers["fixture-bedrock"]
            self.assertEqual(bedrock["package"], "@opencode/ai/providers/amazon-bedrock")
            self.assertEqual(bedrock["settings"]["region"], "eu-west-1")
            self.assertEqual(bedrock["settings"]["baseURL"], "https://provider.eu-west-1.fixture.invalid")
            self.assertNotIn("endpoint", bedrock["settings"])
            self.assertEqual(actual_providers["fixture-bedrock-base"]["settings"]["baseURL"], "https://explicit-base.fixture.invalid")

            inherited = actual_models[("fixture-bedrock", "inherited")]
            self.assertEqual(inherited["package"], "@opencode/ai/providers/amazon-bedrock")
            self.assertEqual(inherited["settings"]["region"], "us-east-1")
            self.assertEqual(inherited["settings"]["baseURL"], "https://provider.eu-west-1.fixture.invalid")
            own_endpoint = actual_models[("fixture-bedrock", "own-endpoint")]
            self.assertEqual(own_endpoint["settings"]["region"], "us-east-1")
            self.assertEqual(own_endpoint["settings"]["baseURL"], "https://model.us-east-1.fixture.invalid")
            self.assertNotIn("endpoint", own_endpoint["settings"])
            credentials = actual_models[("fixture-bedrock", "credentials")]["settings"]
            self.assertEqual(credentials["credentials"], {
                "region": "ap-south-1", "accessKeyId": "fixture-access", "secretAccessKey": "fixture-secret", "sessionToken": "fixture-session",
            })
            self.assertEqual(credentials["apiKey"], "fixture-bearer")
            self.assertNotIn("bearerToken", credentials)
            direct = actual_models[("fixture-bedrock", "direct-credentials")]["settings"]
            self.assertEqual(direct["credentials"], {
                "region": "ca-central-1", "accessKeyId": "direct-access", "secretAccessKey": "direct-secret", "sessionToken": "direct-session",
            })
            for name in ("incomplete-nested", "incomplete-direct"):
                settings = actual_models[("fixture-bedrock", name)]["settings"]
                self.assertNotIn("credentials", settings)
                for key in ("accessKeyId", "secretAccessKey", "sessionToken", "credentialProvider"):
                    self.assertNotIn(key, settings)
            api_key_priority = actual_models[("fixture-bedrock", "api-key-priority")]["settings"]
            self.assertEqual(api_key_priority["apiKey"], "fixture-api-key")
            self.assertNotIn("bearerToken", api_key_priority)
            self.assertEqual(actual_models[("fixture-bedrock", "explicit-package")]["package"], "@opencode/ai/providers/openai")
            explicit_package_model = actual_models[("fixture-bedrock", "explicit-package")]
            self.assertEqual(explicit_package_model["settings"]["custom"], "model-own")
            self.assertNotIn("headers", explicit_package_model["settings"])
            self.assertEqual(explicit_package_model["headers"], {"X-Model-Explicit": "yes"})

            enabled = actual_models[("fixture-bedrock", "anthropic-enabled")]
            self.assertEqual(enabled["settings"]["thinking"], {"type": "enabled", "budgetTokens": 128})
            self.assertEqual(enabled["body"]["additionalModelRequestFields"], {
                "keep": 1, "anthropic_beta": ["base", "extra"], "output_config": {"keep": 1, "effort": "high"},
            })
            self.assertEqual(enabled["body"]["serviceTier"], {"type": "priority"})
            adaptive = actual_models[("fixture-bedrock", "anthropic-adaptive")]
            self.assertEqual(adaptive["body"]["additionalModelRequestFields"], {
                "thinking": {"type": "adaptive", "display": "summarized"}, "output_config": {"effort": "high"},
            })
            self.assertEqual(actual_models[("fixture-bedrock", "openai-harmony")]["body"]["additionalModelRequestFields"], {"reasoning_effort": "high"})
            self.assertEqual(actual_models[("fixture-bedrock", "openai-responses")]["body"]["additionalModelRequestFields"], {"reasoning": {"effort": "high"}})
            self.assertEqual(actual_models[("fixture-bedrock", "other-reasoning")]["body"]["additionalModelRequestFields"], {
                "reasoningConfig": {"type": "enabled", "budgetTokens": 256, "maxReasoningEffort": "high"},
            })
            self.assertEqual(actual_models[("fixture-bedrock", "body-order")]["body"], {
                "own": 1, "additionalModelRequestFields": {"computed": 1, "own": 2, "shared": "own"},
            })
            self.assertEqual(actual_models[("fixture-bedrock", "body-order-no-compute")]["body"], {
                "extra": 1, "own": 1, "additionalModelRequestFields": {"own": 2},
            })
            for model_id in models:
                settings = actual_models[("fixture-bedrock", model_id)]["settings"]
                for key in (
                    "endpoint", "credentialProvider", "bearerToken", "accessKeyId", "secretAccessKey", "sessionToken",
                    "additionalModelRequestFields", "reasoningConfig", "anthropicBeta", "serviceTier",
                ):
                    self.assertNotIn(key, settings)
            for index in range(len(invalid_output_configs)):
                invalid = actual_models[("fixture-bedrock", "output-config-invalid-" + str(index))]
                self.assertEqual(invalid["body"]["additionalModelRequestFields"], {"keep": 1})
            with_effort = actual_models[("fixture-bedrock", "output-config-invalid-with-effort")]
            self.assertEqual(with_effort["body"]["additionalModelRequestFields"], {"keep": 1, "output_config": {"effort": "high"}})
            with_format = actual_models[("fixture-bedrock", "output-config-object")]
            self.assertEqual(with_format["body"]["additionalModelRequestFields"], {"keep": 1, "output_config": {"format": "text", "effort": "high"}})

            mantle = actual_models[("fixture-mantle", "mantle-reason")]
            self.assertEqual(actual_providers["fixture-mantle"]["package"], "@opencode/ai/providers/amazon-bedrock/mantle")
            self.assertEqual(mantle["package"], "@opencode/ai/providers/amazon-bedrock/mantle/messages")
            self.assertEqual(mantle["settings"]["additionalModelRequestFields"], {"keep": 1})
            self.assertEqual(mantle["settings"]["reasoningConfig"], {"maxReasoningEffort": "high"})
            self.assertEqual(mantle["settings"]["anthropicBeta"], ["extra"])
            self.assertEqual(mantle["settings"]["serviceTier"], "priority")

    def test_builtin_cohere_catalog_and_provider_override(self):
        provider_config = {"name": "Configured Cohere"}
        profile = self.custom_profile("cohere-catalog", {"providers": {"cohere": provider_config}})
        with self.running(profile) as url:
            documents = self.config_providers(url)
            self.assertEqual(documents[0]["cohere"], provider_config)
            self.assertNotIn("models", documents[0]["cohere"])
            providers, models = self.public_records(url)
            self.assertEqual(providers["cohere"]["name"], "Configured Cohere")
            model = models[("cohere", "north-mini-code-1-0")]
            self.assertEqual(model["id"], "north-mini-code-1-0")
            self.assertEqual(model["modelID"], "north-mini-code-1-0")
            self.assertEqual(model["providerID"], "cohere")
            self.assertEqual(model["name"], "North Mini Code")
            self.assertEqual(model["package"], "@opencode/ai/providers/cohere/chat")
            self.assertEqual(model["settings"]["baseURL"], "https://api.cohere.ai/compatibility/v1")
            self.assertEqual(model["limit"], {"context": 256000, "output": 64000})

    def test_builtin_cohere_provider_and_model_base_url_overrides(self):
        provider_url = "http://127.0.0.1:19001/v1"
        first_input = {"providers": {"cohere": {"settings": {"baseURL": provider_url}}}}
        first_profile = self.custom_profile("cohere-provider-url", first_input)
        with self.running(first_profile) as url:
            documents = self.config_providers(url)
            self.assertEqual(documents[0]["cohere"], first_input["providers"]["cohere"])
            providers, models = self.public_records(url)
            model = models[("cohere", "north-mini-code-1-0")]
            self.assertEqual(providers["cohere"]["settings"]["baseURL"], provider_url)
            self.assertEqual(model["settings"]["baseURL"], provider_url)
            self.assertEqual(model["name"], "North Mini Code")
            self.assertEqual(model["limit"], {"context": 256000, "output": 64000})

        model_url = "http://127.0.0.1:19002/v1"
        second_input = {"providers": {"cohere": {
            "settings": {"baseURL": provider_url},
            "models": {"north-mini-code-1-0": {"settings": {"baseURL": model_url}, "limit": {"output": 1234}}},
        }}}
        second_profile = self.custom_profile("cohere-model-url", second_input)
        with self.running(second_profile) as url:
            documents = self.config_providers(url)
            self.assertEqual(documents[0]["cohere"], second_input["providers"]["cohere"])
            providers, models = self.public_records(url)
            model = models[("cohere", "north-mini-code-1-0")]
            self.assertEqual(providers["cohere"]["settings"]["baseURL"], provider_url)
            self.assertEqual(model["settings"]["baseURL"], model_url)
            self.assertEqual(model["id"], "north-mini-code-1-0")
            self.assertEqual(model["modelID"], "north-mini-code-1-0")
            self.assertEqual(model["providerID"], "cohere")
            self.assertEqual(model["name"], "North Mini Code")
            self.assertEqual(model["package"], "@opencode/ai/providers/cohere/chat")
            self.assertEqual(model["limit"], {"context": 256000, "output": 1234})

    def test_cohere_canonical_alias_preserves_source_model(self):
        alias_provider = {
            "canonical": "cohere", "name": "Alias",
            "models": {"north-alias": {"modelID": "north-mini-code-1-0", "limit": {"output": 1234}}},
        }
        alias_only = self.custom_profile("cohere-alias-only", {"providers": {"fixture-cohere-alias": alias_provider}})
        with self.running(alias_only) as url:
            documents = self.config_providers(url)[0]
            self.assertEqual(documents["fixture-cohere-alias"], alias_provider)
            self.assertNotIn("cohere", documents)
            providers, models = self.public_records(url)
            self.assertEqual(providers["fixture-cohere-alias"]["canonical"], "cohere")
            self.assertEqual(providers["fixture-cohere-alias"]["name"], "Alias")
            alias = models[("fixture-cohere-alias", "north-alias")]
            self.assertEqual(alias["id"], "north-alias")
            self.assertEqual(alias["providerID"], "fixture-cohere-alias")
            self.assertEqual(alias["modelID"], "north-mini-code-1-0")
            self.assertEqual(alias["name"], "North Mini Code")
            self.assertEqual(alias["package"], "@opencode/ai/providers/cohere/chat")
            self.assertEqual(alias["settings"]["baseURL"], "https://api.cohere.ai/compatibility/v1")
            self.assertEqual(alias["limit"], {"context": 256000, "output": 1234})

        # Naming cohere loads its ordinary catalogue entry without defining that model in config.
        source_provider = {"name": "Configured Cohere"}
        config = {"providers": {"cohere": source_provider, "fixture-cohere-alias": alias_provider}}
        profile = self.custom_profile("cohere-canonical-alias", config)
        with self.running(profile) as url:
            documents = self.config_providers(url)[0]
            self.assertEqual(documents["cohere"], source_provider)
            self.assertEqual(documents["fixture-cohere-alias"], alias_provider)
            providers, models = self.public_records(url)
            self.assertEqual(providers["fixture-cohere-alias"]["canonical"], "cohere")
            self.assertEqual(providers["fixture-cohere-alias"]["name"], "Alias")
            source = models[("cohere", "north-mini-code-1-0")]
            alias = models[("fixture-cohere-alias", "north-alias")]
            self.assertEqual(source["name"], "North Mini Code")
            self.assertEqual(source["limit"], {"context": 256000, "output": 64000})
            self.assertEqual(alias["id"], "north-alias")
            self.assertEqual(alias["providerID"], "fixture-cohere-alias")
            self.assertEqual(alias["modelID"], "north-mini-code-1-0")
            self.assertEqual(alias["name"], "North Mini Code")
            self.assertEqual(alias["package"], "@opencode/ai/providers/cohere/chat")
            self.assertEqual(alias["settings"]["baseURL"], "https://api.cohere.ai/compatibility/v1")
            self.assertEqual(alias["limit"], {"context": 256000, "output": 1234})
            self.assertEqual(self.get(url, "/api/provider"), self.get(url, "/api/provider"))
            self.assertEqual(self.get(url, "/api/model"), self.get(url, "/api/model"))

    def test_c08_alias_snapshot_with_c11_package_mapping(self):
        early = {"providers": {"cohere": {
            "package": "@ai-sdk/openai-compatible",
            "settings": {"custom": "early", "baseURL": "http://127.0.0.1:19001/v1"},
        }}}
        alias = {"providers": {"fixture-layer-alias": {
            "canonical": "cohere", "name": "Alias", "models": {"own": {}},
        }}}
        variants = (
            ("late-package", {"package": "@ai-sdk/openai", "settings": {"custom": "late", "baseURL": "http://127.0.0.1:19002/v1"}}, "@opencode/ai/providers/openai"),
            ("retained-package", {"settings": {"custom": "late", "baseURL": "http://127.0.0.1:19002/v1"}}, "@opencode/ai/providers/cohere/chat"),
        )
        for label, late_provider, final_source_package in variants:
            late = {"providers": {"cohere": late_provider}}
            profile = self.custom_profile(
                "c08-c11-" + label, early, inline=late, explicit=alias,
            )
            with self.running(profile) as url:
                documents = self.config_providers(url)
                self.assertEqual(documents[0]["cohere"], early["providers"]["cohere"])
                self.assertEqual(documents[1]["fixture-layer-alias"], alias["providers"]["fixture-layer-alias"])
                self.assertEqual(documents[2]["cohere"], late_provider)
                providers, models = self.public_records(url)
                source = providers["cohere"]
                alias_provider = providers["fixture-layer-alias"]
                alias_model = models[("fixture-layer-alias", "own")]
                self.assertEqual(source["package"], final_source_package)
                self.assertEqual(source["settings"]["custom"], "late")
                self.assertEqual(source["settings"]["baseURL"], "http://127.0.0.1:19002/v1")
                self.assertEqual(alias_provider["canonical"], "cohere")
                self.assertEqual(alias_provider["name"], "Alias")
                self.assertEqual(alias_provider["package"], "@opencode/ai/providers/cohere/chat")
                self.assertEqual(alias_provider["settings"]["custom"], "early")
                self.assertEqual(alias_provider["settings"]["baseURL"], "http://127.0.0.1:19001/v1")
                self.assertEqual(alias_model["id"], "own")
                self.assertEqual(alias_model["modelID"], "own")
                self.assertEqual(alias_model["providerID"], "fixture-layer-alias")
                self.assertEqual(alias_model["package"], "@opencode/ai/providers/cohere/chat")
                self.assertEqual(alias_model["settings"]["custom"], "early")
                self.assertEqual(alias_model["settings"]["baseURL"], "http://127.0.0.1:19001/v1")


if __name__ == "__main__":
    unittest.main()
