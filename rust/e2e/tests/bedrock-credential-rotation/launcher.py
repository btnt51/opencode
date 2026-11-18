#!/usr/bin/env python3
"""Strict public-contract launcher for the BEDROCK_ROTATION isolated fixture."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

CASE = "BEDROCK_ROTATION"
HERE = Path(__file__).resolve().parent
BASE_PATH = Path("/home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py")
EXTERNAL_PATH = Path("/home/btnt51/ai/opencode/rust/e2e/tests/external-initial/test_adapter.py")
CONSOLE_PATH = Path("/home/btnt51/ai/opencode/rust/e2e/tests/opencode-device-lifecycle/launcher.py")
CONSOLE_DIR = CONSOLE_PATH.parent
HELPER_HASHES = {
    "base": "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460",
    "external": "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c",
    "console": "fa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045",
}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def watch_duration_ms(watch: dict[str, object]) -> float | None:
    start = watch.get("startEpochMs")
    end = watch.get("endEpochMs")
    if isinstance(start, (int, float)) and not isinstance(start, bool) and math.isfinite(start) and isinstance(end, (int, float)) and not isinstance(end, bool) and math.isfinite(end):
        return end - start
    return None


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n", encoding="utf-8")


def finish_signal(pending_exit_code: int | None, watch: dict[str, object], receipt_path: Path) -> None:
    if pending_exit_code not in (None, 130, 143):
        raise ValueError("pending exit code must be 130, 143, or None")
    if not receipt_path.is_absolute() or not receipt_path.parent.is_dir():
        raise ValueError("signal receipt must be absolute and below an existing directory")
    receipt = {
        "schemaVersion": 1,
        "kind": "BEDROCK_SIGNAL_FINISH",
        "pendingExitCode": pending_exit_code,
        "action": "exit" if pending_exit_code is not None else "continue",
        "exitCode": pending_exit_code,
        "scopeDurationMs": None,
        "watch": watch,
        "completedAt": utc(),
    }
    with receipt_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, sort_keys=True) + "\n")
    if pending_exit_code is not None:
        raise SystemExit(pending_exit_code)


def receipt(directory: Path, stage: str, argv: list[str], cwd: Path, inputs: list[Path], result: subprocess.CompletedProcess[str], started_at: str) -> dict[str, object]:
    item = {
        "stage": stage,
        "argv": argv,
        "cwd": str(cwd),
        "inputs": {str(path): digest(path) for path in inputs},
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exit": result.returncode,
        "startedAt": started_at,
        "completedAt": utc(),
    }
    save(directory / f"{stage}.json", item)
    return item


def load_public(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load public helper {name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_helpers(directory: Path) -> dict[str, str]:
    paths = {"base": BASE_PATH, "external": EXTERNAL_PATH, "console": CONSOLE_PATH}
    actual = {name: digest(path) for name, path in paths.items()}
    save(directory / "helper-hashes.json", {"expected": HELPER_HASHES, "actual": actual, "at": utc()})
    if actual != HELPER_HASHES:
        raise RuntimeError("public helper hash mismatch")
    return actual


def links() -> dict[str, str]:
    expected = {
        HERE / "node_modules/@opencode/ai": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai"),
        HERE / "node_modules/effect": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/effect"),
        HERE / "node_modules/@types/bun": Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/@types/bun"),
    }
    actual: dict[str, str] = {}
    for link, target in expected.items():
        if not link.is_symlink() or link.resolve(strict=True) != target.resolve(strict=True):
            raise RuntimeError(f"invalid import-only dependency link: {link}")
        actual[str(link)] = str(link.resolve(strict=True))
    return actual


def check(evidence: Path, attempt: int) -> dict[str, object]:
    evidence.mkdir(parents=True, exist_ok=False)
    stage_receipts: list[dict[str, object]] = []
    links_value = links()
    helper_hashes = verify_helpers(evidence)
    launcher = HERE / "launcher.py"
    runner = HERE / "runner.ts"
    signal_script = HERE / "signal_finish_test.py"
    py_argv = [sys.executable, "-c", "import ast,pathlib,sys; [ast.parse(pathlib.Path(path).read_text(), filename=path) for path in sys.argv[1:]]", str(launcher), str(signal_script)]
    py_started = utc()
    py_result = subprocess.run(py_argv, cwd=HERE, text=True, capture_output=True, check=False)
    stage_receipts.append(receipt(evidence, "python-ast", py_argv, HERE, [launcher, signal_script], py_result, py_started))
    if py_result.returncode:
        raise RuntimeError("Python AST validation failed")
    bun_argv = ["/home/btnt51/.bun/bin/bun", "-e", "const t = await Bun.file(process.argv[1]).text(); new Bun.Transpiler({loader:'ts'}).transformSync(t);", str(runner)]
    bun_started = utc()
    bun_result = subprocess.run(bun_argv, cwd=HERE, text=True, capture_output=True, check=False)
    stage_receipts.append(receipt(evidence, "bun-parse", bun_argv, HERE, [runner], bun_result, bun_started))
    if bun_result.returncode:
        raise RuntimeError("Bun TypeScript parsing failed")
    type_argv = ["bun", "run", "typecheck"]
    type_started = utc()
    type_result = subprocess.run(type_argv, cwd=HERE, text=True, capture_output=True, check=False)
    stage_receipts.append(receipt(evidence, "strict-typecheck", type_argv, HERE, [runner, HERE / "tsconfig.json", HERE / "package.json"], type_result, type_started))
    if type_result.returncode:
        raise RuntimeError("strict typecheck failed")
    result = {
        "schemaVersion": 1,
        "case": CASE,
        "attempt": attempt,
        "status": "PASS",
        "links": links_value,
        "helperHashes": helper_hashes,
        "inputHashes": {str(path): digest(path) for path in [launcher, signal_script, runner, HERE / "tsconfig.json", HERE / "package.json"]},
        "receipts": stage_receipts,
        "completedAt": utc(),
    }
    save(evidence / "readiness.json", result)
    return result


def validate_result(result: dict[str, object]) -> None:
    import hmac

    apps = result.get("applications")
    requests = result.get("requests")
    if not isinstance(apps, list) or len(apps) != 2 or not isinstance(requests, list) or len(requests) != 2:
        raise RuntimeError("public result must contain exactly two applications and credential requests")
    if result.get("sameAuthDefinition") != [True, True]:
        raise RuntimeError("auth definition identity was not retained")
    if result.get("operationError") is not None or result.get("cleanupError") is not None or result.get("cleanupErrors") != []:
        raise RuntimeError("child reported an operation or cleanup error")
    secrets = ["rotation-secret-A", "rotation-secret-B"]
    tokens = ["ROTATE_SESSION_A", "ROTATE_SESSION_B"]
    keys = ["ROTATE_ACCESS_A", "ROTATE_ACCESS_B"]
    body = b'{"rotation":"probe"}'
    signed_headers = "host;x-amz-date;x-amz-security-token;x-rotation-keep"
    for index, app in enumerate(apps):
        if app.get("name") != ("initial" if index == 0 else "rotated") or app.get("requestsSoFar") != index + 1:
            raise RuntimeError("application ordering or cumulative request count is invalid")
        outcome = app.get("outcome")
        if not isinstance(outcome, dict) or outcome.get("status") != "Success":
            raise RuntimeError("auth application did not succeed")
        headers = outcome.get("headers")
        if not isinstance(headers, dict):
            raise RuntimeError("successful application omitted serialized headers")
        lower = {str(key).lower(): str(value) for key, value in headers.items()}
        if lower.get("x-amz-security-token") != tokens[index] or keys[index] not in lower.get("authorization", ""):
            raise RuntimeError("application used the wrong container credential generation")
        if lower.get("content-type") != "application/json" or lower.get("x-rotation-keep") != "KEEP":
            raise RuntimeError("application did not preserve required content and caller headers")
        date_time = lower.get("x-amz-date", "")
        if len(date_time) != 16 or date_time[8] != "T" or not date_time.endswith("Z") or not date_time[:8].isdigit() or not date_time[9:15].isdigit():
            raise RuntimeError("x-amz-date is not a real SigV4 timestamp")
        signed_at = datetime.strptime(date_time, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).timestamp() * 1000
        if signed_at < app.get("startedAtEpochMs", 0) - 1000 or signed_at > app.get("completedAtEpochMs", 0):
            raise RuntimeError("x-amz-date does not correspond to the actual application interval")
        authorization = lower.get("authorization", "")
        prefix = f"AWS4-HMAC-SHA256 Credential={keys[index]}/{date_time[:8]}/us-west-2/bedrock/aws4_request, SignedHeaders={signed_headers}, Signature="
        if not authorization.startswith(prefix):
            raise RuntimeError("SigV4 authorization scope or signed header list is invalid")
        signature = authorization[len(prefix):]
        if len(signature) != 64 or any(char not in "0123456789abcdef" for char in signature):
            raise RuntimeError("SigV4 signature is not lowercase hexadecimal")
        request = requests[index]
        received = {str(key).lower(): str(value) for key, value in request.get("headers", {}).items()}
        host = f"127.0.0.1:{result['receiver']['port']}"
        canonical_headers = f"host:{host}\nx-amz-date:{date_time}\nx-amz-security-token:{tokens[index]}\nx-rotation-keep:KEEP\n"
        canonical_request = "\n".join(["POST", "/probe", "", canonical_headers, signed_headers, hashlib.sha256(body).hexdigest()])
        scope = f"{date_time[:8]}/us-west-2/bedrock/aws4_request"
        string_to_sign = "\n".join(["AWS4-HMAC-SHA256", date_time, scope, hashlib.sha256(canonical_request.encode()).hexdigest()])
        key = hmac.new(("AWS4" + secrets[index]).encode(), date_time[:8].encode(), hashlib.sha256).digest()
        for part in ["us-west-2", "bedrock", "aws4_request"]:
            key = hmac.new(key, part.encode(), hashlib.sha256).digest()
        expected = hmac.new(key, string_to_sign.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise RuntimeError("independent fixed-input signature validation failed")
        if received.get("authorization") != "ROTATION_CONTAINER_AUTH":
            raise RuntimeError("credential request did not use the owned authorization token")
    for index, request in enumerate(requests):
        if request.get("sequence") != index + 1 or request.get("method") != "GET" or request.get("path") != "/credentials" or request.get("query") != "":
            raise RuntimeError("unexpected credential endpoint request")
        expected_body = {
            "AccessKeyId": keys[index],
            "SecretAccessKey": secrets[index],
            "Token": tokens[index],
            "Expiration": "2099-01-01T00:00:00Z",
        }
        if request.get("response", {}).get("body") != expected_body or request.get("response", {}).get("status") != 200:
            raise RuntimeError("owned endpoint returned an unexpected credential response")
    receiver = result.get("receiver")
    if not isinstance(receiver, dict) or not isinstance(receiver.get("port"), int) or not 1 <= receiver["port"] <= 65535:
        raise RuntimeError("credential receiver did not report a valid bound port")
    if requests[0].get("response", {}).get("completedAtEpochMs", 0) > apps[0].get("completedAtEpochMs", 0):
        raise RuntimeError("initial credential response completed after its application")
    if apps[0].get("completedAtEpochMs", 0) > apps[1].get("startedAtEpochMs", 0):
        raise RuntimeError("rotated application began before initial application settled")
    if requests[1].get("receivedAtEpochMs", 0) < apps[1].get("startedAtEpochMs", 0) or requests[1].get("response", {}).get("completedAtEpochMs", 0) > apps[1].get("completedAtEpochMs", 0):
        raise RuntimeError("rotated credential request did not occur within its application")
    if apps[1].get("completedAtEpochMs", 0) > datetime.fromisoformat(receiver["stopStartedAt"].replace("Z", "+00:00")).timestamp() * 1000:
        raise RuntimeError("receiver teardown began before the rotated application completed")
    stop_started = datetime.fromisoformat(receiver["stopStartedAt"].replace("Z", "+00:00"))
    stopped = datetime.fromisoformat(receiver["stoppedAt"].replace("Z", "+00:00"))
    if stopped < stop_started:
        raise RuntimeError("receiver stop settled before it started")
    refusal = receiver.get("refusal")
    if not isinstance(refusal, dict) or refusal.get("code") != "ECONNREFUSED":
        raise RuntimeError("receiver did not produce a real ECONNREFUSED result")
    refusal_started = datetime.fromisoformat(refusal["startedAt"].replace("Z", "+00:00")).timestamp() * 1000
    refusal_observed = datetime.fromisoformat(refusal["observedAt"].replace("Z", "+00:00")).timestamp() * 1000
    if not refusal_started <= refusal_observed <= refusal_started + 3000:
        raise RuntimeError("receiver refusal probe exceeded its three second deadline")


def validate_lifecycle(path: Path, result: dict[str, object]) -> None:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if len(records) != 2 or [item.get("event") for item in records] != ["before-app-disposal", "after-app-disposal"]:
        raise RuntimeError("scope disposal lifecycle markers are incomplete or duplicated")
    if records[0].get("pid") != records[1].get("pid") or records[0].get("pid") != result.get("pid"):
        raise RuntimeError("scope disposal lifecycle marker PID mismatch")
    before = datetime.fromisoformat(records[0]["at"].replace("Z", "+00:00")).timestamp() * 1000
    after = datetime.fromisoformat(records[1]["at"].replace("Z", "+00:00")).timestamp() * 1000
    rotated = result["applications"][1]["completedAtEpochMs"]
    stop = datetime.fromisoformat(result["receiver"]["stopStartedAt"].replace("Z", "+00:00")).timestamp() * 1000
    if not rotated <= before <= after <= stop:
        raise RuntimeError("scope disposal lifecycle chronology is invalid")


def validate_parent(parent: dict[str, object], evidence: Path, root: Path, child: dict[str, object]) -> None:
    if parent.get("schemaVersion") != 1 or parent.get("case") != CASE or parent.get("childrenStarted") != 1:
        raise RuntimeError("parent receipt does not describe one BEDROCK_ROTATION child")
    if parent.get("receivedSignal") is not None or parent.get("operationError") is not None or parent.get("cleanupError") is not None or parent.get("cleanupErrors") != [] or parent.get("childResultPath") is not None:
        raise RuntimeError("parent receipt contains an operation or cleanup error")
    process = parent.get("child")
    cleanup = parent.get("rootCleanup")
    if not isinstance(process, dict) or not isinstance(cleanup, dict):
        raise RuntimeError("parent receipt omitted child or root cleanup details")
    pid = process.get("pid")
    if not isinstance(pid, int) or pid <= 0 or child.get("pid") != pid or process.get("pgid") != pid or process.get("commandKind") != "OWNED_PROCESS" or process.get("exitCode") != 0 or process.get("exitSignal") is not None or process.get("reaped") is not True or process.get("signalsSent") != []:
        raise RuntimeError("owned child did not exit cleanly and get reaped")
    expected_stdout = str(evidence / f"{CASE}.stdout.txt")
    expected_stderr = str(evidence / f"{CASE}.stderr.txt")
    if process.get("stdoutPath") != expected_stdout or process.get("stderrPath") != expected_stderr or not Path(expected_stdout).is_file() or not Path(expected_stderr).is_file():
        raise RuntimeError("owned child output streams are missing or misdirected")
    spawn = json.loads((evidence / f"{CASE}.spawn.json").read_text(encoding="utf-8"))
    spawn_at = datetime.fromisoformat(spawn["at"].replace("Z", "+00:00"))
    observed_exit = datetime.fromisoformat(process["observedExitAt"].replace("Z", "+00:00"))
    if spawn.get("case") != CASE or spawn.get("pid") != pid or spawn.get("pgid") != pid or (observed_exit - spawn_at).total_seconds() > 30:
        raise RuntimeError("owned child exceeded its thirty second bound or had invalid registration")
    if not (evidence / f"{CASE}.evidence/result.json").is_file():
        raise RuntimeError("supervised child result copy is missing")
    if cleanup.get("root") != str(root) or cleanup.get("allocated") is not True or cleanup.get("removed") is not True or cleanup.get("error") is not None:
        raise RuntimeError("parent did not successfully remove the allocated owned root")
    remover = cleanup.get("remover")
    if not isinstance(remover, dict) or not isinstance(remover.get("pid"), int) or remover.get("pid") <= 0 or remover.get("exitCode") != 0 or remover.get("exitSignal") is not None or remover.get("reaped") is not True:
        raise RuntimeError("owned root remover did not exit and reap successfully")
    if root.exists() or root.is_symlink():
        raise RuntimeError("owned root remains after parent cleanup")
    timeline = [
        child.get("completedAt"),
        process.get("observedExitAt"),
        process.get("reapedAt"),
        parent.get("evidenceCopiedAt"),
        cleanup.get("startedAt"),
        cleanup.get("completedAt"),
        remover.get("reapedAt"),
        parent.get("completedAt"),
    ]
    moments = [datetime.fromisoformat(value.replace("Z", "+00:00")) for value in timeline if isinstance(value, str)]
    if len(moments) != len(timeline) or moments != sorted(moments):
        raise RuntimeError("parent and cleanup timestamps are missing or out of order")


def run(evidence: Path, readiness: Path, attempt: int) -> dict[str, object]:
    if not readiness.is_absolute() or not readiness.is_file():
        raise RuntimeError("exact readiness receipt is required")
    ready = json.loads(readiness.read_text(encoding="utf-8"))
    if ready.get("status") != "PASS" or ready.get("case") != CASE:
        raise RuntimeError("readiness receipt is not a BEDROCK_ROTATION pass")
    current = {str(path): digest(path) for path in [HERE / "launcher.py", HERE / "signal_finish_test.py", HERE / "runner.ts", HERE / "tsconfig.json", HERE / "package.json"]}
    if ready.get("inputHashes") != current:
        raise RuntimeError("readiness input hashes no longer match")
    current_helpers = {"base": digest(BASE_PATH), "external": digest(EXTERNAL_PATH), "console": digest(CONSOLE_PATH)}
    if ready.get("helperHashes") != current_helpers or current_helpers != HELPER_HASHES:
        raise RuntimeError("readiness helper hashes no longer match")
    if ready.get("links") != links():
        raise RuntimeError("readiness dependency links no longer match")
    if evidence.resolve() == readiness.parent.resolve():
        raise RuntimeError("runtime evidence must be separate from immutable readiness evidence")
    if not evidence.is_dir():
        raise RuntimeError("runtime evidence directory must already exist")
    protected_namespace_files = {"proof.json", "namespace-route-raw.json"}
    owned_outputs = [
        f"{CASE}.spawn.json",
        f"{CASE}.parent.json",
        f"{CASE}.watch.json",
        f"{CASE}.dispatch.json",
        f"{CASE}.stdout.txt",
        f"{CASE}.stderr.txt",
        f"{CASE}.evidence",
        "standalone-cleanup.json",
        "standalone-cleanup-error.json",
        "dispatch-error.json",
        "watch-secondary-errors.json",
        "primary-child-failure.json",
        "signal-finish.json",
    ]
    collisions = [evidence / name for name in owned_outputs if (evidence / name).exists() or (evidence / name).is_symlink()]
    if collisions:
        raise RuntimeError("runtime evidence contains fixture output collisions")
    base = load_public(BASE_PATH, "bedrock_public_base")
    external = load_public(EXTERNAL_PATH, "bedrock_public_external")
    sys.path.insert(0, str(CONSOLE_DIR))
    console = load_public(CONSOLE_PATH, "bedrock_public_console")
    root = Path(os.environ["BR_OWNED_ROOT"])
    deadline = float(os.environ["BR_OVERALL_DEADLINE"])
    if not root.is_absolute() or not str(root).startswith("/tmp/opencode-local-external-") or (root / CASE).exists():
        raise RuntimeError("owned root is not a fresh accepted-path root")
    work_deadline = min(time.monotonic() + 37.5, deadline - 15)
    proof_path = evidence / "proof.json"
    raw_proof_path = evidence / "namespace-route-raw.json"
    if proof_path.exists():
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        if proof.get("link_address_acceptance") is not True or proof.get("route_acceptance") is not True:
            raise RuntimeError("existing coordinator namespace proof is not accepted")
    elif raw_proof_path.exists():
        raise RuntimeError("runtime evidence contains raw namespace proof without its accepted proof record")
    else:
        proof = base.proof(evidence)
        save(proof_path, proof)
    case_dir = root / CASE
    lifecycle = case_dir / "lifecycle.jsonl"
    spawn = evidence / f"{CASE}.spawn.json"
    stop = threading.Event()
    watch_result: dict[str, object] = {}
    watcher = threading.Thread(target=lambda: watch_result.update(external.watch_lifecycle(spawn, CASE, lifecycle, work_deadline, stop)), daemon=True)
    watcher.start()
    argv = ["/home/btnt51/.bun/bin/bun", "--no-env-file", "run", str(HERE / "runner.ts"), CASE]
    parent: dict[str, object] = {}
    operation_error: dict[str, str] | None = None
    cleanup_error: dict[str, str] | None = None
    system_exit: SystemExit | None = None
    removed_environment = {
        name: value for name, value in os.environ.items()
        if name.upper().startswith("AWS_") or name.upper() in {"HOME", "APPDATA", "AWS_PROFILE", "AWS_DEFAULT_PROFILE"}
        or name.upper().endswith("_PROXY") or name.upper() in {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"}
    }
    for name in removed_environment:
        os.environ.pop(name, None)
    try:
        parent = base.run_case(evidence, CASE, work_deadline, 1, owned_root=root, child_argv=argv)
    except SystemExit as error:
        system_exit = error
    except Exception as error:
        operation_error = {"name": type(error).__name__, "message": str(error)}
    finally:
        stop.set()
        watcher.join(max(0.0, min(10.0, deadline - time.monotonic())))
        save(evidence / f"{CASE}.watch.json", {"schemaVersion": 1, "case": CASE, "watcher": watch_result, "completedAt": utc()})
        os.environ.update(removed_environment)
    dispatch_exit: SystemExit | None = None
    dispatch_error: dict[str, str] | None = None
    cleanup: dict[str, object] = {}
    try:
        cleanup = base.supervised_cleanup(root, deadline)
        save(evidence / "standalone-cleanup.json", cleanup)
    except Exception as error:
        cleanup_error = {"name": type(error).__name__, "message": str(error)}
        save(evidence / "standalone-cleanup-error.json", cleanup_error)
    try:
        console.dispatch_parent_receipt(evidence / f"{CASE}.parent.json", evidence / f"{CASE}.watch.json", evidence / f"{CASE}.dispatch.json")
    except SystemExit as error:
        dispatch_exit = error
    except Exception as error:
        dispatch_error = {"name": type(error).__name__, "message": str(error)}
        save(evidence / "dispatch-error.json", dispatch_error)
    pending_exit_code = system_exit.code if system_exit is not None and (system_exit.code == 130 or system_exit.code == 143) else dispatch_exit.code if dispatch_exit is not None and (dispatch_exit.code == 130 or dispatch_exit.code == 143) else None
    if watcher.is_alive() or watch_result.get("error") is not None or watch_result.get("signalsSent") != []:
        watch_error = watch_result.get("error")
        safe_watch_error = watch_error if isinstance(watch_error, str) else None if watch_error is None else "Watcher reported an error"
        save(evidence / "watch-secondary-errors.json", {"schemaVersion": 1, "case": CASE, "watch": {"startEpochMs": watch_result.get("startEpochMs"), "endEpochMs": watch_result.get("endEpochMs"), "signalsSent": watch_result.get("signalsSent"), "error": safe_watch_error, "deadline": watch_result.get("deadline"), "watcherAlive": watcher.is_alive()}, "completedAt": utc()})
    finish_signal(pending_exit_code, watch_result, evidence / "signal-finish.json")
    if not parent and (evidence / f"{CASE}.parent.json").is_file():
        parent = json.loads((evidence / f"{CASE}.parent.json").read_text(encoding="utf-8"))
    secondary_errors: list[dict[str, object]] = []
    if watcher.is_alive():
        secondary_errors.append({"stage": "lifecycle-watcher", "name": "WatcherAlive", "message": "Lifecycle watcher did not stop", "code": None})
    watch_duration = watch_duration_ms(watch_result)
    if watch_result.get("error") is not None or watch_result.get("signalsSent") != [] or watch_duration is None or watch_duration > 10000:
        secondary_errors.append({"stage": "lifecycle-watcher", "name": "WatchFailure", "message": "Lifecycle watcher reported an error, signal, or timeout", "code": None})
    try:
        external.validate_markers(watch_result)
    except Exception as error:
        secondary_errors.append({"stage": "lifecycle-markers", "name": type(error).__name__, "message": str(error), "code": None})
    if dispatch_error:
        secondary_errors.append({"stage": "parent-dispatch", "name": dispatch_error["name"], "message": dispatch_error["message"], "code": None})
    if operation_error:
        secondary_errors.append({"stage": "owned-child-supervisor", "name": operation_error["name"], "message": operation_error["message"], "code": None})
    if system_exit is not None and system_exit.code != 130 and system_exit.code != 143:
        secondary_errors.append({"stage": "owned-child-supervisor", "name": "SystemExit", "message": "Supervisor exited without a signal status", "code": str(system_exit.code) if system_exit.code is not None else None})
    if dispatch_exit is not None and dispatch_exit.code != 130 and dispatch_exit.code != 143:
        secondary_errors.append({"stage": "parent-dispatch", "name": "SystemExit", "message": "Parent dispatch exited without a signal status", "code": str(dispatch_exit.code) if dispatch_exit.code is not None else None})
    if cleanup_error:
        secondary_errors.append({"stage": "owned-root-cleanup", "name": cleanup_error["name"], "message": cleanup_error["message"], "code": None})
    setup_failure_path = evidence / f"{CASE}.evidence/setup-failure.json"
    setup_failure = json.loads(setup_failure_path.read_text(encoding="utf-8")) if setup_failure_path.is_file() else None
    child_result_path = evidence / f"{CASE}.evidence/result.json"
    child_result = json.loads(child_result_path.read_text(encoding="utf-8")) if child_result_path.is_file() else None
    for record in [setup_failure, child_result]:
        if not isinstance(record, dict):
            continue
        cleanup_records = record.get("cleanupErrors", [])
        if isinstance(cleanup_records, list):
            secondary_errors.extend(item for item in cleanup_records if isinstance(item, dict))
        cleanup_record = record.get("cleanupError")
        if isinstance(cleanup_record, dict) and cleanup_record not in secondary_errors:
            secondary_errors.append(cleanup_record)
    if secondary_errors:
        save(evidence / "watch-secondary-errors.json", {"schemaVersion": 1, "case": CASE, "errors": secondary_errors, "completedAt": utc()})
    child = parent.get("child") if isinstance(parent.get("child"), dict) else {}
    child_failed = bool(child) and (child.get("exitCode") != 0 or child.get("exitSignal") is not None)
    if setup_failure is not None:
        operation = setup_failure.get("operationError")
        if not isinstance(operation, dict):
            operation = {"stage": "owned-aws-file-setup", "name": "SetupFailure", "message": "Owned AWS file setup failed", "code": None}
        save(evidence / "primary-child-failure.json", {"schemaVersion": 1, "case": CASE, "source": "setup-failure", "operationError": operation, "completedAt": utc()})
        raise RuntimeError(f"{operation.get('stage', 'owned-aws-file-setup')}: {operation.get('name', 'SetupFailure')}: {operation.get('message', 'Owned setup failed')}")
    if isinstance(child_result, dict) and isinstance(child_result.get("operationError"), dict):
        operation = child_result["operationError"]
        save(evidence / "primary-child-failure.json", {"schemaVersion": 1, "case": CASE, "source": "child-result", "operationError": operation, "completedAt": utc()})
        raise RuntimeError(f"{operation.get('stage', 'owned-operation')}: {operation.get('name', 'OperationFailure')}: {operation.get('message', 'Owned operation failed')}")
    if isinstance(child_result, dict) and isinstance(child_result.get("cleanupError"), dict) and child_failed:
        cleanup_record = child_result["cleanupError"]
        save(evidence / "primary-child-failure.json", {"schemaVersion": 1, "case": CASE, "source": "child-cleanup", "cleanupError": cleanup_record, "completedAt": utc()})
        raise RuntimeError(f"{cleanup_record.get('stage', 'owned-cleanup')}: {cleanup_record.get('name', 'CleanupFailure')}: {cleanup_record.get('message', 'Owned cleanup failed')}")
    if child_failed:
        save(evidence / "primary-child-failure.json", {"schemaVersion": 1, "case": CASE, "source": "parent-child-status", "exitCode": child.get("exitCode"), "exitSignal": child.get("exitSignal"), "completedAt": utc()})
        raise RuntimeError("owned child exited with a nonzero status")
    if system_exit is not None:
        raise system_exit
    if dispatch_exit is not None:
        raise dispatch_exit
    if secondary_errors:
        raise RuntimeError("lifecycle validation or cleanup failed; see retained secondary errors")
    child_result = json.loads(child_result_path.read_text(encoding="utf-8"))
    validate_result(child_result)
    validate_lifecycle(evidence / f"{CASE}.evidence/lifecycle.jsonl", child_result)
    validate_parent(parent, evidence, root, child_result)
    if operation_error:
        raise RuntimeError("owned child supervisor operation failed")
    if cleanup_error:
        raise RuntimeError("standalone owned-root cleanup failed")
    if dispatch_error:
        raise RuntimeError("parent dispatch validation failed")
    if root.exists() or root.is_symlink():
        raise RuntimeError("owned root remains after cleanup")
    return {"schemaVersion": 1, "case": CASE, "attempt": attempt, "status": "PASS", "proof": proof, "parent": parent, "watch": watch_result, "child": child_result, "cleanup": cleanup, "operationError": operation_error, "cleanupError": cleanup_error, "completedAt": utc()}


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--readiness", type=Path)
    args = parser.parse_args()
    if args.attempt <= 0 or not args.evidence.is_absolute():
        raise RuntimeError("attempt must be positive and evidence path absolute")
    if args.check:
        if args.readiness is not None:
            raise RuntimeError("--check does not accept a runtime readiness path")
        check(args.evidence, args.attempt)
        return 0
    if args.readiness is None or not args.readiness.is_absolute():
        raise RuntimeError("--run requires the exact absolute --readiness path")
    run(args.evidence, args.readiness, args.attempt)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as error:
        print(json.dumps({"status": "FAIL", "name": type(error).__name__, "message": str(error)}), file=sys.stderr)
        raise SystemExit(1)
