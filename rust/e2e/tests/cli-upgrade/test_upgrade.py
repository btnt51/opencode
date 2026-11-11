"""Public CLI upgrade qualification and its local, no-forwarding TLS fixture."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import ssl
import stat
import threading
import time
import unittest
from pathlib import Path

class UpgradeFixture:
    """Serve only the documented upgrade endpoints over a local TLS proxy."""

    _CONNECT_AUTHORITIES = {"opencode.ai:443", "registry.npmjs.org:443"}
    _PINNED = {
        "installer": ("bc70dd317fd12ef09350cdb1667e55e19f9e7b3d2897d3a1b750b165ae579d87", 14769),
        "archive": ("8d3eb19014a59d19a3ea9895a313ed3d3d2efa5bb294ee26d8b490fd72e76dd1", 86550206),
    }
    _AUTHORITY_BY_PATH = {
        "/update/api/dev/cli/npm?current=9.8.7": "opencode.ai:443",
        "/v2/install": "opencode.ai:443",
        "/@opencode%2fcli-linux-arm64/9.8.8": "registry.npmjs.org:443",
        "/@opencode/cli-linux-arm64/-/cli-linux-arm64-9.8.8.tgz": "registry.npmjs.org:443",
    }

    def __init__(self, certfile, keyfile, installer_path, archive_path):
        self._certfile = Path(certfile)
        self._keyfile = Path(keyfile)
        self._payloads = {
            "installer": Path(installer_path).read_bytes(),
            "archive": Path(archive_path).read_bytes(),
        }
        self._payload_metadata = {
            name: {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
            for name, payload in self._payloads.items()
        }
        cert_bytes = self._certfile.read_bytes()
        self._payload_metadata["certificate"] = {
            "sha256": hashlib.sha256(cert_bytes).hexdigest(),
            "bytes": len(cert_bytes),
        }
        for name, (expected_sha, expected_bytes) in self._PINNED.items():
            if self._payload_metadata[name] != {"sha256": expected_sha, "bytes": expected_bytes}:
                raise ValueError(f"{name} fixture does not match the supplied public resource contract")
        self._lock = threading.Lock()
        self._events = []
        self._sockets = set()
        self._workers = set()
        self._case = None
        self._mode = "success"
        self._stopping = threading.Event()
        self._listener = None
        self._thread = None
        self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._tls.load_cert_chain(str(self._certfile), str(self._keyfile))

    def start(self):
        if self._listener is not None:
            raise RuntimeError("fixture already started")
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(16)
        listener.settimeout(0.25)
        self._listener = listener
        self._thread = threading.Thread(target=self._serve, name="upgrade-fixture-accept", daemon=True)
        self._thread.start()
        return self

    @property
    def proxy_url(self):
        if self._listener is None:
            raise RuntimeError("fixture is not started")
        return f"http://127.0.0.1:{self._listener.getsockname()[1]}"

    def set_case(self, name, mode):
        if mode not in {"success", "installer503", "invalid_archive"}:
            raise ValueError("unsupported fixture mode")
        with self._lock:
            self._case = name
            self._mode = mode

    def snapshot(self):
        with self._lock:
            events = [dict(event) for event in self._events]
            case = self._case
            mode = self._mode
        return {
            "case": case,
            "mode": mode,
            "events": events,
            "fixture_payloads": {name: dict(metadata) for name, metadata in self._payload_metadata.items()},
        }

    def stop(self, timeout=10):
        self._stopping.set()
        if self._listener is not None:
            self._close_socket(self._listener)
        with self._lock:
            sockets = list(self._sockets)
            workers = list(self._workers)
        for conn in sockets:
            self._close_socket(conn)
        deadline = time.monotonic() + min(timeout, 10)
        outcomes = []
        if self._thread is not None:
            self._thread.join(max(0, deadline - time.monotonic()))
            outcomes.append({"worker": "accept", "alive": self._thread.is_alive()})
        for worker in workers:
            worker.join(max(0, deadline - time.monotonic()))
            outcomes.append({"worker": worker.name, "alive": worker.is_alive()})
        with self._lock:
            self._events.append({"type": "stop", "outcomes": outcomes})
        return outcomes

    def _serve(self):
        while not self._stopping.is_set():
            try:
                conn, address = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if self._stopping.is_set():
                    return
                self._record({"type": "accept_error"})
                continue
            conn.settimeout(2)
            worker = threading.Thread(target=self._handle, args=(conn, address), daemon=True)
            with self._lock:
                self._sockets.add(conn)
                self._workers.add(worker)
            worker.start()

    def _handle(self, conn, address):
        worker = threading.current_thread()
        authority = None
        try:
            request = self._read_head(conn)
            if request is None:
                return
            method, target, headers = request
            if method != "CONNECT" or target not in self._CONNECT_AUTHORITIES:
                self._record({"type": "connect_rejected", "authority": target, "method": method})
                self._write_response(conn, 502, b"OWNED_CONNECT_REJECTED\n")
                return
            authority = target
            with self._lock:
                case, mode = self._case, self._mode
            self._record({"type": "connect", "case": case, "mode": mode, "authority": authority, "address": str(address)})
            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            with self._tls.wrap_socket(conn, server_side=True) as secure:
                secure.settimeout(2)
                self._serve_http(secure, authority)
        except (OSError, ssl.SSLError, ValueError):
            self._record({"type": "connection_error", "authority": authority})
        finally:
            self._close_socket(conn)
            with self._lock:
                self._sockets.discard(conn)
                self._workers.discard(worker)

    def _serve_http(self, conn, authority):
        request = self._read_head(conn)
        if request is None:
            return
        method, path, headers = request
        host = headers.get("host", "").lower()
        expected_host = authority.removesuffix(":443")
        host_matches = host in {expected_host, authority}
        expected_authority = self._AUTHORITY_BY_PATH.get(path)
        with self._lock:
            case, mode = self._case, self._mode
        body, status = self._resource(method, path, mode)
        if not host_matches or expected_authority is None or expected_authority != authority:
            self._record({
                "type": "request_rejected",
                "case": case,
                "authority": authority,
                "host": host,
                "method": method,
                "path": path,
            })
            body, status = b"OWNED_AUTHORITY_MISMATCH\n", 421
        elif body is None:
            self._record({"type": "unknown_resource", "case": case, "authority": authority, "host": host, "method": method, "path": path})
            body, status = b"OWNED_RESOURCE_NOT_FOUND\n", 404
        self._record({
            "type": "http",
            "case": case,
            "mode": mode,
            "authority": authority,
            "host": host,
            "method": method,
            "path": path,
            "status": status,
            "bytes": len(body),
        })
        self._record({"type": "milestone", "case": case, "name": "response_ready", "status": status})
        self._write_response(conn, status, body)

    def _resource(self, method, path, mode):
        if method != "GET":
            return None, 404
        if path == "/update/api/dev/cli/npm?current=9.8.7":
            return b'{"version":"9.8.8","metadata":{"package":"@opencode/cli"}}', 200
        if path == "/v2/install":
            if mode == "installer503":
                return b"OWNED_INSTALLER_UNAVAILABLE\n", 503
            return self._payloads["installer"], 200
        if path == "/@opencode%2fcli-linux-arm64/9.8.8":
            return b"{}", 200
        if path == "/@opencode/cli-linux-arm64/-/cli-linux-arm64-9.8.8.tgz":
            if mode == "invalid_archive":
                return b"INVALID_TAR_FIXTURE\n", 200
            return self._payloads["archive"], 200
        return None, 404

    @staticmethod
    def _read_head(conn):
        data = bytearray()
        while b"\r\n\r\n" not in data:
            chunk = conn.recv(4096)
            if not chunk:
                return None
            data.extend(chunk)
            if len(data) > 65536:
                raise ValueError("request headers too large")
        head, _, remainder = data.partition(b"\r\n\r\n")
        if remainder:
            raise ValueError("unexpected request body bytes")
        lines = head.decode("ascii", "replace").split("\r\n")
        parts = lines[0].split(" ", 2)
        if len(parts) != 3:
            raise ValueError("malformed request line")
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                headers[name.strip().lower()] = value.strip()
        return parts[0], parts[1], headers

    @staticmethod
    def _write_response(conn, status, body):
        phrase = {200: "OK", 404: "Not Found", 421: "Misdirected Request", 502: "Bad Gateway", 503: "Service Unavailable"}[status]
        head = (
            f"HTTP/1.1 {status} {phrase}\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Connection: close\r\n"
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode("ascii")
        conn.sendall(head + body)

    def _record(self, event):
        with self._lock:
            self._events.append(dict(event))

    @staticmethod
    def _close_socket(sock):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass


class TestUpgrade(unittest.TestCase):
    def test_ordered_upgrade_cases(self):
        from test_mcp_list import TestMcpList

        inner = TestMcpList("test_three_profiles")
        self.inner = inner
        self.evidence_path = Path(os.environ["ROOT_TUI_ARTIFACT_DIR"]) / "upgrade-public-evidence.json"
        self.addCleanup(self._cleanup_inner, inner)
        inner.setUp()
        inner.profile_roots = {"empty": inner.root / "project"}
        inner.bootstrap = inner.profile_roots["empty"]
        bootstrap = inner.bootstrap
        inner._configure_environment()
        inner._install_runtime()
        self.bootstrap = bootstrap
        inner.evidence["upgrade"] = {"cases": [], "operations": []}
        self._save_evidence()

        bootstrap_observation = _path_facts(bootstrap)
        self._record_operation({"kind": "bootstrap_exists_guard", "observed": bootstrap_observation})
        self.assertTrue(bootstrap_observation["is_directory"])

        inputs_path = Path(os.environ["ROOT_UPGRADE_INPUTS_JSON_PATH"])
        oracle_path = Path(os.environ["ROOT_UPGRADE_ORACLES_PATH"])
        inputs = json.loads(inputs_path.read_text())
        oracles = json.loads(oracle_path.read_text())
        self.assertEqual(oracles["version"], "1.0.2")
        self.assertEqual(len(oracles["cases"]), 6)
        artifacts_path = Path(__file__).parents[4] / "specs" / "fixtures" / "rust-m0r1-root-tui-c" / "artifacts.json"
        artifacts = json.loads(artifacts_path.read_text())
        by_profile = {item["profile"]: item for item in artifacts["artifacts"]}
        resources = inputs["fixtures"]
        manifest_facts = {"artifacts": {}, "fixtures": {}}
        for name in ("installer", "archive", "certificate", "private_key"):
            item = resources[name]
            manifest_facts["fixtures"][name] = _file_metadata(item["path"])
        for profile in ("a", "b"):
            item = by_profile[profile]
            manifest_facts["artifacts"][profile] = _file_metadata(item["path"])
        self._record_operation({"kind": "verified_opaque_inputs", "facts": manifest_facts})
        for profile in ("a", "b"):
            item = by_profile[profile]
            self.assertEqual(manifest_facts["artifacts"][profile], {"sha256": item["sha256"], "bytes": item["size"]})
        for name in ("installer", "archive", "certificate", "private_key"):
            item = resources[name]
            self.assertEqual(manifest_facts["fixtures"][name], {"sha256": item["sha256"], "bytes": item["bytes"]})
        self._save_evidence()

        fixture = UpgradeFixture(
            resources["certificate"]["path"],
            resources["private_key"]["path"],
            resources["installer"]["path"],
            resources["archive"]["path"],
        )
        self.fixture = fixture
        self.addCleanup(self._stop_fixture)
        fixture.start()
        inner.evidence["upgrade"]["fixture"] = {"proxy_url": fixture.proxy_url, "initial": fixture.snapshot()}
        self._save_evidence()

        source_preflight_argv = json.loads(os.environ["ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON"])
        source_preflight = inner._run(source_preflight_argv, cwd=bootstrap, timeout=30, extra_env=inner.environment)
        self._record_operation({"kind": "source_runtime_preflight", "argv": source_preflight_argv, "cwd": str(bootstrap), "result": source_preflight})
        self._assert_process_result(source_preflight, expected_exit=0, timeout=30)
        self.assertEqual(source_preflight["exit"], 0)
        self.assertEqual(source_preflight["stderr"], "")
        self.assertEqual(source_preflight["stdout"], "stopped\n")
        command = json.loads(os.environ["ROOT_TUI_COMMAND_JSON"])
        self.assertTrue(command and all(isinstance(part, str) for part in command))
        source_version = inner._run([*command, "--version"], cwd=bootstrap, timeout=30, extra_env=inner.environment)
        self._record_operation({"kind": "source_runtime_version", "argv": [*command, "--version"], "cwd": str(bootstrap), "result": source_version})
        self._assert_process_result(source_version, expected_exit=0, timeout=30)
        self.assertEqual(source_version["exit"], 0)
        self.assertEqual(source_version["stderr"], "")
        self.assertEqual(source_version["stdout"], "opencode vlocal\n")
        a = by_profile["a"]
        b = by_profile["b"]
        for oracle in oracles["cases"]:
            self._run_case(oracle, a, b, fixture, command, inputs)

    def _run_case(self, oracle, artifact_a, artifact_b, fixture, command, inputs):
        name = oracle["name"]
        home = self.inner.root / "upgrade-homes" / name.lower()
        bin_dir = home / ".opencode" / "bin"
        bin_dir.mkdir(parents=True)
        binary = bin_dir / "opencode"
        _copy_executable(artifact_a["path"], binary)
        (home / ".config" / "opencode").mkdir(parents=True)
        config_path = home / ".config" / "opencode" / "opencode.json"
        sentinel_path = home / ".config" / "opencode" / ".upgrade-sentinel"
        shell_path = home / ".bashrc"
        config_path.write_bytes(b"{}\n")
        sentinel_path.write_bytes(b"M0.21 upgrade sentinel\n")
        shell_path.write_bytes(b"# M0.21 shell profile sentinel\n")
        preserved_paths = {"config": config_path, "sentinel": sentinel_path, "shell": shell_path}
        preserved = {}
        preserved_before = {}
        for label, path in preserved_paths.items():
            preserved[label] = path.read_bytes()
            preserved_before[label] = self._save_private_bytes(name, "before", label, path, preserved[label])
        self._record_operation({"kind": "preserved_files_before", "case": name, "observed": preserved_before})
        before_case = fixture.snapshot()
        fixture.set_case(name, oracle["mode"])
        self._record_operation({"kind": "fixture_set_case", "name": name, "mode": oracle["mode"]})

        env = self._case_environment(home, bin_dir, fixture, inputs)
        version_before = self.inner._run([str(binary), "--version"], cwd=self.bootstrap, timeout=120, extra_env=env)
        binary_before = _path_facts(binary)
        self._record_operation({"kind": "version_before", "case": name, "argv": [str(binary), "--version"], "cwd": str(self.bootstrap), "result": version_before, "binary_observed": binary_before})
        self._assert_process_result(version_before, expected_exit=0, timeout=120)
        self.assertEqual(version_before["exit"], 0)
        self.assertEqual(version_before["stderr"], "")
        self.assertEqual(version_before["stdout"], "opencode v9.8.7\n")
        self.assertEqual(binary_before["file_type"], "regular")
        self.assertEqual(binary_before["sha256"], artifact_a["sha256"])

        argv = [str(binary), *oracle["argv_suffix"]]
        result = self.inner._run(argv, cwd=self.bootstrap, timeout=120, extra_env=env)
        after_upgrade = fixture.snapshot()
        normalized = _normalize_stdout(result["stdout"])
        self._record_operation({
            "kind": "upgrade",
            "case": name,
            "argv": argv,
            "cwd": str(self.bootstrap),
            "result": result,
            "normalized_stdout_observed": normalized,
            "fixture_snapshot": after_upgrade,
        })
        self._assert_process_result(result, expected_exit=oracle["exit"], timeout=120)
        self.assertEqual(result["exit"], oracle["exit"])
        self.assertEqual(result["stderr"], oracle["stderr"])
        self.assertEqual(normalized, oracle["normalized_stdout"])

        version_after = self.inner._run([str(binary), "--version"], cwd=self.bootstrap, timeout=120, extra_env=env)
        after_version = fixture.snapshot()
        binary_after = _path_facts(binary)
        shim = bin_dir / "opencode2"
        shim_observed = _path_facts(shim)
        preserved_after = {}
        preserved_after_bytes = {}
        for label, path in preserved_paths.items():
            preserved_after_bytes[label] = path.read_bytes()
            preserved_after[label] = self._save_private_bytes(name, "after", label, path, preserved_after_bytes[label])
        self._record_operation({
            "kind": "version_after",
            "case": name,
            "argv": [str(binary), "--version"],
            "cwd": str(self.bootstrap),
            "result": version_after,
            "binary_observed": binary_after,
            "shim_observed": shim_observed,
            "preserved_files_observed": preserved_after,
            "fixture_snapshot": after_version,
        })
        self._assert_process_result(version_after, expected_exit=0, timeout=120)
        self.assertEqual(version_after["exit"], 0)
        self.assertEqual(version_after["stderr"], "")
        self.assertEqual(version_after["stdout"], oracle["version_stdout"])

        expected_artifact = artifact_b if oracle["installed_sha256"] == artifact_b["sha256"] else artifact_a
        self.assertEqual(binary_after["file_type"], "regular")
        self.assertEqual(binary_after["sha256"], expected_artifact["sha256"])
        self.assertEqual(binary_after["size"], expected_artifact["size"])
        if oracle["shim_sha256"] is None:
            self.assertFalse(shim_observed["exists"])
        else:
            self.assertTrue(shim_observed["exists"])
            self.assertEqual(shim_observed["file_type"], "regular")
            self.assertFalse(shim_observed["is_symlink"])
            self.assertEqual(shim_observed["sha256"], oracle["shim_sha256"])
        self.assertEqual(preserved_after_bytes, preserved)

        actual_http = [
            {key: event[key] for key in ("method", "path", "status", "bytes", "authority")}
            for event in after_version["events"]
            if event.get("type") == "http" and event.get("case") == name
        ]
        self.assertEqual(actual_http, oracle["http"])
        actual_hosts = [
            event["host"]
            for event in after_version["events"]
            if event.get("type") == "http" and event.get("case") == name
        ]
        self.assertEqual(actual_hosts, [request["authority"].removesuffix(":443") for request in oracle["http"]])
        case_connects = [
            event["authority"]
            for event in after_version["events"]
            if event.get("type") == "connect" and event.get("case") == name
        ]
        self.assertEqual(case_connects, [request["authority"] for request in oracle["http"]])
        rejects = [
            event for event in after_version["events"]
            if event.get("case") == name and event.get("type") in {"connect_rejected", "request_rejected", "unknown_resource", "connection_error"}
        ]
        self.assertEqual(rejects, [])
        self.assertGreaterEqual(len(after_upgrade["events"]), len(before_case["events"]))
        case_record = {
            "oracle": oracle,
            "before_case_events": len(before_case["events"]),
            "after_upgrade_snapshot": after_upgrade,
            "observed": {
                "version_before": version_before,
                "binary_before": binary_before,
                "upgrade_result": result,
                "normalized_stdout": normalized,
                "version_after": version_after,
                "binary_after": binary_after,
                "shim_after": shim_observed,
                "preserved_before": preserved_before,
                "preserved_after": preserved_after,
            },
        }
        self.inner.evidence["upgrade"]["cases"].append(case_record)
        self._save_evidence()

    def _case_environment(self, home, bin_dir, fixture, inputs):
        env = dict(self.inner.environment)
        for key in list(env):
            lowered = key.lower()
            if key in {"GITHUB_ACTIONS", "GITHUB_PATH", "VERSION", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy"}:
                env.pop(key, None)
            elif any(token in lowered for token in ("token", "credential", "secret", "password", "_key", "auth")):
                env.pop(key, None)
        xdg = home / "xdg"
        env.update({
            "HOME": str(home),
            "OPENCODE_TEST_HOME": str(home),
            "OPENCODE_CONFIG_DIR": str(home / ".config" / "opencode"),
            "XDG_CONFIG_HOME": str(xdg / "config"),
            "XDG_DATA_HOME": str(xdg / "data"),
            "XDG_STATE_HOME": str(xdg / "state"),
            "XDG_CACHE_HOME": str(xdg / "cache"),
            "TMPDIR": str(xdg / "tmp"),
            "PATH": str(bin_dir) + os.pathsep + env.get("PATH", ""),
            "SHELL": "/bin/bash",
            "HTTPS_PROXY": fixture.proxy_url,
            "https_proxy": fixture.proxy_url,
            "NO_PROXY": "",
            "no_proxy": "",
            "NODE_EXTRA_CA_CERTS": inputs["fixtures"]["certificate"]["path"],
            "CURL_CA_BUNDLE": inputs["fixtures"]["certificate"]["path"],
        })
        for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR"):
            Path(env[key]).mkdir(parents=True, exist_ok=True)
        return env

    def _record_operation(self, operation):
        self.inner.evidence["upgrade"]["operations"].append(operation)
        self._save_evidence()

    def _assert_process_result(self, result, expected_exit, timeout):
        self.assertIs(result["process_started"], True)
        self.assertIs(result["reaped"], True)
        self.assertEqual(result["exit"], expected_exit)
        self.assertIsNone(result["signal"])
        self.assertIs(result["timed_out"], False)
        self.assertIsInstance(result["elapsed_seconds"], (int, float))
        self.assertLessEqual(result["elapsed_seconds"], timeout)
        fallbacks = [value for key, value in result.items() if "fallback" in key.lower()]
        self.assertTrue(all(value in (None, False, 0, "", [], {}) for value in fallbacks))

    def _save_private_bytes(self, case, phase, name, source, content):
        destination = self.evidence_path.parent / "upgrade-private-bytes" / case.lower() / f"{phase}-{name}.bin"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return {
            "path": str(source),
            "artifact_path": str(destination),
            "bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        }

    def _stop_fixture(self):
        outcomes = self.fixture.stop(timeout=10)
        self.inner.evidence["upgrade"]["fixture_stop"] = outcomes
        self._save_evidence()
        self.assertEqual([outcome for outcome in outcomes if outcome["alive"]], [])

    def _cleanup_inner(self, inner):
        cleanup_result = None
        cleanup_error = None
        try:
            cleanup_result = inner.doCleanups()
        except BaseException as error:
            cleanup_error = {"type": type(error).__name__, "message": str(error)}
        evidence = getattr(inner, "evidence", None)
        if evidence is not None:
            evidence.setdefault("upgrade", {})["helper_cleanup"] = {
                "return": cleanup_result,
                "error": cleanup_error,
            }
        save_error = None
        try:
            self._save_evidence()
        except BaseException as error:
            save_error = error
        if cleanup_error is not None:
            raise RuntimeError(f"helper cleanup failed: {cleanup_error['type']}: {cleanup_error['message']}")
        if save_error is not None:
            raise save_error
        self.assertIs(cleanup_result, True)

    def _save_evidence(self):
        errors = []
        try:
            self.inner._save_evidence()
        except BaseException as error:
            errors.append(error)
        try:
            self.evidence_path.parent.mkdir(parents=True, exist_ok=True)
            self.evidence_path.write_text(json.dumps(self.inner.evidence, indent=2, default=str) + "\n")
        except BaseException as error:
            errors.append(error)
        if errors:
            raise RuntimeError(f"evidence save failed ({len(errors)} output target(s))") from errors[0]


def _file_metadata(path):
    content = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def _path_facts(path):
    path = Path(path)
    facts = {"path": str(path), "exists": False, "file_type": "missing", "size": None, "sha256": None, "is_regular": False, "is_symlink": False, "is_directory": False}
    try:
        info = path.lstat()
    except FileNotFoundError:
        return facts
    facts["exists"] = True
    facts["size"] = info.st_size
    facts["is_symlink"] = stat.S_ISLNK(info.st_mode)
    facts["is_regular"] = stat.S_ISREG(info.st_mode)
    facts["is_directory"] = stat.S_ISDIR(info.st_mode)
    facts["file_type"] = "symlink" if facts["is_symlink"] else "regular" if facts["is_regular"] else "directory" if facts["is_directory"] else "other"
    if facts["is_regular"]:
        facts["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    elif facts["is_symlink"]:
        facts["link_target"] = os.readlink(path)
        facts["sha256"] = hashlib.sha256(facts["link_target"].encode()).hexdigest()
    return facts


def _copy_executable(source, destination):
    destination.write_bytes(Path(source).read_bytes())
    destination.chmod(0o755)


def _normalize_stdout(value):
    spinner = re.compile(r"(?:(?<=\n)|(?<=\x1b\[J))[◒◐◓◑]  Upgrading\.{0,3}(?=\x1b\[999D\x1b\[J)")
    csi = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
    return csi.sub("", spinner.sub("", value))
