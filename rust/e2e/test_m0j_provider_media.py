"""Public black-box checks for the M0J provider/media declaration CLI."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PROVIDERS = "Alibaba Anthropic AnthropicCompatible AmazonBedrock AmazonBedrockMantle AssemblyAI Azure Baseten BlackForestLabs Cartesia Cerebras CloudflareAIGateway CloudflareWorkersAI DeepInfra Deepgram DeepSeek ElevenLabs Fal Fireworks Google GoogleVertex GoogleVertexChat GoogleVertexMessages GoogleVertexResponses Groq Meta MiniMax Mistral Moonshot OpenAI OpenAICompatible OpenAICompatibleResponses OpenCodeZen OpenRouter Replicate Runway Stability TogetherAI TypeSafeAI VercelAIGateway XAI ZAI ZAICodingPlan".split()
MEDIA = {
    "assemblyai-transcription": ("queued", []),
    "bfl-images": ("queued", []),
    "cartesia-speech": ("stream", ["instructions"]),
    "deepgram-speech": ("stream", ["voice", "language", "instructions", "timestamps"]),
    "deepgram-transcription": ("inline", ["prompt", "speakers"]),
    "elevenlabs-speech": ("stream", ["instructions"]),
    "fal-images": ("queued", []),
    "fal-video": ("queued", ["n", "durationSeconds", "references"]),
    "google-images": ("inline", ["mask", "size", "format"]),
    "google-speech": ("stream", ["instructions", "speed", "timestamps"]),
    "google-transcription": ("stream", ["prompt", "speakers"]),
    "google-video": ("queued", []),
    "meta-images": ("inline", ["mask", "aspectRatio", "seed"]),
    "openai-images": ("stream", ["aspectRatio", "seed"]),
    "openai-speech": ("stream", ["language", "timestamps"]),
    "openai-transcription": ("stream", ["speakers"]),
    "replicate-images": ("queued", ["images", "mask", "n", "size", "aspectRatio", "seed", "format"]),
    "runway-video": ("queued", ["n"]),
    "stability-images": ("inline", ["size", "mask"]),
    "stability-upscale": ("queued", ["n", "size", "aspectRatio", "mask"]),
    "xai-images": ("inline", ["mask", "size", "seed", "format"]),
    "xai-video": ("queued", ["n", "seed", "negativePrompt"]),
    "zai-images": ("inline", ["images", "mask", "n", "aspectRatio", "seed", "format"]),
}
LIMITATIONS = [
    "provider_configuration_auth_and_model_selection_unqualified",
    "provider_wildcard_subpaths_not_enumerated",
    "llm_protocol_serialization_streaming_tools_usage_continuation_unqualified",
    "media_request_body_response_decoder_and_error_semantics_unqualified",
    "media_model_dependent_restrictions_unqualified",
    "media_stream_poll_resume_cancel_runtime_behavior_unqualified",
    "cli_commands_flags_aliases_defaults_choices_and_errors_next",
    "legacy_plugins_platforms_and_remaining_m0_obligations_open",
    "migration_current_owner_ai_core_plugin_target_owner_rust_ai_bun_sdk_adapter_stage_m5",
    "scenario_mapping_and_runtime_statuses_remain_open",
]
ROOT_KEYS = ["schema_version", "baseline_commit", "providers", "media", "sources", "unresolved", "limitations", "declaration_enumeration_complete", "behavior_qualified", "full_m0_complete"]
PROVIDER_KEYS = ["id", "namespace", "module", "declared_id", "exports", "source"]
MEDIA_KEYS = ["id", "adapter_id", "export_name", "modality", "kind", "provider_id", "base_url", "start_path", "status_path", "result_path", "cancel_path", "lifecycle", "cancel_method", "unsupported", "source", "helper_sources"]
VALUE_KEYS = ["value", "resolution", "source"]
SOURCE_KEYS = ["path", "line"]
BLOB_KEYS = ["path", "blob"]
UNRESOLVED_KEYS = ["owner_id", "field", "reason", "source"]
USAGE = "error: usage: generate-provider-media.ts [--check] [--output <path>]\n"


def ordered_keys(obj, keys):
    return isinstance(obj, dict) and list(obj) == keys


class M0JProviderMedia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(os.environ["OPENCODE_REPO"])
        cls.bun = os.environ["OPENCODE_BUN"]
        cls.expected_path = Path(os.environ.get("OPENCODE_M0J_EXPECTED", Path(__file__).parent / "fixtures/m0j-expected.json"))
        cls.expected = json.loads(cls.expected_path.read_text(encoding="utf-8"))
        cls.command = [cls.bun, "--no-env-file", "rust/tools/generate-provider-media.ts"]

    def run_cli(self, *args, cwd=None, env=None):
        return subprocess.run(
            [*self.command, *map(str, args)], cwd=cwd or self.repo,
            env=env or os.environ.copy(), text=True, capture_output=True,
            timeout=90, check=False,
        )

    def generate(self, directory):
        destination = Path(directory) / "inventory.json"
        result = self.run_cli("--output", destination)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        return destination, destination.read_bytes(), json.loads(destination.read_text(encoding="utf-8"))

    def test_projection_schema_inventory_and_public_semantics(self):
        with tempfile.TemporaryDirectory(prefix="m0j-") as temporary:
            _, raw, doc = self.generate(temporary)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertFalse(raw.endswith(b"\n\n"))
        self.assertEqual(doc["schema_version"], 1)
        self.assertEqual(doc["baseline_commit"], "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a")
        self.assertEqual(doc["declaration_enumeration_complete"], True)
        self.assertEqual(doc["behavior_qualified"], False)
        self.assertEqual(doc["full_m0_complete"], False)
        self.assertEqual(doc["limitations"], LIMITATIONS)
        self.assertTrue(ordered_keys(doc, ROOT_KEYS))
        self.assertEqual(len(doc["providers"]), 43)
        self.assertEqual([p["namespace"] for p in doc["providers"]], sorted(PROVIDERS))
        self.assertEqual(len({p["id"] for p in doc["providers"]}), 43)
        self.assertEqual(len(doc["media"]), 23)
        self.assertEqual([m["adapter_id"] for m in doc["media"]], sorted(MEDIA))
        self.assertEqual(len({m["id"] for m in doc["media"]}), 23)
        for provider in doc["providers"]:
            self.assertTrue(ordered_keys(provider, PROVIDER_KEYS))
            self.assertEqual(provider["id"], "provider:" + provider["namespace"])
            self.assertEqual(provider["declared_id"]["resolution"] in ("literal", "dynamic", "absent"), True)
            self.assertTrue(ordered_keys(provider["declared_id"], VALUE_KEYS))
            self.assertTrue(ordered_keys(provider["source"], SOURCE_KEYS))
            self.assertEqual(provider["exports"], sorted(set(provider["exports"])))
            declared_id = provider["declared_id"]
            matching = [item for item in doc["unresolved"] if item["owner_id"] == provider["id"] and item["field"] == "declared_id"]
            if declared_id["resolution"] == "dynamic":
                self.assertIsNone(declared_id["value"])
                self.assertEqual(matching, [{"owner_id": provider["id"], "field": "declared_id", "reason": "dynamic_declaration", "source": declared_id["source"]}])
            elif declared_id["resolution"] == "absent":
                self.assertEqual((declared_id["value"], declared_id["source"], matching), (None, None, []))
            else:
                self.assertIsInstance(declared_id["value"], str)
                self.assertIsNotNone(declared_id["source"])
                self.assertEqual(matching, [])
        for media in doc["media"]:
            self.assertTrue(ordered_keys(media, MEDIA_KEYS))
            self.assertEqual(media["id"], "media:" + media["adapter_id"])
            kind, unsupported = MEDIA[media["adapter_id"]]
            self.assertEqual(media["kind"], kind, media["adapter_id"])
            self.assertEqual(media["unsupported"], unsupported, media["adapter_id"])
            self.assertEqual(media["modality"], "image" if media["adapter_id"].endswith("images") or media["adapter_id"] == "stability-upscale" else ("video" if media["adapter_id"].endswith("video") else ("speech" if media["adapter_id"].endswith("speech") else "transcription")))
            expected_lifecycle = {"inline": ["body", "response"], "stream": ["body", "frames", "initial", "step", "finish"], "queued": ["start", "status", "result"]}[kind]
            if media["adapter_id"] == "assemblyai-transcription":
                expected_lifecycle.insert(1, "start.prepare")
            if media["adapter_id"] in ("fal-images", "fal-video", "replicate-images", "runway-video"):
                expected_lifecycle.append("cancel")
            self.assertEqual(media["lifecycle"], expected_lifecycle, media["adapter_id"])
            expected_method = {"fal-images": "PUT", "fal-video": "PUT", "replicate-images": "POST", "runway-video": "DELETE"}.get(media["adapter_id"])
            self.assertEqual(media["cancel_method"], expected_method, media["adapter_id"])
            self.assertTrue(ordered_keys(media["source"], SOURCE_KEYS))
            self.assertEqual(media["source"], self.expected["media_sources"][media["adapter_id"]])
            self.assertEqual(media["helper_sources"] != [], media["adapter_id"] in ("fal-images", "fal-video"))
            for field in ("base_url", "start_path", "status_path", "result_path", "cancel_path"):
                value = media[field]
                self.assertTrue(ordered_keys(value, VALUE_KEYS), (media["adapter_id"], field))
                if value["resolution"] == "absent":
                    self.assertEqual((value["value"], value["source"]), (None, None))
                else:
                    self.assertIsNotNone(value["source"])
                    self.assertTrue(ordered_keys(value["source"], SOURCE_KEYS))
                if value["resolution"] == "dynamic":
                    self.assertIsNone(value["value"])
                    self.assertEqual(sum(1 for item in doc["unresolved"] if item["owner_id"] == media["id"] and item["field"] == field and item["reason"] == "dynamic_declaration" and item["source"] == value["source"]), 1)
                else:
                    self.assertFalse(any(item["owner_id"] == media["id"] and item["field"] == field for item in doc["unresolved"]))
                if kind == "queued" and field in ("status_path", "result_path"):
                    self.assertNotEqual(value["resolution"], "absent")
                if kind != "queued" and field in ("status_path", "result_path", "cancel_path"):
                    self.assertEqual(value, {"value": None, "resolution": "absent", "source": None})
        self.assertEqual([x["path"] for x in doc["sources"]], sorted({x["path"] for x in doc["sources"]}))
        self.assertTrue(all(ordered_keys(source, BLOB_KEYS) for source in doc["sources"]))
        self.assertEqual(doc["sources"], sorted(doc["sources"], key=lambda x: x["path"]))
        source_blobs = {source["path"]: source["blob"] for source in doc["sources"]}
        for path, blob in self.expected["blob_sentinels"].items():
            self.assertEqual(source_blobs[path], blob)
        self.assertEqual(doc["unresolved"], sorted(doc["unresolved"], key=lambda x: (x["owner_id"], x["field"], x["source"]["path"], x["source"]["line"])))
        self.assertTrue(all(ordered_keys(item, UNRESOLVED_KEYS) for item in doc["unresolved"]))
        self.assertTrue(all(item["reason"] == "dynamic_declaration" for item in doc["unresolved"]))
        # JSON.stringify(document, null, 2) byte contract, including object key order.
        expected_bytes = (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        self.assertEqual(raw, expected_bytes)

    def test_independent_provider_and_endpoint_sentinels(self):
        with tempfile.TemporaryDirectory(prefix="m0j-") as temporary:
            _, _, doc = self.generate(temporary)
        providers = {item["namespace"]: item for item in doc["providers"]}
        for namespace, sentinel in self.expected["provider_sentinels"].items():
            actual = providers[namespace]
            self.assertEqual(actual["module"], sentinel["module"])
            self.assertEqual(actual["declared_id"]["value"], sentinel["declared_id"])
            self.assertEqual(actual["declared_id"]["source"], sentinel["id_source"])
            self.assertEqual(actual["source"], sentinel["namespace_source"])
            if "exports" in sentinel:
                self.assertEqual(actual["exports"], sentinel["exports"])
        media = {item["adapter_id"]: item for item in doc["media"]}
        for adapter, sentinel in self.expected["endpoint_sentinels"].items():
            for key, value in sentinel.items():
                if isinstance(value, dict) and key in ("base_url", "start_path", "status_path", "result_path", "cancel_path"):
                    for field, field_value in value.items():
                        self.assertEqual(media[adapter][key][field], field_value, f"{adapter}.{key}.{field}")
                else:
                    self.assertEqual(media[adapter][key], value, f"{adapter}.{key}")

    def test_check_and_explicit_output_are_read_only_and_canonical(self):
        with tempfile.TemporaryDirectory(prefix="m0j-") as temporary:
            destination = Path(temporary) / "inventory.json"
            first = self.run_cli("--output", destination)
            self.assertEqual((first.returncode, first.stdout, first.stderr), (0, "", ""))
            original = destination.read_bytes()
            check = self.run_cli("--check", "--output", destination)
            self.assertEqual((check.returncode, check.stdout, check.stderr), (0, "", ""))
            self.assertEqual(destination.read_bytes(), original)
            second = self.run_cli("--output", destination)
            self.assertEqual((second.returncode, second.stdout, second.stderr), (0, "", ""))
            self.assertEqual(destination.read_bytes(), original)
            self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["inventory.json"])

    def test_output_is_independent_of_invocation_directory_and_synthetic_environment(self):
        with tempfile.TemporaryDirectory(prefix="m0j-cwd-") as temporary:
            _, baseline, _ = self.generate(temporary)
            destination = Path(temporary) / "inventory.json"
            destination.unlink()
            environment = os.environ.copy()
            environment["OPENCODE_PROVIDER_MEDIA_TEST_NOISE"] = "must-not-affect-baseline"
            result = subprocess.run([self.bun, "--no-env-file", str(self.repo / "rust/tools/generate-provider-media.ts"), "--output", str(destination)], cwd=temporary, env=environment, text=True, capture_output=True, timeout=90, check=False)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
            self.assertEqual(destination.read_bytes(), baseline)
            self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["inventory.json"])

    def test_fixed_baseline_ignores_local_provider_and_media_sources(self):
        mutated_cli = os.environ["OPENCODE_M0J_MUTATED_GENERATOR"]
        with tempfile.TemporaryDirectory(prefix="m0j-pinned-") as temporary:
            _, baseline, _ = self.generate(temporary)
            destination = Path(temporary) / "mutated-checkout.json"
            result = subprocess.run([self.bun, "--no-env-file", mutated_cli, "--output", str(destination)], cwd=temporary, env=os.environ.copy(), text=True, capture_output=True, timeout=90, check=False)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
            self.assertEqual(destination.read_bytes(), baseline)
            self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["inventory.json", "mutated-checkout.json"])

    def test_cli_arguments_fail_before_mutation(self):
        invalid = [["--output", "--check"], ["--check", "--check"], ["--output", "x", "--output", "y"], ["--unknown"], ["positional"], ["--help"], ["--output", ""]]
        with tempfile.TemporaryDirectory(prefix="m0j-") as temporary:
            destination = Path(temporary) / "keep.json"
            destination.write_bytes(b"preserve-me")
            for arguments in invalid:
                with self.subTest(arguments=arguments):
                    result = self.run_cli(*arguments, "--output", destination) if arguments != ["--output", ""] else self.run_cli(*arguments)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, USAGE)
                    self.assertEqual(destination.read_bytes(), b"preserve-me")
                    self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["keep.json"])

    def test_drift_missing_and_nonexistent_parent_preserve_bytes(self):
        with tempfile.TemporaryDirectory(prefix="m0j-") as temporary:
            destination = Path(temporary) / "drift.json"
            destination.write_bytes(b"different\n")
            drift = self.run_cli("--check", "--output", destination)
            self.assertEqual((drift.returncode, drift.stdout, drift.stderr), (1, "", f"error: artifact differs: {destination}\n"))
            self.assertEqual(destination.read_bytes(), b"different\n")
            missing = Path(temporary) / "missing.json"
            absent = self.run_cli("--check", "--output", missing)
            self.assertEqual((absent.returncode, absent.stdout, absent.stderr), (1, "", f"error: artifact missing: {missing}\n"))
            self.assertFalse(missing.exists())
            directory = Path(temporary) / "directory"
            directory.mkdir()
            marker = directory / "keep.txt"
            marker.write_bytes(b"preserve-directory")
            unreadable = self.run_cli("--check", "--output", directory)
            self.assertEqual((unreadable.returncode, unreadable.stdout, unreadable.stderr), (1, "", f"error: cannot read artifact: {directory}\n"))
            self.assertEqual(marker.read_bytes(), b"preserve-directory")
            failed_directory_write = self.run_cli("--output", directory)
            self.assertEqual((failed_directory_write.returncode, failed_directory_write.stdout, failed_directory_write.stderr), (1, "", f"error: cannot write artifact: {directory}\n"))
            self.assertEqual(marker.read_bytes(), b"preserve-directory")
            self.assertEqual(sorted(path.name for path in directory.iterdir()), ["keep.txt"])
            no_parent = Path(temporary) / "no" / "parent" / "out.json"
            failed_write = self.run_cli("--output", no_parent)
            self.assertEqual((failed_write.returncode, failed_write.stdout, failed_write.stderr), (1, "", f"error: cannot write artifact: {no_parent}\n"))
            self.assertFalse(no_parent.parent.exists())
            self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["directory", "drift.json"])

    def test_required_baseline_unavailable_uses_coordinator_opaque_cli(self):
        opaque_cli = os.environ["OPENCODE_M0J_UNAVAILABLE_GENERATOR"]
        with tempfile.TemporaryDirectory(prefix="m0j-empty-git-") as temporary:
            destination = Path(temporary) / "untouched.json"
            destination.write_bytes(b"preserve")
            result = subprocess.run([self.bun, "--no-env-file", opaque_cli, "--output", str(destination)], cwd=temporary, env=os.environ.copy(), text=True, capture_output=True, timeout=90, check=False)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (1, "", "error: required baseline Git data unavailable\n"))
            self.assertEqual(destination.read_bytes(), b"preserve")
            self.assertEqual(sorted(path.name for path in Path(temporary).iterdir()), ["untouched.json"])


if __name__ == "__main__":
    unittest.main()
