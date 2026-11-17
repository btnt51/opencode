import ast
import hashlib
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
BUN = Path("/home/btnt51/.bun/bin/bun")
BASE_AI = Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai")
BASE_EFFECT = BASE_AI / "node_modules/effect"
TIMEOUT = 180


def parse_gates():
    ast.parse((HERE / "launcher.py").read_text(encoding="utf-8"), filename="launcher.py")
    with tempfile.TemporaryDirectory(prefix="native-auth-parse-") as output:
        result = subprocess.run(
            [str(BUN), "build", str(HERE / "runner.ts"), "--target=bun", "--external", "*", "--outdir", output],
            cwd=HERE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )
        if result.returncode:
            print("own TypeScript parse failed; sanitized parser result:", result.returncode)
            return False
    print("Python AST: PASS")
    print("own TypeScript parse: PASS")
    for path in (HERE / "launcher.py", HERE / "runner.ts"):
        print(f"sha256 {path.name} {hashlib.sha256(path.read_bytes()).hexdigest()}")
    return True


def run_target():
    roots = []
    process = None
    raw_stdout = None
    raw_stderr = None
    status = 0
    try:
        with tempfile.TemporaryDirectory(prefix="native-auth-resolution-") as temp:
            root = Path(temp)
            roots.append(root)
            modules = root / "node_modules"
            (modules / "@opencode").mkdir(parents=True)
            os.symlink(BASE_AI, modules / "@opencode/ai", target_is_directory=True)
            os.symlink(BASE_EFFECT, modules / "effect", target_is_directory=True)
            shutil.copy2(HERE / "runner.ts", root / "runner.ts")
            evidence = HERE / "results" / "attempt1"
            evidence.mkdir(parents=True, exist_ok=True)
            case_path = evidence / "public-cases.jsonl"
            stdout_path = evidence / "raw.stdout"
            stderr_path = evidence / "raw.stderr"
            for path in (case_path, stdout_path, stderr_path):
                path.unlink(missing_ok=True)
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
            for directory in ("tmp", "xdg/cache", "xdg/config", "xdg/data", "xdg/state", "opencode-test-home"):
                (root / directory).mkdir(parents=True, exist_ok=True)
            raw_stdout = stdout_path.open("wb")
            raw_stderr = stderr_path.open("wb")
            process = subprocess.Popen(
                [str(BUN), "run", str(root / "runner.ts")],
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=raw_stdout,
                stderr=raw_stderr,
                start_new_session=True,
            )
            deadline = time.monotonic() + TIMEOUT
            while process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.2)
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                print("target timeout after 180s")
                status = 124
            else:
                status = process.returncode
            raw_stdout.close()
            raw_stderr.close()
            raw_stdout = None
            raw_stderr = None
            if case_path.exists():
                for line in case_path.read_text(encoding="utf-8").splitlines():
                    print(line)
            print(f"target exit: {status}")
            print(f"raw stdout retained: {stdout_path}")
            print(f"raw stderr retained: {stderr_path}")
            print(f"case outcomes retained: {case_path}")
            return status
    except Exception as error:
        # Keep setup diagnostics public and concise; never print traceback/source.
        print(f"launcher setup/cleanup failure: {type(error).__name__}: {error}")
        return 1
    finally:
        if raw_stdout is not None:
            raw_stdout.close()
        if raw_stderr is not None:
            raw_stderr.close()
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                print("child reap failed")
        for root in roots:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    if not parse_gates():
        raise SystemExit(1)
    if len(sys.argv) == 2 and sys.argv[1] == "--check":
        raise SystemExit(0)
    if len(sys.argv) != 2 or sys.argv[1] != "--run":
        print("usage: python3 launcher.py --check|--run")
        raise SystemExit(2)
    raise SystemExit(run_target())
