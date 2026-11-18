#!/usr/bin/env python3
"""Standalone public-contract driver for the ADC renewal fixture."""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from urllib.parse import parse_qsl

ROOT = Path("/home/btnt51/ai/opencode")
OWNED = ROOT / "rust/e2e/tests/vertex-adc-renewal"
CASE = "ADC_RENEWAL"
BASE_PATH = ROOT / "rust/e2e/tests/local-discovery/launcher.py"
EXTERNAL_PATH = ROOT / "rust/e2e/tests/external-initial/test_adapter.py"
CONSOLE_DIR = ROOT / "rust/e2e/tests/opencode-device-lifecycle"
CONSOLE_PATH = CONSOLE_DIR / "launcher.py"
CONSOLE_ORACLE = CONSOLE_DIR / "console_oracle.py"
EXPECTED_HASHES = {
    BASE_PATH: "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460",
    EXTERNAL_PATH: "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c",
    CONSOLE_PATH: "fa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045",
    CONSOLE_ORACLE: "eec3c3e35ca6748b06fb528e27fd02c72d14b8dfa92997c477ea850adf11f181",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def instant(value: object) -> datetime:
    assert_condition(isinstance(value, str), "expected UTC timestamp")
    assert_condition(value.endswith("Z"), "timestamp must use UTC Z notation")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def epoch_ms(value: object) -> int:
    delta = instant(value) - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return delta.days * 86_400_000 + delta.seconds * 1000 + delta.microseconds // 1000


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def store(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def public_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load documented helper module {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fail(message: str) -> None:
    raise RuntimeError(message)


def assert_condition(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def verify_inputs(directory: Path) -> dict[str, str]:
    actual = {str(path): sha(path) for path in EXPECTED_HASHES}
    for path in (OWNED / "launcher.py", OWNED / "runner.ts", OWNED / "package.json", OWNED / "tsconfig.json"):
        actual[str(path)] = sha(path)
    hash_errors = [f"public helper hash mismatch: {path.name}" for path, expected in EXPECTED_HASHES.items() if actual[str(path)] != expected]
    links: list[dict[str, object]] = []
    for link, target in (
        (OWNED / "node_modules/@opencode/ai", ROOT / "rust/target/v2-baseline/packages/ai"),
        (OWNED / "node_modules/effect", ROOT / "rust/target/v2-baseline/packages/ai/node_modules/effect"),
        (OWNED / "node_modules/@types/bun", ROOT / "rust/target/v2-baseline/packages/ai/node_modules/@types/bun"),
    ):
        links.append({"link": str(link), "isSymlink": link.is_symlink(), "target": str(link.resolve(strict=True)) if link.exists() else None, "expectedTarget": str(target.resolve(strict=True)) if target.exists() else None})
    store(directory / "input-hashes-and-links.json", {"hashes": actual, "hashErrors": hash_errors, "links": links})
    assert_condition(not hash_errors, hash_errors[0] if hash_errors else "helper hash mismatch")
    for record in links:
        assert_condition(record["isSymlink"] and record["target"] == record["expectedTarget"], f"owned import link target mismatch: {Path(str(record['link'])).name}")
    return actual


def parse_receipts(directory: Path, inputs: dict[str, str], attempt: int) -> dict[str, object]:
    stages: list[dict[str, object]] = []
    py_started = time.monotonic()
    try:
        ast.parse((OWNED / "launcher.py").read_text(encoding="utf-8"), filename="launcher.py")
        py_exit, py_out, py_err = 0, "Python AST parse passed\n", ""
    except SyntaxError as exc:
        py_exit, py_out, py_err = 1, "", f"Python AST parse failed at line {exc.lineno}\n"
    py = {"stage": "python_ast", "startedMonotonic": py_started, "completedMonotonic": time.monotonic(), "exitCode": py_exit, "stdout": py_out, "stderr": py_err, "inputHashes": inputs}
    stages.append(py)
    store(directory / f"stage-python-ast-attempt-{attempt}.json", py)

    bun_started = time.monotonic()
    command = ["bun", "--no-env-file", "-e", "const t = new Bun.Transpiler({ loader: 'ts' }); t.transformSync(await Bun.file(Bun.argv[1]).text());", str(OWNED / "runner.ts")]
    completed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    bun = {"stage": "bun_parse", "argv": command, "startedMonotonic": bun_started, "completedMonotonic": time.monotonic(), "exitCode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr, "inputHashes": inputs}
    stages.append(bun)
    store(directory / f"stage-bun-parse-attempt-{attempt}.json", bun)
    type_started = time.monotonic()
    typecheck = subprocess.run(["bun", "run", "typecheck"], cwd=OWNED, capture_output=True, text=True, check=False, timeout=30)
    typed = {"stage": "strict_typecheck", "argv": ["bun", "run", "typecheck"], "startedMonotonic": type_started, "completedMonotonic": time.monotonic(), "exitCode": typecheck.returncode, "stdout": typecheck.stdout, "stderr": typecheck.stderr, "inputHashes": inputs}
    stages.append(typed)
    store(directory / f"stage-strict-typecheck-attempt-{attempt}.json", typed)
    assert_condition(py_exit == 0, "Python AST parse failed")
    assert_condition(completed.returncode == 0, "Bun parse failed")
    assert_condition(typecheck.returncode == 0, "strict typecheck failed")
    return {"schemaVersion": 1, "kind": "VERTEX_ADC_RENEWAL_READINESS", "status": "PASS", "attempt": attempt, "inputs": inputs, "stages": stages, "completedAt": utc_now()}


def load_helpers():
    sys.path.insert(0, str(CONSOLE_DIR))
    base = public_module("vertex_renewal_base", BASE_PATH)
    external = public_module("vertex_renewal_external", EXTERNAL_PATH)
    console = public_module("vertex_renewal_console", CONSOLE_PATH)
    return base, external, console


def watch_and_run(args: argparse.Namespace, inputs: dict[str, str]) -> dict[str, object]:
    base, external, console = load_helpers()
    evidence = args.evidence.resolve(strict=True)
    readiness = args.readiness.resolve(strict=True)
    readiness_data = json.loads(readiness.read_text(encoding="utf-8"))
    assert_condition(readiness_data.get("status") == "PASS", "readiness is not PASS")
    assert_condition(readiness_data.get("attempt") == args.attempt, "readiness attempt does not match runtime attempt")
    assert_condition(readiness_data.get("inputs") == inputs, "readiness inputs are stale")
    root_text = os.environ.get("AR_OWNED_ROOT")
    overall = os.environ.get("AR_OVERALL_DEADLINE")
    assert_condition(root_text is not None and overall is not None, "parent-owned root/deadline were not supplied")
    owned_root = Path(root_text).resolve(strict=True)
    assert_condition(owned_root.name.startswith("opencode-local-external-"), "owned root prefix mismatch")
    case_root = owned_root / CASE
    assert_condition(not case_root.exists(), "case output already exists under owned root")
    assert_condition(not (evidence / f"{CASE}.parent.json").exists(), "parent output already exists")
    assert_condition(not (evidence / "proof.json").exists(), "proof output already exists")
    for name in ("namespace-route-raw.json", f"{CASE}.spawn.json", f"{CASE}.watch.json", f"{CASE}.watchdog-failure.json", f"{CASE}.dispatch.json", f"{CASE}.stdout.txt", f"{CASE}.stderr.txt", f"{CASE}.evidence", f"{CASE}.standalone-cleanup.json"):
        assert_condition(not (evidence / name).exists(), f"runtime output already exists: {name}")
    proof = base.proof(evidence)
    store(evidence / "proof.json", proof)

    spawn_path = evidence / f"{CASE}.spawn.json"
    lifecycle_path = case_root / "lifecycle.jsonl"
    work_deadline = min(time.monotonic() + 37.5, float(overall) - 15)
    stop = threading.Event()
    watcher_result: dict[str, object] = {}
    watcher_failure = evidence / f"{CASE}.watchdog-failure.json"

    def watch() -> None:
        try:
            watcher_result.update(external.watch_lifecycle(spawn_path, CASE, lifecycle_path, work_deadline, stop, watcher_failure))
        except Exception as exc:
            watcher_result.update({"error": f"{type(exc).__name__}: {exc}"})

    thread = threading.Thread(target=watch, name="adc-renewal-lifecycle-watcher", daemon=False)
    thread.start()
    parent: dict[str, object] | None = None
    pending: BaseException | None = None
    child = ["/home/btnt51/.bun/bin/bun", "--no-env-file", "run", str(OWNED / "runner.ts"), CASE,
             str(case_root / "result.json"), str(lifecycle_path), str(case_root)]
    try:
        parent = base.run_case(evidence, CASE, work_deadline, 1, owned_root=owned_root, child_argv=child)
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as exc:
        pending = exc
    finally:
        stop.set()
        thread.join(timeout=max(0.1, min(5.0, work_deadline - time.monotonic())))
        watch_record = {"schemaVersion": 1, "case": CASE, "watcher": watcher_result, "completedAt": utc_now()}
        store(evidence / f"{CASE}.watch.json", watch_record)
        assert_condition(not thread.is_alive(), "lifecycle watcher did not stop")
        parent_path = evidence / f"{CASE}.parent.json"
        if parent is not None and not parent_path.exists():
            store(parent_path, parent)
        try:
            if parent_path.is_file():
                console.dispatch_parent_receipt(parent_path, evidence / f"{CASE}.watch.json", evidence / f"{CASE}.dispatch.json")
        finally:
            cleanup_started = time.monotonic()
            cleanup = base.supervised_cleanup(owned_root, deadline=float(os.environ["AR_OVERALL_DEADLINE"]))
            store(evidence / f"{CASE}.standalone-cleanup.json", cleanup)
            assert_condition(cleanup.get("cleanup_error") is None, "independent owned-root cleanup failed")
            assert_condition(not owned_root.exists(), "owned root remains after independent cleanup")
            assert_condition(time.monotonic() <= float(os.environ["AR_OVERALL_DEADLINE"]), "cleanup passed overall deadline")
            assert_condition(time.monotonic() >= cleanup_started, "invalid cleanup timing")
    if pending is not None:
        raise pending
    assert_condition(parent is not None, "supervisor returned no parent record")
    external.validate_markers(watcher_result)
    validate_child(evidence, parent, owned_root)
    return parent


def validate_child(evidence: Path, parent: dict[str, object], owned_root: Path) -> None:
    child_evidence = evidence / f"{CASE}.evidence"
    result = json.loads((child_evidence / "result.json").read_text(encoding="utf-8"))
    lifecycle = [json.loads(line) for line in (child_evidence / "lifecycle.jsonl").read_text(encoding="utf-8").splitlines() if line]
    assert_condition(result.get("kind") == "VERTEX_ADC_RENEWAL" and result.get("case") == CASE, "copied child result identity mismatch")
    assert_condition(result.get("sameAuthDefinition") == [True, True, True], "auth definition was not retained")
    applications = result.get("applications")
    assert_condition(isinstance(applications, list) and len(applications) == 3, "expected three applications")
    expected = [("initial", "ADC_RENEW_1", 1), ("renewed", "ADC_RENEW_2", 2), ("cached", "ADC_RENEW_2", 2)]
    for app, (name, token, count) in zip(applications, expected, strict=True):
        assert_condition(app.get("name") == name and app.get("requestsSoFar") == count, f"application observation mismatch: {name}")
        outcome = app.get("outcome", {})
        assert_condition(outcome.get("_tag") == "Success", f"application did not succeed: {name}")
        headers = outcome.get("headers", {})
        assert_condition(headers.get("authorization") == f"Bearer {token}" and headers.get("x-adc-keep") == "KEEP", f"returned headers mismatch: {name}")
    assert_condition(applications[1]["startedAtEpochMs"] >= applications[0]["completedAtEpochMs"] + 1100, "real expiry wait too short")
    requests = result.get("requests")
    assert_condition(isinstance(requests, list) and len(requests) == 2, "expected exactly two STS requests")
    assert_condition([item.get("sequence") for item in requests] == [1, 2], "STS request sequence mismatch")
    assert_condition([item.get("response", {}).get("status") for item in requests] == [200, 200], "STS response mismatch")
    for item in requests:
        assert_condition(item.get("method") == "POST" and item.get("path") == "/sts" and item.get("query") == "", "unexpected STS route")
        headers = item.get("headers", {})
        assert_condition("authorization" not in headers and "Authorization" not in headers, "STS request included Authorization")
        form_pairs = parse_qsl(item.get("bodyText", ""), keep_blank_values=True, strict_parsing=True)
        form = dict(form_pairs)
        assert_condition(len(form_pairs) == 6 and len(form) == 6 and set(form) == {"grant_type", "audience", "requested_token_type", "subject_token_type", "subject_token", "scope"}, "STS form keys mismatch")
        assert_condition(form == {"grant_type": "urn:ietf:params:oauth:grant-type:token-exchange", "audience": "//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr", "requested_token_type": "urn:ietf:params:oauth:token-type:access_token", "subject_token_type": "urn:ietf:params:oauth:token-type:jwt", "subject_token": "ADC_SUBJECT", "scope": "https://www.googleapis.com/auth/cloud-platform"}, "STS form values mismatch")
    assert_condition(result.get("operationError") is None and result.get("cleanupError") is None and result.get("cleanupErrors") == [], "child operation or cleanup error")
    assert_condition([item.get("event") for item in lifecycle] == ["before-app-disposal", "after-app-disposal"], "lifecycle pair mismatch")
    assert_condition(all(isinstance(item.get("pid"), int) and item["pid"] > 0 for item in lifecycle), "lifecycle PID missing")
    child_pid = parent.get("child", {}).get("pid")
    assert_condition(result.get("pid") == child_pid and [item.get("pid") for item in lifecycle] == [child_pid, child_pid], "lifecycle PID does not match owned child")
    before_ms = epoch_ms(lifecycle[0].get("at"))
    after_ms = epoch_ms(lifecycle[1].get("at"))
    assert_condition(0 <= after_ms - before_ms <= 10_000, "disposal marker pair exceeded its closed 10-second bound")
    cached_completed = applications[2].get("completedAtEpochMs")
    assert_condition(isinstance(cached_completed, int), "cached application completion timestamp missing")
    disposal_timeline = [cached_completed, before_ms, after_ms, epoch_ms(result.get("receiver", {}).get("stopStartedAt"))]
    assert_condition(disposal_timeline == sorted(disposal_timeline), "disposal markers do not bracket completed operation before receiver stop")
    receiver = result.get("receiver", {})
    assert_condition(receiver.get("refusal", {}).get("code") == "ECONNREFUSED", "receiver did not refuse connections after stop")
    receiver_timeline = [instant(lifecycle[1].get("at")), instant(receiver.get("stopStartedAt")), instant(receiver.get("stoppedAt")), instant(receiver.get("refusal", {}).get("startedAt")), instant(receiver.get("refusal", {}).get("observedAt")), instant(result.get("completedAt"))]
    assert_condition(receiver_timeline == sorted(receiver_timeline), "application/receiver disposal chronology mismatch")
    children = parent.get("child", {})
    assert_condition(parent.get("childResultPath") is None and children.get("commandKind") == "OWNED_PROCESS", "owned process contract mismatch")
    assert_condition(children.get("exitCode") == 0 and children.get("exitSignal") is None and children.get("reaped") is True, "child did not exit and reap cleanly")
    assert_condition(children.get("signalsSent") == [] and parent.get("receivedSignal") is None, "child or parent received an unexpected signal")
    assert_condition(parent.get("operationError") is None and parent.get("cleanupError") is None and parent.get("cleanupErrors") == [], "parent operation or cleanup error")
    root_cleanup = parent.get("rootCleanup", {})
    assert_condition(root_cleanup.get("root") == str(owned_root) and root_cleanup.get("allocated") is True and root_cleanup.get("removed") is True, "allocated root cleanup mismatch")
    assert_condition(not owned_root.exists(), "allocated root remains after supervised cleanup")
    assert_condition((evidence / f"{CASE}.stdout.txt").is_file() and (evidence / f"{CASE}.stderr.txt").is_file(), "child streams were not preserved")
    assert_condition(children.get("stdoutPath") == str(evidence / f"{CASE}.stdout.txt") and children.get("stderrPath") == str(evidence / f"{CASE}.stderr.txt"), "parent stream paths mismatch")
    assert_condition(root_cleanup.get("error") is None, "parent root cleanup reported an error")
    timeline = [
        instant(result.get("completedAt")),
        instant(children.get("observedExitAt")),
        instant(children.get("reapedAt")),
        instant(parent.get("evidenceCopiedAt")),
        instant(root_cleanup.get("startedAt")),
        instant(root_cleanup.get("completedAt")),
        instant(root_cleanup.get("remover", {}).get("reapedAt")),
        instant(parent.get("completedAt")),
    ]
    assert_condition(timeline == sorted(timeline), "parent evidence chronology mismatch")
    remover = root_cleanup.get("remover", {})
    assert_condition(remover.get("reaped") is True and remover.get("exitCode") == 0 and remover.get("exitSignal") is None, "owned-root remover did not reap cleanly")


def main() -> int:
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--run", action="store_true")
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--readiness", type=Path)
    args = parser.parse_args()
    if args.attempt < 1:
        fail("attempt must be positive")
    evidence = args.evidence.resolve(strict=True)
    if args.check:
        assert_condition(args.readiness is None, "--check does not accept --readiness")
        assert_condition(not any(evidence.iterdir()), "readiness evidence directory must be empty")
    for key in list(os.environ):
        upper = key.upper()
        if upper in {"HOME", "APPDATA", "GCE_METADATA_HOST", "METADATA_SERVER_DETECTION"} or upper.startswith(("GOOGLE_", "GCLOUD_", "CLOUDSDK_", "GCE_", "AWS_", "AZURE_", "ARM_")) or upper.endswith("_PROXY") or upper in {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"}:
            os.environ.pop(key, None)
    inputs = verify_inputs(evidence)
    if args.check:
        receipt = parse_receipts(evidence, inputs, args.attempt)
        store(evidence / "readiness.json", receipt)
        return 0
    assert_condition(args.readiness is not None, "--run requires --readiness")
    assert_condition(args.readiness.is_absolute(), "--readiness must be absolute")
    try:
        watch_and_run(args, inputs)
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as exc:
        print(f"ADC_RENEWAL failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (SystemExit, KeyboardInterrupt):
        raise
    except Exception as exc:
        print(f"ADC_RENEWAL failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
