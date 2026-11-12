"""M0.22 independent uninstall acceptance test and reusable capture fixture."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import time
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import test_mcp_list


class UninstallCapture:
    """Disposable-profile setup and evidence capture for the eight public cases."""

    case_calls = (
        ("UNINSTALL-C01", "main", ("uninstall", "--dry-run"), False),
        ("UNINSTALL-C02", "main", ("uninstall",), False),
        ("UNINSTALL-C03", "main", ("uninstall",), True),
        ("UNINSTALL-C04", "main", ("uninstall", "--force", "--keep-data", "--keep-config"), False),
        ("UNINSTALL-C05", "main", ("uninstall", "--force"), False),
        ("UNINSTALL-C06", "main", ("uninstall", "--force"), False),
        ("UNINSTALL-C07", "sibling", ("uninstall", "--force"), False),
        ("UNINSTALL-C08", "removal-error", ("uninstall", "--force"), False),
    )

    def __init__(self, test_case: unittest.TestCase):
        self.test_case = test_case
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.evidence = {}
        self.setup_complete = False
        self.artifact_dir = Path(os.environ.get("ROOT_TUI_ARTIFACT_DIR", "."))
        self.profiles = {}
        self.service_maybe_started = False
        self.reserved_port = None
        self.http_facts = []
        self.cli_facts = []
        self.ptys = []
        self.cleanup_errors = []
        self.failures = []
        self.service_facts = []
        self.helper_cleaned = False
        self.test_case.addCleanup(self._close_inner)
        self.inner.setUp()
        self.profile_roots = {"empty": self.inner.root / "project"}
        self.bootstrap = self.profile_roots["empty"]
        self.inner.profile_roots = self.profile_roots
        self.inner.bootstrap = self.bootstrap
        self.inner._configure_environment()
        self.inner._install_runtime()
        self.root = self.inner.root
        self.artifact_dir = self.inner.artifact_dir
        self.environment = self.inner.environment
        self.command = self.inner.command
        self.runtime = self.inner.runtime
        self.evidence = self.inner.evidence
        self.evidence_path = self.inner.evidence_path
        self.setup_complete = True
        self.oracle = json.loads((Path(__file__).parents[4] / "specs" / "rust-m0r1-uninstall-public-oracles.json").read_text(encoding="utf-8"))

    def run_capture(self):
        """Run the declared capture sequence; coordinator owns all execution."""
        self._require_owned_environment()
        manifest = self._manifest()
        self._create_profiles(manifest)
        self._snapshot_all("before-service")
        self._configure_service(manifest)
        self._seed_service_session()
        for case_id, profile_name, argv_tail, interactive in self.case_calls:
            self._record_case(case_id, profile_name, argv_tail, interactive)
        self._assert_service_processes()
        self._save()
        if self.failures:
            self.test_case.fail("public uninstall assertions failed:\n" + "\n".join(self.failures))
        return self.evidence

    def close(self):
        """Independently attempt owned service shutdown, restoration, and evidence save."""
        errors = []
        self._reap_ptys(errors)
        stop_attempted = self.service_maybe_started
        try:
            if self.service_maybe_started:
                result = self._service(("stop",), timeout=90)
                self._record("service-stop", result)
                if not self._natural_process(result, 90, 0):
                    errors.append("service-stop did not complete naturally")
        except BaseException as error:
            errors.append(f"service-stop: {type(error).__name__}: {error}")
        try:
            if stop_attempted:
                listener_fact = self._wait_listener_closed("cleanup", 10)
                self._record("service-cleanup-listener-witness", listener_fact)
                if not listener_fact["closed"] or not listener_fact["within_deadline"]:
                    errors.append("owned listener remained open after cleanup stop")
        except BaseException as error:
            errors.append(f"listener-cleanup: {type(error).__name__}: {error}")
        try:
            if self.profiles.get("removal-error"):
                locked_dir = self.profiles["removal-error"]["locked_dir"]
                if locked_dir.exists():
                    locked_dir.chmod(0o755)
                    if locked_dir.stat().st_mode & 0o777 != 0o755:
                        errors.append("locked directory mode was not restored to 0755")
        except BaseException as error:
            errors.append(f"permission-restore: {type(error).__name__}: {error}")
        try:
            self._save()
        except BaseException as error:
            errors.append(f"evidence-save: {type(error).__name__}: {error}")
        if errors:
            raise AssertionError("capture cleanup failed: " + "; ".join(errors))

    def _close_inner(self):
        failures = []
        try:
            self.close()
        except BaseException as error:
            failures.append(f"capture cleanup: {type(error).__name__}: {error}")
        cleanup_result = None
        try:
            cleanup_result = self.inner.doCleanups()
        except BaseException as error:
            failures.append(f"helper cleanup: {type(error).__name__}: {error}")
        self.helper_cleaned = True
        try:
            self._record("helper-cleanup-result", cleanup_result)
        except BaseException as error:
            failures.append(f"helper cleanup evidence: {type(error).__name__}: {error}")
        try:
            self._save()
        except BaseException as error:
            failures.append(f"final evidence save: {type(error).__name__}: {error}")
        if failures:
            raise AssertionError("; ".join(failures))
        self.test_case.assertTrue(cleanup_result)

    def _manifest(self):
        manifest_path = Path(__file__).parents[4] / "specs" / "fixtures" / "rust-m0r1-root-tui-c" / "artifacts.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in manifest["artifacts"]:
            source = Path(item["path"])
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            self.test_case.assertEqual(digest, item["sha256"])
        return manifest

    def _require_owned_environment(self):
        root = self.inner.root.resolve()
        artifact_dir = self.inner.artifact_dir.resolve()
        self.test_case.assertFalse(artifact_dir == root or root in artifact_dir.parents)
        if hasattr(os, "geteuid"):
            self.test_case.assertNotEqual(os.geteuid(), 0, "locked-file case requires an unprivileged runtime")
        self.test_case.assertTrue(self.inner.command)

    def _create_profiles(self, manifest):
        for profile_name in ("main", "sibling", "removal-error"):
            profile = self.root / "uninstall-profiles" / profile_name
            home = profile / "home"
            tmp = profile / "tmp"
            xdg = {name: profile / name for name in ("xdg-data", "xdg-cache", "xdg-config", "xdg-state")}
            for directory in (home / ".opencode" / "bin", tmp, *xdg.values(), xdg["xdg-config"] / "opencode"):
                directory.mkdir(parents=True, exist_ok=True)
            env = {
                "HOME": str(home),
                "OPENCODE_TEST_HOME": str(home),
                "XDG_DATA_HOME": str(xdg["xdg-data"]),
                "XDG_CACHE_HOME": str(xdg["xdg-cache"]),
                "XDG_CONFIG_HOME": str(xdg["xdg-config"]),
                "XDG_STATE_HOME": str(xdg["xdg-state"]),
                "OPENCODE_CONFIG_DIR": str(xdg["xdg-config"] / "opencode"),
                "TMPDIR": str(tmp),
                "LANG": "C.UTF-8",
                "LC_ALL": "C.UTF-8",
                "TZ": "UTC",
                "OPENCODE_DISABLE_AUTOUPDATE": "1",
                "OPENCODE_DISABLE_MODELS_FETCH": "1",
                "SHELL": "/bin/bash",
            }
            binary = home / ".opencode" / "bin" / "opencode"
            artifact = next(item for item in manifest["artifacts"] if item["profile"] == "a")
            shutil.copy2(artifact["path"], binary)
            binary.chmod(0o755)
            self.test_case.assertEqual(self._sha256(binary), artifact["sha256"])
            env["PATH"] = str(binary.parent) + os.pathsep + os.environ.get("PATH", "")
            self._seed_profile(home, xdg)
            self.profiles[profile_name] = {"root": profile, "home": home, "env": env, "binary": binary, "xdg": xdg}
            self._require_profile_owned(self.profiles[profile_name])
        sibling = self.profiles["sibling"]
        artifact_b = next(item for item in manifest["artifacts"] if item["profile"] == "b")
        sibling_binary = sibling["home"] / ".opencode" / "bin" / "opencode2"
        shutil.copy2(artifact_b["path"], sibling_binary)
        sibling_binary.chmod(0o755)
        self.test_case.assertEqual(self._sha256(sibling_binary), artifact_b["sha256"])
        error = self.profiles["removal-error"]
        locked_dir = error["xdg"]["xdg-data"] / "opencode" / "locked"
        locked_dir.mkdir(parents=True, exist_ok=True)
        locked = locked_dir / "keep.txt"
        locked.write_text("LOCKED_SENTINEL\n", encoding="utf-8")
        locked_dir.chmod(0o555)
        error["locked_dir"] = locked_dir
        error["locked"] = locked

    def _require_profile_owned(self, profile):
        root = self.root.resolve()
        paths = (
            profile["home"],
            profile["root"] / "tmp",
            profile["binary"],
            *profile["xdg"].values(),
            Path(profile["env"]["OPENCODE_CONFIG_DIR"]),
            Path(profile["env"]["TMPDIR"]),
        )
        for path in paths:
            resolved = path.resolve()
            self.test_case.assertTrue(resolved == root or root in resolved.parents, str(resolved))
        allowed = {"HOME", "OPENCODE_TEST_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "OPENCODE_CONFIG_DIR", "TMPDIR", "LANG", "LC_ALL", "TZ", "OPENCODE_DISABLE_AUTOUPDATE", "OPENCODE_DISABLE_MODELS_FETCH", "SHELL", "PATH"}
        self.test_case.assertEqual(set(profile["env"]), allowed)

    def _seed_profile(self, home, xdg):
        for base in xdg.values():
            appdir = base / "opencode"
            appdir.mkdir(parents=True, exist_ok=True)
            (appdir / "marker.txt").write_text("UNINSTALL_MARKER\n", encoding="utf-8")
        (xdg["xdg-config"] / "opencode" / "opencode.json").write_text("{}\n", encoding="utf-8")
        (home / ".bashrc").write_text(
            '# KEEP_HEAD\n# opencode\nexport PATH="$HOME/.opencode/bin:$PATH"\n'
            "export KEEP_UNINSTALL_SENTINEL=1\n# KEEP_TAIL\n",
            encoding="utf-8",
        )
        (home / "unrelated-sentinel.txt").write_text("UNRELATED_SENTINEL\n", encoding="utf-8")

    def _configure_service(self, manifest):
        profile = self.profiles["main"]
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            self.reserved_port = reservation.getsockname()[1]
            for args in (("set", "hostname", "127.0.0.1"), ("set", "port", str(self.reserved_port)), ("set", "password", "uninstall-owned-password")):
                self._record("service-set", self._service(args, profile=profile, timeout=90))
        self.service_maybe_started = True
        start = self._service(("start",), profile=profile, timeout=90)
        self._record("service-start", start)
        status = self._service(("status",), profile=profile, timeout=90)
        self._record("service-status", status)
        self.service_url = f"http://127.0.0.1:{self.reserved_port}"
        self.server_info = self._wait_ready(profile, "initial")
        self._expect(isinstance(self.server_info, dict), "initial service info is a JSON object")
        if isinstance(self.server_info, dict):
            self._expect(self.server_info.get("version") == "9.8.7", "initial service version is 9.8.7")
            self._expect(isinstance(self.server_info.get("pid"), int) and self.server_info["pid"] > 0, "initial service PID is positive")
            self._expect(self.service_url in json.dumps(self.server_info), "initial service info contains the owned URL")

    def _seed_service_session(self):
        info = self._http("POST", "/api/session", {"title": "UNINSTALL_KEEP_SESSION", "location": {"directory": str(self.bootstrap)}})
        self.session = info["data"]
        self.session_export = self._http("GET", f"/api/experimental/session/{self.session['id']}/export")
        self.active = self._http("GET", "/api/session/active")
        self._record("session-seed-export", self.session_export)
        self._record("session-seed-active", self.active)
        self._expect(isinstance(self.session, dict) and bool(self.session.get("id")), "public session creation returns an ID")
        self._expect(self.session_export.get("data", {}).get("messages") == [], "seed Session export has no messages")
        self._expect(self.active == {"data": {}}, "owned service has no active Session after seed")

    def _record_case(self, case_id, profile_name, argv_tail, interactive):
        profile = self.profiles[profile_name]
        argv = [str(profile["binary"]), *argv_tail]
        before = self._snapshot_profile(profile, case_id + "-before")
        identity_before = self.server_info if case_id in ("UNINSTALL-C01", "UNINSTALL-C02", "UNINSTALL-C03") else None
        if case_id == "UNINSTALL-C01":
            result = self.inner._run(argv, self.root, timeout=30, extra_env=profile["env"])
        elif interactive:
            result = self._pty(argv, profile)
        else:
            result = self.inner._run(argv, self.root, timeout=30, extra_env=profile["env"])
        self.cli_facts.append({"case_id": case_id, "profile": profile_name, "argv": argv, "interactive": interactive, "result": result})
        self._record("uninstall", self.cli_facts[-1])
        after = self._snapshot_profile(profile, case_id + "-after")
        if case_id in ("UNINSTALL-C01", "UNINSTALL-C02", "UNINSTALL-C03"):
            identity_after = self._http("GET", "/api/info")
            self._record("service-identity-after-" + case_id, identity_after)
            self._expect(identity_after == identity_before, case_id + " preserves service identity")
        self._assert_cli(case_id, profile, result)
        self._assert_effects(case_id, profile, before, after)
        if case_id == "UNINSTALL-C04":
            initial_identity = self.server_info
            witness = self._shutdown_witness("after-c04", result)
            self._expect(witness["shutdown_observed"], "C04 shuts down the owned service within 10 seconds")
            self._record("service-stop-after-c04-decision", {"manual_stop_needed": not witness["shutdown_observed"]})
            self.service_maybe_started = not witness["shutdown_observed"]
            if self.service_maybe_started:
                self.service_maybe_started = not self._manual_stop_and_witness(profile, "after-c04")
            self._record("service-restart-set-host", self._service(("set", "hostname", "127.0.0.1"), profile=profile, timeout=90))
            self._record("service-restart-set-port", self._service(("set", "port", str(self.reserved_port)), profile=profile, timeout=90))
            self._record("service-restart-set-password", self._service(("set", "password", "uninstall-owned-password"), profile=profile, timeout=90))
            self.service_maybe_started = True
            self._record("service-restart", self._service(("start",), profile=profile, timeout=90))
            restarted_identity = self._wait_ready(profile, "after-c04-restart")
            self._expect(isinstance(restarted_identity, dict) and restarted_identity.get("version") == "9.8.7", "C04 restart returns the owned service version")
            if isinstance(restarted_identity, dict):
                self._expect(isinstance(restarted_identity.get("pid"), int) and restarted_identity["pid"] > 0, "C04 restart has a positive service PID")
                self._expect(self.service_url in json.dumps(restarted_identity), "C04 restart reports the owned URL")
                self._expect(restarted_identity.get("pid") != (initial_identity or {}).get("pid"), "C04 restart has a new service process identity")
            retained = self._http("GET", f"/api/experimental/session/{self.session['id']}/export")
            self._record("session-export-after-c04-restart", retained)
            self._expect(retained == self.session_export, "complete Session export is unchanged after C04 restart")
            self._snapshot_profile(profile, "after-c04-restart")
        if case_id == "UNINSTALL-C05":
            witness = self._shutdown_witness("after-c05", result)
            self._expect(witness["shutdown_observed"], "C05 shuts down the owned service within 10 seconds")
            self._record("service-stop-after-c05-decision", {"manual_stop_needed": not witness["shutdown_observed"]})
            self.service_maybe_started = not witness["shutdown_observed"]
            if self.service_maybe_started:
                self.service_maybe_started = not self._manual_stop_and_witness(profile, "after-c05")
        if case_id == "UNINSTALL-C06":
            listening = self._listener_observed()
            self._record("service-listener-after-c06", {"listener_observed": listening})
            self._expect(not listening, "C06 leaves no owned service listener")

    def _snapshot_all(self, label):
        for profile_name, profile in self.profiles.items():
            self._snapshot_profile(profile, f"{label}-{profile_name}")

    def _expect(self, condition, message):
        if not condition:
            self.failures.append(message)

    def _assert_cli(self, case_id, profile, result):
        oracle_case = next(item for item in self.oracle["cases"] if item["id"] == case_id)
        lifecycle = self.oracle["lifecycle"]
        self._expect(self._natural_process(result, lifecycle["cli_seconds"], oracle_case["exit"]), case_id + " matches the natural lifecycle and expected exit")
        self._expect(result.get("completed_monotonic") is not None and result.get("completed_at_utc"), case_id + " records completion timestamps")
        self._expect(result.get("stderr") == oracle_case["stderr"], case_id + " stderr exactly matches the public oracle")
        normalized = re.sub(self.oracle["normalization"]["raw_spinner_regex"], "", result.get("stdout", ""))
        normalized = re.sub(self.oracle["normalization"]["ansi_csi_regex"], "", normalized)
        profile_root = str(profile["binary"].parents[3])
        normalized = normalized.replace(profile_root, "<PROFILE>")
        self._expect(normalized == oracle_case["stdout"], case_id + " entire normalized stdout exactly matches the public oracle")
        if case_id == "UNINSTALL-C03":
            self._expect(result.get("fallback_used") is False, "C03 local PTY used no fallback")
            self._expect(result.get("pty_combined_streams") is True, "C03 captures combined PTY streams")
            self._expect(result.get("terminal_dimensions") == {"rows": 24, "columns": 80}, "C03 PTY is 80x24")
            self._expect(result.get("pty_prompt_seen") is True, "C03 observed the real confirmation prompt")
            self._expect(result.get("pty_enter_sent") is True, "C03 sent physical Enter")
            self._expect(result.get("pty_input_hex") == "0d", "C03 sent carriage-return byte")
            self._expect(result.get("pty_eof") is True, "C03 drained PTY through EOF")
            self._expect(result.get("fallback_action") is None, "C03 used no termination fallback")

    def _assert_effects(self, case_id, profile, before, after):
        appdirs = ("xdg-data", "xdg-cache", "xdg-config", "xdg-state")
        marker = b"UNINSTALL_MARKER\n".hex()
        config = b"{}\n".hex()
        clean_shell = b"# KEEP_HEAD\nexport KEEP_UNINSTALL_SENTINEL=1\n# KEEP_TAIL\n".hex()
        self._expect(after["unrelated_sentinel"] == before["unrelated_sentinel"], case_id + " preserves unrelated sentinel bytes")
        self._expect(self._binary_preserved(before["binaries"]["opencode"], after["binaries"]["opencode"]), case_id + " preserves copied binary type, mode, and hash")
        if case_id in ("UNINSTALL-C01", "UNINSTALL-C02", "UNINSTALL-C03"):
            self._expect(before == after, case_id + " preserves all recorded profile fixtures")
            return
        if case_id == "UNINSTALL-C04":
            for name in ("xdg-data", "xdg-config"):
                self._expect(after[name]["appdir_exists"], "C04 retains " + name + " appdir")
                self._expect(after[name]["marker"] == marker, "C04 retains " + name + " marker")
            self._expect(after["xdg-config"]["config"] == config, "C04 retains config file bytes")
            for name in ("xdg-cache", "xdg-state"):
                self._expect(not after[name]["appdir_exists"], "C04 removes " + name + " appdir")
            self._expect(after["bashrc"] == clean_shell, "C04 removes the PATH block and preserves other shell lines")
            return
        if case_id == "UNINSTALL-C05":
            for name in appdirs:
                self._expect(not after[name]["appdir_exists"], "C05 removes " + name + " appdir")
            self._expect(after["bashrc"] == before["bashrc"], "C05 leaves the already-clean shell file unchanged")
            return
        if case_id == "UNINSTALL-C06":
            for name in appdirs:
                self._expect(not before[name]["appdir_exists"] and not after[name]["appdir_exists"], "C06 has no retained " + name + " appdir")
            self._expect(after["binaries"]["opencode"]["exists"], "C06 retains the copied binary")
            self._expect(after["bashrc"] == before["bashrc"] == clean_shell, "C06 preserves cleaned shell contents")
            return
        if case_id == "UNINSTALL-C07":
            for name in appdirs:
                self._expect(not after[name]["appdir_exists"], "C07 removes sibling profile " + name + " appdir")
            self._expect(after["binaries"] == before["binaries"], "C07 preserves both executable types and hashes")
            self._expect(self._binary_preserved(before["binaries"]["opencode2"], after["binaries"]["opencode2"]), "C07 preserves sibling binary type, mode, and hash")
            self._expect(after["binaries"]["opencode"]["exists"] and after["binaries"]["opencode2"]["exists"], "C07 preserves both sibling binaries")
            self._expect(after["bashrc"] == before["bashrc"], "C07 preserves the complete shared PATH shell file")
            return
        if case_id == "UNINSTALL-C08":
            data = after["xdg-data"]
            self._expect(data["appdir_exists"], "C08 retains data appdir after removal error")
            self._expect(data["locked_dir_exists"] and data["locked_dir_mode"] == "0o555", "C08 leaves the locked directory read-only")
            self._expect(data["locked_sentinel"] == b"LOCKED_SENTINEL\n".hex(), "C08 preserves the locked sentinel bytes")
            for name in ("xdg-cache", "xdg-config", "xdg-state"):
                self._expect(not after[name]["appdir_exists"], "C08 continues cleanup of " + name)
            self._expect(after["bashrc"] == clean_shell, "C08 continues PATH cleanup")
            self._expect(self._binary_preserved(before["binaries"]["opencode"], after["binaries"]["opencode"]), "C08 retains copied binary type, mode, and hash")

    def _binary_preserved(self, before, after):
        return (
            before["exists"] is True
            and before["is_file"] is True
            and before["is_symlink"] is False
            and before["executable"] is True
            and after["exists"] is True
            and after["is_file"] is True
            and after["is_symlink"] is False
            and after["executable"] is True
            and after["mode"] == before["mode"]
            and after["sha256"] == before["sha256"]
        )

    def _assert_service_processes(self):
        for fact in self.service_facts:
            result = fact["result"]
            label = "service " + " ".join(fact["args"])
            self._expect(self._natural_process(result, 90, 0), label + " completed naturally within service deadline")
            self._expect(result.get("completed_monotonic") is not None and result.get("completed_at_utc"), label + " records completion timestamps")
            if fact["args"] and fact["args"][0] == "set":
                self._expect(result.get("exit") == 0 and result.get("stdout") == "" and result.get("stderr") == "", label + " succeeds with empty streams")
            if fact["args"] and fact["args"][0] in ("start", "status"):
                self._expect(result.get("exit") == 0 and result.get("stdout") == self.service_url + "\n" and result.get("stderr") == "", label + " reports the owned URL")
            if fact["args"] and fact["args"][0] == "stop":
                self._expect(result.get("exit") == 0, label + " exits successfully")

    def _snapshot_profile(self, profile, label):
        snapshot = {}
        for name, base in profile["xdg"].items():
            appdir = base / "opencode"
            snapshot[name] = {
                "appdir_path": str(appdir),
                "appdir_exists": appdir.exists(),
                "marker_path": str(appdir / "marker.txt"),
                "marker": self._read_bytes(appdir / "marker.txt"),
                "config_path": str(appdir / "opencode.json"),
                "config": self._read_bytes(appdir / "opencode.json"),
                "locked_dir_path": str(appdir / "locked"),
                "locked_dir_exists": (appdir / "locked").exists(),
                "locked_dir_mode": oct((appdir / "locked").stat().st_mode & 0o777) if (appdir / "locked").exists() else None,
                "locked_sentinel_path": str(appdir / "locked" / "keep.txt"),
                "locked_sentinel": self._read_bytes(appdir / "locked" / "keep.txt"),
            }
        snapshot["binaries"] = {
            profile["binary"].name: self._binary_fact(profile["binary"]),
            "opencode2": self._binary_fact(profile["binary"].parent / "opencode2"),
        }
        snapshot["binary_paths"] = {"opencode": str(profile["binary"]), "opencode2": str(profile["binary"].parent / "opencode2")}
        snapshot["bashrc_path"] = str(profile["home"] / ".bashrc")
        snapshot["bashrc"] = self._read_bytes(profile["home"] / ".bashrc")
        snapshot["unrelated_sentinel"] = self._read_bytes(profile["home"] / "unrelated-sentinel.txt")
        self._record(label, snapshot)
        return snapshot

    def _read_bytes(self, path):
        return path.read_bytes().hex() if path.is_file() else None

    def _sha256(self, path):
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

    def _binary_fact(self, path):
        return {
            "exists": path.exists(),
            "is_file": path.is_file(),
            "is_symlink": path.is_symlink(),
            "executable": bool(path.stat().st_mode & 0o111) if path.exists() else False,
            "mode": oct(path.stat().st_mode & 0o777) if path.exists() else None,
            "sha256": self._sha256(path),
        }

    def _wait_ready(self, profile, label, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                response = self._http("GET", "/api/info", timeout=min(2, max(0.1, deadline - time.monotonic())), retry_503=True)
                if response is None:
                    time.sleep(0.2)
                    continue
                self._record("service-ready", {"label": label, "response": response})
                self.server_info = response
                return response
            except (AssertionError, ValueError):
                time.sleep(0.2)
                continue
        self._record("service-ready-timeout", {"label": label, "timeout_seconds": timeout})
        return None

    def _shutdown_witness(self, label, cli_result):
        completed = cli_result.get("completed_monotonic", time.monotonic())
        deadline = min(time.monotonic() + 10, completed + 10)
        observations = []
        while time.monotonic() < deadline:
            connected = self._listener_observed(min(0.25, max(0.01, deadline - time.monotonic())))
            observations.append({"monotonic": time.monotonic(), "listener_observed": connected})
            if not connected:
                break
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        pid = self.server_info.get("pid") if isinstance(self.server_info, dict) else None
        fact = {"label": label, "pid": pid, "elapsed_since_completion": time.monotonic() - completed, "observations": observations, "shutdown_observed": bool(observations and not observations[-1]["listener_observed"])}
        self._record("service-shutdown-witness", fact)
        return fact

    def _listener_observed(self, timeout=0.25):
        with socket.socket() as probe:
            probe.settimeout(timeout)
            return probe.connect_ex(("127.0.0.1", self.reserved_port)) == 0

    def _manual_stop_and_witness(self, profile, label):
        result = self._service(("stop",), profile=profile, timeout=90)
        self._record("service-manual-stop-" + label, result)
        listener_fact = self._wait_listener_closed(label, 10)
        self._record("service-manual-stop-listener-" + label, listener_fact)
        self._expect(self._natural_process(result, 90, 0), label + " manual stop exits naturally with status 0")
        self._expect(listener_fact["closed"] and listener_fact["within_deadline"], label + " manual stop closes listener within 10 seconds")
        return listener_fact["closed"] and listener_fact["within_deadline"]

    def _wait_listener_closed(self, label, timeout):
        started = time.monotonic()
        deadline = started + timeout
        observations = []
        while time.monotonic() < deadline:
            listening = self._listener_observed(min(0.25, max(0.01, deadline - time.monotonic())))
            observations.append({"monotonic": time.monotonic(), "listener_observed": listening})
            if not listening:
                break
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        completed = time.monotonic()
        return {"label": label, "closed": bool(observations and not observations[-1]["listener_observed"]), "elapsed_seconds": completed - started, "within_deadline": completed - started <= timeout, "observations": observations}

    def _natural_process(self, result, timeout, expected_exit):
        return (
            result.get("process_started") is True
            and result.get("reaped") is True
            and result.get("exit") == expected_exit
            and result.get("timed_out") is False
            and result.get("signal") is None
            and not result.get("fallback_termination")
            and result.get("fallback_cleanup_exhausted") is not True
            and result.get("elapsed_seconds", timeout + 1) <= timeout
        )

    def _service(self, args, profile=None, timeout=90):
        target = profile or self.profiles["main"]
        result = self.inner._run([str(target["binary"]), "service", *args], self.root, timeout=timeout, extra_env=target["env"])
        self.service_facts.append({"args": list(args), "profile": target["root"].name, "result": result})
        return result

    def _http(self, method, path, payload=None, timeout=10, retry_503=False):
        import base64

        body = None if payload is None else json.dumps(payload).encode("utf-8")
        target = urlsplit(self.service_url)
        started = time.monotonic()
        deadline = started + timeout
        connection = http.client.HTTPConnection(target.hostname, target.port, timeout=timeout)
        headers = {"Authorization": "Basic " + base64.b64encode(b"opencode:uninstall-owned-password").decode("ascii")}
        if body is not None:
            headers["Content-Type"] = "application/json"
        fact = {"method": method, "path": path, "started_monotonic": started, "status": None, "error": None}
        response_bytes = bytearray()
        response = None
        try:
            connection.request(method, path, body=body, headers=headers)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("HTTP total deadline exceeded before response")
            if connection.sock:
                connection.sock.settimeout(remaining)
            response = connection.getresponse()
            fact["status"] = response.status
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("HTTP total deadline exceeded while reading body")
                if connection.sock:
                    connection.sock.settimeout(remaining)
                chunk = response.read1(4096)
                if not chunk:
                    break
                response_bytes.extend(chunk)
        except http.client.IncompleteRead as error:
            response_bytes.extend(error.partial)
            fact["error"] = f"{type(error).__name__}: {error}"
            fact["read_error"] = fact["error"]
            if response is not None:
                fact["status"] = response.status
        except (http.client.HTTPException, TimeoutError, OSError) as error:
            fact["error"] = f"{type(error).__name__}: {error}"
            fact["read_error"] = fact["error"]
            if response is not None:
                fact["status"] = response.status
        finally:
            connection.close()
        fact["body_bytes_hex"] = bytes(response_bytes).hex()
        fact["body"] = bytes(response_bytes).decode("utf-8", errors="replace")
        fact["elapsed_seconds"] = time.monotonic() - started
        fact["timed_out"] = isinstance(fact.get("error"), str) and "TimeoutError" in fact["error"]
        fact["within_deadline"] = fact["elapsed_seconds"] <= timeout
        if not fact["within_deadline"] and fact["error"] is None:
            fact["error"] = "HTTP total deadline exceeded"
            fact["timed_out"] = True
        self.http_facts.append(fact)
        self._record("http", fact)
        self._expect(fact["within_deadline"], f"public HTTP {method} {path} completes connection and body read within {timeout}s")
        if fact.get("status") == 503 and retry_503:
            self.test_case.assertIsNone(fact["error"], f"public HTTP {method} {path} read failed")
            return None
        self._expect(fact.get("status") == 200, f"public HTTP {method} {path} returns 200")
        self.test_case.assertIsNone(fact["error"], f"public HTTP {method} {path} failed")
        return json.loads(fact["body"])

    def _reap_ptys(self, errors):
        for record in self.ptys:
            process = record.get("process")
            try:
                if process is not None and process.poll() is None:
                    process.kill()
                    record["cleanup_action"] = "kill"
                if process is not None:
                    record["cleanup_exit"] = process.wait(timeout=10)
                self._record("pty-cleanup", {"cleanup_action": record.get("cleanup_action"), "cleanup_exit": record.get("cleanup_exit"), "reaped": process is None or process.poll() is not None})
            except BaseException as error:
                errors.append(f"pty-reap: {type(error).__name__}: {error}")
            for fd_name in ("master", "slave"):
                fd = record.get(fd_name)
                if fd is None:
                    continue
                try:
                    os.close(fd)
                except OSError:
                    pass

    def _pty(self, argv, profile):
        import errno
        import fcntl
        import pty
        import select
        import struct
        import termios
        import tty

        started = time.monotonic()
        master, slave = pty.openpty()
        record = {"master": master, "slave": slave, "process": None}
        self.ptys.append(record)
        tty.setraw(slave)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        actual_rows, actual_columns, _, _ = struct.unpack("HHHH", fcntl.ioctl(slave, termios.TIOCGWINSZ, b"\0" * 8))
        dimensions = {"rows": actual_rows, "columns": actual_columns}
        output = bytearray()
        prompt = b"Are you sure you want to uninstall?"
        sent = False
        input_bytes = bytearray()
        eof = False
        timed_out = False
        operation_error = None
        process = None
        try:
            process = subprocess.Popen(argv, cwd=self.root, env={**profile["env"], "TERM": "xterm-256color"}, stdin=slave, stdout=slave, stderr=slave, close_fds=True)
            record["process"] = process
            os.close(slave)
            record["slave"] = None
        except OSError as error:
            operation_error = f"launch: {type(error).__name__}: {error}"
        if process is not None:
            os.set_blocking(master, False)
            deadline = started + 30
            try:
                while time.monotonic() < deadline:
                    ready, _, _ = select.select([master], [], [], min(0.2, max(0, deadline - time.monotonic())))
                    if ready:
                        try:
                            chunk = os.read(master, 4096)
                        except OSError as error:
                            if error.errno == errno.EIO:
                                if process.poll() is not None:
                                    eof = True
                                else:
                                    operation_error = "PTY EIO before child completion"
                                break
                            if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                                continue
                            raise
                        if not chunk:
                            eof = True
                            break
                        output.extend(chunk)
                        if not sent and prompt in output:
                            enter = b"\r"
                            os.write(master, enter)
                            input_bytes.extend(enter)
                            sent = True
                    if process.poll() is not None and not ready:
                        break
            except BaseException as error:
                operation_error = f"pty-read: {type(error).__name__}: {error}"
            timed_out = process.poll() is None and time.monotonic() >= deadline
            fallback_action = None
            if process.poll() is None and (timed_out or operation_error):
                try:
                    process.kill()
                    fallback_action = "kill"
                except OSError as error:
                    operation_error = f"{operation_error or 'pty-read'}; kill: {type(error).__name__}: {error}"
            try:
                exit_code = process.wait(timeout=10)
                reaped = True
            except (subprocess.TimeoutExpired, OSError) as error:
                exit_code = None
                reaped = False
                operation_error = f"{operation_error or 'pty-run'}; wait: {type(error).__name__}: {error}"
            drain_deadline = time.monotonic() + 2
            while not eof and time.monotonic() < drain_deadline:
                try:
                    ready, _, _ = select.select([master], [], [], 0.1)
                    if not ready:
                        continue
                    chunk = os.read(master, 4096)
                except OSError as error:
                    if error.errno == errno.EIO:
                        eof = True
                        break
                    if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                        continue
                    operation_error = f"{operation_error or 'pty-drain'}; {type(error).__name__}: {error}"
                    break
                if not chunk:
                    eof = True
                    break
                output.extend(chunk)
        else:
            exit_code = None
            reaped = False
        for fd_name in ("master", "slave"):
            fd = record.get(fd_name)
            if fd is None:
                continue
            try:
                os.close(fd)
            except OSError as error:
                operation_error = f"{operation_error or 'pty-close'}; {type(error).__name__}: {error}"
            record[fd_name] = None
        completed = time.monotonic()
        result = {
            "process_started": process is not None,
            "exit": exit_code,
            "stdout": output.decode("utf-8", errors="replace"),
            "stderr": "",
            "timed_out": timed_out,
            "reaped": reaped,
            "signal": -exit_code if exit_code is not None and exit_code < 0 else None,
            "elapsed_seconds": completed - started,
            "completed_monotonic": completed,
            "completed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "pty_prompt_seen": prompt in output,
            "pty_enter_sent": sent,
            "pty_input_hex": bytes(input_bytes).hex(),
            "pty_raw": bytes(output).hex(),
            "pty_eof": eof,
            "pty_combined_streams": True,
            "operation_error": operation_error,
            "fallback_used": process is not None and fallback_action is not None,
            "fallback_action": fallback_action if process is not None else None,
            "terminal_dimensions": dimensions,
        }
        self._record("pty-result", result)
        return result

    def _record(self, name, value):
        self.evidence.setdefault("uninstall", {}).setdefault(name, []).append(value)
        self._save()

    def _save(self):
        if not self.setup_complete:
            return
        self.evidence.setdefault("uninstall", {})["cli_calls"] = self.cli_facts
        self.evidence["uninstall"]["http_calls"] = self.http_facts
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        (self.artifact_dir / "uninstall-public-evidence.json").write_text(
            json.dumps(self.evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if not self.helper_cleaned:
            self.inner._save_evidence()


class TestUninstall(unittest.TestCase):
    def test_uninstall_reference(self):
        UninstallCapture(self).run_capture()
