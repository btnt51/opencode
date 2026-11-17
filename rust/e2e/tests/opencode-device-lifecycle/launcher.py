"""CLI orchestration for the isolated OpenCode device lifecycle fixture."""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from console_oracle import PublicOracleError, validate_result


REPO = Path("/home/btnt51/ai/opencode")
FIXTURE = REPO / "rust/e2e/tests/opencode-device-lifecycle"
BASE = REPO / "rust/target/v2-baseline"
EVIDENCE = REPO / "specs/evidence/rust-m0r3-opencode-device"
EXTERNAL = REPO / "rust/e2e/tests/external-initial/test_adapter.py"
LOCAL = REPO / "rust/e2e/tests/local-discovery/launcher.py"
REGRESSION = REPO / "specs/evidence/rust-m0r2-external-initial/adapter-regression8.json"
RUNNER = FIXTURE / "runner.ts"
PACKAGE = FIXTURE / "package.json"
TSCONFIG = FIXTURE / "tsconfig.json"
COMPILER = REPO / "node_modules/@typescript/native-preview/bin/tsgo.js"
CASES = ("OC01", "OC02", "OC03", "OC04", "OC05", "OC06")


class FixtureError(Exception):
    """Sanitized fixture failure suitable for command-line reporting."""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--run", action="store_true")
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--cases", nargs="+")
    args = parser.parse_args(argv)
    if args.attempt <= 0:
        parser.error("--attempt must be positive")
    cases = tuple(args.cases) if args.cases is not None else CASES
    if not cases or len(cases) != len(set(cases)) or any(case not in CASES for case in cases):
        parser.error("--cases must contain unique known case IDs")
    try:
        if args.check:
            _check(args.attempt, cases)
        else:
            _run(args.attempt, cases)
    except FixtureError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    except Exception:
        print("FAIL: fixture operation failed", file=sys.stderr)
        return 1
    print("PASS")
    return 0


def _check(attempt: int, cases: tuple[str, ...]) -> None:
    strict_path = EVIDENCE / f"strict{attempt}.public.json"
    reuse_path = EVIDENCE / f"helper-reuse{attempt}.json"
    readiness_path = EVIDENCE / f"attempt{attempt}/readiness.json"
    try:
        strict = _json(strict_path)
        reuse = _json(reuse_path)
    except FixtureError:
        raise FixtureError("strict and helper-reuse receipts are required") from None

    _validate_strict_public(strict, attempt, strict_path)
    _validate_reuse(reuse, attempt)
    _validate_scaffold()
    ast_receipt = _validate_python_syntax(attempt)
    bun_receipt = _validate_bun_parse(attempt)
    inputs = _input_hashes()
    readiness = {
        "kind": "opencode-device-readiness",
        "attempt": attempt,
        "verdict": "PASS",
        "selectedCases": list(cases),
        "inputs": inputs,
        "strictReceiptSha256": _sha256(strict_path),
        "helperReuseReceiptSha256": _sha256(reuse_path),
        "stageReceiptSha256": {
            "python-ast": _sha256(ast_receipt),
            "bun-transpiler": _sha256(bun_receipt),
        },
        "checkedAt": _utc_now(),
    }
    _write_json_immutable(readiness_path, readiness)


def _validate_strict_public(receipt: object, attempt: int, path: Path) -> None:
    _require(isinstance(receipt, dict), "strict public receipt must be an object")
    _require(receipt.get("kind") == "opencode-device-stage" and receipt.get("stage") == "strict", "strict receipt identity mismatch")
    _require(receipt.get("attempt") == attempt and receipt.get("verdict") == "PASS", "strict receipt did not pass for this attempt")
    _receipt_fields(receipt)
    _require(receipt.get("stdout") == "" and receipt.get("stderr") == "" and receipt.get("outputsOmitted") is True, "strict public receipt is not sanitized")
    origin = receipt.get("origin")
    _require(isinstance(origin, dict) and isinstance(origin.get("path"), str) and isinstance(origin.get("sha256"), str), "strict receipt origin missing")
    expected_origin = f"specs/evidence/rust-m0r3-opencode-device/strict{attempt}.json"
    _require(origin["path"] == expected_origin, "strict receipt origin path mismatch")
    _require(_sha256(REPO / expected_origin) == origin["sha256"], "strict full receipt hash mismatch")
    _require(receipt.get("inputHashes") == _strict_input_hashes(), "strict public input hashes are stale")


def _receipt_fields(receipt: dict) -> None:
    for key in ("exit_code", "exitCode"):
        _require(isinstance(receipt.get(key), int), "receipt exit code missing")
    _require(receipt.get("exitSignal") is None, "receipt signal is unexpected")
    _require(receipt.get("timedOut") is False and receipt.get("executed") is True, "receipt execution fields mismatch")
    _require(isinstance(receipt.get("startedAt"), str) and isinstance(receipt.get("completedAt"), str), "receipt times missing")
    _require(isinstance(receipt.get("argv"), list) and all(isinstance(x, str) for x in receipt["argv"]), "receipt argv missing")
    _require(isinstance(receipt.get("cwd"), str) and Path(receipt["cwd"]).is_absolute(), "receipt cwd must be absolute")
    hashes = receipt.get("inputHashes")
    _require(isinstance(hashes, dict), "receipt input hashes missing")


def _validate_reuse(receipt: object, attempt: int) -> None:
    _require(isinstance(receipt, dict), "helper reuse receipt must be an object")
    _require(receipt.get("kind") == "opencode-device-stage" and receipt.get("stage") == "helper-reuse" and receipt.get("attempt") == attempt and receipt.get("verdict") == "PASS" and receipt.get("executed") is False, "helper reuse receipt mismatch")
    bindings = receipt.get("bindings")
    _require(isinstance(bindings, list), "helper reuse bindings missing")
    expected = {
        "rust/e2e/tests/external-initial/test_adapter.py": "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c",
        "rust/e2e/tests/local-discovery/launcher.py": "46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460",
        "specs/evidence/rust-m0r2-external-initial/adapter-regression8.json": "091f4c6d011fc366930e92a65e4b29f572584adb931624c120ae305adf4d55fc",
    }
    found = {item.get("path"): item for item in bindings if isinstance(item, dict)}
    _require(len(found) == len(bindings), "helper reuse binding is malformed")
    for path, item in found.items():
        _require(isinstance(path, str) and not Path(path).is_absolute() and ".." not in Path(path).parts, "helper reuse binding path is invalid")
        _require(isinstance(item.get("expected"), str) and item.get("expected") == item.get("sha256") and _sha256(REPO / path) == item.get("sha256"), "helper reuse source binding is not truthful")
    for path, digest in expected.items():
        _require(path in found and found[path].get("expected") == digest and found[path].get("sha256") == digest and _sha256(REPO / path) == digest, "accepted helper binding mismatch")
    origin = receipt.get("origin")
    _require(isinstance(origin, dict) and origin.get("path") == "specs/evidence/rust-m0r2-external-initial/adapter-regression8.json" and origin.get("sha256") == expected["specs/evidence/rust-m0r2-external-initial/adapter-regression8.json"], "helper reuse origin mismatch")


def _validate_scaffold() -> None:
    links = {
        FIXTURE / "node_modules/@opencode/server": BASE / "packages/server",
        FIXTURE / "node_modules/@opencode/core": BASE / "packages/core",
        FIXTURE / "node_modules/@opencode/schema": BASE / "packages/schema",
        FIXTURE / "node_modules/effect": BASE / "packages/server/node_modules/effect",
        FIXTURE / "node_modules/@types/bun": BASE / "packages/server/node_modules/@types/bun",
    }
    for link, target in links.items():
        _require(link.is_symlink(), f"required owned link missing: {link.name}")
        _require(link.resolve(strict=True) == target.resolve(strict=True), f"owned link target mismatch: {link.name}")
    package = _json(PACKAGE)
    _require(package.get("private") is True and package.get("type") == "module" and package.get("name") == "opencode-device-owned-tests", "owned package metadata mismatch")
    _require(package.get("scripts") == {"typecheck": f"bun {COMPILER} --noEmit -p tsconfig.json"}, "owned package script mismatch")
    config = _json(TSCONFIG)
    options = config.get("compilerOptions", {})
    expected = {"strict": True, "noEmit": True, "skipLibCheck": True, "target": "ESNext", "module": "Preserve", "moduleResolution": "Bundler", "types": ["bun"], "lib": ["ESNext", "DOM", "DOM.Iterable"]}
    _require(all(options.get(key) == value for key, value in expected.items()), "owned TypeScript compiler options mismatch")
    _require(config.get("include") == ["runner.ts"], "owned TypeScript include mismatch")


def _validate_python_syntax(attempt: int) -> Path:
    started = _utc_now()
    exit_code = 0
    try:
        for source in (Path(__file__), FIXTURE / "console_oracle.py", FIXTURE / "test_signal_dispatch.py"):
            ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    except (OSError, SyntaxError, UnicodeError):
        exit_code = 1
    completed = _utc_now()
    receipt = _stage_receipt(attempt, "python-ast", exit_code, [], FIXTURE, started, completed, {"launcher.py": _sha256(Path(__file__)), "console_oracle.py": _sha256(FIXTURE / "console_oracle.py"), "test_signal_dispatch.py": _sha256(FIXTURE / "test_signal_dispatch.py")}, "", "")
    path = _write_stage_receipt(attempt, "python-ast", receipt)
    _require(exit_code == 0, "owned Python syntax validation failed")
    return path


def _validate_bun_parse(attempt: int) -> Path:
    started = _utc_now()
    script = "const source = await Bun.file(process.env.OWN_PARSE_INPUT).text(); new Bun.Transpiler({ loader: 'ts', target: 'bun' }).transformSync(source)"
    env = {"PATH": os.environ.get("PATH", ""), "OWN_PARSE_INPUT": str(RUNNER)}
    proc = subprocess.run(["bun", "--no-env-file", "--eval", script], cwd=FIXTURE, capture_output=True, text=True, check=False, env=env)
    completed = _utc_now()
    receipt = _stage_receipt(attempt, "bun-transpiler", proc.returncode, ["bun", "--no-env-file", "--eval", script], FIXTURE, started, completed, {"runner.ts": _sha256(RUNNER)}, proc.stdout, proc.stderr)
    path = _write_stage_receipt(attempt, "bun-transpiler", receipt)
    _require(proc.returncode == 0, "Bun parser rejected runner.ts")
    return path


def _stage_receipt(attempt: int, stage: str, exit_code: int, argv: list[str], cwd: Path, started: str, completed: str, input_hashes: dict[str, str], stdout: str, stderr: str) -> dict:
    return {
        "kind": "opencode-device-stage",
        "attempt": attempt,
        "stage": stage,
        "verdict": "PASS" if exit_code == 0 else "FAIL",
        "exit_code": exit_code,
        "exitCode": exit_code,
        "exitSignal": None,
        "timedOut": False,
        "executed": True,
        "startedAt": started,
        "completedAt": completed,
        "argv": argv,
        "cwd": str(cwd),
        "inputHashes": input_hashes,
        "stdout": stdout,
        "stderr": stderr,
    }


def _write_stage_receipt(attempt: int, stage: str, value: dict) -> Path:
    path = EVIDENCE / f"attempt{attempt}/{stage}.json"
    _write_json_immutable(path, value)
    return path


def _input_hashes() -> dict[str, str]:
    paths = (RUNNER, PACKAGE, TSCONFIG, Path(__file__), FIXTURE / "console_oracle.py", FIXTURE / "test_signal_dispatch.py")
    return {path.relative_to(FIXTURE).as_posix(): _sha256(path) for path in paths}


def _strict_input_hashes() -> dict[str, str]:
    return {path.name: _sha256(path) for path in (RUNNER, PACKAGE, TSCONFIG)}


def _run(attempt: int, cases: tuple[str, ...]) -> None:
    readiness_path = EVIDENCE / f"attempt{attempt}/readiness.json"
    _require(readiness_path.is_file(), "matching readiness is required")
    readiness = _json(readiness_path)
    _require(readiness.get("kind") == "opencode-device-readiness" and readiness.get("attempt") == attempt and readiness.get("verdict") == "PASS", "readiness did not pass for this attempt")
    _require(readiness.get("selectedCases") == list(cases), "run case selection does not match readiness")
    _require(readiness.get("inputs") == _input_hashes(), "readiness inputs are stale")
    strict_path = EVIDENCE / f"strict{attempt}.public.json"
    reuse_path = EVIDENCE / f"helper-reuse{attempt}.json"
    _require(readiness.get("strictReceiptSha256") == _sha256(strict_path) and readiness.get("helperReuseReceiptSha256") == _sha256(reuse_path), "readiness receipt hashes are stale")
    stage_hashes = readiness.get("stageReceiptSha256")
    _require(isinstance(stage_hashes, dict) and stage_hashes == {
        "python-ast": _sha256(EVIDENCE / f"attempt{attempt}/python-ast.json"),
        "bun-transpiler": _sha256(EVIDENCE / f"attempt{attempt}/bun-transpiler.json"),
    }, "readiness stage hashes are stale")
    for stage in ("python-ast", "bun-transpiler"):
        record = _json(EVIDENCE / f"attempt{attempt}/{stage}.json")
        _require(record.get("kind") == "opencode-device-stage" and record.get("attempt") == attempt and record.get("stage") == stage and record.get("verdict") == "PASS" and record.get("executed") is True, "readiness stage did not pass")
    _validate_strict_public(_json(strict_path), attempt, strict_path)
    _validate_reuse(_json(reuse_path), attempt)
    _validate_scaffold()

    external = _load_external()
    base = external.load_driver()
    evidence = Path(f"/tmp/opencode-device-lifecycle/story1-006/attempt{attempt}/runtime")
    _require(evidence.is_dir(), "attempt runtime evidence directory is missing")
    _require(_monotonic_deadline_valid(), "overall deadline is missing or invalid")
    overall = float(os.environ["OC_OVERALL_DEADLINE"])
    native_deadline = min(time.monotonic() + 270.0, overall)
    proof = base.proof(evidence)
    _require(isinstance(proof, dict), "fresh namespace proof failed")
    _write_json_immutable(evidence / "proof.json", proof)
    for case in cases:
        now = time.monotonic()
        _require(now < overall and now < native_deadline, "runtime deadline elapsed before case dispatch")
        root = Path(tempfile.mkdtemp(prefix="opencode-local-external-", dir="/tmp"))
        stop = threading.Event()
        watch_result: dict = {}
        case_dir = root / case
        spawn_path = evidence / f"{case}.spawn.json"
        lifecycle_path = case_dir / "lifecycle.jsonl"
        failure_path = evidence / f"{case}.watchdog-failure.json"
        call_start = time.monotonic()
        deadline = min(call_start + 56.25, native_deadline, overall)
        watcher = threading.Thread(target=_watch, args=(external, spawn_path, case, lifecycle_path, deadline, stop, failure_path, watch_result), daemon=True)
        watcher.start()
        argv = ["/home/btnt51/.bun/bin/bun", "--no-env-file", "run", str(RUNNER), case]
        parent = None
        run_failed = False
        parent_finished_at = None
        try:
            parent = base.run_case(evidence, case, deadline, 1, owned_root=root, child_argv=argv)
            parent_finished_at = time.monotonic()
        except Exception:
            run_failed = True
        finally:
            stop.set()
            watcher.join()
        watch_path = evidence / f"{case}.watch.json"
        _write_json_immutable(watch_path, watch_result)
        dispatch_parent_receipt(evidence / f"{case}.parent.json", watch_path, evidence / f"{case}.dispatch.json")
        _require(not run_failed, "accepted parent process operation failed")
        _require(parent_finished_at is not None and parent_finished_at <= deadline, "case exceeded its child deadline")
        _require(not watcher.is_alive(), "lifecycle watcher did not stop")
        _require(watch_result.get("error") is None and "signalsSent" in watch_result and not watch_result["signalsSent"], "lifecycle watcher rejected normal child lifecycle")
        case_evidence = evidence / f"{case}.evidence"
        result_path = case_evidence / "result.json"
        try:
            result = validate_result(result_path, case)
        except PublicOracleError as exc:
            raise FixtureError(str(exc)) from None
        copied = result.get("completedAt")
        validate_parent(case, evidence / f"{case}.parent.json", root, copied)
        _require(isinstance(parent, dict), "accepted parent result missing")
    _require(time.monotonic() <= overall, "overall runtime exceeded")
    request_counts = {"OC01": 7, "OC02": 1, "OC03": 2, "OC04": 4, "OC05": 6, "OC06": 1}
    _write_json_immutable(evidence / "summary.json", {"kind": "opencode-device-summary", "attempt": attempt, "verdict": "PASS", "actualCases": list(cases), "cases": len(cases), "consoleRequests": sum(request_counts[case] for case in cases), "completedAt": _utc_now()})


def _watch(external: object, spawn_path: Path, case: str, lifecycle_path: Path, deadline: float, stop: threading.Event, failure_path: Path, output: dict) -> None:
    try:
        output.update(external.watch_lifecycle(spawn_path, case, lifecycle_path, deadline, stop, failure_path))
        external.validate_markers(output)
    except Exception:
        output["error"] = "lifecycle watcher failed"


def dispatch_parent_receipt(parent_path: Path, watch_path: Path, receipt_path: Path) -> None:
    parent = _json(parent_path)
    _require(watch_path.is_file(), "watch receipt is unavailable")
    _json(watch_path)
    signal = parent.get("receivedSignal")
    if signal not in ("SIGTERM", "SIGINT", None):
        raise FixtureError("parent receipt contains an unsupported signal")
    if signal == "SIGTERM":
        action, exit_code = "exit", 143
    elif signal == "SIGINT":
        action, exit_code = "exit", 130
    else:
        action, exit_code = "continue", None
    receipt = {
        "schemaVersion": 1,
        "kind": "console-parent-dispatch",
        "receivedSignal": signal,
        "action": action,
        "exitCode": exit_code,
        "parent": {"path": str(parent_path.resolve()), "sha256": _sha256(parent_path)},
        "watch": {"path": str(watch_path.resolve()), "sha256": _sha256(watch_path)},
        "completedAt": _utc_now(),
    }
    _write_json_immutable(receipt_path, receipt)
    if exit_code is not None:
        raise SystemExit(exit_code)


def validate_parent(case: str, parent_path: Path, owned_root: Path, copied_result_completed_at: str | None) -> dict:
    _require(case in CASES, "unknown parent case")
    _require(isinstance(copied_result_completed_at, str), "copied result completion time missing")
    parent = _json(parent_path)
    _require(parent.get("schemaVersion") == 1 and parent.get("case") == case, "parent receipt identity mismatch")
    _require(parent.get("childrenStarted") == 1 and parent.get("childResultPath") is None, "parent child count or result path mismatch")
    _require(parent.get("operationError") is None and parent.get("cleanupError") is None and parent.get("cleanupErrors") == [] and parent.get("receivedSignal") is None, "parent recorded an unexpected error or signal")

    child = parent.get("child")
    _require(isinstance(child, dict) and child.get("commandKind") == "OWNED_PROCESS", "owned child record missing")
    _require(isinstance(child.get("pid"), int) and child["pid"] > 0 and child.get("pgid") == child.get("pid"), "child PID and process group mismatch")
    _require(child.get("exitCode") == 0 and child.get("exitSignal") is None and child.get("reaped") is True and child.get("signalsSent") == [], "child did not exit normally")
    for key in ("observedExitAt", "reapedAt"):
        _utc_time(child.get(key))
    _require(_utc_time(child["observedExitAt"]) <= _utc_time(child["reapedAt"]), "child reap chronology mismatch")

    for key, suffix in (("stdoutPath", "stdout.txt"), ("stderrPath", "stderr.txt")):
        stream_path = child.get(key)
        _require(isinstance(stream_path, str) and Path(stream_path) == parent_path.parent / f"{case}.{suffix}" and Path(stream_path).is_file(), "child stream evidence missing")
    result_path = parent_path.parent / f"{case}.evidence/result.json"
    result = _json(result_path)
    _require(result.get("case") == case and result.get("completedAt") == copied_result_completed_at, "copied result does not match completed result")

    cleanup = parent.get("rootCleanup")
    _require(isinstance(cleanup, dict) and cleanup.get("allocated") is True and cleanup.get("removed") is True and cleanup.get("root") == str(owned_root), "owned root cleanup receipt mismatch")
    _require(not owned_root.exists() and not owned_root.is_symlink(), "owned root remains after cleanup")
    _require(cleanup.get("error") is None, "root cleanup reported an error")
    remover = cleanup.get("remover")
    _require(isinstance(remover, dict) and isinstance(remover.get("pid"), int) and remover["pid"] > 0 and remover.get("exitCode") == 0 and remover.get("exitSignal") is None and remover.get("reaped") is True, "root remover did not complete normally")

    copied_at = _utc_time(parent.get("evidenceCopiedAt"))
    root_started = _utc_time(cleanup.get("startedAt"))
    root_completed = _utc_time(cleanup.get("completedAt"))
    remover_reaped = _utc_time(remover.get("reapedAt"))
    parent_completed = _utc_time(parent.get("completedAt"))
    _require(_utc_time(copied_result_completed_at) <= _utc_time(child["observedExitAt"]) <= _utc_time(child["reapedAt"]) <= copied_at <= root_started <= root_completed <= remover_reaped <= parent_completed, "parent lifecycle chronology mismatch")
    return parent


def _utc_time(value: object) -> datetime:
    _require(isinstance(value, str) and value.endswith("Z"), "parent timestamp must be UTC ISO-8601")
    try:
        result = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise FixtureError("parent timestamp is invalid ISO-8601") from None
    _require(result.tzinfo == timezone.utc, "parent timestamp must be UTC")
    return result


def _load_external() -> object:
    _require(_sha256(EXTERNAL) == "77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c", "accepted external driver hash mismatch")
    spec = importlib.util.spec_from_file_location("opencode_device_external_driver", EXTERNAL)
    _require(spec is not None and spec.loader is not None, "accepted lifecycle driver unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _monotonic_deadline_valid() -> bool:
    raw = os.environ.get("OC_OVERALL_DEADLINE")
    if raw is None:
        return False
    try:
        deadline = float(raw)
    except ValueError:
        return False
    return math.isfinite(deadline) and deadline > time.monotonic()


def _json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise FixtureError(f"required JSON is unavailable: {path.name}") from None
    _require(isinstance(value, dict), f"required JSON is not an object: {path.name}")
    return value


def _write_json_immutable(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _require(not path.exists(), f"immutable evidence already exists: {path.name}")
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, separators=(",", ":")) + "\n")
    temporary.replace(path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise FixtureError(message)


if __name__ == "__main__":
    raise SystemExit(main())
