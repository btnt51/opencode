"""Public capture scaffold for the eight original compiled service channels.

Root runs this capture through ServiceChannelsCapture directly. Semantic unittest
acceptance remains disabled until the captured CLI oracle is supplied publicly.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import socket
import stat
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import test_mcp_list


PROFILES = {
    "c1": ("latest", "service.json"),
    "c2": ("beta", "service.json"),
    "c3": ("next", "service.json"),
    "c4": ("prod", "service-prod.json"),
    "c5": ("feature/a", "service-feature-a.json"),
    "c6": ("feature?a", "service-feature-a.json"),
}
SERVICE_FILENAMES = sorted({name for _, name in PROFILES.values()} | {"service-local.json"})

CASES = (
    {"id": "B01", "profiles": ("c1",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B02", "profiles": ("c2",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B03", "profiles": ("c3",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B04", "profiles": ("c4",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B05", "profiles": ("c5",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B06", "profiles": ("c6",), "operations": ("get", "start", "status", "start", "restart", "stop", "status")},
    {"id": "B07", "profiles": ("c1", "c2", "c3"), "operations": (("c1", "start"), ("c2", "start"), ("c3", "restart"), ("c1", "stop"), ("c1", "status"))},
    {"id": "B08", "profiles": ("c5", "c6"), "operations": (("c5", "start"), ("c6", "start"), ("c6", "restart"), ("c6", "stop"), ("c5", "status"))},
)

ORACLE_PATH = Path("/home/btnt51/ai/opencode/rust/target/continuation-worktree/specs/rust-m0r1-service-channels-public-oracles.json")
CONFIG_PASSWORD = "service-channels-test-password"
CONFIG_HOST = "127.0.0.1"
CONFIG_CORS = ["https://service-channels.example.test"]
HTTP_DEADLINE = 5
READY_DEADLINE = 15
POST_STOP_DEADLINE = 10
CLI_TIMEOUT = {"start": 150, "restart": 150, "stop": 90, "other": 30}


class ServiceChannelsCapture:
    """Reusable capture interface for the coordinator's runtime operation."""

    def __init__(self):
        self.inner = test_mcp_list.TestMcpList("test_three_profiles")
        self.inner.addCleanup(self._save)
        self.artifact_dir = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"])
        self.ready = False
        self.setup_done = False
        self.setup_attempted = False
        self.closed = False
        self.root = None
        self.evidence = None
        self.evidence_path = None
        self.case_data = {}
        self.scenario_cleanups = {}
        self.artifacts = {}
        self.artifact_initial_facts = []

    def start(self):
        """Set up the documented helper and prepare the eight isolated fixtures."""
        self.setup_attempted = True
        try:
            self.inner.setUp()
        except BaseException as error:
            self._bind_failed_setup_evidence(error)
            raise
        self.setup_done = True
        self._bind_evidence()
        try:
            self.root = self.inner.root
            bootstrap = self.root / "project"
            self.inner.profile_roots = {"empty": bootstrap}
            self.inner.bootstrap = bootstrap
            self.evidence.setdefault("profiles", {}).setdefault("empty", {})["cwd"] = str(bootstrap)
            self.evidence["service_channels"].setdefault("profiles", {}).setdefault("empty", {})["cwd"] = str(bootstrap)
            self._save()
            self.inner._configure_environment()
            self.inner._install_runtime()
            self._prepare_capture()
        except BaseException as error:
            self.evidence["service_channels"]["setup_error"] = {"type": type(error).__name__, "message": str(error)}
            try:
                self._save()
            except BaseException as save_error:
                self.evidence["service_channels"]["setup_error_save_error"] = str(save_error)
            raise
        return self

    def _bind_evidence(self):
        self.evidence = self.inner.evidence
        self.evidence_path = self.inner.evidence_path
        service = self.evidence.setdefault("service_channels", {})
        service.setdefault("capture_schema", "M0.23.b-public-capture-v1")
        service.setdefault("oracle_status", "frozen-public-oracles-v1.0.3")
        service.setdefault("cases", [])
        service.setdefault("captured_case_count", 0)
        service.setdefault("completed_case_count", 0)
        self.ready = True

    def _bind_failed_setup_evidence(self, error):
        self.setup_done = False
        self.root = None
        try:
            self.evidence = self.inner.evidence
            helper_evidence_available = True
        except AttributeError:
            self.evidence = {"profiles": {}}
            helper_evidence_available = False
        try:
            self.evidence_path = self.inner.evidence_path
        except AttributeError:
            self.evidence_path = None
        service = self.evidence.setdefault("service_channels", {})
        service.setdefault("capture_schema", "M0.23.b-public-capture-v1")
        service["setup_error"] = {"type": type(error).__name__, "message": str(error)}
        service["evidence_source_available"] = helper_evidence_available
        service.setdefault("cases", [])
        service.setdefault("captured_case_count", 0)
        service.setdefault("completed_case_count", 0)
        self.ready = True
        try:
            self._save()
        except BaseException as save_error:
            service["setup_error_save_error"] = str(save_error)

    def _prepare_capture(self):
        manifest_path = Path(os.environ["ROOT_SERVICE_CHANNEL_ARTIFACTS_JSON_PATH"])
        manifest_hash = os.environ["ROOT_SERVICE_CHANNEL_ARTIFACTS_SHA256"]
        manifest_bytes = manifest_path.read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != manifest_hash:
            raise AssertionError("artifact manifest hash differs from supplied SHA256")
        manifest = json.loads(manifest_bytes)
        expected = {profile for profile in PROFILES}
        artifacts = {item["profile"]: item for item in manifest["artifacts"]}
        self.artifacts = artifacts
        if set(artifacts) != expected:
            raise AssertionError("artifact manifest does not contain exactly profiles c1-c6")
        for profile, (channel, _) in PROFILES.items():
            artifact = artifacts[profile]
            path = Path(artifact["path"])
            info = path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_size != artifact["size"]:
                raise AssertionError(f"artifact metadata mismatch for {profile}")
            if stat.S_IMODE(info.st_mode) != artifact["mode"] or not os.access(path, os.X_OK):
                raise AssertionError(f"artifact mode mismatch for {profile}")
            if hashlib.sha256(path.read_bytes()).hexdigest() != artifact["sha256"]:
                raise AssertionError(f"artifact SHA256 mismatch for {profile}")
            if artifact["channel"] != channel or artifact["version"] != "9.8.9":
                raise AssertionError(f"artifact identity mismatch for {profile}")
            artifact["artifact_path"] = str(path)
            self.artifact_initial_facts.append(
                {"profile": profile, "sha256": artifact["sha256"], "size": info.st_size, "mode": stat.S_IMODE(info.st_mode)}
            )
        self.evidence["service_channels"].update(
            {
                "manifest_sha256": manifest_hash,
                "artifact_manifest": [
                    {key: artifact[key] for key in ("profile", "channel", "version", "path", "sha256", "size", "mode")}
                    for artifact in manifest["artifacts"]
                ],
            }
        )
        for case in CASES:
            self._prepare_case(case)
        self._save()

    def run_capture(self):
        """Capture operations and public HTTP observations; do not assert pending CLI oracles."""
        service = self.evidence["service_channels"]
        for case in service["cases"]:
            try:
                self._run_case(case)
            except BaseException as error:
                case["capture_error"] = {"type": type(error).__name__, "message": str(error)}
                self._save()
            finally:
                try:
                    self._cleanup_case(case)
                except BaseException as error:
                    case.setdefault("cleanup_errors", []).append({"type": type(error).__name__, "message": str(error)})
                else:
                    case["cleanup_complete"] = True
                self._save()
            if case.get("capture_error") is None:
                if case.get("cleanup_errors"):
                    case["capture_error"] = {"type": "CleanupError", "message": "public cleanup observations failed"}
                else:
                    service["completed_case_count"] += 1
            service["captured_case_count"] += 1
            self._save()
        return service

    def close(self):
        """Attempt remaining stops, helper cleanup, artifact audit, and final save."""
        if self.closed:
            return self.evidence["service_channels"].get("helper_cleanup_result") if self.evidence else None
        self.closed = True
        if not self.setup_done:
            if not self.setup_attempted:
                return None
            try:
                result = self.inner.doCleanups()
            except BaseException as error:
                result = False
                self.evidence["service_channels"]["helper_cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
            self.evidence["service_channels"]["helper_cleanup_result"] = result
            try:
                self._save()
            except BaseException as error:
                self.evidence["service_channels"]["final_save_error"] = {"type": type(error).__name__, "message": str(error)}
                target = self.artifact_dir / "service-channels-public-evidence.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(self.evidence, indent=2, sort_keys=True) + "\n")
            return result
        if self.evidence is None:
            self.evidence = {"profiles": {}}
            self.evidence_path = None
            service = self.evidence.setdefault("service_channels", {})
            service.update(
                {
                    "capture_schema": "M0.23.b-public-capture-v1",
                    "evidence_source_available": False,
                    "cases": [],
                    "captured_case_count": 0,
                    "completed_case_count": 0,
                    "setup_error": {"type": "EvidenceUnavailable", "message": "helper evidence was unavailable after setUp"},
                }
            )
            self.ready = True
        service = self.evidence["service_channels"]
        service["close_cleanup_errors"] = []
        for case in service["cases"]:
            if not case.get("cleanup_complete"):
                try:
                    self._cleanup_case(case)
                    case["cleanup_complete"] = True
                except BaseException as error:
                    service["close_cleanup_errors"].append({"case": case["id"], "type": type(error).__name__, "message": str(error)})
        try:
            result = self.inner.doCleanups()
        except BaseException as error:
            result = False
            service["helper_cleanup_error"] = {"type": type(error).__name__, "message": str(error)}
        service["helper_cleanup_result"] = result
        service["artifact_initial_facts"] = self.artifact_initial_facts
        service["artifact_final_facts"] = []
        for profile, artifact in self.artifacts.items():
            try:
                path = Path(artifact["artifact_path"])
                info = path.stat()
                service["artifact_final_facts"].append(
                    {"profile": profile, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": info.st_size, "mode": stat.S_IMODE(info.st_mode)}
                )
            except BaseException as error:
                service["artifact_final_facts"].append({"profile": profile, "error": str(error)})
        try:
            self._save()
        except BaseException as error:
            service["final_save_error"] = {"type": type(error).__name__, "message": str(error)}
            target = self.artifact_dir / "service-channels-public-evidence.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(self.evidence, indent=2, sort_keys=True) + "\n")
        return result

    def _prepare_case(self, definition):
        case_root = self.root / "service-channels" / definition["id"]
        profile_roots = {}
        shared = definition["id"] in ("B07", "B08")
        shared_q = case_root / "shared"
        if shared:
            for name in ("home", "config", "state", "data", "cache", "xdg-config", "tmp"):
                (shared_q / name).mkdir(parents=True, exist_ok=True)
        self._reservations = getattr(self, "_reservations", {})
        shared_port = self._reserve_port(shared_q) if shared else None
        for profile in definition["profiles"]:
            channel, filename = PROFILES[profile]
            q = shared_q if shared else case_root / profile
            if not shared:
                for name in ("home", "config", "state", "data", "cache", "xdg-config", "tmp"):
                    (q / name).mkdir(parents=True, exist_ok=True)
            marker = "shared" if definition["id"] == "B07" else "collision" if definition["id"] == "B08" else channel
            port = shared_port if shared else self._reserve_port(q)
            config = {
                "hostname": CONFIG_HOST,
                "port": port,
                "password": CONFIG_PASSWORD,
                "cors": CONFIG_CORS,
                "env": {"M023_CHANNEL_MARKER": marker},
            }
            config_path = q / "config" / filename
            config_bytes = (json.dumps(config, indent=2) + "\n").encode()
            config_path.write_bytes(config_bytes)
            config_path.chmod(0o600)
            registration_path = q / "state" / "opencode" / filename
            registration_path.parent.mkdir(parents=True, exist_ok=True)
            profile_roots[profile] = {
                "channel": channel,
                "root": q,
                "artifact_path": self.artifacts[profile]["artifact_path"],
                "config_path": config_path,
                "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
                "config_bytes": config_bytes,
                "registration_path": registration_path,
                "port": port,
                "url": f"http://127.0.0.1:{port}",
                "marker": marker,
                "reservation": self._reservations[str(q)],
            }
        case = {
            "id": definition["id"],
            "profiles": {
                profile: {
                    "channel": data["channel"],
                    "config_path": str(data["config_path"]),
                    "config_sha256": data["config_sha256"],
                    "registration_path": str(data["registration_path"]),
                    "port": data["port"],
                    "url": data["url"],
                    "marker": data["marker"],
                    "artifact_path": data["artifact_path"],
                }
                for profile, data in profile_roots.items()
            },
            "operations": list(definition["operations"]),
            "records": [],
            "http": [],
            "cleanup": [],
            "initial_status": None,
            "capture_error": None,
            "cleanup_profiles": list(definition["profiles"]),
            "action_counts": {},
            "snapshots_before": {},
        }
        for profile, data in profile_roots.items():
            sentinel = data["root"] / "unrelated-sentinel.txt"
            sentinel_bytes = f"{definition['id']}:{'shared' if shared else profile}:unchanged\n".encode()
            sentinel.write_bytes(sentinel_bytes)
            data["sentinel_path"] = sentinel
            data["sentinel_bytes"] = sentinel_bytes
            q = data["root"]
            config_names = SERVICE_FILENAMES
            config_nodes = {
                name: self._node_kind(q / "config" / name)
                for name in config_names
            }
            registration_nodes = {
                name: self._node_kind(q / "state" / "opencode" / name)
                for name in config_names
            }
            case["snapshots_before"][profile] = {
                "config_nodes": config_nodes,
                "config_mode": stat.S_IMODE(data["config_path"].stat().st_mode),
                "registration_nodes": registration_nodes,
                "sentinel_sha256": hashlib.sha256(sentinel_bytes).hexdigest(),
                "tmp_nodes": self._directory_nodes(q / "tmp"),
                "database_nodes": self._database_nodes(q / "state" / "opencode"),
            }
        self.case_data[definition["id"]] = profile_roots
        self.evidence["service_channels"]["cases"].append(case)
        self.scenario_cleanups[case["id"]] = []
        for profile in definition["profiles"]:
            self.scenario_cleanups[case["id"]].append(
                lambda case=case, profile=profile: self._stop_profile(case, profile)
            )
        primary = definition["profiles"][0]
        source_preflight = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        runtime = json.loads(os.environ["ROOT_TUI_SOURCE_RUNTIME_JSON"])
        preflight = self.inner._run(source_preflight, self.root / "project", timeout=30, extra_env=None)
        case["source_preflight"] = {
            "argv": source_preflight,
            "cwd": str(self.root / "project"),
            "runtime": runtime,
            "requested_timeout": 30,
            **preflight,
        }
        self._save()
        version = self._cli(case, primary, ("--version",), 30, label="version")
        case["artifact_version"] = version
        case["initial_status"] = self._cli(case, primary, ("service", "status"), 30, label="initial_status")

    def _run_case(self, case):
        profiles = self.case_data[case["id"]]
        operations = case["operations"]
        for operation_index, operation in enumerate(operations):
            if isinstance(operation, tuple):
                profile, action = operation
            else:
                profile = next(iter(profiles))
                action = operation
            if action == "get":
                self._cli(case, profile, ("service", "get", "env", "M023_CHANNEL_MARKER"), 30, label="get")
                continue
            if action in ("start", "restart"):
                profiles[profile]["reservation"].close()
            if action in ("start", "restart"):
                count = case["action_counts"].get(action, 0)
                label = "restart" if action == "restart" else "start" if count == 0 else "repeat_start"
                case["action_counts"][action] = count + 1
                record = self._cli(case, profile, ("service", action), CLI_TIMEOUT[action], label=label)
                self._health(case, profile, action, record)
                continue
            if action == "status":
                label = "final_status" if operation_index == len(operations) - 1 else "status_live"
                self._cli(case, profile, ("service", "status"), 30, label=label)
                continue
            if action == "stop":
                record = self._cli(case, profile, ("service", "stop"), CLI_TIMEOUT[action], label="stop")
                self._listener(case, profile, expected_unreachable=True, purpose="after_stop")
                continue
            raise AssertionError(f"unknown public operation {action}")

    def _cli(self, case, profile, args, timeout, label="setup"):
        data = self.case_data[case["id"]][profile]
        env = {
            "OPENCODE_TEST_HOME": str(data["root"] / "home"),
            "OPENCODE_CONFIG_DIR": str(data["root"] / "config"),
            "XDG_STATE_HOME": str(data["root"] / "state"),
            "XDG_DATA_HOME": str(data["root"] / "data"),
            "XDG_CACHE_HOME": str(data["root"] / "cache"),
            "XDG_CONFIG_HOME": str(data["root"] / "xdg-config"),
            "TMPDIR": str(data["root"] / "tmp"),
            "TMP": str(data["root"] / "tmp"),
            "TEMP": str(data["root"] / "tmp"),
        }
        argv = [data["artifact_path"]] + list(args)
        record = self.inner._run(argv, self.root / "project", timeout=timeout, extra_env=env)
        observed = {"label": label, "profile": profile, "argv": argv, "cwd": str(self.root / "project"), "requested_timeout": timeout, **record}
        case["records"].append(observed)
        self._save()
        return observed

    def _health(self, case, profile, action, record):
        data = self.case_data[case["id"]][profile]
        try:
            registration_bytes = data["registration_path"].read_bytes()
        except OSError as error:
            case.setdefault("registrations", []).append(
                {"profile": profile, "path": str(data["registration_path"]), "read_error": str(error)}
            )
            self._save()
            raise
        registration_record = {
            "profile": profile,
            "action": action,
            "path": str(data["registration_path"]),
            "sha256": hashlib.sha256(registration_bytes).hexdigest(),
            "body_hex": registration_bytes.hex(),
        }
        case.setdefault("registrations", []).append(registration_record)
        self._save()
        registration = json.loads(registration_bytes)
        registration_record["registration"] = registration
        self._save()
        if not isinstance(registration, dict):
            raise AssertionError("service registration is not a JSON object")
        if not isinstance(registration.get("id"), str) or not registration["id"]:
            raise AssertionError("service registration has no nonempty id")
        if registration.get("version") != "9.8.9" or registration.get("url") != data["url"]:
            raise AssertionError("service registration identity differs from selected artifact/configuration")
        if type(registration.get("pid")) is not int or registration["pid"] <= 0:
            raise AssertionError("service registration has no positive integer pid")
        if registration.get("password") != CONFIG_PASSWORD:
            raise AssertionError("service registration password differs from synthetic configuration")
        ready_started = time.monotonic()
        deadline = ready_started + READY_DEADLINE
        observed = {"profile": profile, "action": action, "url": data["url"], "attempts": []}
        case["http"].append(observed)
        while time.monotonic() < deadline:
            started = time.monotonic()
            request = urllib.request.Request(
                data["url"] + "/api/info",
                headers={"Authorization": "Basic b3BlbmNvZGU6c2VydmljZS1jaGFubmVscy10ZXN0LXBhc3N3b3Jk"},
            )
            status = None
            body = b""
            read_error = None
            try:
                with urllib.request.urlopen(request, timeout=min(HTTP_DEADLINE, max(0.001, deadline - started))) as response:
                    status = response.status
                    body, read_error = self._read_body(response)
            except urllib.error.HTTPError as error:
                status = error.code
                body, read_error = self._read_body(error)
            except (OSError, TimeoutError, http.client.HTTPException) as error:
                read_error = str(error)
            attempt = {"status": status, "body_hex": body.hex(), "read_error": read_error, "duration_seconds": time.monotonic() - started}
            try:
                attempt["json"] = json.loads(body)
            except (UnicodeDecodeError, json.JSONDecodeError):
                attempt["json_error"] = "response body is not JSON"
            observed["attempts"].append(attempt)
            self._save()
            if status not in (200, 503) or read_error or "json" not in attempt:
                raise AssertionError("public health probe did not return a typed 200/503 JSON response")
            info = attempt["json"]
            if not isinstance(info, dict) or info.get("version") != "9.8.9":
                raise AssertionError("public health response is not the required flat 9.8.9 object")
            if type(info.get("pid")) is not int or info["pid"] <= 0:
                raise AssertionError("public health response has no positive integer pid")
            if not isinstance(info.get("urls"), list) or not all(isinstance(url, str) for url in info["urls"]) or data["url"] not in info["urls"]:
                raise AssertionError("public health response does not include the configured URL")
            if not isinstance(info.get("paths"), dict) or not isinstance(info["paths"].get("tmp"), str):
                raise AssertionError("public health response has no paths.tmp string")
            if info["pid"] != registration["pid"] or info["version"] != registration["version"] or data["url"] not in info["urls"]:
                raise AssertionError("public health identity differs from the service registration")
            observed["info"] = info
            self._save()
            if status == 503:
                continue
            history = case.setdefault("generation_history", [])
            previous = history[-1] if history else None
            if action == "start" and previous and (registration["id"], registration["pid"]) != (previous["id"], previous["pid"]):
                raise AssertionError("repeated service start changed the registered generation")
            if action == "restart" and previous and (registration["id"] == previous["id"] or registration["pid"] == previous["pid"]):
                raise AssertionError("service restart did not replace both registered generation identity fields")
            history.append({"profile": profile, "action": action, "id": registration["id"], "pid": registration["pid"]})
            observed["ready_duration_seconds"] = time.monotonic() - ready_started
            self._save()
            return
        raise AssertionError("public health readiness deadline expired")

    def _read_body(self, response):
        chunks = []
        try:
            while chunk := response.read(4096):
                chunks.append(chunk)
        except http.client.IncompleteRead as error:
            return b"".join(chunks) + error.partial, str(error)
        except (OSError, TimeoutError, http.client.HTTPException) as error:
            return b"".join(chunks), str(error)
        return b"".join(chunks), None

    def _listener(self, case, profile, expected_unreachable, purpose="cleanup"):
        data = self.case_data[case["id"]][profile]
        deadline = time.monotonic() + POST_STOP_DEADLINE
        listener_started = time.monotonic()
        observations = []
        closure_proven = False
        while time.monotonic() < deadline:
            started = time.monotonic()
            try:
                with socket.create_connection((CONFIG_HOST, data["port"]), timeout=min(HTTP_DEADLINE, max(0.001, deadline - started))):
                    observations.append({"reachable": True, "tcp_connected": True, "closure_proven": False, "duration_seconds": time.monotonic() - started})
            except ConnectionRefusedError as error:
                closure_proven = True
                observations.append({"reachable": False, "tcp_connected": False, "closure_proven": True, "error_type": type(error).__name__, "error": str(error), "duration_seconds": time.monotonic() - started})
                break
            except (OSError, TimeoutError) as error:
                observations.append({"reachable": None, "tcp_connected": None, "closure_proven": False, "error_type": type(error).__name__, "error": str(error), "duration_seconds": time.monotonic() - started})
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        case["cleanup"].append({"profile": profile, "purpose": purpose, "listener_observations": observations, "expected_unreachable": expected_unreachable, "closure_proven": closure_proven, "duration_seconds": time.monotonic() - listener_started})
        self._save()
        if expected_unreachable and not closure_proven:
            raise AssertionError("listener closure was not proven by a refused connection within the deadline")

    def _cleanup_case(self, case):
        snapshots_after = {}
        for cleanup in self.scenario_cleanups.get(case["id"], []):
            try:
                cleanup()
            except BaseException as error:
                case["cleanup"].append({"cleanup_callback_error": str(error)})
        for profile, data in self.case_data[case["id"]].items():
            try:
                data["reservation"].close()
            except BaseException as error:
                case["cleanup"].append({"profile": profile, "reservation_close_error": str(error)})
            try:
                unchanged = data["config_path"].read_bytes() == data["config_bytes"]
                if not unchanged or stat.S_IMODE(data["config_path"].stat().st_mode) != 0o600:
                    case["cleanup"].append({"profile": profile, "config_unchanged": False})
                else:
                    case["cleanup"].append({"profile": profile, "config_unchanged": True})
            except OSError as error:
                case["cleanup"].append({"profile": profile, "config_check_error": str(error)})
            q = data["root"]
            names = SERVICE_FILENAMES
            snapshots_after[profile] = {
                "config_nodes": {name: self._node_kind(q / "config" / name) for name in names},
                "registration_nodes": {name: self._node_kind(q / "state" / "opencode" / name) for name in names},
                "sentinel_sha256": hashlib.sha256(data["sentinel_path"].read_bytes()).hexdigest() if data["sentinel_path"].exists() else None,
                "tmp_nodes": self._directory_nodes(q / "tmp"),
                "database_nodes": self._database_nodes(q / "state" / "opencode"),
            }
        case["snapshots_after"] = snapshots_after
        self._save()
        for profile, data in self.case_data[case["id"]].items():
            before = case["snapshots_before"][profile]
            after = snapshots_after[profile]
            selected_name = data["config_path"].name
            if before["config_nodes"].get(selected_name) != "regular" or after["config_nodes"].get(selected_name) != "regular":
                raise AssertionError("selected service configuration is not a regular file")
            if before["registration_nodes"].get(selected_name) != "absent":
                raise AssertionError("selected service registration existed before the scenario")
            if before["config_mode"] != 0o600 or stat.S_IMODE(data["config_path"].stat().st_mode) != 0o600:
                raise AssertionError("service configuration mode changed")
            if before["sentinel_sha256"] != after["sentinel_sha256"]:
                raise AssertionError("unrelated synthetic sentinel changed")
            if any(kind != "absent" for name, kind in after["config_nodes"].items() if name != selected_name):
                raise AssertionError("an unselected service configuration filename appeared")
            if any(kind != "absent" for name, kind in after["registration_nodes"].items() if name != selected_name):
                raise AssertionError("an unselected service registration filename appeared")
        cleanup_failures = [
            item
            for item in case["cleanup"]
            if any(key.endswith("_error") for key in item) or item.get("config_unchanged") is False
        ]
        if cleanup_failures:
            raise AssertionError("one or more public cleanup observations failed")

    def _stop_profile(self, case, profile):
        data = self.case_data[case["id"]][profile]
        try:
            data["reservation"].close()
        except BaseException as error:
            case["cleanup"].append({"profile": profile, "reservation_close_error": str(error)})
        try:
            record = self._cli(case, profile, ("service", "stop"), CLI_TIMEOUT["stop"], label="cleanup_stop")
            case["cleanup"].append({"profile": profile, "cleanup_stop": record})
        except BaseException as error:
            case["cleanup"].append({"profile": profile, "cleanup_stop_error": str(error)})
        try:
            self._listener(case, profile, expected_unreachable=True)
        except BaseException as error:
            case["cleanup"].append({"profile": profile, "cleanup_listener_error": str(error)})

    def _reserve_port(self, q):
        import socket

        listener = socket.socket()
        listener.bind((CONFIG_HOST, 0))
        port = listener.getsockname()[1]
        self._reservations[str(q)] = listener
        return port

    def _node_kind(self, path):
        if path.is_symlink():
            return "symlink"
        if path.is_dir():
            return "directory"
        if path.is_file():
            return "regular"
        if path.exists():
            return "other"
        return "absent"

    def _directory_nodes(self, path):
        return {child.name: self._node_kind(child) for child in sorted(path.iterdir())}

    def _database_nodes(self, path):
        if not path.exists():
            return {}
        return {
            child.name: self._node_kind(child)
            for child in sorted(path.iterdir())
            if child.name.lower().endswith((".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"))
        }

    def _save(self):
        if not self.ready:
            return
        target = self.artifact_dir / "service-channels-public-evidence.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        helper_error = None
        try:
            self.inner._save_evidence()
        except BaseException as error:
            helper_error = error
        target.write_text(json.dumps(self.evidence, indent=2, sort_keys=True) + "\n")
        if helper_error:
            raise helper_error

class TestServiceChannels(unittest.TestCase):
    def test_all_original_channels(self):
        capture = ServiceChannelsCapture()
        result = None
        try:
            capture.start()
            result = capture.run_capture()
        finally:
            helper_cleanup = capture.close()
        self.assertIs(helper_cleanup, True)
        self.assertIsNotNone(result)
        self.assertEqual(result["captured_case_count"], 8)
        self.assertEqual(result["completed_case_count"], 8)
        self.assertEqual(len(result["cases"]), 8)
        self.assertEqual(result.get("close_cleanup_errors"), [])

        oracle = json.loads(ORACLE_PATH.read_text())
        expected_cases = {item["id"] for item in CASES}
        self.assertEqual({case["id"] for case in result["cases"]}, expected_cases)
        by_id = {case["id"]: case for case in result["cases"]}
        independent_config_paths = [by_id[f"B0{index}"]["profiles"][f"c{index}"]["config_path"] for index in range(1, 7)]
        self.assertEqual(len(set(independent_config_paths)), 6)
        for case_id in ("B07", "B08"):
            paths = {profile["config_path"] for profile in by_id[case_id]["profiles"].values()}
            registration_paths = {profile["registration_path"] for profile in by_id[case_id]["profiles"].values()}
            urls = {profile["url"] for profile in by_id[case_id]["profiles"].values()}
            self.assertEqual(len(paths), 1)
            self.assertEqual(len(registration_paths), 1)
            self.assertEqual(len(urls), 1)
        primary_versions = {case["artifact_version"]["profile"] for case in result["cases"] if case["id"] <= "B06"}
        self.assertEqual(primary_versions, set(PROFILES))
        for case in result["cases"]:
            with self.subTest(case=case["id"]):
                self.assertIsNone(case.get("capture_error"))
                self.assertEqual(case.get("cleanup_errors", []), [])
                self.assertTrue(case.get("cleanup_complete"))
                self._assert_cli(case["source_preflight"], oracle["oracles"]["source_preflight"], url=None, marker=None)
                self._assert_cli(case["artifact_version"], oracle["oracles"]["version"], url=None, marker=None)
                self._assert_cli(case["initial_status"], oracle["oracles"]["initial_status"], url=None, marker=None)

                expected_sequence = oracle["semantic_sequences"]["B01-B06" if case["id"] <= "B06" else "B07-B08"]
                semantics = [record for record in case["records"] if record["label"] in expected_sequence]
                self.assertEqual([record["label"] for record in semantics], expected_sequence)
                for record in semantics:
                    profile = record["profile"]
                    data = case["profiles"][profile]
                    self.assertEqual(record["argv"][0], data["artifact_path"])
                    self._assert_cli(
                        record,
                        oracle["oracles"][record["label"]],
                        url=data["url"],
                        marker=data["marker"],
                    )
                cleanup_stops = [record for record in case["records"] if record["label"] == "cleanup_stop"]
                self.assertGreaterEqual(len(cleanup_stops), 1)
                for record in cleanup_stops:
                    self.assertEqual(record["argv"][0], case["profiles"][record["profile"]]["artifact_path"])
                    self._assert_cli(record, oracle["oracles"]["cleanup_stop"], url=None, marker=None)
                self._assert_health_and_generations(case)
                self._assert_snapshots(case)
                listeners = [item for item in case["cleanup"] if item.get("purpose") == "after_stop"]
                self.assertTrue(listeners)
                self.assertTrue(any(item["closure_proven"] for item in listeners))
                self.assertTrue(all(item["duration_seconds"] <= POST_STOP_DEADLINE for item in listeners))

        initial = {fact["profile"]: fact for fact in result["artifact_initial_facts"]}
        final = {fact["profile"]: fact for fact in result["artifact_final_facts"]}
        self.assertEqual(set(initial), set(PROFILES))
        self.assertEqual(set(final), set(PROFILES))
        self.assertEqual(initial, final)

    def _assert_cli(self, record, expected, url, marker):
        stdout = expected["stdout"].replace("{URL}", url or "").replace("{MARKER}", marker or "")
        self.assertTrue(record["process_started"])
        self.assertTrue(record["reaped"])
        self.assertFalse(record["timed_out"])
        self.assertIsNone(record["signal"])
        self.assertEqual(record["exit"], expected["exit"])
        self.assertEqual(record["stdout"], stdout)
        self.assertEqual(record["stderr"], expected["stderr"])
        self.assertLessEqual(record["elapsed_seconds"], record.get("requested_timeout", 1000))
        label = record.get("label", "source_preflight")
        bound = 150 if label in ("start", "repeat_start", "restart") else 90 if label in ("stop", "cleanup_stop") else 30
        self.assertEqual(record.get("requested_timeout"), bound)
        self.assertFalse(record.get("fallback_termination", False))
        self.assertFalse(record.get("fallback_cleanup_exhausted", False))
        args = record["argv"][1:] if record.get("label") != "source_preflight" else None
        expected_args = {
            "version": ["--version"],
            "initial_status": ["service", "status"],
            "get": ["service", "get", "env", "M023_CHANNEL_MARKER"],
            "start": ["service", "start"],
            "status_live": ["service", "status"],
            "repeat_start": ["service", "start"],
            "restart": ["service", "restart"],
            "stop": ["service", "stop"],
            "final_status": ["service", "status"],
            "cleanup_stop": ["service", "stop"],
        }
        if label != "source_preflight":
            self.assertEqual(args, expected_args[label])

    def _assert_health_and_generations(self, case):
        starts = [item for item in case["http"] if item["action"] in ("start", "restart")]
        self.assertEqual(len(starts), 3)
        self.assertEqual(len(case["registrations"]), 3)
        for observation, registration_record in zip(starts, case["registrations"]):
            registration = registration_record["registration"]
            self.assertEqual(observation["profile"], registration_record["profile"])
            self.assertEqual(observation["action"], registration_record["action"])
            self.assertEqual(observation["url"], case["profiles"][observation["profile"]]["url"])
            self.assertTrue(observation["attempts"])
            self.assertLessEqual(observation["ready_duration_seconds"], READY_DEADLINE)
            self.assertEqual(observation["attempts"][-1]["status"], 200)
            self.assertTrue(all(attempt["status"] in (200, 503) for attempt in observation["attempts"]))
            self.assertTrue(all(attempt["duration_seconds"] <= HTTP_DEADLINE for attempt in observation["attempts"]))
            info = observation["attempts"][-1]["json"]
            self.assertIsInstance(info, dict)
            self.assertNotIn("data", info)
            self.assertEqual(info["version"], "9.8.9")
            self.assertIs(type(info["pid"]), int)
            self.assertGreater(info["pid"], 0)
            self.assertIsInstance(info["urls"], list)
            self.assertTrue(all(isinstance(url, str) for url in info["urls"]))
            self.assertIn(observation["url"], info["urls"])
            self.assertIsInstance(info.get("paths"), dict)
            self.assertIsInstance(info["paths"].get("tmp"), str)
            self.assertTrue(registration["id"])
            self.assertEqual(registration["version"], "9.8.9")
            self.assertEqual(registration["url"], observation["url"])
            self.assertGreater(registration["pid"], 0)
            self.assertEqual(registration["password"], CONFIG_PASSWORD)
            self.assertEqual(registration["pid"], info["pid"])
            self.assertEqual(registration["version"], info["version"])
        generations = case["generation_history"]
        self.assertEqual(len(generations), 3)
        self.assertEqual(generations[0]["action"], "start")
        self.assertEqual(generations[1]["action"], "start")
        self.assertEqual(generations[2]["action"], "restart")
        self.assertEqual((generations[0]["id"], generations[0]["pid"]), (generations[1]["id"], generations[1]["pid"]))
        self.assertNotEqual(generations[1]["id"], generations[2]["id"])
        self.assertNotEqual(generations[1]["pid"], generations[2]["pid"])

    def _assert_snapshots(self, case):
        for profile, before in case["snapshots_before"].items():
            after = case["snapshots_after"][profile]
            selected = PROFILES[profile][1]
            self.assertEqual(before["config_mode"], 0o600)
            self.assertEqual(before["config_nodes"][selected], "regular")
            self.assertEqual(after["config_nodes"][selected], "regular")
            self.assertEqual(before["config_nodes"]["service-local.json"], "absent")
            self.assertEqual(before["registration_nodes"]["service-local.json"], "absent")
            self.assertEqual(after["config_nodes"]["service-local.json"], "absent")
            self.assertEqual(after["registration_nodes"]["service-local.json"], "absent")
            self.assertTrue(all(kind == "absent" for name, kind in before["config_nodes"].items() if name != selected))
            self.assertTrue(all(kind == "absent" for name, kind in before["registration_nodes"].items() if name != selected))
            self.assertEqual(before["sentinel_sha256"], after["sentinel_sha256"])
            self.assertTrue(all(kind == "absent" for name, kind in after["config_nodes"].items() if name != selected))
            self.assertTrue(all(kind == "absent" for name, kind in after["registration_nodes"].items() if name != selected))
        config_paths = [data["config_path"] for data in case["profiles"].values()]
        if case["id"] in ("B07", "B08"):
            self.assertEqual(len(set(config_paths)), 1)
        else:
            self.assertEqual(len(set(config_paths)), 1)
        self.assertTrue(all(item.get("config_unchanged") is True for item in case["cleanup"] if "config_unchanged" in item))
