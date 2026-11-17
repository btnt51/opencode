import ast
import hashlib
import json
import ipaddress
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path


OWN = Path(__file__).resolve().parent
REPO = Path("/home/btnt51/ai/opencode")
BUN = Path("/home/btnt51/.bun/bin/bun")
EVIDENCE_BASE = Path("/tmp/opencode-iam-resolution-evidence")
ATTEMPT_ID = "attempt5"
CASE_IDS = (
    "BD_STATIC", "BD_STATIC_SESSION", "BD_ENV", "BD_PROFILE", "BD_ECS", "BD_EMPTY", "BD_INVALID_ECS",
    "MR_STATIC", "MR_STATIC_SESSION", "MR_ENV", "MR_PROFILE", "MR_ECS", "MR_EMPTY", "MR_INVALID_ECS",
    "MC_STATIC", "MC_ECS",
)
EXPECTED = {
    "BD_STATIC": ("SIGNED", "IAM_STATIC", None, "bedrock", 0),
    "BD_STATIC_SESSION": ("SIGNED", "IAM_STATIC", "IAM_STATIC_SESSION", "bedrock", 0),
    "BD_ENV": ("SIGNED", "IAM_ENV", "IAM_ENV_SESSION", "bedrock", 0),
    "BD_PROFILE": ("SIGNED", "IAM_PROFILE", "IAM_PROFILE_SESSION", "bedrock", 0),
    "BD_ECS": ("SIGNED", "IAM_CONTAINER", "IAM_CONTAINER_SESSION", "bedrock", 1),
    "BD_EMPTY": ("AUTH_FAILURE", None, None, None, 0),
    "BD_INVALID_ECS": ("AUTH_FAILURE", None, None, None, 5),
    "MR_STATIC": ("SIGNED", "IAM_STATIC", None, "bedrock-mantle", 0),
    "MR_STATIC_SESSION": ("SIGNED", "IAM_STATIC", "IAM_STATIC_SESSION", "bedrock-mantle", 0),
    "MR_ENV": ("SIGNED", "IAM_ENV", "IAM_ENV_SESSION", "bedrock-mantle", 0),
    "MR_PROFILE": ("SIGNED", "IAM_PROFILE", "IAM_PROFILE_SESSION", "bedrock-mantle", 0),
    "MR_ECS": ("SIGNED", "IAM_CONTAINER", "IAM_CONTAINER_SESSION", "bedrock-mantle", 1),
    "MR_EMPTY": ("AUTH_FAILURE", None, None, None, 0),
    "MR_INVALID_ECS": ("AUTH_FAILURE", None, None, None, 5),
    "MC_STATIC": ("SIGNED", "IAM_STATIC", None, "bedrock-mantle", 0),
    "MC_ECS": ("SIGNED", "IAM_CONTAINER", "IAM_CONTAINER_SESSION", "bedrock-mantle", 1),
}
received_signal = None


def record_signal(signum, _frame):
    global received_signal
    received_signal = signum


def finalize_root_cleanup(root, prior_failure, evidence_path, *, deadline):
    root_failure = None
    remover_reaped = True
    root_path = Path(root) if root is not None else None
    if root_path is not None and root_path.exists():
        remaining = max(0, deadline - time.monotonic() - 2)
        try:
            remover = subprocess.Popen(["/usr/bin/rm", "-rf", "--", str(root_path)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       start_new_session=True)
            try:
                remover.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                root_failure = {"stage": "root-remover-timeout"}
                try:
                    os.killpg(remover.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    remover.wait(timeout=min(1, max(0, deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(remover.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        remover.wait(timeout=min(1, max(0, deadline - time.monotonic())))
                    except subprocess.TimeoutExpired:
                        remover_reaped = False
            if remover.returncode not in (None, 0):
                root_failure = root_failure or {"stage": "root-remover-exit", "exitCode": remover.returncode}
        except Exception as error:
            root_failure = {"stage": "root-remover", "detail": type(error).__name__}
    root_removed = root_path is None or not root_path.exists()
    if not root_removed:
        root_failure = root_failure or {"stage": "root-remains"}
    if not remover_reaped:
        root_failure = root_failure or {"stage": "root-remover-unreaped"}
    result = {
        "rootRemoved": root_removed,
        "cleanupFailure": prior_failure if prior_failure is not None else root_failure,
        "rootFailure": root_failure,
        "rootRemoverReaped": remover_reaped,
    }
    Path(evidence_path).write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
    return result


def main():
    signal.signal(signal.SIGTERM, record_signal)
    signal.signal(signal.SIGINT, record_signal)
    if len(sys.argv) < 2:
        return fail("missing operation")
    if sys.argv[1] == "--check":
        if len(sys.argv) < 3 or sys.argv[2] != "--attempt5":
            return fail("attempt must be --attempt5")
        return readiness_check()
    if sys.argv[1] == "--run":
        return run_all(sys.argv[2] if len(sys.argv) > 2 else None)
    return fail("unknown operation")


def readiness_check():
    transcript = {"python": {}, "typescript": {}}
    inputs = input_hashes()
    readiness_dir = EVIDENCE_BASE / ATTEMPT_ID / "readiness"
    try:
        readiness_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        return fail("readiness evidence already exists")
    py_files = (OWN / "launcher.py", OWN / "test_cleanup.py")
    try:
        for path in py_files:
            ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        transcript["python"] = {"exitCode": 0, "stdout": "AST parse passed", "stderr": ""}
    except SyntaxError as error:
        transcript["python"] = {"exitCode": 1, "stdout": "", "stderr": f"syntax error at line {error.lineno}"}
    command = [str(BUN), "-e", 'new Bun.Transpiler({loader:"ts"}).transformSync(await Bun.file("runner.ts").text())']
    result = subprocess.run(command, cwd=OWN, text=True, capture_output=True, timeout=20, check=False)
    transcript["typescript"] = {"exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    transcript["attemptID"] = ATTEMPT_ID
    transcript["inputHashes"] = inputs
    transcript["passed"] = transcript["python"].get("exitCode") == 0 and transcript["typescript"].get("exitCode") == 0
    save_immutable(transcript, "receipt.json", readiness_dir)
    print(json.dumps({"readiness": transcript}, sort_keys=True))
    return result.returncode or transcript["python"]["exitCode"]


def run_all(attempt):
    if attempt != "--attempt5":
        return fail("attempt must be --attempt5")
    parent_started = time.monotonic()
    native_deadline = parent_started + 180
    parent_deadline = parent_started + 210
    attempt_dir = EVIDENCE_BASE / ATTEMPT_ID
    readiness_path = attempt_dir / "readiness" / "receipt.json"
    current_inputs = input_hashes()
    try:
        readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fail("matching readiness receipt missing")
    if readiness.get("attemptID") != ATTEMPT_ID or readiness.get("passed") is not True or readiness.get("inputHashes") != current_inputs:
        return fail("matching readiness receipt required")
    evidence = attempt_dir / "runtime"
    try:
        evidence.mkdir(parents=False, exist_ok=False)
    except FileExistsError:
        return fail("runtime evidence already exists")
    save_immutable({"attemptID": ATTEMPT_ID, "inputHashes": current_inputs}, "claim.json", evidence)
    try:
        isolation = check_isolation()
        save_immutable(isolation, "isolation.json", evidence)
        isolation_failure = validate_isolation(isolation)
        if isolation_failure:
            save_immutable({"attemptID": ATTEMPT_ID, "inputHashes": current_inputs, "completed": 0, "failure": isolation_failure}, "receipt.json", evidence)
            print(json.dumps({"completed": 0, "failure": isolation_failure}, sort_keys=True))
            return 1
    except Exception as error:
        isolation = {"failure": {"stage": "isolation-setup", "detail": type(error).__name__}}
        save_immutable(isolation, "isolation.json", evidence)
        save_immutable({"attemptID": ATTEMPT_ID, "inputHashes": current_inputs, "completed": 0, "failure": isolation["failure"]}, "receipt.json", evidence)
        print(json.dumps(isolation, sort_keys=True))
        return 1
    failure = None
    child_records = []
    for case_id in CASE_IDS:
        if received_signal is not None:
            failure = {"stage": "parent-signal", "signal": received_signal}
            break
        if time.monotonic() >= native_deadline:
            failure = {"stage": "native-deadline", "caseID": case_id}
            break
        case_result = run_case(case_id, evidence, native_deadline, parent_deadline)
        child_records.append(case_result)
        save_immutable(case_result, f"case-{case_id}.json", evidence)
        if case_result.get("operationFailure") or case_result.get("cleanupFailure"):
            failure = case_result.get("operationFailure") or case_result.get("cleanupFailure")
            break
        failure = validate_case(case_id, case_result)
        if failure:
            break
    elapsed_ms = int((time.monotonic() - parent_started) * 1000)
    if elapsed_ms > 210000 and failure is None:
        failure = {"stage": "parent-deadline"}
    summary = {
        "attemptID": ATTEMPT_ID,
        "inputHashes": current_inputs,
        "cases": child_records,
        "completed": len(child_records),
        "credentialRequests": sum(case.get("child", {}).get("receiver", {}).get("credentialRequests", 0) for case in child_records),
        "modelRequests": sum(case.get("child", {}).get("receiver", {}).get("modelRequests", 0) for case in child_records),
        "failure": failure,
        "parentElapsedMs": elapsed_ms,
    }
    save_immutable(summary, "receipt.json", evidence)
    print(json.dumps({"completed": len(child_records), "failure": failure}, sort_keys=True))
    return 1 if failure else 0


def run_case(case_id, evidence, native_deadline, parent_deadline, *, owned_root=None):
    case_evidence = evidence / f"{case_id}.json"
    scope_start_path = evidence / f"{case_id}-scope-start.json"
    scope_end_path = evidence / f"{case_id}-scope-end.json"
    record = {"caseID": case_id, "childPID": None, "observedExitAtMs": None, "exitCode": None,
              "reaped": False, "operationFailure": None, "cleanupFailure": None}
    if owned_root is not None:
        case_root = Path(owned_root)
    else:
        try:
            case_root = Path(tempfile.mkdtemp(prefix=f"iam-{case_id}-"))
        except Exception as error:
            record["operationFailure"] = {"stage": "case-root-allocation", "detail": type(error).__name__}
            save_immutable(record, f"{case_id}-parent.json", evidence)
            return record
    primary = None
    process = None
    try:
        env = child_environment(case_id, case_root, case_evidence, scope_start_path, scope_end_path)
        prepare_links()
        process = subprocess.Popen(
            [str(BUN), "run", "runner.ts", case_id], cwd=OWN, env=env, text=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        record["childPID"] = process.pid
        scope_started_at = None
        while process.poll() is None:
            if received_signal is not None:
                primary = {"stage": "parent-signal", "signal": received_signal}
                stop_process_group(process)
                break
            if time.monotonic() >= native_deadline:
                primary = {"stage": "child-timeout", "detail": "native deadline exceeded"}
                stop_process_group(process)
                break
            if scope_start_path.exists():
                start = json.loads(scope_start_path.read_text(encoding="utf-8"))
                if start.get("caseID") != case_id or not isinstance(start.get("startedAtEpochMs"), int) or isinstance(start.get("startedAtEpochMs"), bool):
                    primary = {"stage": "scope-start-marker"}
                    stop_process_group(process)
                    break
                scope_started_at = start["startedAtEpochMs"]
                scope_end = None
                if scope_end_path.exists():
                    try:
                        scope_end = json.loads(scope_end_path.read_text(encoding="utf-8"))
                    except json.JSONDecodeError:
                        scope_end = None
                if scope_end is not None and (
                    scope_end.get("caseID") != case_id or
                    not isinstance(scope_end.get("closedAtEpochMs"), int) or
                    isinstance(scope_end.get("closedAtEpochMs"), bool) or
                    scope_end.get("closedAtEpochMs", 0) - scope_started_at > 10000
                ):
                    primary = {"stage": "scope-end-marker"}
                    stop_process_group(process)
                    break
                if scope_end is None and int(time.time() * 1000) >= scope_started_at + 10000:
                    primary = {"stage": "scope-close-deadline"}
                    stop_process_group(process)
                    break
            time.sleep(0.02)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            stop_process_group(process)
            process.wait(timeout=10)
        record.update({"observedExitAtMs": int(time.time() * 1000), "exitCode": process.returncode, "reaped": process.poll() is not None})
        if process.returncode != 0 and primary is None:
            primary = {"stage": "child-exit", "detail": f"exit {process.returncode}"}
        if not case_evidence.exists():
            primary = primary or {"stage": "child-evidence", "detail": "record missing"}
        else:
            record["child"] = json.loads(case_evidence.read_text(encoding="utf-8"))
            input_value = record["child"].get("input")
            record["inputHash"] = hashlib.sha256(json.dumps(input_value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            record["expectedProjection"] = EXPECTED[case_id]
            save_immutable(record["child"], f"parent-child-{case_id}.json", evidence)
        record["scopeMarkers"] = {
            "start": json.loads(scope_start_path.read_text(encoding="utf-8")) if scope_start_path.exists() else None,
            "end": json.loads(scope_end_path.read_text(encoding="utf-8")) if scope_end_path.exists() else None,
        }
    except Exception as error:
        primary = primary or {"stage": "case-setup" if process is None else "launcher-operation", "detail": type(error).__name__}
        if process is not None and process.poll() is None:
            stop_process_group(process)
            process.wait(timeout=10)
            record["observedExitAtMs"] = int(time.time() * 1000)
            record["exitCode"] = process.returncode
            record["reaped"] = process.poll() is not None
    finally:
        record["operationFailure"] = primary
        cleanup_path = evidence / f"{case_id}-cleanup.json"
        try:
            result = finalize_root_cleanup(case_root, record["cleanupFailure"], cleanup_path, deadline=parent_deadline)
            record["cleanupFailure"] = result["cleanupFailure"]
            record["rootRemoved"] = result["rootRemoved"]
            record["rootFailure"] = result["rootFailure"]
            record["rootRemoverReaped"] = result["rootRemoverReaped"]
        except Exception as error:
            record["cleanupFailure"] = {"stage": "root-cleanup-evidence", "detail": type(error).__name__}
    if record.get("child"):
        child = record["child"]
        record["ordering"] = {
            "scopeEndBeforeStop": child.get("scopeMarkers", {}).get("scopeCloseEndMs", 0) <= child.get("receiver", {}).get("receiverStoppedAtMs", 0),
            "stopBeforeRefusal": child.get("receiver", {}).get("receiverStoppedAtMs", 0) <= child.get("tcpProbe", {}).get("listenerRefusedAtMs", 0),
            "refusalBeforeExit": child.get("tcpProbe", {}).get("listenerRefusedAtMs", 0) <= record.get("observedExitAtMs", 0),
            "scopeWithin10s": child.get("scopeMarkers", {}).get("scopeCloseEndMs", 0) - child.get("scopeMarkers", {}).get("scopeCloseStartMs", 0) <= 10000,
        }
    save_immutable(record, f"{case_id}-parent.json", evidence)
    return record


def child_environment(case_id, root, evidence_path, scope_start_path, scope_end_path):
    inputs = root / "inputs"
    inputs.mkdir()
    shared = inputs / "credentials"
    config = inputs / "config"
    shared.write_text("", encoding="utf-8")
    config.write_text("", encoding="utf-8")
    env = {
        "PATH": "/home/btnt51/.bun/bin:/usr/bin:/bin",
        "TMPDIR": str(root),
        "TMP": str(root),
        "TEMP": str(root),
        "LANG": "C",
        "TZ": "UTC",
        "AWS_SHARED_CREDENTIALS_FILE": str(shared),
        "AWS_CONFIG_FILE": str(config),
        "AWS_EC2_METADATA_DISABLED": "true",
        "IAM_EVIDENCE_PATH": str(evidence_path),
        "IAM_SCOPE_START": str(scope_start_path),
        "IAM_SCOPE_END": str(scope_end_path),
    }
    if case_id in {"BD_STATIC", "MR_STATIC", "MC_STATIC"}:
        env.update({"AWS_BEARER_TOKEN_BEDROCK": "IGNORED_BEARER", "AWS_ACCESS_KEY_ID": "IAM_DISTRACTOR", "AWS_SECRET_ACCESS_KEY": "distractor-secret"})
    if case_id in {"BD_ENV", "MR_ENV"}:
        env.update({"AWS_ACCESS_KEY_ID": "IAM_ENV", "AWS_SECRET_ACCESS_KEY": "env-secret", "AWS_SESSION_TOKEN": "IAM_ENV_SESSION", "AWS_BEARER_TOKEN_BEDROCK": "IGNORED_BEARER"})
    if case_id in {"BD_PROFILE", "MR_PROFILE"}:
        shared.write_text("[default]\naws_access_key_id = IAM_DISTRACTOR\naws_secret_access_key = default-secret\n\n[iam-owned]\naws_access_key_id = IAM_PROFILE\naws_secret_access_key = profile-secret\naws_session_token = IAM_PROFILE_SESSION\n", encoding="utf-8")
    if case_id in {"BD_ECS", "MR_ECS", "MC_ECS", "BD_INVALID_ECS", "MR_INVALID_ECS"}:
        env.update({"AWS_CONTAINER_CREDENTIALS_FULL_URI": "set-by-runner", "AWS_CONTAINER_AUTHORIZATION_TOKEN": "OWNED_CONTAINER_TOKEN"})
    return env


def validate_case(case_id, record):
    child = record.get("child")
    if child is None:
        return {"stage": "validation", "caseID": case_id, "detail": "missing child record"}
    if record.get("exitCode") != 0 or not record.get("reaped") or not record.get("rootRemoved") or record.get("cleanupFailure") is not None:
        return {"stage": "cleanup-status", "caseID": case_id}
    markers = record.get("scopeMarkers") or {}
    start = markers.get("start") or {}
    end = markers.get("end") or {}
    if start.get("caseID") != case_id or end.get("caseID") != case_id:
        return {"stage": "scope-markers", "caseID": case_id}
    started_at = start.get("startedAtEpochMs")
    closed_at = end.get("closedAtEpochMs")
    if not isinstance(started_at, int) or isinstance(started_at, bool) or not isinstance(closed_at, int) or isinstance(closed_at, bool) or closed_at < started_at or closed_at - started_at > 10000:
        return {"stage": "scope-duration", "caseID": case_id}
    child_markers = child.get("scopeMarkers") or {}
    if child_markers.get("scopeCloseStartMs") != started_at or child_markers.get("scopeCloseEndMs") != closed_at:
        return {"stage": "scope-marker-consistency", "caseID": case_id}
    if closed_at > record.get("observedExitAtMs", 0):
        return {"stage": "scope-exit-order", "caseID": case_id}
    if not all(record.get("ordering", {}).values()):
        return {"stage": "ordering", "caseID": case_id}
    if child.get("tcpProbe", {}).get("code") != "ECONNREFUSED":
        return {"stage": "tcp-refusal", "caseID": case_id}
    if child.get("receiver", {}).get("modelRequests") != 0:
        return {"stage": "model-request-count", "caseID": case_id}
    mode, key, token, service, requests = EXPECTED[case_id]
    if child.get("receiver", {}).get("credentialRequests") != requests:
        return {"stage": "credential-request-count", "caseID": case_id}
    observed_requests = child.get("receiver", {}).get("requests", [])
    if len(observed_requests) != requests or any(
        request.get("method") != "GET" or request.get("path") != "/credentials" or request.get("query") != "" or request.get("authorization") != "OWNED_CONTAINER_TOKEN"
        for request in observed_requests
    ):
        return {"stage": "credential-request-shape", "caseID": case_id}
    if mode == "AUTH_FAILURE":
        error = child.get("error") or {}
        reason = error.get("reason") or {}
        if child.get("outcome") != "Failure" or error.get("_tag") != "AI.Error" or reason.get("_tag") != "Authentication" or not str(reason.get("message", "")).startswith("AWS default credential chain failed: "):
            return {"stage": "auth-failure-projection", "caseID": case_id}
        return None
    headers = {name.lower(): value for name, value in (child.get("captures") or {}).items()}
    authorization = headers.get("authorization", "")
    signed = re.fullmatch(r"AWS4-HMAC-SHA256 Credential=([^/]+)/(\d{8})/us-west-2/([^/]+)/aws4_request, SignedHeaders=([^,]+), Signature=([0-9a-f]{64})", authorization)
    if child.get("outcome") != "Success" or signed is None or signed.group(1) != key or signed.group(3) != service:
        return {"stage": "signed-envelope", "caseID": case_id}
    date = signed.group(2)
    amz_date = headers.get("x-amz-date", "")
    if not re.fullmatch(r"\d{8}T\d{6}Z", amz_date) or amz_date[:8] != date:
        return {"stage": "date-envelope", "caseID": case_id}
    if headers.get("x-iam-keep") != "KEEP" or headers.get("content-type") != "application/json" or headers.get("authorization") == "OLD":
        return {"stage": "preserved-headers", "caseID": case_id}
    if token is None and "x-amz-security-token" in headers or token is not None and headers.get("x-amz-security-token") != token:
        return {"stage": "session-token", "caseID": case_id}
    return None


def check_isolation():
    required = ("DR_HOST_NS_USER", "DR_HOST_NS_MNT", "DR_HOST_NS_PID", "DR_HOST_NS_NET")
    if any(not os.environ.get(name) for name in required):
        raise RuntimeError("namespace proof environment missing")
    names = ("user", "mnt", "pid", "net")
    current = {name: os.readlink(f"/proc/self/ns/{name}") for name in names}
    ids = {name: os.environ[f"DR_HOST_NS_{name.upper()}"] for name in names}
    raw = {}
    for key, command in {
        "link": ["ip", "-j", "link", "show"],
        "address": ["ip", "-j", "address", "show"],
        "route4": ["ip", "-j", "-4", "route", "show", "table", "all"],
        "route6": ["ip", "-j", "-6", "route", "show", "table", "all"],
    }.items():
        result = subprocess.run(command, text=True, capture_output=True, timeout=5, check=False)
        raw[key] = {"exitCode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    return {"namespaceIDs": ids, "currentNamespaces": current, "pid1": os.readlink("/proc/1/ns/pid"), "network": raw}


def validate_isolation(proof):
    if any(proof["namespaceIDs"][name] == proof["currentNamespaces"][name] for name in ("user", "mnt", "pid", "net")):
        return {"stage": "namespace-separation"}
    if proof["pid1"] != proof["currentNamespaces"]["pid"]:
        return {"stage": "pid1-membership"}
    parsed = {}
    for name, value in proof["network"].items():
        if value["exitCode"] != 0:
            return {"stage": "network-proof-command", "command": name}
        try:
            parsed[name] = json.loads(value["stdout"])
        except json.JSONDecodeError:
            return {"stage": "network-proof-json", "command": name}
    up_links = sorted(link.get("ifname") for link in parsed["link"] if "UP" in link.get("flags", []))
    if up_links != ["lo"]:
        return {"stage": "up-links"}
    for interface in parsed["address"]:
        for address in interface.get("addr_info", []):
            family = address.get("family")
            local = address.get("local", "")
            prefix = address.get("prefixlen")
            try:
                valid = family == "inet" and ipaddress.ip_address(local) in ipaddress.ip_network("127.0.0.0/8")
            except ValueError:
                return {"stage": "address-scope"}
            valid = valid or family == "inet6" and local == "::1" and prefix == 128
            if not valid:
                return {"stage": "address-scope"}
    for name, family in (("route4", "inet"), ("route6", "inet6")):
        if any(not route_allowed(route, family) for route in parsed[name]):
            return {"stage": "route-scope", "family": name}
    return None


def route_allowed(route, family):
    if route.get("dev") != "lo" or route.get("family", family) != family:
        return False
    destination = route.get("dst")
    if not isinstance(destination, str) or destination == "default":
        return False
    try:
        network = ipaddress.ip_network(destination, strict=False)
    except ValueError:
        return False
    if family == "inet":
        return network.version == 4 and network.subnet_of(ipaddress.ip_network("127.0.0.0/8"))
    if family == "inet6":
        return network.version == 6 and network == ipaddress.ip_network("::1/128")
    return False


def prepare_links():
    node_modules = OWN / "node_modules"
    scopes = node_modules / "@opencode"
    types = node_modules / "@types"
    if scopes.is_symlink() or types.is_symlink():
        raise RuntimeError("owned import parent cannot be a symlink")
    scopes.mkdir(parents=True, exist_ok=True)
    types.mkdir(parents=True, exist_ok=True)
    expected = {
        scopes / "ai": REPO / "rust/target/v2-baseline/packages/ai",
        node_modules / "effect": REPO / "rust/target/v2-baseline/packages/ai/node_modules/effect",
        node_modules / "@types" / "bun": REPO / "rust/target/v2-baseline/packages/ai/node_modules/@types/bun",
    }
    for link, target in expected.items():
        if not target.exists():
            raise FileNotFoundError("required public runtime link target missing")
        if link.is_symlink():
            if not stat.S_ISLNK(link.lstat().st_mode):
                raise RuntimeError("owned import link lstat is not a symlink")
            if link.resolve() != target.resolve():
                raise RuntimeError("owned import link points elsewhere")
        elif link.exists():
            raise RuntimeError("owned import link path is not a symlink")
        else:
            link.symlink_to(target, target_is_directory=True)
        if not link.is_symlink() or not stat.S_ISLNK(link.lstat().st_mode) or link.resolve() != target.resolve():
            raise RuntimeError("owned import link verification failed")


def stop_process_group(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


def input_hashes():
    paths = (OWN / "launcher.py", OWN / "runner.ts", OWN / "test_cleanup.py", OWN / "package.json", OWN / "tsconfig.json")
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def save_immutable(value, name, directory):
    path = directory / name
    if path.exists():
        raise FileExistsError("immutable evidence already exists")
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")


def fail(message):
    print(json.dumps({"failure": message}))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
