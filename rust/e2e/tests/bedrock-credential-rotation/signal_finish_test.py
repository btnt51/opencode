#!/usr/bin/env python3
"""Focused subprocess coverage for the public signal-finish receipt boundary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
CHILD = """import json,sys
from pathlib import Path
from launcher import finish_signal
watch=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
pending=None if sys.argv[2]=='none' else int(sys.argv[2])
finish_signal(pending,watch,Path(sys.argv[3]))
Path(sys.argv[4]).write_text('continued\\n',encoding='utf-8')
"""


def utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def run_case(evidence: Path, name: str, pending: int | None, watch: dict[str, object]) -> dict[str, object]:
    case_dir = evidence / name
    case_dir.mkdir()
    watch_path = case_dir / "watch-input.json"
    receipt_path = case_dir / "receipt.json"
    continuation_path = case_dir / "continued.txt"
    watch_path.write_text(json.dumps(watch, sort_keys=True) + "\n", encoding="utf-8")
    argv = [
        sys.executable,
        "-c",
        CHILD,
        str(watch_path),
        "none" if pending is None else str(pending),
        str(receipt_path),
        str(continuation_path),
    ]
    started_at = utc()
    completed = subprocess.run(argv, cwd=HERE, text=True, capture_output=True, check=False)
    receipt_text = receipt_path.read_text(encoding="utf-8") if receipt_path.is_file() else None
    result = {
        "schemaVersion": 1,
        "case": name,
        "pendingExitCode": pending,
        "watchInput": watch,
        "argv": argv,
        "cwd": str(HERE),
        "startedAt": started_at,
        "completedAt": utc(),
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "exitCode": completed.returncode,
        "receiptText": receipt_text,
        "receipt": None,
        "continuationExists": continuation_path.is_file(),
    }
    (case_dir / "process.json").write_text(json.dumps(result, sort_keys=True) + "\n", encoding="utf-8")
    if receipt_text is not None:
        try:
            result["receipt"] = json.loads(receipt_text)
        except json.JSONDecodeError:
            pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if not args.evidence.is_absolute() or not args.evidence.parent.is_dir():
        raise ValueError("--evidence must be an absolute new directory with an existing parent")
    args.evidence.mkdir(exist_ok=False)
    cases = [
        ("term-143", 143, {"startEpochMs": None, "endEpochMs": None, "signalsSent": [], "error": None, "deadline": None}),
        ("int-130", 130, {"startEpochMs": None, "endEpochMs": None, "signalsSent": [], "error": None, "deadline": None}),
        ("continue", None, {"startEpochMs": 1000.0, "endEpochMs": 1500.0, "signalsSent": [], "error": None, "deadline": 2000.0}),
    ]
    results = [run_case(args.evidence, name, pending, watch) for name, pending, watch in cases]
    failures: list[str] = []
    for result in results:
        pending = result["pendingExitCode"]
        expected_exit = 0 if pending is None else pending
        if result["exitCode"] != expected_exit:
            failures.append(f"{result['case']}: subprocess exit code mismatch")
        receipt = result["receipt"]
        if not isinstance(receipt, dict):
            failures.append(f"{result['case']}: receipt is missing")
            continue
        expected_action = "continue" if pending is None else "exit"
        if receipt.get("schemaVersion") != 1 or receipt.get("kind") != "BEDROCK_SIGNAL_FINISH":
            failures.append(f"{result['case']}: receipt schema mismatch")
        if receipt.get("pendingExitCode") != pending or receipt.get("action") != expected_action or receipt.get("exitCode") != pending:
            failures.append(f"{result['case']}: receipt exit decision mismatch")
        if receipt.get("scopeDurationMs") is not None or receipt.get("watch") != result["watchInput"]:
            failures.append(f"{result['case']}: receipt duration or watch preservation mismatch")
        if not isinstance(receipt.get("completedAt"), str) or not receipt["completedAt"].endswith("Z"):
            failures.append(f"{result['case']}: receipt timestamp is missing")
        if result["continuationExists"] is not (pending is None):
            failures.append(f"{result['case']}: continuation marker mismatch")
    report = {"schemaVersion": 1, "kind": "BEDROCK_SIGNAL_FINISH_TEST", "status": "PASS" if not failures else "FAIL", "cases": [result["case"] for result in results], "failures": failures, "completedAt": utc()}
    (args.evidence / "report.json").write_text(json.dumps(report, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as error:
        print(json.dumps({"status": "FAIL", "name": type(error).__name__, "message": str(error)}, sort_keys=True), file=sys.stderr)
        raise SystemExit(1)
