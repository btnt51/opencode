import ast
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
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
CLEANUP_RESERVE = 12


class ParentSignal(Exception):
    def __init__(self, signum):
        self.signum = signum


def interrupt_parent(signum, frame):
    raise ParentSignal(signum)


def prepare_evidence(attempt):
    evidence = HERE / "results" / attempt
    evidence.mkdir(parents=True, exist_ok=True)
    return evidence


def input_hashes():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (HERE / "launcher.py", HERE / "runner.ts")}


def parse_gates(evidence):
    ast_path = evidence / "python-ast.stdout"
    ast_err = evidence / "python-ast.stderr"
    parser_out = evidence / "typescript-parse.stdout"
    parser_err = evidence / "typescript-parse.stderr"
    manifest_path = evidence / "parse-inputs.json"
    paths = (ast_path, ast_err, parser_out, parser_err, manifest_path)
    hashes = input_hashes()
    if any(path.exists() for path in paths):
        if not all(path.exists() for path in paths):
            raise RuntimeError("immutable parse evidence is incomplete")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("inputs") != hashes or manifest.get("pythonAst") != 0 or manifest.get("typescriptParse") != 0:
            raise RuntimeError("immutable parse evidence does not match passing inputs")
        print("Python AST: PASS (matching immutable evidence reused)")
        print("own TypeScript parse: PASS (matching immutable evidence reused)")
        for name, digest in hashes.items():
            print(f"sha256 {name} {digest}")
        return True
    ast_result = subprocess.run(
        [sys.executable, "-c", "import ast,pathlib; ast.parse(pathlib.Path('launcher.py').read_text(), filename='launcher.py')"],
        cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False,
    )
    ast_path.write_bytes(ast_result.stdout)
    ast_err.write_bytes(ast_result.stderr)
    if ast_result.returncode:
        print("Python AST: FAIL; diagnostics retained")
        manifest_path.write_text(json.dumps({"inputs": hashes, "pythonAst": ast_result.returncode, "typescriptParse": None}) + "\n", encoding="utf-8")
        return False
    parser_result = subprocess.run(
        [str(BUN), "-e", 'new Bun.Transpiler({ loader: "ts" }).transformSync(await Bun.file("runner.ts").text())'],
        cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    parser_out.write_bytes(parser_result.stdout)
    parser_err.write_bytes(parser_result.stderr)
    manifest_path.write_text(json.dumps({"inputs": hashes, "pythonAst": 0, "typescriptParse": parser_result.returncode}) + "\n", encoding="utf-8")
    if parser_result.returncode:
        print("own TypeScript parse: FAIL; diagnostics retained without displaying compiler output")
        return False
    print("Python AST: PASS")
    print("own TypeScript parse: PASS")
    for name, digest in hashes.items():
        print(f"sha256 {name} {digest}")
    return True


def isolation_proof(evidence):
    proof_path = evidence / "isolation-proof.json"
    if proof_path.exists():
        raise RuntimeError("immutable isolation evidence already exists")
    names = {"user": "DR_HOST_NS_USER", "mnt": "DR_HOST_NS_MNT", "pid": "DR_HOST_NS_PID", "net": "DR_HOST_NS_NET"}
    proof = {"hostNamespaces": {}, "currentNamespaces": {}, "network": {}, "verdict": False}
    try:
        for namespace, variable in names.items():
            host = os.environ.get(variable, "")
            current = os.readlink(f"/proc/self/ns/{namespace}")
            if not re.fullmatch(rf"{namespace}:\[\d+\]", host) or not re.fullmatch(rf"{namespace}:\[\d+\]", current) or host == current:
                raise RuntimeError(f"namespace isolation failed: {namespace}")
            proof["hostNamespaces"][namespace] = host
            proof["currentNamespaces"][namespace] = current
        if os.readlink("/proc/1/ns/pid") != proof["currentNamespaces"]["pid"]:
            raise RuntimeError("proc is not mounted for the current PID namespace")
        commands = {
            "links": ["ip", "-j", "link", "show"],
            "addresses": ["ip", "-j", "address", "show"],
            "routes4": ["ip", "-j", "route", "show", "table", "all"],
            "routes6": ["ip", "-j", "-6", "route", "show", "table", "all"],
        }
        for key, command in commands.items():
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=3, check=True)
            proof["network"][key] = json.loads(result.stdout)
        links = proof["network"]["links"]
        if len(links) != 1 or links[0].get("ifname") != "lo" or "UP" not in links[0].get("flags", []):
            raise RuntimeError("network namespace contains a non-loopback or inactive interface")
        allowed4 = ipaddress.ip_network("127.0.0.0/8")
        allowed6 = ipaddress.ip_network("::1/128")
        addresses = proof["network"]["addresses"]
        if len(addresses) != 1 or addresses[0].get("ifname") != "lo":
            raise RuntimeError("network namespace address inventory is not loopback-only")
        for address in addresses[0].get("addr_info", []):
            parsed = ipaddress.ip_address(address["local"])
            if not (parsed in allowed4 or parsed in allowed6):
                raise RuntimeError("network namespace has a non-loopback address")
        for key in ("routes4", "routes6"):
            for route in proof["network"][key]:
                destination = route.get("dst")
                if route.get("dev") != "lo" or not destination or destination == "default":
                    raise RuntimeError("network namespace route is not loopback-only")
                network = ipaddress.ip_network(destination, strict=False)
                allowed = allowed4 if network.version == 4 else allowed6
                if not network.subnet_of(allowed):
                    raise RuntimeError("network namespace route escapes loopback")
        proof["verdict"] = True
    except Exception as error:
        proof["failureType"] = type(error).__name__
        proof["failure"] = str(error)
    proof_path.write_text(json.dumps(proof) + "\n", encoding="utf-8")
    if not proof["verdict"]:
        raise RuntimeError("private namespace and loopback readiness failed")
    return proof


def stop_group(process, deadline):
    if process.poll() is not None:
        return True
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=max(0.05, min(2, deadline - time.monotonic())))
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=max(0.05, min(5, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            return False
    except ProcessLookupError:
        process.wait(timeout=max(0.05, min(5, deadline - time.monotonic())))
    return process.poll() is not None


def run_target(evidence):
    started = time.monotonic()
    parent_deadline = started + PARENT_LIMIT
    work_deadline = parent_deadline - CLEANUP_RESERVE
    started_at_ms = time.time_ns() // 1_000_000
    root = None
    process = None
    stdout_path = evidence / "raw.stdout"
    stderr_path = evidence / "raw.stderr"
    case_path = evidence / "public-cases.jsonl"
    launcher_path = evidence / "launcher-cleanup.json"
    stdout_file = None
    stderr_file = None
    first_failure = None
    write_cleanup = not launcher_path.exists()
    cleanup = {"root": None, "rootRemoved": False, "processReaped": False, "status": "setup-failure", "cleanupFailure": None, "startedAtMs": started_at_ms}
    old_handlers = {signum: signal.signal(signum, interrupt_parent) for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM)}
    old_timer = signal.getitimer(signal.ITIMER_REAL)
    signal.setitimer(signal.ITIMER_REAL, max(0, work_deadline - time.monotonic()))
    try:
        if any(path.exists() for path in (stdout_path, stderr_path, case_path, launcher_path)):
            raise RuntimeError("immutable target evidence already exists")
        isolation_proof(evidence)
        root = Path(tempfile.mkdtemp(prefix="native-auth-resolution-"))
        cleanup["root"] = str(root)
        stdout_file = stdout_path.open("xb")
        stderr_file = stderr_path.open("xb")
        modules = root / "node_modules"
        (modules / "@opencode").mkdir(parents=True)
        os.symlink(BASE_AI, modules / "@opencode/ai", target_is_directory=True)
        os.symlink(BASE_EFFECT, modules / "effect", target_is_directory=True)
        shutil.copy2(HERE / "runner.ts", root / "runner.ts")
        for directory in ("tmp", "xdg/cache", "xdg/config", "xdg/data", "xdg/state", "opencode-test-home"):
            (root / directory).mkdir(parents=True, exist_ok=True)
        if time.monotonic() >= work_deadline:
            raise TimeoutError("target setup exceeded parent budget")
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
        deadline = min(time.monotonic() + TARGET_LIMIT, work_deadline)
        while process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.2)
        if process.poll() is None:
            first_failure = "target-timeout"
            cleanup["status"] = "target-timeout"
            cleanup["processReaped"] = stop_group(process, parent_deadline)
        else:
            cleanup["status"] = process.returncode
            cleanup["processReaped"] = True
            if process.returncode != 0:
                first_failure = {"stage": "target-exit", "code": process.returncode}
    except ParentSignal as error:
        stage = "parent-deadline" if error.signum == signal.SIGALRM else "parent-signal"
        first_failure = {"stage": stage, "signal": signal.Signals(error.signum).name}
        cleanup["status"] = stage
    except Exception as error:
        first_failure = {"stage": "setup", "type": type(error).__name__}
        cleanup["status"] = "setup-failure"
    finally:
        prior_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT, signal.SIGALRM})
        cleanup_started = time.monotonic()
        cleanup_deadline = min(parent_deadline, cleanup_started + CLEANUP_RESERVE)
        if process is not None and process.poll() is None:
            cleanup["processReaped"] = stop_group(process, cleanup_deadline)
        elif process is None:
            cleanup["processReaped"] = True
        if case_path.exists():
            records = []
            for line in case_path.read_text(encoding="utf-8").splitlines():
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    cleanup["cleanupFailure"] = {"stage": "public-case-log"}
                    break
            timed_out = first_failure == "target-timeout"
            failed = next((record for record in records if record.get("check") == "public-observation" and record.get("status") == "failed"), None)
            if timed_out or first_failure and first_failure.get("stage") == "parent-deadline":
                running = next((record for record in reversed(records) if record.get("check") == "public-observation" and record.get("status") == "running"), None)
                first_failure = {"stage": "target-timeout" if timed_out else "parent-deadline", "caseID": running.get("caseID") if running else None}
            elif failed:
                first_failure = {"stage": failed.get("stage", "public-case"), "caseID": failed.get("caseID"), "exitCode": process.returncode if process is not None else None}
            receiver_failure = next((record for record in records if record.get("check") in ("cleanup", "termination-cleanup") and record.get("cleanupFailure")), None)
            if receiver_failure:
                cleanup["cleanupFailure"] = {"stage": receiver_failure.get("check"), "caseID": receiver_failure.get("caseID")}
        if stdout_file is not None:
            stdout_file.close()
        if stderr_file is not None:
            stderr_file.close()
        try:
            if root is not None and root.exists():
                removal_budget = min(4, max(0.05, cleanup_deadline - time.monotonic() - 0.1))
                subprocess.run(["/usr/bin/rm", "-rf", str(root)], timeout=removal_budget, check=True)
        except (OSError, subprocess.SubprocessError) as error:
            cleanup["cleanupFailure"] = {"stage": "root-removal", "type": type(error).__name__}
        cleanup["rootRemoved"] = root is None or not root.exists()
        cleanup["elapsedSeconds"] = time.monotonic() - started
        cleanup["finishedAtMs"] = time.time_ns() // 1_000_000
        cleanup["withinParentLimit"] = cleanup["elapsedSeconds"] <= PARENT_LIMIT
        if not cleanup["processReaped"] or not cleanup["rootRemoved"] or not cleanup["withinParentLimit"]:
            cleanup["cleanupFailure"] = cleanup["cleanupFailure"] or "target-parent-cleanup"
        cleanup["firstFailure"] = first_failure
        if write_cleanup:
            launcher_path.write_text(json.dumps(cleanup) + "\n", encoding="utf-8")
        signal.setitimer(signal.ITIMER_REAL, old_timer[0], old_timer[1])
        for signum, handler in old_handlers.items():
            signal.signal(signum, handler)
        signal.pthread_sigmask(signal.SIG_SETMASK, prior_mask)
    print(json.dumps(cleanup))
    if case_path.exists():
        for line in case_path.read_text(encoding="utf-8").splitlines():
            print(line)
    print(f"case outcomes retained: {case_path if case_path.exists() else 'none'}")
    print(f"raw stdout retained: {stdout_path if stdout_path.exists() else 'none'}")
    print(f"raw stderr retained: {stderr_path if stderr_path.exists() else 'none'}")
    if cleanup["cleanupFailure"] is not None:
        return 1
    return cleanup["status"] if isinstance(cleanup["status"], int) else 124 if cleanup["status"] == "target-timeout" else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("--check", "--run") or not re.fullmatch(r"--attempt\d+", sys.argv[2]):
        print("usage: python3 launcher.py --check|--run --attemptN")
        raise SystemExit(2)
    attempt = sys.argv[2][2:]
    try:
        evidence = prepare_evidence(attempt)
        if not parse_gates(evidence):
            raise SystemExit(1)
        if sys.argv[1] == "--check":
            raise SystemExit(0)
        raise SystemExit(run_target(evidence))
    except SystemExit:
        raise
    except Exception as error:
        print(f"readiness/operation setup failed: {type(error).__name__}")
        raise SystemExit(1)
