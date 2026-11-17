"""Host-safe EXTERNAL readiness and isolated runtime CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from test_adapter import BaseInterrupted, CASES, DRIVER_PATH, DRIVER_SHA256, load_driver, run_case

HERE = Path(__file__).resolve().parent
REPO = Path("/home/btnt51/ai/opencode")
EVIDENCE = REPO / "specs/evidence/rust-m0r2-external-initial"
REUSE_METADATA = EVIDENCE / "public-driver-reuse1.json"
BUN = "/home/btnt51/.bun/bin/bun"
PARSE_JS = 'const input = process.env.OWN_PARSE_INPUT; if (!input) throw new Error("OWN_PARSE_INPUT is required"); const loader = input.endsWith(".ts") ? "ts" : "js"; new Bun.Transpiler({ loader }).transformSync(await Bun.file(input).text())'
OWN_PACKAGE_PATHS = ("runner.ts", "package.json", "tsconfig.json")
LINKS = {
    "node_modules/@opencode/server": REPO / "rust/target/v2-baseline/packages/server",
    "node_modules/@opencode/core": REPO / "rust/target/v2-baseline/packages/core",
    "node_modules/@opencode/schema": REPO / "rust/target/v2-baseline/packages/schema",
    "node_modules/effect": REPO / "rust/target/v2-baseline/packages/server/node_modules/effect",
    "node_modules/@types/bun": REPO / "rust/target/v2-baseline/packages/server/node_modules/@types/bun",
}
REUSE_BINDINGS = {
    "rust/e2e/tests/local-discovery/launcher.py": DRIVER_SHA256,
    "rust/e2e/tests/local-discovery/test_cleanup.py": "73c4ac159b61be9a763b2d8ae9cd393b21883cb4776806b2e5bb2703ff6cf55c",
    "specs/evidence/rust-m0r2-local-discovery/cleanup-regression6.json": "43df778784314b8398c20f95faede513b7fe537b241c8d6847d9a3b0b9a24641",
    "specs/rust-m0r2-local-discovery-qualification.json": "08c9e35f367d1de4476341cc7093f5fc416e48fda67ee5ea2c390f5663fac916",
}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _own_files() -> list[Path]:
    return sorted(path for path in HERE.rglob("*") if path.is_file() and "node_modules" not in path.parts and "__pycache__" not in path.parts and ".git" not in path.parts)


def _hashes(paths: list[Path]) -> dict[str, str]:
    return {path.relative_to(HERE).as_posix(): _sha(path) for path in paths}


def _persist_stage(attempt: int, name: str, receipt: dict[str, object]) -> None:
    attempt_receipts = EVIDENCE / f"attempt{attempt}"
    attempt_receipts.mkdir(parents=True, exist_ok=True)
    with (attempt_receipts / f"{name}.json").open("x", encoding="utf-8") as output:
        json.dump(receipt, output, sort_keys=True)
        output.write("\n")


def _stage_command(attempt: int, name: str, argv: list[str], cwd: Path, input_paths: list[Path], env: dict[str, str] | None = None) -> dict[str, object]:
    start = _utc()
    started = time.monotonic()
    input_hashes = _hashes(input_paths)
    error = None
    try:
        completed = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, env=env)
        exit_code = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except BaseException as exc:
        completed = None
        exit_code = None
        stdout, stderr = "", ""
        error = f"{type(exc).__name__}: {exc}"
    receipt = {"kind":"external-readiness-stage","attempt":attempt,"stage":name,"verdict":"PASS" if exit_code == 0 else "FAIL",
               "exit_code":exit_code,"exitCode":exit_code,"exitSignal":None,"timedOut":False,"startedAt":start,"completedAt":_utc(),
               "elapsed_seconds":time.monotonic()-started,"argv":argv,"cwd":str(cwd),"inputHashes":input_hashes,
               "stdout":stdout,"stderr":stderr,"error":error}
    _persist_stage(attempt, name, receipt)
    if exit_code != 0:
        raise RuntimeError(f"readiness stage failed: {name}")
    return receipt


def _skip_json_string(data: bytes, offset: int) -> int:
    if data[offset] != 34:
        raise ValueError("JSON string expected")
    offset += 1
    while offset < len(data):
        if data[offset] == 92:
            offset += 2
            continue
        if data[offset] == 34:
            return offset + 1
        offset += 1
    raise ValueError("incomplete JSON string")


def _skip_json_value(data: bytes, offset: int) -> int:
    while data[offset] in b" \t\r\n":
        offset += 1
    if data[offset] == 34:
        return _skip_json_string(data, offset)
    if data[offset] in (123, 91):
        stack = [125 if data[offset] == 123 else 93]
        offset += 1
        while stack and offset < len(data):
            byte = data[offset]
            if byte == 34:
                offset = _skip_json_string(data, offset)
                continue
            if byte in (123, 91):
                stack.append(125 if byte == 123 else 93)
            elif byte in (125, 93):
                if byte != stack[-1]:
                    raise ValueError("invalid JSON container")
                stack.pop()
            offset += 1
        if stack:
            raise ValueError("incomplete JSON container")
        return offset
    while offset < len(data) and data[offset] not in b",}] \t\r\n":
        offset += 1
    return offset


def _coordinator_fields(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    wanted = {"kind", "attempt", "stage", "verdict", "exit_code", "exitCode", "exitSignal", "timedOut", "startedAt", "completedAt", "argv", "cwd", "inputHashes", "inputs", "executedTests", "passedTests", "failedTests", "errorTests", "skippedTests", "reused", "executed", "origin", "validatedAt", "elapsed_seconds"}
    fields: dict[str, object] = {}
    seen: set[str] = set()
    offset = 0
    while data[offset] in b" \t\r\n":
        offset += 1
    if data[offset] != 123:
        raise ValueError("coordinator receipt must be a JSON object")
    offset += 1
    while True:
        while data[offset] in b" \t\r\n":
            offset += 1
        if data[offset] == 125:
            offset += 1
            break
        key_start = offset
        offset = _skip_json_string(data, offset)
        key = json.loads(data[key_start:offset].decode("utf-8"))
        if key in seen:
            raise ValueError("duplicate coordinator receipt field")
        seen.add(key)
        while data[offset] in b" \t\r\n":
            offset += 1
        if data[offset] != 58:
            raise ValueError("coordinator receipt field separator invalid")
        offset += 1
        while data[offset] in b" \t\r\n":
            offset += 1
        value_start = offset
        offset = _skip_json_value(data, offset)
        if key in wanted:
            fields[key] = json.loads(data[value_start:offset].decode("utf-8"))
        while data[offset] in b" \t\r\n":
            offset += 1
        if data[offset] == 44:
            offset += 1
            continue
        if data[offset] == 125:
            offset += 1
            break
        raise ValueError("coordinator receipt object separator invalid")
    if any(byte not in b" \t\r\n" for byte in data[offset:]):
        raise ValueError("trailing coordinator receipt data")
    return fields


def _verify_coordinator_receipt(path: Path, attempt: int, kind: str, stage: str, required_hashes: dict[str, str]) -> dict[str, object]:
    receipt = _coordinator_fields(path)
    if not isinstance(receipt, dict):
        raise ValueError(f"coordinator receipt is not an object: {path.name}")
    expected = {"kind":kind,"attempt":attempt,"stage":stage,"verdict":"PASS","exit_code":0,"exitCode":0,"exitSignal":None,"timedOut":False}
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise ValueError(f"coordinator receipt is not current PASS: {path.name}")
    if not isinstance(receipt.get("startedAt"), str) or not isinstance(receipt.get("completedAt"), str) or not isinstance(receipt.get("argv"), list) or not isinstance(receipt.get("cwd"), str):
        raise ValueError(f"coordinator receipt fields incomplete: {path.name}")
    if receipt.get("inputHashes") != required_hashes:
        raise ValueError(f"coordinator receipt input hashes differ: {path.name}")
    if receipt.get("inputs") != required_hashes:
        raise ValueError(f"coordinator receipt input alias differs: {path.name}")
    if kind == "adapter-regression":
        if not isinstance(receipt.get("executedTests"), int) or receipt["executedTests"] < 3 or receipt.get("passedTests") != receipt["executedTests"]:
            raise ValueError("adapter regression did not execute and pass all tests")
        if any(receipt.get(key) != 0 for key in ("failedTests", "errorTests", "skippedTests")):
            raise ValueError("adapter regression has failed, errored, or skipped tests")
    return receipt


def _validate_reused_strict_receipt(reused_receipt: dict[str, object], strict3_path: Path, required_hashes: dict[str, str]) -> None:
    strict3 = _verify_coordinator_receipt(strict3_path, 3, "strict", "strict", required_hashes)
    origin = reused_receipt.get("origin")
    expected_origin = {"path":"specs/evidence/rust-m0r2-external-initial/strict3.json","sha256":_sha(strict3_path),"attempt":3,"compiler_executed":True}
    if reused_receipt.get("reused") is not True or reused_receipt.get("executed") is not False or origin != expected_origin:
        raise ValueError("strict compiler reuse metadata mismatch")
    if reused_receipt.get("startedAt") != strict3.get("startedAt") or reused_receipt.get("completedAt") != strict3.get("completedAt") or reused_receipt.get("elapsed_seconds") != strict3.get("elapsed_seconds"):
        raise ValueError("strict original compiler timing differs")
    validated_at = reused_receipt.get("validatedAt")
    if not isinstance(validated_at, str) or not validated_at.endswith("Z"):
        raise ValueError("strict validation timestamp missing")
    datetime.fromisoformat(validated_at[:-1] + "+00:00")


def _check(attempt: int) -> int:
    python_files = [path for path in _own_files() if path.suffix == ".py"]
    python_code = "import ast,pathlib,sys; [ast.parse(pathlib.Path(p).read_text(encoding='utf-8'), filename=p) for p in sys.argv[1:]]"
    _stage_command(attempt, "python-parse", [sys.executable, "-c", python_code, *map(str, python_files)], HERE, python_files)
    parse_files = sorted(path for path in _own_files() if path.suffix in (".ts", ".js", ".mjs", ".cjs"))
    for path in parse_files:
        parse_env = {"PATH":str(Path(BUN).parent),"OWN_PARSE_INPUT":str(path)}
        _stage_command(attempt, "bun-parse-" + hashlib.sha256(str(path).encode()).hexdigest()[:12], [BUN, "--eval", PARSE_JS], HERE, [path], parse_env)
    strict_hashes = {path: _sha(HERE / path) for path in OWN_PACKAGE_PATHS if (HERE / path).is_file()}
    strict_receipt = EVIDENCE / f"strict{attempt}.json"
    probe_receipt = EVIDENCE / f"adapter-regression{attempt}.json"
    strict_started = _utc()
    strict_clock = time.monotonic()
    strict_error = None
    try:
        if len(strict_hashes) != len(OWN_PACKAGE_PATHS):
            raise FileNotFoundError("strict package inputs missing")
        strict = _verify_coordinator_receipt(strict_receipt, attempt, "strict", "strict", strict_hashes)
        if "reused" in strict:
            if strict.get("reused") is True:
                _validate_reused_strict_receipt(strict, EVIDENCE / "strict3.json", strict_hashes)
            elif strict.get("reused") is not False:
                raise ValueError("strict reuse flag must be boolean")
        if attempt in (4, 5) and strict.get("reused") is not True:
            raise ValueError("reserved attempt must reuse the validated strict3 compiler result")
        if attempt == 7 and (strict.get("reused") is not False or strict.get("executed") is not True):
            raise ValueError("strict7 must record a fresh compiler execution")
    except BaseException as exc:
        strict_error = f"{type(exc).__name__}: {exc}"
    _persist_stage(attempt, "strict-receipt", {"kind":"external-readiness-stage","attempt":attempt,"stage":"strict-receipt","verdict":"PASS" if strict_error is None else "FAIL",
        "exit_code":0 if strict_error is None else 1,"exitCode":0 if strict_error is None else 1,"exitSignal":None,"timedOut":False,"startedAt":strict_started,"completedAt":_utc(),
        "elapsed_seconds":time.monotonic()-strict_clock,"argv":[],"cwd":str(HERE),"inputHashes":strict_hashes,"stdout":"","stderr":"","error":strict_error})
    if strict_error:
        raise RuntimeError("strict receipt prerequisite failed")
    own_hashes = _hashes(_own_files())
    probe_started = _utc()
    probe_clock = time.monotonic()
    probe_error = None
    try:
        _verify_coordinator_receipt(probe_receipt, attempt, "adapter-regression", "adapter-regression", own_hashes)
    except BaseException as exc:
        probe_error = f"{type(exc).__name__}: {exc}"
    _persist_stage(attempt, "probe-receipt", {"kind":"external-readiness-stage","attempt":attempt,"stage":"probe-receipt","verdict":"PASS" if probe_error is None else "FAIL",
        "exit_code":0 if probe_error is None else 1,"exitCode":0 if probe_error is None else 1,"exitSignal":None,"timedOut":False,"startedAt":probe_started,"completedAt":_utc(),
        "elapsed_seconds":time.monotonic()-probe_clock,"argv":[],"cwd":str(HERE),"inputHashes":own_hashes,"stdout":"","stderr":"","error":probe_error})
    if probe_error:
        raise RuntimeError("adapter regression receipt prerequisite failed")
    link_started = _utc()
    link_clock = time.monotonic()
    link_errors = []
    driver_hash = _sha(DRIVER_PATH) if DRIVER_PATH.is_file() else None
    if driver_hash != DRIVER_SHA256:
        link_errors.append("accepted driver hash mismatch")
    authority_hashes = {relative: _sha(REPO / relative) for relative in REUSE_BINDINGS if (REPO / relative).is_file()}
    if authority_hashes != REUSE_BINDINGS:
        link_errors.append("accepted reuse authority identity mismatch")
    reuse_hash = _sha(REUSE_METADATA) if REUSE_METADATA.is_file() else None
    try:
        reuse = json.loads(REUSE_METADATA.read_text(encoding="utf-8"))
        if reuse.get("schemaVersion") != 1 or reuse.get("dependency") != "acceptedLocalDriver6" or reuse.get("coordinator_verified") is not True or reuse.get("newLocalEdits") is not False or reuse.get("publicAPI") != "specs/rust-m0r2-external-initial-public-operation-v1a.md" or reuse.get("bindings") != REUSE_BINDINGS:
            raise ValueError("accepted driver reuse metadata mismatch")
    except BaseException as exc:
        reuse = {}
        link_errors.append(f"reuse metadata invalid: {type(exc).__name__}")
    for relative, target in LINKS.items():
        link = HERE / relative
        try:
            correct = link.is_symlink() and link.resolve(strict=True) == target.resolve(strict=True)
        except OSError:
            correct = False
        if not correct:
            link_errors.append(f"strict dependency link mismatch: {relative}")
    link_receipt = {"kind":"external-readiness-stage","attempt":attempt,"stage":"hash-link","verdict":"PASS" if not link_errors else "FAIL",
                    "exit_code":0 if not link_errors else 1,"exitCode":0 if not link_errors else 1,"exitSignal":None,"timedOut":False,"startedAt":link_started,"completedAt":_utc(),
                    "elapsed_seconds":time.monotonic()-link_clock,"argv":[],"cwd":str(HERE),"inputHashes":_hashes(_own_files()),"stdout":"","stderr":"",
                    "driverSha256":driver_hash,"reuseMetadataSha256":reuse_hash,"reuseAuthorities":authority_hashes,"ownHashes":_hashes(_own_files()),
                    "links":{key:str((HERE / key).resolve()) for key in LINKS},"errors":link_errors}
    _persist_stage(attempt, "hash-link", link_receipt)
    if link_errors:
        raise RuntimeError("hash/link readiness prerequisite failed")
    attempt_receipts = EVIDENCE / f"attempt{attempt}"
    readiness = {"kind":"EXTERNAL_READINESS","attempt":attempt,"verdict":"PASS","completedAt":_utc(),"stageDirectory":str(attempt_receipts),
                 "strictReceipt":str(strict_receipt),"probeReceipt":str(probe_receipt),"ownHashes":_hashes(_own_files()),
                 "stageHashes":{path.name:_sha(path) for path in sorted(attempt_receipts.glob("*.json"))},
                 "driverSha256":driver_hash,"reuseMetadataSha256":reuse_hash,"reuseAuthorities":authority_hashes,
                 "links":link_receipt["links"]}
    with (attempt_receipts / "readiness.json").open("x", encoding="utf-8") as output:
        json.dump(readiness, output, sort_keys=True)
        output.write("\n")
    return 0


def _run(attempt: int) -> int:
    attempt_receipts = EVIDENCE / f"attempt{attempt}"
    runtime = Path(f"/tmp/opencode-external-initial/story1-005/attempt{attempt}/runtime")
    readiness_path = attempt_receipts / "readiness.json"
    readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
    if readiness.get("kind") != "EXTERNAL_READINESS" or readiness.get("attempt") != attempt or readiness.get("verdict") != "PASS" or readiness.get("ownHashes") != _hashes(_own_files()):
        raise RuntimeError("matching immutable readiness PASS required before runtime proof")
    if readiness.get("stageHashes") != {path.name:_sha(path) for path in sorted(attempt_receipts.glob("*.json")) if path != readiness_path}:
        raise RuntimeError("immutable readiness stage receipts changed")
    if runtime.exists():
        raise RuntimeError(f"attempt{attempt} runtime evidence path already exists")
    runtime.mkdir(parents=True)
    started = time.monotonic()
    overall = started + 750
    driver = load_driver()
    proof = driver.proof(runtime)
    with (runtime / "namespace-proof.json").open("x", encoding="utf-8") as output:
        json.dump(proof, output, sort_keys=True)
        output.write("\n")
    for case in CASES:
        call_start = time.monotonic()
        if overall - call_start < 75:
            raise TimeoutError("insufficient time for next EXTERNAL case")
        root = Path(tempfile.mkdtemp(prefix="opencode-local-external-", dir="/tmp"))
        run_case(driver, runtime, case, min(overall, call_start + 75), root, ["/home/btnt51/.bun/bin/bun", "--no-env-file", "run", str(HERE / "runner.ts"), case])
        parent = json.loads((runtime / f"{case}.parent.json").read_text(encoding="utf-8"))
        if parent.get("receivedSignal") == "SIGTERM":
            return 143
        if parent.get("receivedSignal") == "SIGINT":
            return 130
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--run", action="store_true")
    parser.add_argument("--attempt", type=int, required=True)
    args = parser.parse_args()
    if args.attempt <= 0:
        parser.error("--attempt must be positive")
    try:
        return _check(args.attempt) if args.check else _run(args.attempt)
    except KeyboardInterrupt:
        return 130
    except BaseInterrupted as exc:
        return 143 if exc.signal_name == "SIGTERM" else 130
    except BaseException as exc:
        print(f"EXTERNAL launcher: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
