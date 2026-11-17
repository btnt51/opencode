import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
BUN = Path("/home/btnt51/.bun/bin/bun")
BASE_AI = Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai")
BASE_EFFECT = BASE_AI / "node_modules/effect"
TARGET_LIMIT = 180
PARENT_LIMIT = 210


def prepare_evidence(attempt):
    evidence = HERE / "results" / attempt
    evidence.mkdir(parents=True, exist_ok=True)
    return evidence


def parse_gates(evidence):
    ast_path = evidence / "python-ast.stdout"
    ast_err = evidence / "python-ast.stderr"
    parser_out = evidence / "typescript-parse.stdout"
    parser_err = evidence / "typescript-parse.stderr"
    if any(path.exists() for path in (ast_path, ast_err, parser_out, parser_err)):
        raise RuntimeError("immutable parse evidence already exists")
    ast_result = subprocess.run(
        [sys.executable, "-c", "import ast,pathlib; ast.parse(pathlib.Path('launcher.py').read_text(), filename='launcher.py')"],
        cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False,
    )
    ast_path.write_bytes(ast_result.stdout)
    ast_err.write_bytes(ast_result.stderr)
    if ast_result.returncode:
        print("Python AST: FAIL; diagnostics retained")
        return False
    parser_result = subprocess.run(
        [str(BUN), "-e", 'new Bun.Transpiler({ loader: "ts" }).transformSync(await Bun.file("runner.ts").text())'],
        cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    parser_out.write_bytes(parser_result.stdout)
    parser_err.write_bytes(parser_result.stderr)
    if parser_result.returncode:
        print("own TypeScript parse: FAIL; diagnostics retained without displaying compiler output")
        return False
    print("Python AST: PASS")
    print("own TypeScript parse: PASS")
    for path in (HERE / "launcher.py", HERE / "runner.ts"):
        print(f"sha256 {path.name} {hashlib.sha256(path.read_bytes()).hexdigest()}")
    return True


def run_target(evidence):
    started = time.monotonic()
    started_at_ms = time.time_ns() // 1_000_000
    root = Path(tempfile.mkdtemp(prefix="native-auth-resolution-"))
    process = None
    stdout_path = evidence / "raw.stdout"
    stderr_path = evidence / "raw.stderr"
    case_path = evidence / "public-cases.jsonl"
    launcher_path = evidence / "launcher-cleanup.json"
    if any(path.exists() for path in (stdout_path, stderr_path, case_path, launcher_path)):
        raise RuntimeError("immutable target evidence already exists")
    stdout_file = None
    stderr_file = None
    cleanup = {"root": str(root), "rootRemoved": False, "processReaped": False, "status": "running", "startedAtMs": started_at_ms}
    try:
        stdout_file = stdout_path.open("xb")
        stderr_file = stderr_path.open("xb")
        modules = root / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        os.symlink(BASE_AI, modules / "@opencode/ai", target_is_directory=True)
        os.symlink(BASE_EFFECT, modules / "effect", target_is_directory=True)
        shutil.copy2(HERE / "runner.ts", root / "runner.ts")
        for directory in ("tmp", "xdg/cache", "xdg/config", "xdg/data", "xdg/state", "opencode-test-home"):
            (root / directory).mkdir(parents=True, exist_ok=True)
        env = {
            "PATH": "/home/btnt51/.bun/bin:/usr/bin:/bin",
            "TMPDIR": str(root / "tmp"),
            "XDG_CACHE_HOME": str(root / "xdg/cache"),
            "XDG_CONFIG_HOME": str(root / "xdg/config"),
            "XDG_DATA_HOME": str(root / "xdg/data"),
            "XDG_STATE_HOME": str(root / "xdg/state"),
            "OPENCODE_TEST_HOME": str(root / "opencode-test-home"),
            "DR_CASES": str(case_path),
            "DR_ORIGIN": "http://127.0.0.1:1",
        }
        process = subprocess.Popen(
            [str(BUN), "run", str(root / "runner.ts")], cwd=root, env=env,
            stdin=subprocess.DEVNULL, stdout=stdout_file, stderr=stderr_file, start_new_session=True,
        )
        deadline = time.monotonic() + TARGET_LIMIT
        while process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.2)
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            cleanup["status"] = "target-timeout"
        else:
            cleanup["status"] = process.returncode
        cleanup["processReaped"] = process.poll() is not None
        cleanup["elapsedSeconds"] = time.monotonic() - started
    except Exception as error:
        cleanup["status"] = f"setup-or-run-failure:{type(error).__name__}"
    finally:
        if stdout_file is not None:
            stdout_file.close()
        if stderr_file is not None:
            stderr_file.close()
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            except ProcessLookupError:
                pass
            cleanup["processReaped"] = process.poll() is not None
        try:
            if root.exists():
                shutil.rmtree(root)
        except OSError as error:
            cleanup["rootCleanupError"] = type(error).__name__
        cleanup["rootRemoved"] = not root.exists()
        cleanup["elapsedSeconds"] = time.monotonic() - started
        cleanup["finishedAtMs"] = time.time_ns() // 1_000_000
        cleanup["withinParentLimit"] = cleanup["elapsedSeconds"] <= PARENT_LIMIT
        launcher_path.write_text(json.dumps(cleanup) + "\n", encoding="utf-8")
    print(json.dumps(cleanup))
    if case_path.exists():
        for line in case_path.read_text(encoding="utf-8").splitlines():
            print(line)
    print(f"case outcomes retained: {case_path if case_path.exists() else 'none'}")
    print(f"raw stdout retained: {stdout_path if stdout_path.exists() else 'none'}")
    print(f"raw stderr retained: {stderr_path if stderr_path.exists() else 'none'}")
    if not cleanup["rootRemoved"] or not cleanup["processReaped"] or not cleanup["withinParentLimit"]:
        return 1
    if isinstance(cleanup["status"], int):
        return cleanup["status"]
    return 124 if cleanup["status"] == "target-timeout" else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("--check", "--run") or not sys.argv[2].startswith("--attempt"):
        print("usage: python3 launcher.py --check|--run --attemptN")
        raise SystemExit(2)
    attempt = sys.argv[2][2:]
    evidence = prepare_evidence(attempt)
    if not parse_gates(evidence):
        raise SystemExit(1)
    if sys.argv[1] == "--check":
        raise SystemExit(0)
    raise SystemExit(run_target(evidence))
