#!/usr/bin/env python3
"""Task-specific readiness and isolated public-operation launcher."""

import argparse
import ast
import base64
import hashlib
import ipaddress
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
IDS = (
    "ROOT_FILE_OK", "CHAT_FILE_OK", "MESSAGES_FILE_OK", "RESPONSES_FILE_OK",
    "ROOT_FILE_MISSING", "CHAT_FILE_MISSING", "MESSAGES_FILE_MISSING", "RESPONSES_FILE_MISSING",
    "ROOT_FILE_EMPTY", "ROOT_FILE_REJECT", "ROOT_FILE_MALFORMED", "ROOT_FILE_TYPE",
    "ROOT_METADATA_OK", "ROOT_METADATA_EMPTY", "ROOT_METADATA_MISSING", "ROOT_CUSTOM",
)
NAMESPACES = ("USER", "MNT", "PID", "NET")
OWN_INPUTS = ("launcher.py", "runner.ts", "package.json", "tsconfig.json")
TSGO = "/home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js"
ACTIVE_CHILD = None
PARENT_HARD_LIMIT_SECONDS = 205
READINESS_STAGES = ("python-parse", "typescript-parse", "import-links")


class GateFailure(Exception):
    def __init__(self, stage, detail, case=None):
        super().__init__(detail)
        self.stage = stage
        self.detail = detail
        self.case = case


class ParentInterrupted(Exception):
    def __init__(self, signum):
        self.signum = signum


class ParentDeadline(Exception):
    pass


def signal_handler(signum, _frame):
    raise ParentInterrupted(signum)


def deadline_handler(_signum, _frame):
    raise ParentDeadline()


def input_hashes():
    return {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in OWN_INPUTS}


def readiness_hashes():
    return {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in ("runner.ts", "launcher.py")}


def save_stage(stage_dir, stage, hashes, stdout, stderr, exit_code, timeout_category=None):
    for name, content in (("stdout", stdout), ("stderr", stderr)):
        with (stage_dir / f"{name}.bin").open("xb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
    manifest = {
        "stage": stage,
        "verdict": "PASS" if exit_code == 0 and timeout_category is None else "FAIL",
        "exitCode": exit_code,
        "timeoutCategory": timeout_category,
        "inputSha256": hashes,
    }
    with (stage_dir / "stage.json").open("x", encoding="utf-8") as output:
        output.write(json.dumps(manifest, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())
    return manifest


def process_stage(command_args, cwd, timeout):
    try:
        result = subprocess.run(command_args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False)
        return result.stdout, result.stderr, result.returncode, None
    except subprocess.TimeoutExpired as failure:
        stdout = failure.stdout or b""
        stderr = failure.stderr or b""
        if isinstance(stdout, str):
            stdout = stdout.encode()
        if isinstance(stderr, str):
            stderr = stderr.encode()
        return stdout, stderr, None, f"{timeout}s"
    except OSError as failure:
        return b"", str(failure).encode(), None, "launch-error"


def attempt_args(parser):
    for number in range(1, 15):
        parser.add_argument(f"--attempt{number}", action="store_true")


def selected_attempt(args):
    selected = [number for number in range(1, 15) if getattr(args, f"attempt{number}")]
    if len(selected) != 1:
        raise GateFailure("arguments", "specify exactly one attempt flag")
    return selected[0]


def bun_path():
    found = shutil.which("bun", path="/home/btnt51/.bun/bin:" + os.environ.get("PATH", ""))
    if not found:
        raise GateFailure("setup", "required Bun executable unavailable")
    return found


def check_input(attempt, bun):
    results = HERE / "results"
    results.mkdir(exist_ok=True)
    attempt_dir = results / f"attempt{attempt}"
    try:
        attempt_dir.mkdir()
    except FileExistsError:
        raise GateFailure("manifest", "attempt readiness evidence already exists; refusing overwrite") from None
    hashes = readiness_hashes()

    python_stage = attempt_dir / "python-parse"
    python_stage.mkdir()
    try:
        ast.parse((HERE / "launcher.py").read_text(), filename="launcher.py")
        python_result = (b"", b"", 0, None)
    except (OSError, SyntaxError) as failure:
        python_result = (b"", str(failure).encode(), 1, None)
    python_manifest = save_stage(python_stage, "python-parse", hashes, *python_result)
    if python_manifest["verdict"] != "PASS":
        raise GateFailure("python-parse", "launcher Python syntax failed")

    ts_stage = attempt_dir / "typescript-parse"
    ts_stage.mkdir()
    parser = process_stage(
        [bun, "-e", 'new Bun.Transpiler({loader:"ts"}).transformSync(await Bun.file("runner.ts").text())'],
        HERE,
        20,
    )
    ts_manifest = save_stage(ts_stage, "typescript-parse", hashes, *parser)
    if ts_manifest["verdict"] != "PASS":
        raise GateFailure("typescript-parse", "runner TypeScript parser failed")

    links_stage = attempt_dir / "import-links"
    links_stage.mkdir()
    links = {
        HERE / "node_modules/@opencode/ai": "/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai",
        HERE / "node_modules/effect": "/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/effect",
        HERE / "node_modules/@types/bun": "/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai/node_modules/@types/bun",
    }
    link_records = []
    link_errors = []
    for path, target in links.items():
        try:
            match = path.is_symlink() and os.readlink(path) == target and path.resolve(strict=True) == Path(target).resolve(strict=True)
            link_records.append({"path": str(path), "isSymlink": path.is_symlink(), "matches": match})
            if not match:
                link_errors.append(path.name)
        except OSError:
            link_records.append({"path": str(path), "isSymlink": False, "matches": False})
            link_errors.append(path.name)
    link_stdout = json.dumps(link_records, sort_keys=True).encode()
    link_stderr = ",".join(link_errors).encode()
    links_manifest = save_stage(links_stage, "import-links", hashes, link_stdout, link_stderr, 1 if link_errors else 0)
    if links_manifest["verdict"] != "PASS":
        raise GateFailure("import-links", "required import-only links failed validation")

    payload = {"status": "PASS", "complete": True, "attempt": attempt, "inputSha256": hashes, "stages": list(READINESS_STAGES)}
    manifest = attempt_dir / "readiness.json"
    with manifest.open("x", encoding="utf-8") as output:
        output.write(json.dumps(payload, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())
    manifest.chmod(0o444)
    return manifest


def matching_manifest(attempt):
    attempt_dir = HERE / "results" / f"attempt{attempt}"
    manifest = attempt_dir / "readiness.json"
    try:
        value = json.loads(manifest.read_text())
    except (OSError, json.JSONDecodeError):
        raise GateFailure("manifest", "matching passing readiness manifest unavailable") from None
    if value.get("status") != "PASS" or value.get("complete") is not True or value.get("attempt") != attempt or value.get("inputSha256") != readiness_hashes() or value.get("stages") != list(READINESS_STAGES):
        raise GateFailure("manifest", "readiness manifest does not match exact current inputs")
    for stage in READINESS_STAGES:
        stage_dir = attempt_dir / stage
        try:
            stage_value = json.loads((stage_dir / "stage.json").read_text())
            (stage_dir / "stdout.bin").stat()
            (stage_dir / "stderr.bin").stat()
        except (OSError, json.JSONDecodeError):
            raise GateFailure("manifest", "readiness stage evidence is incomplete") from None
        if stage_value.get("verdict") != "PASS" or stage_value.get("inputSha256") != readiness_hashes():
            raise GateFailure("manifest", "readiness stage evidence is not a matching pass")
    return manifest


def namespace_proof(evidence_path):
    pairs = {}

    def fail(detail, record):
        append_evidence(evidence_path, {"event": "namespace-proof", "verdict": "FAIL", "namespacePairs": pairs, "offendingRecord": record})
        raise GateFailure("namespace", detail)

    for name in NAMESPACES:
        key = f"DR_HOST_NS_{name}"
        original = os.environ.get(key, "")
        try:
            current_id = os.readlink(f"/proc/self/ns/{name.lower()}")
        except OSError:
            pairs[name.lower()] = {"original": original, "current": None}
            fail(f"cannot read current {name} namespace ID", {"namespace": name, "original": original, "current": None})
        pairs[name.lower()] = {"original": original, "current": current_id}
        if not original.startswith(name.lower() + ":[") or not original.endswith("]"):
            fail(f"missing or malformed original {name} namespace ID", pairs[name.lower()])
        if current_id == original:
            fail(f"{name} namespace is not isolated", pairs[name.lower()])
    try:
        current_pid_ns = pairs["pid"]["current"]
        proc_pid1_ns = os.readlink("/proc/1/ns/pid")
    except OSError:
        fail("proc does not expose the current PID namespace", {"procPid1": None, "currentPidNamespace": pairs.get("pid")})
    if proc_pid1_ns != current_pid_ns:
        fail("proc view does not reflect the current PID namespace", {"procPid1": proc_pid1_ns, "currentPidNamespace": current_pid_ns})
    pairs["procPid1"] = proc_pid1_ns
    append_evidence(evidence_path, {"event": "namespace-proof", "verdict": "PASS", "namespacePairs": pairs})
    return pairs


def network_proof(evidence_path):
    commands = {
        "links": ["ip", "-j", "link", "show"],
        "addresses": ["ip", "-j", "address", "show"],
        "routes4": ["ip", "-j", "-4", "route", "show", "table", "all"],
        "routes6": ["ip", "-j", "-6", "route", "show", "table", "all"],
    }
    snapshots = {}
    for name, argv in commands.items():
        try:
            result = subprocess.run(argv, check=False, capture_output=True, timeout=5)
            snapshots[name] = {
                "argv": argv,
                "stdout": result.stdout.decode("utf-8", errors="replace"),
                "stderr": result.stderr.decode("utf-8", errors="replace"),
                "stdoutBase64": base64.b64encode(result.stdout).decode("ascii"),
                "stderrBase64": base64.b64encode(result.stderr).decode("ascii"),
                "stdoutSha256": hashlib.sha256(result.stdout).hexdigest(),
                "exitCode": result.returncode,
                "timeoutCategory": None,
            }
        except subprocess.TimeoutExpired as failure:
            stdout = failure.stdout or b""
            stderr = failure.stderr or b""
            if isinstance(stdout, str):
                stdout = stdout.encode()
            if isinstance(stderr, str):
                stderr = stderr.encode()
            snapshots[name] = {"argv": argv, "stdout": stdout.decode("utf-8", errors="replace"), "stderr": stderr.decode("utf-8", errors="replace"), "stdoutBase64": base64.b64encode(stdout).decode("ascii"), "stderrBase64": base64.b64encode(stderr).decode("ascii"), "stdoutSha256": hashlib.sha256(stdout).hexdigest(), "exitCode": None, "timeoutCategory": "5s"}
        except OSError as failure:
            stderr = str(failure).encode()
            snapshots[name] = {"argv": argv, "stdout": "", "stderr": str(failure), "stdoutBase64": "", "stderrBase64": base64.b64encode(stderr).decode("ascii"), "stdoutSha256": hashlib.sha256(b"").hexdigest(), "exitCode": None, "timeoutCategory": "launch-error"}
    append_evidence(evidence_path, {"event": "network-raw", "commands": snapshots})

    parsed = {}
    for name, snapshot in snapshots.items():
        if snapshot["exitCode"] != 0 or snapshot["timeoutCategory"] is not None:
            append_evidence(evidence_path, {"event": "network-verdict", "stage": f"{name}-command", "verdict": "FAIL", "parsed": parsed, "offendingRecord": snapshot})
            raise GateFailure("network", f"{name} command failed")
        try:
            parsed[name] = json.loads(snapshot["stdout"])
        except json.JSONDecodeError:
            append_evidence(evidence_path, {"event": "network-verdict", "stage": f"{name}-json", "verdict": "FAIL", "parsed": parsed, "offendingRecord": {"command": name, "stdout": snapshot["stdout"]}})
            raise GateFailure("network", f"{name} JSON could not be parsed") from None

    def fail(stage, detail, record):
        append_evidence(evidence_path, {"event": "network-verdict", "stage": stage, "verdict": "FAIL", "parsed": parsed, "offendingRecord": record})
        raise GateFailure("network", detail)

    links = parsed["links"]
    addresses = parsed["addresses"]
    routes4 = parsed["routes4"]
    routes6 = parsed["routes6"]
    if not isinstance(links, list):
        fail("links-shape", "link output is not a JSON list", {"actual": links})
    if any(not isinstance(item, dict) for item in links):
        fail("link-record", "link record has an invalid shape", links)
    if [item.get("ifname") for item in links] != ["lo"]:
        fail("links", "network namespace has non-loopback interfaces", {"expected": ["lo"], "actual": links})
    if "UP" not in links[0].get("flags", []):
        fail("loopback-state", "loopback interface is not up", links[0])
    allowed4 = ipaddress.ip_network("127.0.0.0/8")
    allowed6 = ipaddress.ip_network("::1/128")
    for name, records in (("addresses", addresses), ("routes4", routes4), ("routes6", routes6)):
        if not isinstance(records, list):
            fail(f"{name}-shape", f"{name} output is not a JSON list", {"actual": records})
    for interface in addresses:
        if not isinstance(interface, dict):
            fail("address-record", "address record has an invalid shape", interface)
        if interface.get("ifname") != "lo":
            fail("address-interface", "address inventory contains a non-loopback interface", interface)
        for info in interface.get("addr_info", []):
            if not isinstance(info, dict):
                fail("address-record", "address detail has an invalid shape", info)
            try:
                address = ipaddress.ip_address(info.get("local", ""))
            except ValueError:
                fail("address-parse", "address value could not be parsed", info)
            if not (address.version == 4 and address in allowed4 or address.version == 6 and address in allowed6):
                fail("address-range", "non-loopback address is configured", info)
    for routes, version, allowed in ((routes4, 4, allowed4), (routes6, 6, allowed6)):
        for route in routes:
            if not isinstance(route, dict):
                fail("route-record", "route record has an invalid shape", route)
            destination = route.get("dst", "default")
            if destination == "default" or route.get("dev") != "lo":
                fail("route-interface-or-default", "default or non-loopback route is present", route)
            try:
                network = ipaddress.ip_network(destination, strict=False)
            except ValueError:
                fail("route-parse", "route destination could not be parsed", route)
            if network.version != version or not network.subnet_of(allowed):
                fail("route-range", "route destination is outside loopback ranges", route)
    proof = {"links": links, "addresses": addresses, "routes4": routes4, "routes6": routes6}
    append_evidence(evidence_path, {"event": "network-verdict", "stage": "network", "verdict": "PASS", "parsed": proof})
    return proof


def safe_environment(case_root):
    return {
        "PATH": "/home/btnt51/.bun/bin:" + os.environ.get("PATH", ""),
        "TMPDIR": str(case_root),
    }


def append_evidence(path, record):
    with path.open("a", encoding="utf-8") as output:
        output.write(json.dumps(record, sort_keys=True) + "\n")
        output.flush()
        os.fsync(output.fileno())


def stop_group(child):
    if child is None or child.poll() is not None:
        return True
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            return False
    return True


def remove_owned_root(root, attempt=None):
    expected_prefix = f"vertex-adc-attempt{attempt}-" if attempt is not None else "vertex-adc-attempt"
    temp_root = Path(tempfile.gettempdir()).resolve()
    if not root.resolve(strict=False).is_relative_to(temp_root) or not root.name.startswith(expected_prefix):
        return {"stage": "cleanup", "detail": "owned root path did not match its task scope"}
    remover = None
    try:
        remover = subprocess.Popen(["rm", "-rf", "--", str(root)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        remover.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        if remover is not None and remover.poll() is None:
            try:
                os.killpg(remover.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                remover.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        return {"stage": "cleanup", "detail": "owned root removal failed or exceeded its bound"}
    if remover.returncode or root.exists():
        return {"stage": "cleanup", "detail": "owned root remains after bounded removal"}
    return None


def finalize_root_cleanup(root, prior_failure, evidence_path):
    root_failure = remove_owned_root(root) if root is not None and root.exists() else None
    root_removed = root is None or not root.exists()
    cleanup_failure = prior_failure if prior_failure is not None else root_failure
    result = {"rootRemoved": root_removed, "cleanupFailure": cleanup_failure, "rootFailure": root_failure}
    append_evidence(evidence_path, {"event": "root-cleanup", "result": result})
    return result


def safe_child_env(case_root):
    env = safe_environment(case_root)
    return env


def run_cases(attempt, evidence_path, begun):
    global ACTIVE_CHILD
    bun = bun_path()
    evidence = {"namespaces": namespace_proof(evidence_path), "network": network_proof(evidence_path), "bun": bun}
    append_evidence(evidence_path, {"event": "setup", "proof": evidence})
    root = None
    cases = []
    first_failure = None
    cleanup_failure = None
    total_deadline = begun + 180
    try:
        root = Path(tempfile.mkdtemp(prefix=f"vertex-adc-attempt{attempt}-"))
        for case_id in IDS:
            case_root = root / case_id
            case_root.mkdir()
            remaining = total_deadline - time.monotonic()
            if remaining <= 0:
                first_failure = {"stage": "deadline", "case": case_id, "detail": "target total deadline exceeded"}
                break
            ACTIVE_CHILD = subprocess.Popen(
                [bun, str(HERE / "runner.ts"), case_id, str(case_root)],
                cwd=HERE,
                env=safe_child_env(case_root),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            timed_out_stage = None
            child_deadline = min(total_deadline, time.monotonic() + 20)
            scope_deadline_epoch_ms = None
            scope_marker = case_root / "scope-start.json"
            while ACTIVE_CHILD.poll() is None:
                if scope_deadline_epoch_ms is None and scope_marker.exists():
                    try:
                        scope_deadline_epoch_ms = json.loads(scope_marker.read_text()).get("startedAtEpochMs", 0) + 10000
                    except (OSError, json.JSONDecodeError):
                        scope_deadline_epoch_ms = 0
                if scope_deadline_epoch_ms and time.time() * 1000 >= scope_deadline_epoch_ms:
                    timed_out_stage = "scope-close-deadline"
                    if not stop_group(ACTIVE_CHILD):
                        cleanup_failure = cleanup_failure or {"stage": "child-reap", "case": case_id, "detail": "child process group did not reap within its bound"}
                    break
                if time.monotonic() >= child_deadline:
                    timed_out_stage = "child-deadline"
                    if not stop_group(ACTIVE_CHILD):
                        cleanup_failure = cleanup_failure or {"stage": "child-reap", "case": case_id, "detail": "child process group did not reap within its bound"}
                    break
                time.sleep(0.05)
            if ACTIVE_CHILD.poll() is None and timed_out_stage is None:
                timed_out_stage = "child-exit"
                if not stop_group(ACTIVE_CHILD):
                    cleanup_failure = {"stage": "child-reap", "case": case_id, "detail": "child process group did not reap within its bound"}
            child_status = ACTIVE_CHILD.returncode
            if ACTIVE_CHILD.poll() is not None:
                ACTIVE_CHILD.wait(timeout=0.1)
                ACTIVE_CHILD = None
            try:
                raw = (case_root / "result.json").read_bytes()
                result = json.loads(raw)
            except (OSError, json.JSONDecodeError):
                result = None
                raw = b""
            try:
                cleanup = json.loads((case_root / "receiver-cleanup.json").read_text())
            except (OSError, json.JSONDecodeError):
                cleanup = {}
            record = {
                "case": case_id,
                "expected": result.get("expected") if result else None,
                "actual": result.get("actual") if result else None,
                "requests": result.get("requests") if result else None,
                "expectedRequests": result.get("expectedRequests") if result else None,
                "requestFailure": result.get("requestFailure") if result else None,
                "captureCount": len(result.get("requests", [])) if result else None,
                "scopeMs": result.get("scopeMs") if result else None,
                "receiverCleanup": cleanup,
                "evidenceSha256": hashlib.sha256(raw).hexdigest() if raw else None,
            }
            cases.append(record)
            append_evidence(evidence_path, {"event": "case", **record})
            if timed_out_stage:
                first_failure = {"stage": timed_out_stage, "case": case_id, "detail": "case deadline exceeded"}
            if not cleanup.get("stopped") or not cleanup.get("tcpRefused") or cleanup.get("tcpCode") != "ECONNREFUSED":
                cleanup_failure = cleanup_failure or {"stage": "receiver-cleanup", "case": case_id, "detail": "receiver stop or TCP refusal not verified"}
            if first_failure is None and result is None:
                first_failure = {"stage": "evidence", "case": case_id, "detail": "public case evidence unavailable"}
            elif first_failure is None and (result.get("id") != case_id or result.get("scopeMs", 999999) > 10000):
                first_failure = {"stage": "scope", "case": case_id, "detail": "scope-close timing or case identity assertion failed"}
            elif first_failure is None and (result.get("scopeCloseStartedAt", 0) <= 0 or result.get("scopeCloseEndedAt", 0) < result.get("scopeCloseStartedAt", 0) or result.get("tcpProbeStartedAt", 0) < result.get("receiverStopEndedAt", 0) or result.get("tcpProbeEndedAt", 0) < result.get("tcpProbeStartedAt", 0)):
                first_failure = {"stage": "timing", "case": case_id, "detail": "scope or receiver cleanup timestamps are invalid"}
            elif first_failure is None and (child_status or result.get("requestFailure") or len(result.get("requests", [])) != result.get("expectedRequests") or result.get("actual") != result.get("expected")):
                first_failure = {"stage": "case", "case": case_id, "detail": "public projection or request assertion failed"}
            if first_failure or cleanup_failure:
                break
        if first_failure is None and cleanup_failure is None and (len(cases) != len(IDS) or sum(case["captureCount"] or 0 for case in cases) != 9):
            first_failure = {"stage": "coverage", "detail": "completed cases or aggregate capture count did not match the public operation"}
        append_evidence(evidence_path, {"event": "firstFailure", "value": first_failure})
    except OSError:
        first_failure = first_failure or {"stage": "setup", "detail": "owned case setup or evidence operation failed"}
        try:
            append_evidence(evidence_path, {"event": "firstFailure", "value": first_failure})
        except OSError:
            pass
    except ParentInterrupted as interruption:
        first_failure = {"stage": "parent-signal", "detail": f"parent received signal {interruption.signum}"}
        append_evidence(evidence_path, {"event": "firstFailure", "value": first_failure})
    finally:
        if ACTIVE_CHILD is not None:
            if not stop_group(ACTIVE_CHILD):
                cleanup_failure = cleanup_failure or {"stage": "child-reap", "detail": "owned child process group did not reap within its bound"}
            ACTIVE_CHILD = None
        if root is not None:
            cleanup = finalize_root_cleanup(root, cleanup_failure, evidence_path)
            cleanup_failure = cleanup["cleanupFailure"]
            try:
                append_evidence(evidence_path, {"event": "cleanup", **cleanup})
            except OSError:
                cleanup_failure = cleanup_failure or {"stage": "cleanup", "detail": "cleanup evidence could not be persisted"}
    elapsed = time.monotonic() - begun
    if elapsed > PARENT_HARD_LIMIT_SECONDS and cleanup_failure is None:
        cleanup_failure = {"stage": "deadline", "detail": "parent total including cleanup exceeded 210 seconds"}
    return {"cases": cases, "firstFailure": first_failure, "cleanupFailure": cleanup_failure, "evidence": evidence, "elapsedSeconds": round(elapsed, 3), "ownedRootRemoved": root is None or not root.exists()}


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", action="store_true")
    attempt_args(parser)
    args = parser.parse_args()
    begun = time.monotonic()
    try:
        attempt = selected_attempt(args)
        if args.check:
            bun = bun_path()
            manifest = check_input(attempt, bun)
            print(json.dumps({"mode": "check", "attempt": attempt, "manifest": str(manifest), "manifestStatus": "PASS"}, sort_keys=True))
            return 0
        matching_manifest(attempt)
        evidence_path = Path(tempfile.gettempdir()) / f"vertex-adc-resolution-attempt{attempt}-evidence.jsonl"
        with evidence_path.open("x", encoding="utf-8"):
            pass
    except GateFailure as failure:
        print(json.dumps({"mode": "run" if args.run else "check", "firstFailure": {"stage": failure.stage, "detail": failure.detail}}, sort_keys=True))
        return 1
    except OSError:
        print(json.dumps({"mode": "run" if args.run else "check", "firstFailure": {"stage": "evidence", "detail": "immutable evidence path unavailable"}}, sort_keys=True))
        return 1
    if args.run:
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)
        try:
            result = run_cases(attempt, evidence_path, begun)
        except GateFailure as failure:
            append_evidence(evidence_path, {"event": "firstFailure", "value": {"stage": failure.stage, "case": failure.case, "detail": failure.detail}})
            result = {"firstFailure": {"stage": failure.stage, "case": failure.case, "detail": failure.detail}, "cleanupFailure": None, "cases": [], "ownedRootRemoved": True}
        except ParentInterrupted as interruption:
            failure = {"stage": "parent-signal", "detail": f"parent received signal {interruption.signum}"}
            append_evidence(evidence_path, {"event": "firstFailure", "value": failure})
            result = {"firstFailure": failure, "cleanupFailure": None, "cases": [], "ownedRootRemoved": True}
        raw_evidence = evidence_path.read_bytes()
        result["evidencePath"] = str(evidence_path)
        result["evidenceSha256"] = hashlib.sha256(raw_evidence).hexdigest()
        print(json.dumps({"mode": "run", "attempt": attempt, **result}, sort_keys=True))
        return 1 if result.get("firstFailure") or result.get("cleanupFailure") else 0
    return 0


if __name__ == "__main__":
    is_run = "--run" in sys.argv
    if is_run:
        signal.signal(signal.SIGALRM, deadline_handler)
        signal.setitimer(signal.ITIMER_REAL, PARENT_HARD_LIMIT_SECONDS)
    try:
        sys.exit(main())
    except ParentDeadline:
        print(json.dumps({"mode": "run", "firstFailure": {"stage": "parent-deadline", "detail": "parent hard deadline reached"}, "cleanupFailure": {"stage": "cleanup", "detail": "hard deadline interrupted completion; cleanup status requires review"}}, sort_keys=True))
        sys.exit(1)
    finally:
        if is_run:
            signal.setitimer(signal.ITIMER_REAL, 0)
