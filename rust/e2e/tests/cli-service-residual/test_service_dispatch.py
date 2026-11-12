"""Public source-local service dispatch residual capture and acceptance."""

from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path

import test_mcp_list


class ServiceDispatchCapture:
    """Reusable capture interface for the coordinator's public qualification."""

    def __init__(self) -> None:
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.evidence: dict[str, object] = {}
        self.closed = False
        self.inner.addCleanup(self._save)

    def start(self) -> None:
        self.inner.setUp()
        self.evidence = self.inner.evidence
        self.inner.profile_roots = {"empty": self.inner.root / "project"}
        self.inner.bootstrap = self.inner.profile_roots["empty"]
        self.inner._configure_environment()
        self.input_facts = self._verify_runtime_inputs()
        self.inner._install_runtime()
        self.evidence["service_dispatch"] = {
            "runtime": self._runtime_facts(),
            "runtime_inputs": self.input_facts,
            "operations": [],
        }
        self._save()

    def run_capture(self) -> dict[str, object]:
        if not self.evidence:
            self.start()

        preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        oracle_path = Path(__file__).parents[4] / "specs" / "rust-m0r1-service-dispatch-public-oracles.json"
        oracles = json.loads(oracle_path.read_text())["oracles"]
        cases = [
            ("source_status_preflight", "source_status_preflight", preflight),
            ("version", "version", command + ["--version"]),
            ("S23A-C01", "service_bare", command + ["service"]),
            ("S23A-C02", "service_status", command + ["service", "status"]),
            ("S23A-C03", "service_unknown_child", command + ["service", "m0r1-unknown-child"]),
        ]
        for case_id, oracle_key, argv in cases:
            before = self._snapshot()
            result = self.inner._run(argv, self.inner.bootstrap, timeout=30)
            operation = {
                "id": case_id,
                "oracle_key": oracle_key,
                "argv": argv,
                "cwd": str(self.inner.bootstrap),
                "before": before,
                "result": result,
                "after": self._snapshot(),
                "expected": oracles[oracle_key],
                "expected_natural_exit": True,
            }
            self._operations().append(operation)
            self._save()
            self._assert_result(result, oracles[oracle_key])
            self._assert_process_facts(result)
            self._assert_unchanged(operation)
        actual_case_ids = [operation["id"] for operation in self._operations()]
        required_case_ids = ["source_status_preflight", "version", "S23A-C01", "S23A-C02", "S23A-C03"]
        assert actual_case_ids == required_case_ids, "public service dispatch case coverage mismatch"
        return self.evidence

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            cleanup_result = self.inner.doCleanups()
            self.evidence.setdefault("service_dispatch", {})["helper_cleanup_result"] = cleanup_result
            assert cleanup_result is True, "helper cleanup reported incomplete cleanup"
        except Exception as error:
            self.evidence.setdefault("service_dispatch", {})["helper_cleanup_error"] = type(error).__name__
            raise
        finally:
            self._save()

    def _runtime_facts(self) -> dict[str, object]:
        return {
            "root": str(self.inner.root),
            "artifact_dir": str(self.inner.artifact_dir),
            "environment": self._sanitized_environment(),
            "runtime": self.inner.runtime,
        }

    def _verify_runtime_inputs(self) -> dict[str, object]:
        supplied = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        verified: dict[str, object] = {}
        for path_key, hash_key in (("bunfig_path", "bunfig_sha256"), ("tsconfig_path", "tsconfig_sha256")):
            source = Path(supplied[path_key])
            content = source.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            assert digest == supplied[hash_key], f"supplied runtime fixture hash mismatch: {path_key}"
            verified[path_key] = {"path": str(source), "sha256": digest}
        node_modules = Path(supplied["node_modules_path"])
        assert node_modules.is_dir(), "supplied dependency projection is unavailable"
        verified["node_modules_path"] = str(node_modules)
        verified["bun_executable"] = os.environ["OPENCODE_BUN"]
        return verified

    def _sanitized_environment(self) -> dict[str, str]:
        return {
            key: value
            for key, value in self.inner.environment.items()
            if key in {
                "HOME", "OPENCODE_TEST_HOME", "OPENCODE_CONFIG_DIR", "XDG_CONFIG_HOME",
                "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR",
                "LANG", "LC_ALL", "TZ", "OPENCODE_DISABLE_AUTOUPDATE",
                "OPENCODE_DISABLE_MODELS_FETCH", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL",
            }
        }

    def _owned_paths(self) -> dict[str, Path]:
        env = self.inner.environment
        config = Path(env["OPENCODE_CONFIG_DIR"])
        state = Path(env["XDG_STATE_HOME"]) / "opencode"
        data = Path(env["XDG_DATA_HOME"]) / "opencode"
        return {
            "config_service_local": config / "service-local.json",
            "config_service_local_tmp": config / "service-local.json.tmp",
            "config_legacy_service": config / "service.json",
            "config_legacy_service_tmp": config / "service.json.tmp",
            "state_service_local": state / "service-local.json",
            "state_legacy_service": state / "service.json",
            "data_database": data / "opencode-local.db",
            "data_database_wal": data / "opencode-local.db-wal",
            "data_database_shm": data / "opencode-local.db-shm",
        }

    def _snapshot(self) -> dict[str, object]:
        paths = self._owned_paths()
        facts = {name: self._node_fact(path, read_bytes=not name.startswith("data_database")) for name, path in paths.items()}
        state_dir = paths["state_service_local"].parent
        facts["state_registration_temporary_files"] = [
            self._node_fact(path, read_bytes=True)
            for pattern in ("service-local.json.tmp", "service.json.tmp")
            for path in sorted(state_dir.glob(pattern))
        ]
        config_file = Path(self.inner.environment["OPENCODE_CONFIG_DIR"]) / "opencode.json"
        facts["fixture_config"] = self._node_fact(config_file, read_bytes=True)
        return facts

    @staticmethod
    def _node_fact(path: Path, read_bytes: bool) -> dict[str, object]:
        fact: dict[str, object] = {"path": str(path), "exists": path.exists(), "is_symlink": path.is_symlink()}
        if not path.exists() and not path.is_symlink():
            return fact
        fact["kind"] = "directory" if path.is_dir() else "file"
        if read_bytes and path.is_file():
            content = path.read_bytes()
            fact["bytes_hex"] = content.hex()
            fact["sha256"] = hashlib.sha256(content).hexdigest()
        return fact

    def _operations(self) -> list[dict[str, object]]:
        return self.evidence["service_dispatch"]["operations"]

    def _save(self) -> None:
        if not self.evidence:
            return
        self.evidence_path = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]) / "service-dispatch-public-evidence.json"
        self.evidence_path.parent.mkdir(parents=True, exist_ok=True)
        self.evidence_path.write_text(json.dumps(self.evidence, indent=2, sort_keys=True) + "\n")

    @staticmethod
    def _assert_result(result: dict[str, object], expected: dict[str, object]) -> None:
        for key, value in expected.items():
            assert result.get(key) == value, f"public process result {key} mismatch"

    @staticmethod
    def _assert_process_facts(result: dict[str, object]) -> None:
        assert result.get("process_started") is True, "process did not start"
        assert result.get("reaped") is True, "process was not reaped"
        assert result.get("timed_out") is False, "process timed out"
        assert result.get("signal") is None, "process ended by signal"
        assert isinstance(result.get("exit"), int) and result.get("exit") >= 0, "process did not exit naturally"
        assert result.get("fallback_termination") in (None, ""), "fallback termination was used"
        assert result.get("fallback_cleanup_exhausted") is not True, "fallback cleanup was exhausted"
        assert result.get("elapsed_seconds", 31) <= 30, "process exceeded its time bound"

    @staticmethod
    def _assert_unchanged(operation: dict[str, object]) -> None:
        before = operation["before"]
        after = operation["after"]
        for name, old in before.items():
            new = after.get(name)
            assert old == new, f"owned service-local path changed: {name}"
            if name in {
                "config_service_local", "config_service_local_tmp", "config_legacy_service",
                "config_legacy_service_tmp", "state_service_local", "state_legacy_service",
                "data_database", "data_database_wal", "data_database_shm",
            }:
                assert old.get("exists") is False, f"owned service-local path was not initially absent: {name}"
            if name == "state_registration_temporary_files":
                assert old == [], "owned registration temporary files were not initially absent"


class TestServiceDispatch(unittest.TestCase):
    def test_service_dispatch_source_local(self) -> None:
        capture = ServiceDispatchCapture()
        try:
            capture.run_capture()
        finally:
            capture.close()
