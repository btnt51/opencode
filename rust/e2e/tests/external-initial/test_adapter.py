"""EXTERNAL public-result adapter and lifecycle watchdog."""

from __future__ import annotations

import hashlib
import importlib.util
import ipaddress
import json
import os
import signal
import subprocess
import sys
import tempfile
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import unittest

DRIVER_PATH = Path("/home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py")
DRIVER_SHA256 = "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460"
CASES = ("COHERE", "FACTORY_OK", "FACTORY_NO_EXPORT", "FACTORY_NONCALLABLE", "FACTORY_MISSING_MODULE", "FACTORY_THROWS", "DISPATCH_UNSUPPORTED", "AUTH_DIGITALOCEAN", "AUTH_GITLAB", "AUTH_OPENAI", "AUTH_POE", "AUTH_SNOWFLAKE")
FACTORY = {
    "FACTORY_OK": (1, 1, 1, [{"name": "external-owned", "marker": "EXTERNAL_MARKER"}], ["external-model"]),
    "FACTORY_NO_EXPORT": (1, 0, 0, [], []), "FACTORY_NONCALLABLE": (1, 0, 0, [], []),
    "FACTORY_MISSING_MODULE": (0, 0, 0, [], []),
    "FACTORY_THROWS": (1, 1, 0, [{"name": "external-owned", "marker": "EXTERNAL_MARKER"}], []),
    "DISPATCH_UNSUPPORTED": (0, 0, 0, [], []),
}


class BaseInterrupted(Exception):
    def __init__(self, signal_name: str):
        self.signal_name = signal_name
        super().__init__(signal_name)


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _iso(value: Any) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
        return True
    except ValueError:
        return False


def _error(stage: str, exc: BaseException) -> dict[str, Any]:
    code = getattr(exc, "code", None)
    return {"stage": stage, "name": type(exc).__name__, "message": f"{stage} failed", "code": code if isinstance(code, str) else None}


def load_driver() -> Any:
    if hashlib.sha256(DRIVER_PATH.read_bytes()).hexdigest() != DRIVER_SHA256:
        raise RuntimeError("accepted driver identity mismatch")
    spec = importlib.util.spec_from_file_location("accepted_local_driver", DRIVER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("accepted driver unavailable")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    return driver


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("expected JSON object")
    return value


def validate_result(case: str, result_path: Path, pid: int) -> None:
    result = _read_json(result_path)
    required = ("schemaVersion", "kind", "case", "pid", "outcome", "countersFile", "resources", "operationError", "cleanupError", "cleanupErrors", "completedAt")
    if not all(key in result for key in required):
        raise ValueError("EXTERNAL result fields incomplete")
    expected_kind = "UNIT_PROBE" if case == "UNIT_PROBE" else "EXTERNAL"
    if (result.get("schemaVersion"), result.get("kind"), result.get("case"), result.get("pid")) != (1, expected_kind, case, pid):
        raise ValueError("EXTERNAL result identity mismatch")
    if not _iso(result.get("completedAt")):
        raise ValueError("EXTERNAL completion timestamp invalid")
    if result.get("operationError") is not None or result.get("cleanupError") is not None or result.get("cleanupErrors") != []:
        raise ValueError("EXTERNAL operation or cleanup error")
    if result.get("countersFile") != ("factory-counters.json" if case in FACTORY else None):
        raise ValueError("EXTERNAL counter-file reference mismatch")
    resources = result.get("resources")
    if not isinstance(resources, list) or len(resources) != (1 if case.startswith("AUTH_") else 0):
        raise ValueError("EXTERNAL resource count mismatch")
    if case in FACTORY:
        counters = _read_json(result_path.parent / "factory-counters.json")
        evaluations, factories, languages, options, ids = FACTORY[case]
        expected = {"schemaVersion": 1, "moduleEvaluations": evaluations, "factoryCalls": factories, "languageCalls": languages,
                    "modelCalls": 0, "receivedOptions": options, "modelIDs": ids}
        if counters != expected:
            raise ValueError("factory counter contract mismatch")
    outcome = result.get("outcome")
    if case == "UNIT_PROBE":
        if result.get("outcome") is not None or resources:
            raise ValueError("UNIT_PROBE must not exercise a provider")
        return
    if case == "COHERE":
        expected = {"_tag": "Success", "provider": "cohere.chat", "modelId": "command-r-plus", "specificationVersion": "v3"}
        if outcome != expected:
            raise ValueError("Cohere outcome mismatch")
    elif case in FACTORY:
        if case == "FACTORY_OK":
            expected = {"_tag": "Success", "provider": "owned.external", "modelId": "external-model", "specificationVersion": "v3"}
            if outcome != expected:
                raise ValueError("factory success outcome mismatch")
        elif not isinstance(outcome, dict) or outcome.get("_tag") != "Failure" or not isinstance(outcome.get("error"), dict) or outcome["error"].get("_tag") != "AISDK.InitError" or outcome["error"].get("providerID") != "external-owned":
            raise ValueError("factory failure outcome mismatch")
    elif case.startswith("AUTH_"):
        _validate_oauth(resources[0])
    else:
        raise ValueError("unknown EXTERNAL case")


def _validate_oauth(item: Any) -> None:
    if not isinstance(item, dict) or item.get("name") != "oauth-callback" or type(item.get("port")) is not int or not (1 <= item["port"] <= 65535):
        raise ValueError("OAuth callback identity mismatch")
    probe, refusal = item.get("probe404"), item.get("refusal")
    if not isinstance(probe, dict) or not isinstance(refusal, dict) or probe.get("status") != 404 or refusal.get("code") != "ECONNREFUSED" or refusal.get("error") is not None:
        raise ValueError("OAuth callback probe/refusal mismatch")
    probe_endpoint = _validate_endpoint(probe.get("endpoint"), item["port"])
    refusal_endpoint = _validate_endpoint(refusal.get("endpoint"), item["port"])
    if probe_endpoint != refusal_endpoint:
        raise ValueError("OAuth callback endpoint changed between request and refusal")
    times = (probe.get("startedAt"), probe.get("observedAt"), item.get("cancelStartedAt"), item.get("cancelledAt"), refusal.get("startedAt"), refusal.get("observedAt"))
    if not all(_iso(value) for value in times) or tuple(times) != tuple(sorted(times)):
        raise ValueError("OAuth callback order/timestamps invalid")
    refusal_elapsed = datetime.fromisoformat(refusal["observedAt"][:-1] + "+00:00").timestamp() - datetime.fromisoformat(refusal["startedAt"][:-1] + "+00:00").timestamp()
    if refusal_elapsed > 3:
        raise ValueError("OAuth callback refusal exceeded 3 seconds")
    redirect = item.get("redirectURI")
    if not isinstance(redirect, str) or not redirect:
        raise ValueError("OAuth redirect URI missing")


def _validate_endpoint(endpoint: Any, callback_port: int) -> dict[str, Any]:
    if not isinstance(endpoint, dict) or set(endpoint) != {"address", "family", "port"}:
        raise ValueError("OAuth socket endpoint fields invalid")
    if not isinstance(endpoint.get("address"), str) or type(endpoint.get("family")) is not int or type(endpoint.get("port")) is not int:
        raise ValueError("OAuth socket endpoint values invalid")
    address = ipaddress.ip_address(endpoint["address"])
    if address.version == 4:
        loopback = address in ipaddress.IPv4Network("127.0.0.0/8")
    else:
        loopback = address == ipaddress.IPv6Address("::1")
    if not loopback or endpoint["family"] != address.version or endpoint["port"] != callback_port:
        raise ValueError("OAuth socket endpoint is not the callback loopback")
    return endpoint


def validate_oauth_outcome(outcome: Any, resource: dict[str, Any]) -> None:
    from urllib.parse import parse_qs, urlparse
    if not isinstance(outcome, dict) or not isinstance(outcome.get("attemptID"), str) or not outcome["attemptID"] or outcome.get("mode") != "auto":
        raise ValueError("OAuth attempt metadata invalid")
    authorization = outcome.get("authorizationURL")
    if not isinstance(authorization, str):
        raise ValueError("OAuth authorization URL missing")
    parsed = urlparse(authorization)
    values = parse_qs(parsed.query).get("redirect_uri", [])
    if parsed.scheme not in ("http", "https") or len(values) != 1:
        raise ValueError("OAuth authorization URL redirect parameter invalid")
    redirect = urlparse(values[0])
    if redirect.scheme != "http" or redirect.hostname not in ("localhost", "127.0.0.1") or not redirect.port or redirect.username is not None or redirect.password is not None:
        raise ValueError("OAuth redirect URI is not numeric loopback HTTP")
    if redirect.port != resource.get("port") or values[0] != resource.get("redirectURI"):
        raise ValueError("OAuth redirect URI and callback resource differ")


def validate_parent(case: str, parent_path: Path, owned_root: Path, copied_result_completed_at: str | None = None) -> dict[str, Any]:
    parent = _read_json(parent_path)
    if parent.get("schemaVersion") != 1 or parent.get("case") != case or parent.get("childrenStarted") != 1:
        raise ValueError("base parent identity/child count mismatch")
    if parent.get("receivedSignal") is not None or parent.get("operationError") is not None or parent.get("cleanupError") is not None or parent.get("cleanupErrors") != []:
        raise ValueError("base parent operation or cleanup error")
    child = parent.get("child")
    if not isinstance(child, dict):
        raise ValueError("base child record missing")
    pid = child.get("pid")
    if not isinstance(pid, int) or pid <= 0 or child.get("pgid") != pid or child.get("commandKind") != "OWNED_PROCESS":
        raise ValueError("base child identity mismatch")
    if child.get("exitCode") != 0 or child.get("exitSignal") is not None or child.get("reaped") is not True or child.get("signalsSent") != []:
        raise ValueError("base child exit/reap mismatch")
    cleanup = parent.get("rootCleanup")
    if not isinstance(cleanup, dict) or cleanup.get("root") != str(owned_root) or cleanup.get("allocated") is not True or cleanup.get("removed") is not True or cleanup.get("error") is not None:
        raise ValueError("base root cleanup mismatch")
    remover = cleanup.get("remover")
    if not isinstance(remover, dict) or not isinstance(remover.get("pid"), int) or remover["pid"] <= 0 or remover.get("exitCode") != 0 or remover.get("exitSignal") is not None or remover.get("reaped") is not True:
        raise ValueError("base remover mismatch")
    if owned_root.exists() or owned_root.is_symlink():
        raise ValueError("owned root remains")
    ordered = (child.get("observedExitAt"), child.get("reapedAt"), parent.get("evidenceCopiedAt"), cleanup.get("startedAt"), cleanup.get("completedAt"), parent.get("completedAt"))
    if not all(_iso(value) for value in ordered) or not _iso(remover.get("reapedAt")):
        raise ValueError("base lifecycle timestamp invalid")
    epochs = [datetime.fromisoformat(value[:-1] + "+00:00").timestamp() for value in ordered]
    if epochs != sorted(epochs) or datetime.fromisoformat(remover["reapedAt"][:-1] + "+00:00").timestamp() > epochs[4]:
        raise ValueError("base lifecycle ordering invalid")
    if copied_result_completed_at is not None and (not _iso(copied_result_completed_at) or datetime.fromisoformat(copied_result_completed_at[:-1] + "+00:00").timestamp() > epochs[0]):
        raise ValueError("copied result completion ordering invalid")
    if parent.get("childResultPath") is not None or not (parent_path.parent / f"{case}.evidence").is_dir():
        raise ValueError("base copied evidence missing")
    for stream_key, suffix in (("stdoutPath", "stdout.txt"), ("stderrPath", "stderr.txt")):
        stream_path = child.get(stream_key)
        if not isinstance(stream_path, str) or Path(stream_path) != parent_path.parent / f"{case}.{suffix}" or not Path(stream_path).is_file():
            raise ValueError("base child stream evidence missing")
    return parent


def validate_probe_reaped_cleanup(case: str, parent_path: Path, owned_root: Path) -> dict[str, Any]:
    parent = _read_json(parent_path)
    child = parent.get("child")
    cleanup = parent.get("rootCleanup")
    if parent.get("schemaVersion") != 1 or parent.get("case") != case or parent.get("childrenStarted") != 1 or parent.get("receivedSignal") is not None:
        raise ValueError("UNIT_PROBE parent identity invalid")
    if not isinstance(child, dict) or not isinstance(child.get("pid"), int) or child["pid"] <= 0 or child.get("pgid") != child["pid"] or child.get("commandKind") != "OWNED_PROCESS":
        raise ValueError("UNIT_PROBE child identity invalid")
    if child.get("reaped") is not True:
        raise ValueError("UNIT_PROBE child was not reaped")
    if not isinstance(cleanup, dict) or cleanup.get("root") != str(owned_root) or cleanup.get("allocated") is not True or cleanup.get("removed") is not True or cleanup.get("error") is not None:
        raise ValueError("UNIT_PROBE root cleanup failed")
    remover = cleanup.get("remover")
    if not isinstance(remover, dict) or not isinstance(remover.get("pid"), int) or remover["pid"] <= 0 or remover.get("exitCode") != 0 or remover.get("exitSignal") is not None or remover.get("reaped") is not True:
        raise ValueError("UNIT_PROBE root remover was not reaped")
    if owned_root.exists() or owned_root.is_symlink():
        raise ValueError("UNIT_PROBE root remains")
    ordered = (child.get("observedExitAt"), child.get("reapedAt"), parent.get("evidenceCopiedAt"), cleanup.get("startedAt"), cleanup.get("completedAt"), parent.get("completedAt"))
    if not all(_iso(value) for value in ordered) or not _iso(remover.get("reapedAt")):
        raise ValueError("UNIT_PROBE cleanup timestamps invalid")
    epochs = [datetime.fromisoformat(value[:-1] + "+00:00").timestamp() for value in ordered]
    if epochs != sorted(epochs) or datetime.fromisoformat(remover["reapedAt"][:-1] + "+00:00").timestamp() > epochs[4]:
        raise ValueError("UNIT_PROBE cleanup timestamp order invalid")
    if parent.get("childResultPath") is not None or not (parent_path.parent / f"{case}.evidence").is_dir():
        raise ValueError("UNIT_PROBE copied evidence missing")
    for stream_key, suffix in (("stdoutPath", "stdout.txt"), ("stderrPath", "stderr.txt")):
        stream_path = child.get(stream_key)
        if not isinstance(stream_path, str) or Path(stream_path) != parent_path.parent / f"{case}.{suffix}" or not Path(stream_path).is_file():
            raise ValueError("UNIT_PROBE child stream evidence missing")
    return parent


def _fail_watch(watch: dict[str, Any], case: str, failure_path: Path | None, pgid: int | None, error: dict[str, Any]) -> dict[str, Any]:
    watch["error"] = error
    if failure_path is not None:
        with failure_path.open("x", encoding="utf-8") as output:
            json.dump({"case":case,"error":error,"recordedAt":_utc()}, output, sort_keys=True)
            output.write("\n")
    if pgid is None:
        return watch
    watch["signalsSent"].append({"signal":"SIGTERM","at":_utc()})
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        watch["signalsSent"].pop()
        return watch
    time.sleep(1)
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return watch
    watch["signalsSent"].append({"signal":"SIGKILL","at":_utc()})
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        watch["signalsSent"].pop()
    return watch


def validate_markers(watch: dict[str, Any]) -> None:
    start, end = watch.get("startEpochMs"), watch.get("endEpochMs")
    if start is None or end is None or watch.get("error") is not None:
        raise ValueError("watchdog did not retain a valid marker pair")
    if not (start <= end <= start + 10000):
        raise ValueError("disposal interval exceeded 10 seconds")


def watch_lifecycle(spawn_path: Path, case: str, lifecycle: Path, deadline: float, stop: threading.Event, failure_path: Path | None = None) -> dict[str, Any]:
    watch: dict[str, Any] = {"startEpochMs": None, "endEpochMs": None, "signalsSent": [], "error": None}
    pid = pgid = None
    offset, pending = 0, b""
    seen: set[str] = set()
    while True:
        if pid is None and spawn_path.is_file():
            try:
                spawn = _read_json(spawn_path)
                pid, pgid = spawn.get("pid"), spawn.get("pgid")
                if spawn.get("case") != case or not isinstance(pid, int) or pid <= 0 or pgid != pid:
                    raise ValueError("spawn checkpoint identity invalid")
            except (ValueError, OSError) as exc:
                watch["error"] = _error("spawn-checkpoint", exc)
                return watch
        if pid is not None and lifecycle.exists():
            with lifecycle.open("rb") as source:
                source.seek(offset)
                pending += source.read()
                offset = source.tell()
            lines = pending.split(b"\n")
            pending = lines.pop()
            for raw in lines:
                try:
                    row = json.loads(raw)
                except (ValueError, UnicodeDecodeError):
                    return _fail_watch(watch, case, failure_path, pgid, {"stage":"lifecycle-marker","name":"ValueError","message":"malformed complete marker","code":None})
                if not isinstance(row, dict):
                    return _fail_watch(watch, case, failure_path, pgid, {"stage":"lifecycle-marker","name":"ValueError","message":"complete marker is not an object","code":None})
                event = row.get("event")
                if event not in ("before-app-disposal", "after-app-disposal"):
                    return _fail_watch(watch, case, failure_path, pgid, {"stage":"lifecycle-marker","name":"ValueError","message":"unknown lifecycle marker","code":None})
                if row.get("pid") != pid or event in seen or not _iso(row.get("at")):
                    return _fail_watch(watch, case, failure_path, pgid, {"stage":"lifecycle-marker","name":"ValueError","message":"wrong identity, duplicate, or invalid marker","code":None})
                seen.add(event)
                stamp = datetime.fromisoformat(row["at"][:-1] + "+00:00").timestamp() * 1000
                if event == "before-app-disposal":
                    watch["startEpochMs"] = stamp
                    watch["deadline"] = time.monotonic() + max(0, (stamp + 10000 - time.time() * 1000) / 1000)
                elif watch["startEpochMs"] is None:
                    return _fail_watch(watch, case, failure_path, pgid, {"stage":"lifecycle-marker","name":"ValueError","message":"end marker preceded start","code":None})
                else:
                    watch["endEpochMs"] = stamp
        if watch["startEpochMs"] is not None and watch["endEpochMs"] is None and time.monotonic() >= min(watch.get("deadline", deadline), deadline):
            return _fail_watch(watch, case, failure_path, pgid, {"stage":"live-watchdog","name":"TimeoutError","message":"app disposal exceeded 10 seconds","code":None})
        if time.monotonic() >= deadline:
            return watch
        if stop.is_set():
            return watch
        time.sleep(0.02)
    return watch


def run_case(driver: Any, evidence: Path, case: str, deadline: float, root: Path, argv: list[str]) -> dict[str, Any]:
    stop = threading.Event()
    watch: dict[str, Any] = {"startEpochMs": None, "endEpochMs": None, "signalsSent": [], "error": None}
    call_start = time.monotonic()
    call_deadline = min(deadline, call_start + 75)
    def monitor() -> None:
        try:
            watch.update(watch_lifecycle(evidence / f"{case}.spawn.json", case, root / case / "lifecycle.jsonl", call_deadline, stop, evidence / f"{case}.watchdog-failure.json"))
        except BaseException as exc:
            watch["error"] = _error("live-watchdog", exc)

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()
    call_error = None
    try:
        driver.run_case(evidence, case, call_deadline, 1, owned_root=root, child_argv=argv)
    except BaseException as exc:
        call_error = _error("base-runner", exc)
    finally:
        stop.set()
        thread.join(timeout=2)
    validation_error = None
    parent_signal = None
    parent_path = evidence / f"{case}.parent.json"
    result_path = evidence / f"{case}.evidence" / "result.json"
    try:
        parent_record = _read_json(parent_path)
        if parent_record.get("receivedSignal") in ("SIGTERM", "SIGINT"):
            parent_signal = parent_record["receivedSignal"]
            raise ValueError("base operation interrupted")
        copied_result = _read_json(result_path)
        parent = validate_parent(case, parent_path, root, copied_result.get("completedAt"))
        validate_markers(watch)
        validate_result(case, result_path, parent["child"]["pid"])
        if case.startswith("AUTH_"):
            result = _read_json(result_path)
            validate_oauth_outcome(result.get("outcome"), result["resources"][0])
            boundary = watch["startEpochMs"]
            all_times = [result["resources"][0]["probe404"][key] for key in ("startedAt", "observedAt")]
            all_times += [result["resources"][0][key] for key in ("cancelStartedAt", "cancelledAt")]
            all_times += [result["resources"][0]["refusal"][key] for key in ("startedAt", "observedAt")]
            if any(datetime.fromisoformat(value[:-1] + "+00:00").timestamp() * 1000 > boundary for value in all_times):
                raise ValueError("OAuth callback lifecycle crossed disposal boundary")
    except BaseException as exc:
        validation_error = _error("external-validation", exc)
    receipt = {"schemaVersion":1,"case":case,"baseParentPath":str(parent_path),"childResultPath":str(result_path),
               "watchdog":{key:watch[key] for key in ("startEpochMs","endEpochMs","signalsSent","error")},
               "validationError":validation_error or call_error,"verdict":"PASS" if validation_error is None and call_error is None else "FAIL","completedAt":_utc()}
    with (evidence / f"{case}.external.json").open("x", encoding="utf-8") as output:
        json.dump(receipt, output, sort_keys=True)
        output.write("\n")
    if parent_signal:
        raise BaseInterrupted(parent_signal)
    if isinstance(call_error, dict) and call_error.get("name") == "KeyboardInterrupt":
        raise BaseInterrupted("SIGINT")
    if validation_error or call_error:
        raise RuntimeError(f"{case}: {(validation_error or call_error)['message']}")
    return receipt


class ExternalAdapterProbeTest(unittest.TestCase):
    def controller(self, mode: str) -> dict[str, Any]:
        path = Path(__file__).parent / "probes" / "unit_probe_controller.py"
        attempt = int(os.environ["OWN_TEST_ATTEMPT"])
        if attempt <= 0:
            raise ValueError("OWN_TEST_ATTEMPT must be positive")
        workspace = Path(tempfile.mkdtemp(prefix="opencode-external-unit-controller-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, workspace, True)
        timed_out = False
        controller_signals = []
        launch_error = None
        try:
            process = subprocess.Popen([sys.executable, str(path), mode, str(workspace)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        except OSError as exc:
            process = None
            stdout, stderr, exit_code = "", "", None
            launch_error = type(exc).__name__
        if process is not None:
            try:
                stdout, stderr = process.communicate(timeout=23)
                exit_code = process.returncode
            except subprocess.TimeoutExpired:
                timed_out = True
                controller_signals.append("SIGTERM")
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    controller_signals.pop()
                try:
                    stdout, stderr = process.communicate(timeout=0.5)
                except subprocess.TimeoutExpired:
                    stdout = stderr = ""
                try:
                    os.killpg(process.pid, 0)
                except ProcessLookupError:
                    group_active = False
                else:
                    group_active = True
                if group_active:
                    controller_signals.append("SIGKILL")
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        controller_signals.pop()
                if process.poll() is None:
                    try:
                        stdout, stderr = process.communicate(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        stdout = stderr = ""
                exit_code = process.returncode
        structured = None
        parse_error = None
        try:
            structured = json.loads(stdout)
        except (ValueError, TypeError) as exc:
            parse_error = type(exc).__name__
        probe_evidence = Path("/home/btnt51/ai/opencode/specs/evidence/rust-m0r2-external-initial") / f"attempt{attempt}-probes"
        probe_evidence.mkdir(parents=True, exist_ok=True)
        receipt = {"schemaVersion":1,"kind":"UNIT_PROBE","attempt":attempt,"probe":mode,"argv":[sys.executable,str(path),mode,str(workspace)],
                   "exitCode":exit_code,"timedOut":timed_out,"controllerSignals":controller_signals,"stdout":stdout,"stderr":stderr,"structuredResult":structured,
                   "parseError":parse_error,"launchError":launch_error,"completedAt":_utc()}
        with (probe_evidence / f"{mode}.json").open("x", encoding="utf-8") as output:
            json.dump(receipt, output, sort_keys=True)
            output.write("\n")
        receipt["evidencePath"] = str(probe_evidence / f"{mode}.json")
        return receipt

    def assert_controller_passed(self, receipt: dict[str, Any], mode: str) -> dict[str, Any]:
        self.assertFalse(receipt.get("timedOut"), receipt.get("evidencePath"))
        self.assertEqual(receipt.get("exitCode"), 0, receipt.get("evidencePath"))
        result = receipt.get("structuredResult")
        self.assertIsInstance(result, dict, receipt.get("evidencePath"))
        self.assertEqual(result.get("kind"), "UNIT_PROBE")
        self.assertEqual(result.get("mode"), mode)
        self.assertEqual(result.get("verdict"), "PASS", receipt.get("evidencePath"))
        return result

    def test_valid_markers_and_result_pass(self) -> None:
        result = self.assert_controller_passed(self.controller("valid"), "valid")
        self.assertEqual(result.get("copiedResult", {}).get("case"), "UNIT_PROBE")
        self.assertTrue(result.get("base", {}).get("reaped"))
        self.assertTrue(result.get("rootRemoved"))

    def test_missing_end_marker_escalates_and_cleans_up(self) -> None:
        result = self.assert_controller_passed(self.controller("missing-end"), "missing-end")
        self.assertEqual(result.get("watchdog", {}).get("error", {}).get("stage"), "live-watchdog")
        self.assertEqual(result.get("watchdog", {}).get("error", {}).get("name"), "TimeoutError")
        self.assertIsNone(result.get("watchdog", {}).get("endEpochMs"))
        self.assertEqual([item.get("signal") for item in result.get("watchdog", {}).get("signalsSent", [])], ["SIGTERM", "SIGKILL"])
        self.assertTrue(result.get("base", {}).get("reaped"))
        self.assertTrue(result.get("rootRemoved"))

    def test_malformed_result_fails_with_diagnostic_retained(self) -> None:
        result = self.assert_controller_passed(self.controller("malformed"), "malformed")
        self.assertTrue(result.get("diagnosticRetained"))
        self.assertEqual(result.get("copiedResultText"), "{")
        self.assertTrue(result.get("rootRemoved"))
