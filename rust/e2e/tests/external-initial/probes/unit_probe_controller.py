"""Fresh public-process controllers for EXTERNAL adapter probes."""

from __future__ import annotations

import importlib.util
import json
import os
import signal
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from test_adapter import DRIVER_PATH, DRIVER_SHA256, validate_markers, validate_parent, validate_probe_reaped_cleanup, validate_result, watch_lifecycle


def _driver():
    import hashlib
    if hashlib.sha256(DRIVER_PATH.read_bytes()).hexdigest() != DRIVER_SHA256:
        raise RuntimeError("accepted driver identity mismatch")
    spec = importlib.util.spec_from_file_location("accepted_local_driver", DRIVER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("accepted driver unavailable")
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def run_probe(mode: str, workspace: Path) -> dict[str, object]:
        root = Path(tempfile.mkdtemp(prefix="opencode-local-external-", dir="/tmp"))
        evidence = workspace / "evidence"
        evidence.mkdir()
        case = "UNIT_PROBE"
        child_source = r'''
import json, os, signal, sys, time
from datetime import datetime, timezone
from pathlib import Path
root=Path(os.environ["OPENCODE_TEST_ROOT"]); case="UNIT_PROBE"; d=root/case; d.mkdir(parents=True,exist_ok=True)
mode=sys.argv[1]
def stamp(): return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
def event(name):
 with (d/"lifecycle.jsonl").open("a",encoding="utf-8") as f: f.write(json.dumps({"event":name,"at":stamp(),"pid":os.getpid()})+"\n")
if mode=="missing-end":
 signal.signal(signal.SIGTERM,signal.SIG_IGN); event("before-app-disposal")
 while True: time.sleep(1)
event("before-app-disposal")
if mode!="missing-end": event("after-app-disposal")
result={"schemaVersion":1,"kind":"UNIT_PROBE","case":"UNIT_PROBE","pid":os.getpid(),"outcome":None,"countersFile":None,"resources":[],"operationError":None,"cleanupError":None,"cleanupErrors":[],"completedAt":stamp()}
(d/"result.json").write_text(json.dumps(result) if mode!="malformed" else "{",encoding="utf-8")
'''
        argv = [sys.executable, "-c", child_source, mode]
        driver = _driver()
        stop = threading.Event()
        watch: dict[str, object] = {"startEpochMs":None,"endEpochMs":None,"signalsSent":[],"error":None}
        call_deadline = time.monotonic() + (20 if mode == "missing-end" else 15)
        def monitor_case() -> None:
            try:
                watch.update(watch_lifecycle(evidence / f"{case}.spawn.json", case, root / case / "lifecycle.jsonl", call_deadline, stop, evidence / f"{case}.watchdog-failure.json"))
            except BaseException as exc:
                watch["error"] = {"stage":"live-watchdog","name":type(exc).__name__,"message":"watch controller failed","code":None}

        monitor = threading.Thread(target=monitor_case, daemon=True)
        monitor.start()
        base_error = None
        try:
            parent = driver.run_case(evidence, case, call_deadline, 1, owned_root=root, child_argv=argv)
        except BaseException as exc:
            parent = {}
            base_error = type(exc).__name__
        finally:
            stop.set()
            monitor.join(timeout=2)
        parent_path = evidence / f"{case}.parent.json"
        if parent_path.exists():
            parent = json.loads(parent_path.read_text(encoding="utf-8"))
        if mode == "valid":
            result_path = evidence / f"{case}.evidence" / "result.json"
            copied_result = json.loads(result_path.read_text(encoding="utf-8"))
            validate_parent(case, parent_path, root, copied_result.get("completedAt"))
            validate_markers(watch)
            validate_result("UNIT_PROBE", result_path, parent["child"]["pid"])
            return {"kind":"UNIT_PROBE","mode":mode,"verdict":"PASS","copiedResult":copied_result,"watchdog":watch,"base":{"observedExitAt":parent["child"]["observedExitAt"],"reapedAt":parent["child"]["reapedAt"],"reaped":parent["child"]["reaped"],"rootCleanup":parent["rootCleanup"]},"rootRemoved":not root.exists()}
        if mode == "missing-end":
            parent = validate_probe_reaped_cleanup(case, parent_path, root)
            good = isinstance(watch["error"], dict) and watch["error"].get("stage") == "live-watchdog" and watch["error"].get("name") == "TimeoutError"
            good = good and watch["endEpochMs"] is None and [item.get("signal") for item in watch["signalsSent"]] == ["SIGTERM", "SIGKILL"]
            if len(watch["signalsSent"]) == 2:
                kill_sent_at = datetime.fromisoformat(watch["signalsSent"][1]["at"].replace("Z", "+00:00")).timestamp()
                observed_exit_at = datetime.fromisoformat(parent["child"]["observedExitAt"].replace("Z", "+00:00")).timestamp()
                good = good and kill_sent_at <= observed_exit_at
            good = good and parent.get("child", {}).get("reaped") is True and not root.exists()
            return {"kind":"UNIT_PROBE","mode":mode,"verdict":"PASS" if good else "FAIL","watchdog":watch,"base":{"observedExitAt":parent["child"]["observedExitAt"],"reapedAt":parent["child"]["reapedAt"],"reaped":parent["child"]["reaped"],"rootCleanup":parent["rootCleanup"]},"rootRemoved":not root.exists()}
        result_path = evidence / f"{case}.evidence" / "result.json"
        validate_parent(case, parent_path, root)
        validate_markers(watch)
        try:
            validate_result("UNIT_PROBE", result_path, parent["child"]["pid"])
        except (ValueError, json.JSONDecodeError):
            return {"kind":"UNIT_PROBE","mode":mode,"verdict":"PASS","watchdog":watch,"base":{"observedExitAt":parent["child"]["observedExitAt"],"reapedAt":parent["child"]["reapedAt"],"reaped":parent["child"]["reaped"],"rootCleanup":parent["rootCleanup"]},"diagnosticRetained":result_path.exists(),"copiedResultText":result_path.read_text(encoding="utf-8"),"rootRemoved":not root.exists()}
        return {"kind":"UNIT_PROBE","mode":mode,"verdict":"FAIL","watchdog":watch,"diagnosticRetained":result_path.exists(),"baseError":base_error}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {"valid", "missing-end", "malformed"}:
        raise SystemExit(2)
    print(json.dumps(run_probe(sys.argv[1], Path(sys.argv[2])), sort_keys=True))
