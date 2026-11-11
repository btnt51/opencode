import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


URL = "http://127.0.0.1:48731/mcp"
CANDIDATES = ("opencode.json", "opencode.jsonc", ".opencode/opencode.json", ".opencode/opencode.jsonc")


class McpAddTests(unittest.TestCase):
    """Public CLI checks for MCPADD01–06."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="op-mcp-add-"))
        self.cwd = self.root / "cwd"
        self.home = self.root / "home"
        self.tmp = self.root / "tmp"
        self.config = self.root / "config"
        self.xdg = self.root / "xdg"
        self.artifacts = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.case = self.id().replace(".", "_")
        self.evidence = {"requirement_ids": ["MCPADD01", "MCPADD02", "MCPADD03", "MCPADD04", "MCPADD05", "MCPADD06"],
                         "invocations": [], "preflights": [], "parser_calls": [], "config_snapshots": {},
                         "missing_observations": []}
        for path in (self.cwd, self.home, self.tmp, self.config, self.xdg):
            path.mkdir(parents=True, exist_ok=True)
        for name in ("config", "data", "state", "cache"):
            (self.xdg / name).mkdir(parents=True, exist_ok=True)
        self.prefix = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self.runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        self.bun = os.environ["OPENCODE_BUN"]
        self.base_env = {
            "HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8", "TZ": "UTC", "TMPDIR": str(self.tmp),
            "OPENCODE_TEST_HOME": str(self.home), "XDG_CONFIG_HOME": str(self.xdg / "config"),
            "XDG_DATA_HOME": str(self.xdg / "data"), "XDG_STATE_HOME": str(self.xdg / "state"),
            "XDG_CACHE_HOME": str(self.xdg / "cache"), "OPENCODE_CONFIG_DIR": str(self.config),
            "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
        }

    def tearDown(self):
        try:
            shutil.rmtree(self.root)
            self.evidence["cleanup"] = {"owned_root": str(self.root), "complete": True}
        except Exception as exc:
            self.evidence["cleanup"] = {"owned_root": str(self.root), "complete": False,
                                         "failure": f"{type(exc).__name__}: {exc}"}
        self._save_evidence()

    def _save_evidence(self):
        path = self.artifacts / f"{self.case}-evidence.json"
        try:
            path.write_text(json.dumps(self.evidence, indent=2, sort_keys=True))
        except Exception as exc:
            self.evidence["evidence_write_failure"] = f"{type(exc).__name__}: {exc}"

    def _raw(self, label, data):
        path = self.artifacts / f"{self.case}-{label}"
        path.write_bytes(data)
        return {"private_file": str(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

    def _install_runtime(self):
        bunfig = Path(self.runtime["bunfig_path"]).read_bytes()
        tsconfig = Path(self.runtime["tsconfig_path"]).read_bytes()
        self.assertEqual(hashlib.sha256(bunfig).hexdigest(), self.runtime["bunfig_sha256"])
        self.assertEqual(hashlib.sha256(tsconfig).hexdigest(), self.runtime["tsconfig_sha256"])
        (self.cwd / "bunfig.toml").write_bytes(bunfig)
        (self.cwd / "tsconfig.json").write_bytes(tsconfig)
        os.symlink(self.runtime["node_modules_path"], self.cwd / "node_modules", target_is_directory=True)
        self.evidence["source_runtime_fixture"] = {
            "bunfig_sha256": self.runtime["bunfig_sha256"], "tsconfig_sha256": self.runtime["tsconfig_sha256"],
            "actual_bunfig_sha256": hashlib.sha256(bunfig).hexdigest(),
            "actual_tsconfig_sha256": hashlib.sha256(tsconfig).hexdigest(),
            "node_modules_target": self.runtime["node_modules_path"],
        }
        self._save_evidence()
        preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        status = self._command("preflight_status", preflight, timeout=30, is_mcp=False)
        self.assertEqual((status["exit_code"], status["stdout"], status["stderr_sha256"], status["timeout"]),
                         (0, "stopped\n", hashlib.sha256(b"").hexdigest(), False))
        version = self._command("preflight_version", self.prefix + ["--version"], timeout=30, is_mcp=False)
        self.assertEqual((version["exit_code"], version["stdout"], version["stderr_sha256"], version["timeout"]),
                         (0, "opencode vlocal\n", hashlib.sha256(b"").hexdigest(), False))

    def _command(self, label, argv, timeout=30, is_mcp=True):
        item = {"label": label, "argv": argv, "cwd": str(self.cwd), "started_monotonic": time.monotonic(),
                "timeout_seconds": timeout, "mcp_add_invocation": is_mcp,
                "environment": dict(self.base_env)}
        self.evidence["invocations" if is_mcp else "preflights"].append(item)
        self._save_evidence()
        try:
            result = subprocess.run(argv, cwd=self.cwd, env=self.base_env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False)
            stdout, stderr = result.stdout, result.stderr
            item.update({"exit_code": result.returncode, "signal": -result.returncode if result.returncode < 0 else None,
                         "timeout": False})
        except subprocess.TimeoutExpired as exc:
            stdout, stderr = exc.stdout or b"", exc.stderr or b""
            item.update({"exit_code": None, "signal": None, "timeout": True})
        except Exception as exc:
            stdout, stderr = b"", b""
            item.update({"exit_code": None, "signal": None, "timeout": False,
                         "launch_failure": f"{type(exc).__name__}: {exc}"})
        item.update({"elapsed_seconds": round(time.monotonic() - item["started_monotonic"], 3),
                     "stdout": stdout.decode("utf-8", "replace"), "stdout_base64": base64.b64encode(stdout).decode("ascii"),
                     "stderr_bytes": len(stderr),
                     "stderr_sha256": hashlib.sha256(stderr).hexdigest(), "stderr_evidence": self._raw(label + ".stderr", stderr)})
        self._save_evidence()
        return item

    def _jsonc(self, label, path):
        parser_env = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "LANG": "C.UTF-8",
                      "LC_ALL": "C.UTF-8", "MCP_ADD_JSONC_PATH": str(path)}
        argv = [self.bun, "--no-env-file", "-e",
                'process.stdout.write(JSON.stringify(Bun.JSONC.parse(await Bun.file(process.env.MCP_ADD_JSONC_PATH).text())))']
        started = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=self.cwd, env=parser_env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
            item = {"label": label, "argv": argv, "path": str(path), "exit_code": result.returncode,
                    "stdout": result.stdout.decode("utf-8", "replace"),
                    "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
                    "stderr_evidence": self._raw(label + ".parser.stderr", result.stderr),
                    "elapsed_seconds": round(time.monotonic() - started, 3)}
            self.evidence["parser_calls"].append(item)
            self._save_evidence()
            self.assertEqual(result.returncode, 0, f"{label}: JSONC parsing failed")
            self.assertEqual(result.stderr, b"", f"{label}: JSONC parser wrote to stderr")
            return json.loads(result.stdout)
        except Exception:
            self.evidence["missing_observations"].append(label + "_parsed_config")
            self._save_evidence()
            raise

    def _candidate_paths(self):
        return [self.cwd / relative for relative in CANDIDATES]

    def _snapshots(self, paths):
        return {str(path): path.read_bytes() if path.exists() else None for path in paths}

    def _capture_configs(self, label, phase, paths):
        snapshots = self._snapshots(paths)
        captured = {name: {"bytes_base64": None if raw is None else base64.b64encode(raw).decode("ascii"),
                           "sha256": None if raw is None else hashlib.sha256(raw).hexdigest(), "parsed": None}
                    for name, raw in snapshots.items()}
        self.evidence.setdefault("config_snapshots", {})[label + "_" + phase] = captured
        self._save_evidence()
        for index, (name, raw) in enumerate(snapshots.items()):
            if raw is None:
                continue
            snapshot = self.root / "snapshots" / f"{label}-{phase}-{index}.jsonc"
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            snapshot.write_bytes(raw)
            captured[name]["parsed"] = self._jsonc(f"{label}_{phase}_{index}", snapshot)
            self._save_evidence()
        return snapshots

    def _captured_parsed(self, label, phase):
        return {name: item["parsed"] for name, item in self.evidence["config_snapshots"][label + "_" + phase].items()}

    def _fixture(self, tag):
        return (f"// fixture comment {tag}\n{{\n  \"mcp\": {{\n    \"servers\": {{\n"
                f"      \"unrelated-{tag}\": {{\"type\": \"remote\", \"url\": \"http://example.invalid/{tag}\"}}\n"
                f"    }}\n  }}\n}}\n").encode()

    def _seed_project_candidates(self):
        paths = self._candidate_paths()
        for index, path in enumerate(paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self._fixture(f"project-{index}"))
        return paths

    def _assert_success(self, result, name, selected_path, expected, actual):
        self.assertFalse(result["timeout"], f"{name}: CLI timed out")
        self.assertEqual(result["exit_code"], 0, f"{name}: CLI did not succeed")
        self.assertEqual(result["stdout"], f'MCP server "{name}" added to {selected_path}\n')
        self.assertEqual(result["stderr_bytes"], 0)
        self.assertEqual(result["stderr_sha256"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(actual["mcp"]["servers"][name], expected)
        return actual

    def _mcpadd01_local_creation(self):
        name = "owned"
        argv = self.prefix + ["mcp", "add", name, "--env", "FIRST=one", "--env", "SECOND=two", "--",
                              "rooti-command", "--own-flag", "operand"]
        path = self.cwd / "opencode.json"
        self._capture_configs("mcpadd01", "before", self._candidate_paths())
        result = self._command("mcpadd01_local", argv)
        self._capture_configs("mcpadd01", "after", self._candidate_paths())
        actual = self._captured_parsed("mcpadd01", "after")[str(path)]
        self._assert_success(result, name, path, {"type": "local", "command": ["rooti-command", "--own-flag", "operand"],
                                                  "environment": {"FIRST": "one", "SECOND": "two"}}, actual)

    def _mcpadd02_remote_overwrite(self):
        path = self.cwd / "opencode.json"
        path.write_text('{"mcp":{"servers":{"owned":{"type":"local","command":["old"],"environment":{"OLD":"yes"}}}}}\n')
        name = "owned"
        self._capture_configs("mcpadd02", "before", self._candidate_paths())
        argv = self.prefix + ["mcp", "add", name, "--url", URL, "--header", "X-First=one", "--header", "X-Second=two"]
        result = self._command("mcpadd02_remote", argv)
        self._capture_configs("mcpadd02", "after", self._candidate_paths())
        actual = self._captured_parsed("mcpadd02", "after")[str(path)]
        self._assert_success(result, name, path, {"type": "remote", "url": URL,
                                                  "headers": {"X-First": "one", "X-Second": "two"}}, actual)

    def _mcpadd03_project_priority(self):
        paths = self._seed_project_candidates()
        name = "priority-owned"
        for index, selected in enumerate(paths):
            before = self._capture_configs(f"priority_{index}", "before", paths)
            parsed_before = self._captured_parsed(f"priority_{index}", "before")
            argv = self.prefix + ["mcp", "add", name, "--url", URL]
            result = self._command(f"mcpadd03_priority_{index}", argv)
            after = self._capture_configs(f"priority_{index}", "after", paths)
            parsed_after = self._captured_parsed(f"priority_{index}", "after")
            actual = parsed_after[str(selected)]
            self._assert_success(result, name, selected, {"type": "remote", "url": URL}, actual)
            self.assertEqual(actual["mcp"]["servers"][f"unrelated-project-{index}"],
                             {"type": "remote", "url": f"http://example.invalid/project-{index}"})
            self.assertEqual(after[str(selected)], selected.read_bytes())
            for other in paths:
                if other != selected and before[str(other)] is not None:
                    self.assertEqual(after[str(other)], before[str(other)], f"priority phase {index}: unselected file changed")
            selected_text = selected.read_text()
            self.assertIn(f"// fixture comment project-{index}", selected_text)
            for other, old_value in zip(paths, parsed_before.values()):
                if other != selected:
                    self.assertEqual(parsed_after[str(other)], old_value)
            selected.unlink()
            self._save_evidence()

    def _mcpadd04_global_and_project_isolation(self):
        project_paths = self._candidate_paths()
        for index, path in enumerate(project_paths):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self._fixture(f"global-project-{index}"))
        project_before = self._snapshots(project_paths)
        global_path = self.config / "opencode.json"
        self.assertFalse(global_path.exists(), "global config candidate must be absent before MCPADD04")
        self._capture_configs("mcpadd04", "before", project_paths + [global_path])
        name = "global-owned"
        result = self._command("mcpadd04_global", self.prefix + ["mcp", "add", name, "--global", "--url", URL])
        self._capture_configs("mcpadd04", "after", project_paths + [global_path])
        actual = self._captured_parsed("mcpadd04", "after")[str(global_path)]
        self._assert_success(result, name, global_path, {"type": "remote", "url": URL}, actual)
        self.assertEqual(self._snapshots(project_paths), project_before)

    def _mcpadd05_semantic_failures_preserve_configs(self):
        project_paths = self._seed_project_candidates()
        global_path = self.config / "opencode.json"
        global_path.write_bytes(self._fixture("failure-global"))
        tracked = project_paths + [global_path]
        expected_messages = (
            "Provide either --url <url> or a command after --",
            "Provide either --url <url> or a command after --, not both",
            "Invalid URL: not-a-url",
            "--env is only valid for local MCP servers",
            "--header is only valid for remote MCP servers",
        )
        cases = (
            ("nameonly", ["mcp", "add", "missing-mode"]),
            ("both", ["mcp", "add", "both-modes", "--url", URL, "--", "command"]),
            ("badurl", ["mcp", "add", "bad-url", "--url", "not-a-url"]),
            ("remoteenv", ["mcp", "add", "remote-env", "--url", URL, "--env", "K=V"]),
            ("localheader", ["mcp", "add", "local-header", "--header", "X-Test=one", "--", "command"]),
        )
        for (label, args), message in zip(cases, expected_messages):
            before = self._capture_configs("mcpadd05_" + label, "before", tracked)
            parsed_before = self._captured_parsed("mcpadd05_" + label, "before")
            result = self._command("mcpadd05_" + label, self.prefix + args)
            after = self._capture_configs("mcpadd05_" + label, "after", tracked)
            parsed_after = self._captured_parsed("mcpadd05_" + label, "after")
            self.assertFalse(result["timeout"], f"{label}: CLI timed out")
            self.assertEqual(result["exit_code"], 1, f"{label}: expected semantic error")
            self.assertEqual(result["stdout"], "", f"{label}: expected empty stdout")
            raw_path = Path(result["stderr_evidence"]["private_file"])
            stderr = raw_path.read_bytes().decode("utf-8", "replace")
            self.assertIn(f"Error: {message}", stderr.splitlines(), f"{label}: expected logical diagnostic line")
            self.assertEqual(after, before, f"{label}: configuration bytes changed")
            self.assertEqual(parsed_after, parsed_before, f"{label}: parsed configurations changed")

    def test_mcp_add_public_contract(self):
        expected = ["preflight_status", "preflight_version", "mcpadd01_local", "mcpadd02_remote"] + [
            f"mcpadd03_priority_{index}" for index in range(4)
        ] + [
            "mcpadd04_global", "mcpadd05_nameonly", "mcpadd05_both", "mcpadd05_badurl",
            "mcpadd05_remoteenv", "mcpadd05_localheader",
        ]
        try:
            self._install_runtime()
            self._mcpadd01_local_creation()
            self._mcpadd02_remote_overwrite()
            self._mcpadd03_project_priority()
            self._mcpadd04_global_and_project_isolation()
            self._mcpadd05_semantic_failures_preserve_configs()
            self.assertEqual(len(self.evidence["invocations"]), 12)
            self.assertEqual(len(self.evidence["preflights"]), 2)
        finally:
            completed = {item["label"] for item in self.evidence["invocations"] + self.evidence.get("preflights", [])}
            self.evidence["missing_observations"].extend(label for label in expected if label not in completed)
            self._save_evidence()


if __name__ == "__main__":
    unittest.main()
