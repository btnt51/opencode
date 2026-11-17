#!/usr/bin/env python3
"""Isolated operation wrapper for the LOCAL01–06 public test contract."""

from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
from datetime import datetime
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

HERE = Path(__file__).resolve().parent
EVIDENCE_BASE = Path("/tmp/opencode-local-discovery/story1-004/attempt6")
NAMESPACE_NAMES = ("user", "mnt", "pid", "net")
RECEIVED_SIGNAL: str | None = None
FINALIZING = False


class LauncherInterrupted(Exception):
    def __init__(self, name: str):
        self.name = name
        super().__init__(name)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def error_record(stage: str, error: object) -> dict[str, object]:
    name = type(error).__name__
    message = str(error) if isinstance(error, (Exception, str)) else "operation failed"
    return {"stage": stage, "name": name, "message": message, "code": None}


def install_signal_handlers() -> None:
    def interrupt(signum: int, _frame: object) -> None:
        global RECEIVED_SIGNAL
        if FINALIZING:
            return
        RECEIVED_SIGNAL = "SIGTERM" if signum == signal.SIGTERM else "SIGINT"
        raise LauncherInterrupted(RECEIVED_SIGNAL)

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)


def persist(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, sort_keys=True, indent=2) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(data)


def input_hashes() -> dict[str, str]:
    paths = [HERE / "runner.ts", HERE / "launcher.py", HERE / "test_cleanup.py", HERE / "package.json", HERE / "tsconfig.json"]
    result = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    server_package = Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server")
    for label, path, expected in (
        ("server-link", HERE / "node_modules/@opencode/server", server_package),
        ("effect-link", HERE / "node_modules/effect", server_package / "node_modules/effect"),
        ("bun-types-link", HERE / "node_modules/@types/bun", server_package / "node_modules/@types/bun"),
    ):
        try:
            resolved_expected = expected.resolve(strict=True)
            resolved_link = path.resolve(strict=True)
        except OSError as error:
            raise RuntimeError(f"{label} or its assigned target is missing") from error
        if not path.is_symlink() or resolved_link != resolved_expected:
            raise RuntimeError(f"{label} does not resolve to its assigned public dependency")
        result[label] = hashlib.sha256(f"{os.readlink(path)}\0{resolved_link}".encode()).hexdigest()
    return result


def route_records(raw: list[dict[str, object]], family: str) -> list[dict[str, str]]:
    rows = []
    for item in raw:
        destination = item.get("dst", "default")
        device = item.get("dev")
        if not isinstance(destination, str) or not isinstance(device, str):
            rows.append({"malformed": json.dumps(item)})
            continue
        rows.append({"destination": destination, "device": device, "family": family})
    return rows


def route_ok(rows: list[dict[str, str]]) -> bool:
    for row in rows:
        if "malformed" in row or row.get("device") != "lo":
            return False
        destination = row.get("destination", "")
        if destination in {"default", "0.0.0.0/0", "::/0"}:
            return False
        try:
            network = ipaddress.ip_network(destination, strict=False)
        except ValueError:
            return False
        if row.get("family") == "inet" and (network.version != 4 or not network.subnet_of(ipaddress.ip_network("127.0.0.0/8"))):
            return False
        if row.get("family") == "inet6" and (network.version != 6 or str(network) != "::1/128"):
            return False
        if row.get("family") not in {"inet", "inet6"}:
            return False
    return True


def link_address_ok(links: list[dict[str, object]], addresses4: list[dict[str, object]], addresses6: list[dict[str, object]]) -> bool:
    up = [item for item in links if "UP" in item.get("flags", [])]
    if len(up) != 1 or up[0].get("ifname") != "lo":
        return False
    seen4 = False
    seen6 = False
    for family, records in (("inet", addresses4), ("inet6", addresses6)):
        for record in records:
            if record.get("ifname") != "lo":
                return False
            for address in record.get("addr_info", []):
                if not isinstance(address, dict):
                    return False
                local = address.get("local")
                prefix = address.get("prefixlen")
                allowed = (family == "inet" and isinstance(local, str) and local.startswith("127.") and prefix in range(8, 33)) or (family == "inet6" and local == "::1" and prefix == 128)
                if not allowed:
                    return False
                seen4 = seen4 or family == "inet"
                seen6 = seen6 or family == "inet6"
    return seen4 and seen6


def proof(evidence: Path) -> dict[str, object]:
    commands = {
        "links": ["ip", "-j", "link"],
        "addresses4": ["ip", "-4", "-j", "address"],
        "addresses6": ["ip", "-6", "-j", "address"],
        "routes4": ["ip", "-j", "-4", "route", "show", "table", "all"],
        "routes6": ["ip", "-j", "-6", "route", "show", "table", "all"],
    }
    output: dict[str, object] = {"at": utc_now(), "pid": os.getpid(), "pid1": os.readlink("/proc/1/ns/pid")}
    for name in NAMESPACE_NAMES:
        output[f"ns_{name}"] = os.readlink(f"/proc/self/ns/{name}")
    raw: dict[str, object] = {}
    for name, command in commands.items():
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=5)
        raw[name] = {"argv": command, "returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    output["raw"] = raw
    persist(evidence / "namespace-route-raw.json", output)
    if any(raw[name]["returncode"] != 0 for name in commands):  # type: ignore[index]
        raise RuntimeError("namespace route proof command failed")
    links = json.loads(raw["links"]["stdout"])  # type: ignore[index]
    addresses4 = json.loads(raw["addresses4"]["stdout"])  # type: ignore[index]
    addresses6 = json.loads(raw["addresses6"]["stdout"])  # type: ignore[index]
    route4 = json.loads(raw["routes4"]["stdout"])  # type: ignore[index]
    route6 = json.loads(raw["routes6"]["stdout"])  # type: ignore[index]
    output["link_address_acceptance"] = isinstance(links, list) and isinstance(addresses4, list) and isinstance(addresses6, list) and link_address_ok(links, addresses4, addresses6)
    if not output["link_address_acceptance"]:
        raise RuntimeError("network namespace is not restricted to an UP loopback link and addresses")
    output["route_acceptance"] = isinstance(route4, list) and isinstance(route6, list) and route_ok(route_records(route4, "inet") + route_records(route6, "inet6"))
    if not output["route_acceptance"]:
        raise RuntimeError("network namespace is not loopback-only")
    for name in NAMESPACE_NAMES:
        host_namespace = os.environ.get(f"DR_HOST_NS_{name.upper()}")
        if not host_namespace or host_namespace == output[f"ns_{name}"]:
            raise RuntimeError(f"{name} namespace is the host namespace")
    if output["ns_pid"] != output["pid1"]:
        raise RuntimeError("current PID namespace does not match private PID1")
    return output


def cleanup_root(root: Path, prior_error: str | None = None, deadline: float | None = None) -> dict[str, object]:
    started = time.monotonic()
    allocated = root.exists() or root.is_symlink()
    cleanup_error = prior_error
    if allocated and deadline is not None and started >= deadline:
        cleanup_error = cleanup_error or "cleanup deadline expired before root removal"
    elif allocated:
        try:
            shutil.rmtree(root)
        except Exception as error:  # preserve the first failure separately
            cleanup_error = cleanup_error or f"{type(error).__name__}: {error}"
    return {"root": str(root), "allocated": allocated, "removed": allocated and not root.exists() and not root.is_symlink(), "elapsed_seconds": time.monotonic() - started, "cleanup_error": cleanup_error}


def supervised_cleanup(root: Path, deadline: float | None = None) -> dict[str, object]:
    allocated = root.exists() or root.is_symlink()
    started_at = utc_now()
    remaining = deadline - time.monotonic() if deadline is not None else 15
    if not allocated or remaining <= 0:
        report = cleanup_root(root, deadline=deadline)
        return {**report, "startedAt": started_at, "completedAt": utc_now(), "remover": None}
    cleanup_deadline = min(time.monotonic() + 15, deadline) if deadline is not None else time.monotonic() + 15
    remover = subprocess.Popen([sys.executable, str(HERE / "launcher.py"), "--remove-root", str(root)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        stdout, stderr = remover.communicate(timeout=max(0, cleanup_deadline - time.monotonic() - 2))
        report = json.loads(stdout) if stdout else {}
        report["startedAt"] = started_at
        report["completedAt"] = utc_now()
        report["remover"] = {"pid": remover.pid, "exitCode": remover.returncode if remover.returncode is not None and remover.returncode >= 0 else None, "exitSignal": -remover.returncode if remover.returncode is not None and remover.returncode < 0 else None, "reaped": True, "reapedAt": utc_now()}
        report["removerStderr"] = stderr
        return report
    except subprocess.TimeoutExpired:
        signals_sent = []
        stdout = ""
        stderr = ""
        for sent_signal in (signal.SIGTERM, signal.SIGKILL):
            if remover.poll() is not None:
                break
            try:
                os.killpg(remover.pid, sent_signal)
                signals_sent.append({"signal": "SIGTERM" if sent_signal == signal.SIGTERM else "SIGKILL", "at": utc_now()})
            except ProcessLookupError:
                pass
            try:
                stdout, stderr = remover.communicate(timeout=max(0, min(1, cleanup_deadline - time.monotonic())))
                break
            except subprocess.TimeoutExpired:
                continue
        reaped = remover.returncode is not None
        reaped_at = utc_now() if reaped else None
        report = {"root": str(root), "allocated": allocated, "removed": allocated and not root.exists() and not root.is_symlink(), "cleanup_error": "independently supervised remover exceeded its deadline"}
        report["startedAt"] = started_at
        report["completedAt"] = utc_now()
        report["remover"] = {"pid": remover.pid, "exitCode": remover.returncode if remover.returncode is not None and remover.returncode >= 0 else None, "exitSignal": -remover.returncode if remover.returncode is not None and remover.returncode < 0 else None, "reaped": reaped, "reapedAt": reaped_at}
        report["removerStderr"] = stderr
        report["signalsSent"] = signals_sent
        return report


def lifecycle_times(path: Path, child_pid: int, complete: bool = False) -> tuple[float | None, float | None]:
    if not path.exists():
        return (None, None)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    records = []
    for line in lines:
        if not line.endswith("\n") and not complete:
            continue
        record = json.loads(line)
        if not isinstance(record, dict) or record.get("event") not in {"before-app-disposal", "after-app-disposal"}:
            raise ValueError("invalid lifecycle marker")
        if record.get("pid") != child_pid or not isinstance(record.get("at"), str) or not record["at"].endswith("Z"):
            raise ValueError("lifecycle marker identity or timestamp is invalid")
        stamp = datetime.fromisoformat(record["at"][:-1] + "+00:00")
        if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
            raise ValueError("lifecycle marker timestamp is not UTC")
        records.append((record["event"], stamp.timestamp() * 1000))
    starts = [at for event, at in records if event == "before-app-disposal"]
    ends = [at for event, at in records if event == "after-app-disposal"]
    if len(starts) > 1 or len(ends) > 1:
        raise ValueError("duplicate lifecycle markers")
    start = starts[0] if starts else None
    end = ends[0] if ends else None
    if start is not None and end is not None and not start <= end <= start + 10000:
        raise ValueError("lifecycle scope duration exceeded its ten second bound")
    if complete and (start is None or end is None):
        raise ValueError("lifecycle marker pair is incomplete")
    return (start, end)


def utc_milliseconds(value: object) -> float:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("expected a UTC ISO timestamp")
    return datetime.fromisoformat(value[:-1] + "+00:00").timestamp() * 1000


def valid_error_record(value: object) -> bool:
    return value is None or isinstance(value, dict) and isinstance(value.get("stage"), str) and isinstance(value.get("name"), str) and isinstance(value.get("message"), str) and (value.get("code") is None or isinstance(value.get("code"), str))


def validate_child_result(result: object, case: str, child_pid: int, end_ms: float) -> None:
    if not isinstance(result, dict) or result.get("schemaVersion") != 1 or result.get("scenario") != case or result.get("pid") != child_pid:
        raise ValueError("child result identity does not match the launched case")
    if not isinstance(result.get("appPort"), int) or not isinstance(result.get("fixturePort"), int):
        raise ValueError("child result is missing saved listener ports")
    cleanup_errors = result.get("cleanupErrors")
    if not valid_error_record(result.get("operationError")) or not valid_error_record(result.get("cleanupError")) or not isinstance(cleanup_errors, list) or not all(valid_error_record(error) for error in cleanup_errors):
        raise ValueError("child result contains an invalid error record")
    if result.get("operationError") is not None or result.get("cleanupError") is not None or cleanup_errors:
        raise ValueError("child result reports an operation or cleanup error")
    fixture_stopped = utc_milliseconds(result.get("fixtureStoppedAt"))
    if utc_milliseconds(result.get("fixtureStopStartedAt")) > fixture_stopped:
        raise ValueError("fixture stop timestamps are out of order")
    if end_ms > utc_milliseconds(result.get("fixtureStopStartedAt")):
        raise ValueError("fixture stop began before app scope disposal completed")
    refusals = result.get("refusals")
    if not isinstance(refusals, list) or len(refusals) != 2:
        raise ValueError("child result must contain one refusal probe for each listener")
    for listener, port in (("app", result["appPort"]), ("fixture", result["fixturePort"])):
        item = next((value for value in refusals if isinstance(value, dict) and value.get("listener") == listener), None)
        if item is None or item.get("port") != port or item.get("code") != "ECONNREFUSED" or item.get("error") is not None:
            raise ValueError(f"{listener} listener did not produce a real ECONNREFUSED result")
        probe_started = utc_milliseconds(item.get("startedAt"))
        probe_observed = utc_milliseconds(item.get("observedAt"))
        if probe_observed < probe_started:
            raise ValueError(f"{listener} refusal probe timestamps are out of order")
        if probe_started < fixture_stopped:
            raise ValueError(f"{listener} refusal probe began before fixture stop settled")
    utc_milliseconds(result.get("completedAt"))


def terminate_and_reap(child: subprocess.Popen[str], deadline: float, signals_sent: list[dict[str, str]]) -> tuple[str, str, str | None, str | None, bool]:
    observed_exit_at = utc_now() if child.poll() is not None else None
    if child.poll() is not None:
        stdout, stderr = child.communicate(timeout=max(0, deadline - time.monotonic()))
        return (stdout, stderr, observed_exit_at, utc_now(), True)
    for sent_signal in (signal.SIGTERM, signal.SIGKILL):
        if child.poll() is not None:
            break
        try:
            os.killpg(child.pid, sent_signal)
            signals_sent.append({"signal": "SIGTERM" if sent_signal == signal.SIGTERM else "SIGKILL", "at": utc_now()})
        except ProcessLookupError:
            pass
        try:
            stdout, stderr = child.communicate(timeout=max(0, min(1, deadline - time.monotonic())))
            observed_exit_at = observed_exit_at or utc_now()
            return (stdout, stderr, observed_exit_at, utc_now(), True)
        except subprocess.TimeoutExpired:
            continue
    try:
        stdout, stderr = child.communicate(timeout=max(0, deadline - time.monotonic()))
        observed_exit_at = observed_exit_at or utc_now()
        return (stdout, stderr, observed_exit_at, utc_now(), True)
    except subprocess.TimeoutExpired:
        return ("", "child could not be reaped before its deadline", observed_exit_at, None, False)


def run_case(evidence: Path, case: str, parent_deadline: float, remaining_cases: int, *, owned_root: Path | None = None, child_argv: list[str] | None = None) -> dict[str, object]:
    global FINALIZING
    install_signal_handlers()
    root = owned_root
    started_at = utc_now()
    child: subprocess.Popen[str] | None = None
    child_pid = None
    child_pgid = None
    children_started = 0
    child_exit_code = None
    child_exit_signal = None
    observed_exit_at = None
    reaped_at = None
    reaped = False
    signals_sent: list[dict[str, str]] = []
    child_stdout = ""
    child_stderr = ""
    operation_error: dict[str, object] | None = None
    cleanup_errors: list[dict[str, object]] = []
    child_result_path = None
    child_completed_at = None
    evidence_copied_at = None
    root_cleanup: dict[str, object] = {"root": str(root) if root is not None else "", "allocated": (root.exists() or root.is_symlink()) if root is not None else False, "removed": False, "startedAt": started_at, "completedAt": started_at, "error": None, "remover": None}
    case_root = None
    command_kind = "OWNED_PROCESS" if child_argv is not None else "LOCAL"
    try:
        if root is None:
            blocked = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
            try:
                root = Path(tempfile.mkdtemp(prefix=f"opencode-local-{case.lower()}-", dir="/tmp"))
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, blocked)
        root_cleanup["root"] = str(root)
        case_root = root / case
        prepare_case_root(case_root)
        if time.monotonic() >= parent_deadline:
            raise TimeoutError("parent cleanup deadline expired before child dispatch")
        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "OPENCODE_TEST_ROOT": str(root),
            "XDG_DATA_HOME": str(case_root / "data"),
            "XDG_CACHE_HOME": str(case_root / "cache"),
            "XDG_STATE_HOME": str(case_root / "state"),
            "XDG_CONFIG_HOME": str(case_root / "config"),
            "TMPDIR": str(case_root / "tmp"),
            "OPENCODE_TEST_HOME": str(case_root / "home"),
        }
        command = child_argv if child_argv is not None else ["/home/btnt51/.bun/bin/bun", "run", str(HERE / "runner.ts"), case]
        available_slot = (parent_deadline - time.monotonic()) / remaining_cases
        cleanup_reserve = min(15, max(2, available_slot * 0.2))
        available_child_time = available_slot - cleanup_reserve
        if available_child_time <= 0:
            raise TimeoutError("parent operation has no child and cleanup budget remaining")
        child_deadline = time.monotonic() + min(120, available_child_time)
        blocked = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            child = subprocess.Popen(command, cwd=HERE, env=clean_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            child_pid = child.pid
            child_pgid = child.pid
            children_started += 1
            persist(evidence / f"{case}.spawn.json", {"case": case, "pid": child_pid, "pgid": child_pgid, "at": utc_now()})
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, blocked)
        scope_deadline = None
        lifecycle = case_root / "lifecycle.jsonl"
        while child.poll() is None:
            if time.monotonic() >= child_deadline:
                operation_error = error_record("child-timeout", TimeoutError("LOCAL child exceeded the 120 second bound"))
                break
            try:
                start_ms, end_ms = lifecycle_times(lifecycle, child.pid) if command_kind == "LOCAL" else (None, None)
            except (OSError, ValueError, json.JSONDecodeError) as error:
                operation_error = error_record("lifecycle", error)
                break
            if start_ms is not None and scope_deadline is None:
                observed_wall_ms = time.time() * 1000
                observed_monotonic = time.monotonic()
                remaining = max(0, (start_ms + 10000 - observed_wall_ms) / 1000)
                scope_deadline = min(child_deadline, parent_deadline, observed_monotonic + remaining)
            if end_ms is not None:
                scope_deadline = None
            if scope_deadline is not None and time.monotonic() >= scope_deadline:
                operation_error = error_record("scope-timeout", TimeoutError("app scope teardown exceeded ten seconds"))
                break
            time.sleep(0.05)
        if child.poll() is not None:
            observed_exit_at = utc_now()
            child_stdout, child_stderr = child.communicate(timeout=max(0, parent_deadline - time.monotonic()))
            reaped = True
            reaped_at = utc_now()
            child_exit_code = child.returncode if child.returncode is not None and child.returncode >= 0 else None
            child_exit_signal = -child.returncode if child.returncode is not None and child.returncode < 0 else None
            if command_kind == "LOCAL":
                start_ms, end_ms = lifecycle_times(lifecycle, child.pid, complete=True)
                if start_ms is None or end_ms is None:
                    raise RuntimeError("lifecycle marker pair is incomplete")
                child_result = json.loads((case_root / "result.json").read_text(encoding="utf-8"))
                child_completed_at = child_result.get("completedAt")
                if child_result.get("operationError") is not None and operation_error is None:
                    operation_error = child_result["operationError"]
                child_cleanup_errors = child_result.get("cleanupErrors", [])
                if isinstance(child_cleanup_errors, list):
                    cleanup_errors.extend(child_cleanup_errors)
                elif child_result.get("cleanupError") is not None:
                    cleanup_errors.append(child_result["cleanupError"])
                validate_child_result(child_result, case, child.pid, end_ms)
            if child_exit_code != 0 or child_exit_signal is not None:
                operation_error = operation_error or error_record("child-exit", RuntimeError("child did not exit normally"))
    except BaseException as error:
        operation_error = operation_error or error_record("operation", error)
    finally:
        FINALIZING = True
        if child is not None and not reaped:
            try:
                child_stdout, child_stderr, observed_exit_at, reaped_at, reaped = terminate_and_reap(child, parent_deadline, signals_sent)
                child_exit_code = child.returncode if child.returncode is not None and child.returncode >= 0 else None
                child_exit_signal = -child.returncode if child.returncode is not None and child.returncode < 0 else None
            except BaseException as error:
                cleanup_errors.append(error_record("child-finalization", error))
        if child is not None and not reaped:
            cleanup_errors.append(error_record("child-finalization", TimeoutError("owned child was not reaped before the parent deadline")))
        stdout_path = evidence / f"{case}.stdout.txt"
        stderr_path = evidence / f"{case}.stderr.txt"
        if child is not None and reaped:
            try:
                stdout_path.write_text(child_stdout, encoding="utf-8")
                stderr_path.write_text(child_stderr, encoding="utf-8")
                if command_kind == "LOCAL" and case_root is not None and (case_root / "result.json").is_file():
                    destination = evidence / f"{case}.evidence"
                    if case_root.is_dir():
                        shutil.copytree(case_root, destination)
                        child_result_path = str(destination / "result.json")
                    else:
                        raise RuntimeError("child evidence root is not a directory")
                elif case_root is not None and case_root.is_dir():
                    shutil.copytree(case_root, evidence / f"{case}.evidence")
                evidence_copied_at = utc_now()
            except BaseException as error:
                cleanup_errors.append(error_record("evidence-copy", error))
        elif child is None and case_root is not None and case_root.is_dir():
            try:
                shutil.copytree(case_root, evidence / f"{case}.evidence")
                evidence_copied_at = utc_now()
            except BaseException as error:
                cleanup_errors.append(error_record("evidence-copy", error))
        elif child is None:
            evidence_copied_at = utc_now()
        cleanup_started = utc_now()
        if child is not None and not reaped:
            root_cleanup = {"root": str(root), "allocated": root.exists() or root.is_symlink(), "removed": False, "startedAt": cleanup_started, "completedAt": utc_now(), "error": error_record("root-cleanup", RuntimeError("root retained because owned child was not reaped")), "remover": None}
            cleanup_errors.append(root_cleanup["error"])
        elif root is None:
            root_cleanup = {"root": "", "allocated": False, "removed": False, "startedAt": cleanup_started, "completedAt": utc_now(), "error": None, "remover": None}
        else:
            try:
                cleanup = supervised_cleanup(root, deadline=parent_deadline)
                cleanup_error = cleanup.get("cleanup_error")
                root_cleanup = {
                    "root": str(root), "allocated": bool(cleanup.get("allocated")), "removed": bool(cleanup.get("removed")),
                    "startedAt": cleanup.get("startedAt", cleanup_started), "completedAt": cleanup.get("completedAt", utc_now()),
                    "error": error_record("root-cleanup", cleanup_error) if cleanup_error else None,
                    "remover": cleanup.get("remover"),
                }
                if cleanup_error:
                    cleanup_errors.append(root_cleanup["error"])
            except BaseException as error:
                root_cleanup = {"root": str(root), "allocated": root.exists() or root.is_symlink(), "removed": False, "startedAt": cleanup_started, "completedAt": utc_now(), "error": error_record("root-cleanup", error), "remover": None}
                cleanup_errors.append(root_cleanup["error"])
        if child_result_path and child_completed_at and reaped_at and observed_exit_at and evidence_copied_at:
            try:
                sequence = [utc_milliseconds(child_completed_at), utc_milliseconds(observed_exit_at), utc_milliseconds(reaped_at), utc_milliseconds(evidence_copied_at), utc_milliseconds(root_cleanup["completedAt"])]
                if sequence != sorted(sequence):
                    operation_error = operation_error or error_record("parent-evidence-order", ValueError("child, reap, evidence, and root cleanup timestamps are out of order"))
            except ValueError as error:
                operation_error = operation_error or error_record("parent-evidence-order", error)
    result = {
        "schemaVersion": 1, "case": case, "childrenStarted": children_started,
        "receivedSignal": RECEIVED_SIGNAL,
        "operationError": operation_error,
        "cleanupError": cleanup_errors[0] if cleanup_errors else None,
        "cleanupErrors": cleanup_errors,
        "child": None if child is None else {
            "pid": child_pid, "pgid": child_pgid, "commandKind": command_kind,
            "exitCode": child_exit_code, "exitSignal": child_exit_signal,
            "observedExitAt": observed_exit_at, "reaped": reaped, "reapedAt": reaped_at,
            "signalsSent": signals_sent, "stdoutPath": str(stdout_path), "stderrPath": str(stderr_path),
        },
        "childResultPath": child_result_path, "evidenceCopiedAt": evidence_copied_at,
        "rootCleanup": root_cleanup, "completedAt": utc_now(),
    }
    persist(evidence / f"{case}.parent.json", result)
    FINALIZING = False
    return result


def prepare_case_root(case_root: Path) -> None:
    case_root.mkdir()
    for directory in ("config", "data", "cache", "state", "tmp", "home", "bin", "logs", "repos"):
        (case_root / directory).mkdir()


def route_cases_valid() -> bool:
    accepted = [
        {"destination": "127.0.0.0/8", "device": "lo", "family": "inet"},
        {"destination": "127.0.0.1/32", "device": "lo", "family": "inet"},
        {"destination": "127.255.255.255/32", "device": "lo", "family": "inet"},
        {"destination": "::1/128", "device": "lo", "family": "inet6"},
    ]
    rejected = [
        {"destination": "10.0.0.0/8", "device": "lo", "family": "inet"},
        {"destination": "default", "device": "lo", "family": "inet"},
        {"destination": "0.0.0.0/0", "device": "lo", "family": "inet"},
        {"destination": "::/0", "device": "lo", "family": "inet6"},
        {"destination": "ff00::/8", "device": "lo", "family": "inet6"},
        {"malformed": "bad", "device": "lo", "family": "inet"},
        {"destination": "::1/128", "device": "lo", "family": "inet"},
        {"destination": "127.0.0.1/32", "device": "eth0", "family": "inet"},
    ]
    return all(route_ok([row]) for row in accepted) and not any(route_ok([row]) for row in rejected)


def stage_input_hashes() -> dict[str, str]:
    paths = [HERE / "runner.ts", HERE / "launcher.py", HERE / "test_cleanup.py", HERE / "package.json", HERE / "tsconfig.json"]
    result = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    for label, path in (("server-link", HERE / "node_modules/@opencode/server"), ("effect-link", HERE / "node_modules/effect"), ("bun-types-link", HERE / "node_modules/@types/bun")):
        target = os.path.realpath(path) if path.is_symlink() else "missing"
        link = os.readlink(path) if path.is_symlink() else "missing"
        result[label] = hashlib.sha256(f"{link}\0{target}".encode()).hexdigest()
    return result


def write_stage_receipt(evidence: Path, stage: str, input_hashes_value: dict[str, str], started_at: str, argv: list[str] | None, exit_code: int | None, timed_out: bool, stdout: str, stderr: str, verdict: str) -> Path:
    path = evidence / "stages" / f"{stage}.json"
    persist(path, {"stage": stage, "attempt": 6, "inputHashes": input_hashes_value, "startedAt": started_at, "completedAt": utc_now(), "argv": argv, "exitCode": exit_code, "exitSignal": -exit_code if exit_code is not None and exit_code < 0 else None, "timedOut": timed_out, "stdout": stdout, "stderr": stderr, "verdict": verdict})
    if verdict != "PASS":
        raise RuntimeError(f"readiness stage failed: {stage}")
    return path


def check_host_safe(evidence: Path) -> dict[str, str]:
    stage_paths = []
    hashes = stage_input_hashes()
    started = utc_now()
    try:
        for path in (HERE / "launcher.py", HERE / "test_cleanup.py"):
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        result = "parsed launcher.py and test_cleanup.py"
        passed = True
    except (OSError, SyntaxError, ValueError) as error:
        result = ""
        diagnostic = str(error)
        passed = False
    stage_paths.append(write_stage_receipt(evidence, "python-parse", hashes, started, None, None, False, result, "" if passed else diagnostic, "PASS" if passed else "FAIL"))

    transpile_argv = ["/home/btnt51/.bun/bin/bun", "-e", "new Bun.Transpiler({loader:'ts'}).transformSync(await Bun.file('runner.ts').text())"]
    started = utc_now()
    try:
        result = subprocess.run(transpile_argv, cwd=HERE, check=False, capture_output=True, text=True, timeout=30)
        stage_paths.append(write_stage_receipt(evidence, "bun-ts-parse", stage_input_hashes(), started, transpile_argv, result.returncode, False, result.stdout, result.stderr, "PASS" if result.returncode == 0 else "FAIL"))
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout if isinstance(error.stdout, str) else ""
        stderr = error.stderr if isinstance(error.stderr, str) else ""
        stage_paths.append(write_stage_receipt(evidence, "bun-ts-parse", stage_input_hashes(), started, transpile_argv, None, True, stdout, stderr, "FAIL"))
    except OSError as error:
        stage_paths.append(write_stage_receipt(evidence, "bun-ts-parse", stage_input_hashes(), started, transpile_argv, None, False, "", str(error), "FAIL"))

    typecheck_argv = ["/home/btnt51/.bun/bin/bun", "/home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js", "--noEmit", "-p", "tsconfig.json"]
    started = utc_now()
    try:
        result = subprocess.run(typecheck_argv, cwd=HERE, check=False, capture_output=True, text=True, timeout=120)
        stage_paths.append(write_stage_receipt(evidence, "strict-typing", stage_input_hashes(), started, typecheck_argv, result.returncode, False, result.stdout, result.stderr, "PASS" if result.returncode == 0 else "FAIL"))
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout if isinstance(error.stdout, str) else ""
        stderr = error.stderr if isinstance(error.stderr, str) else ""
        stage_paths.append(write_stage_receipt(evidence, "strict-typing", stage_input_hashes(), started, typecheck_argv, None, True, stdout, stderr, "FAIL"))
    except OSError as error:
        stage_paths.append(write_stage_receipt(evidence, "strict-typing", stage_input_hashes(), started, typecheck_argv, None, False, "", str(error), "FAIL"))

    cleanup_argv = [sys.executable, "-m", "unittest", "test_cleanup.py"]
    started = utc_now()
    try:
        result = subprocess.run(cleanup_argv, cwd=HERE, check=False, capture_output=True, text=True, timeout=90)
        stage_paths.append(write_stage_receipt(evidence, "cleanup-execution-boundary-regressions", stage_input_hashes(), started, cleanup_argv, result.returncode, False, result.stdout, result.stderr, "PASS" if result.returncode == 0 else "FAIL"))
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout if isinstance(error.stdout, str) else ""
        stderr = error.stderr if isinstance(error.stderr, str) else ""
        stage_paths.append(write_stage_receipt(evidence, "cleanup-execution-boundary-regressions", stage_input_hashes(), started, cleanup_argv, None, True, stdout, stderr, "FAIL"))
    except OSError as error:
        stage_paths.append(write_stage_receipt(evidence, "cleanup-execution-boundary-regressions", stage_input_hashes(), started, cleanup_argv, None, False, "", str(error), "FAIL"))

    started = utc_now()
    hashes = stage_input_hashes()
    passed = route_cases_valid()
    result = "finite route contract records accepted" if passed else "finite route contract record mismatch"
    diagnostic = "" if passed else "one or more finite route records had the wrong acceptance result"
    stage_paths.append(write_stage_receipt(evidence, "finite-route-cases", hashes, started, None, None, False, result, "" if passed else diagnostic, "PASS" if passed else "FAIL"))

    started = utc_now()
    snapshot = stage_input_hashes()
    try:
        hashes = input_hashes()
        binding = json.dumps(hashes, sort_keys=True)
        passed = snapshot == hashes
        diagnostic = "" if passed else "input hashes changed during link binding"
    except (OSError, RuntimeError) as error:
        hashes = snapshot
        binding = ""
        diagnostic = str(error)
        passed = False
    stage_paths.append(write_stage_receipt(evidence, "hash-link-binding", snapshot, started, None, None, False, binding, diagnostic, "PASS" if passed else "FAIL"))
    if stage_input_hashes() != hashes:
        raise RuntimeError("inputs changed after readiness stages")
    return hashes


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--run", action="store_true")
    parser.add_argument("--attempt6", action="store_const", const=6, dest="attempt")
    parser.add_argument("--remove-root")
    args = parser.parse_args()
    if args.remove_root:
        if args.check or args.run or args.attempt is not None:
            raise SystemExit("cleanup-only mode cannot be combined with another mode")
        root = Path(os.path.abspath(args.remove_root))
        if root == Path("/tmp") or not root.is_relative_to(Path("/tmp")) or not root.relative_to(Path("/tmp")).parts[0].startswith(("opencode-local-", "local-discovery-")):
            raise SystemExit("cleanup-only mode accepts only owned temporary roots")
        print(json.dumps(cleanup_root(root)))
        return 0
    if args.attempt != 6:
        raise SystemExit("this launcher is reserved for attempt 6")
    if args.check == args.run:
        raise SystemExit("select exactly one of --check or --run")
    evidence = EVIDENCE_BASE / ("readiness" if args.check else "runtime")
    if args.check:
        evidence.mkdir(parents=True, exist_ok=False)
        hashes = check_host_safe(evidence)
        persist(evidence / "input-hashes.json", hashes)
        receipts = sorted((evidence / "stages").glob("*.json"))
        expected_stages = {"python-parse", "bun-ts-parse", "strict-typing", "cleanup-execution-boundary-regressions", "finite-route-cases", "hash-link-binding"}
        if {path.stem for path in receipts} != expected_stages:
            raise RuntimeError("readiness stage receipt set is incomplete")
        stage_results = [json.loads(path.read_text(encoding="utf-8")) for path in receipts]
        if any(item.get("attempt") != args.attempt or item.get("verdict") != "PASS" or item.get("inputHashes") != hashes for item in stage_results):
            raise RuntimeError("readiness stage receipt is failed or stale")
        persist(evidence / "PASS.json", {"attempt": args.attempt, "completedAt": utc_now(), "input_hashes": hashes, "stages": [str(path) for path in receipts]})
        return 0
    ready = EVIDENCE_BASE / "readiness"
    evidence.mkdir(parents=True, exist_ok=False)
    recorded = json.loads((ready / "PASS.json").read_text(encoding="utf-8"))
    current = input_hashes()
    if recorded.get("attempt") != args.attempt or recorded.get("input_hashes") != current:
        raise RuntimeError("readiness evidence is missing or does not cover current inputs")
    persist(evidence / "runtime-claim.json", {"attempt": args.attempt, "claimedAt": utc_now(), "inputHashes": current})
    total_deadline = time.monotonic() + 510
    if time.monotonic() >= total_deadline:
        raise TimeoutError("LOCAL parent operation exceeded the 510 second bound")
    proof(evidence)
    if time.monotonic() >= total_deadline:
        raise TimeoutError("LOCAL parent operation exceeded the 510 second bound")
    cases = ("LOCAL_SUCCESS", "LOCAL_EMPTY", "LOCAL_HTTP_FAILURE", "LOCAL_DECODE_SHOW_FAILURE")
    for index, case in enumerate(cases):
        if time.monotonic() >= total_deadline:
            raise TimeoutError("LOCAL parent operation exceeded the 510 second bound")
        result = run_case(evidence, case, total_deadline, len(cases) - index)
        if result["receivedSignal"] == "SIGTERM":
            return 143
        if result["receivedSignal"] == "SIGINT":
            return 130
        if result["operationError"] is not None or result["cleanupError"] is not None:
            return 1
        if result["childrenStarted"] != 1 or result["child"] is None or not result["child"]["reaped"] or result["child"]["exitCode"] != 0 or result["child"]["exitSignal"] is not None or result["childResultPath"] is None or result["evidenceCopiedAt"] is None or result["rootCleanup"]["allocated"] is not True or result["rootCleanup"]["removed"] is not True:
            return 1
    if time.monotonic() > total_deadline:
        raise TimeoutError("LOCAL parent operation exceeded the 510 second bound")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
