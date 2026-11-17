#!/usr/bin/env python3
"""Isolated public-operation launcher for the Vertex ADC cases."""

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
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


class GateFailure(Exception):
    def __init__(self, stage, detail):
        super().__init__(detail)
        self.stage = stage
        self.detail = detail


def command(argv, timeout=5):
    try:
        result = subprocess.run(argv, check=False, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        raise GateFailure("setup", "required isolation command unavailable or timed out") from None
    if result.returncode:
        raise GateFailure("setup", "required isolation command failed")
    return result.stdout


def namespace_proof():
    pairs = {}
    for name in NAMESPACES:
        original = os.environ.get(f"DR_HOST_NS_{name}", "")
        if not original.startswith(name.lower() + ":[") or not original.endswith("]"):
            raise GateFailure("namespace", f"missing or malformed original {name} namespace ID")
        try:
            current_id = os.readlink(f"/proc/self/ns/{name.lower()}")
        except OSError:
            raise GateFailure("namespace", f"cannot read current {name} namespace ID") from None
        if current_id == original:
            raise GateFailure("namespace", f"{name} namespace is not isolated")
        pairs[name.lower()] = {"original": original, "current": current_id}
    return pairs


def network_proof():
    links = json.loads(command(["ip", "-j", "link", "show"]))
    addresses = json.loads(command(["ip", "-j", "address", "show"]))
    routes4 = json.loads(command(["ip", "-j", "route", "show", "table", "all"]))
    routes6 = json.loads(command(["ip", "-j", "-6", "route", "show", "table", "all"]))
    if not isinstance(links, list) or [item.get("ifname") for item in links] != ["lo"]:
        raise GateFailure("network", "network namespace has non-loopback interfaces")
    if "UP" not in links[0].get("flags", []):
        raise GateFailure("network", "loopback interface is not up")
    allowed4 = ipaddress.ip_network("127.0.0.0/8")
    allowed6 = ipaddress.ip_network("::1/128")
    for interface in addresses:
        if interface.get("ifname") != "lo":
            raise GateFailure("network", "address inventory contains a non-loopback interface")
        for info in interface.get("addr_info", []):
            address = ipaddress.ip_address(info.get("local", ""))
            if not (address.version == 4 and address in allowed4 or address.version == 6 and address in allowed6):
                raise GateFailure("network", "non-loopback address is configured")
    for routes, version, allowed in ((routes4, 4, allowed4), (routes6, 6, allowed6)):
        for route in routes:
            destination = route.get("dst", "default")
            if destination == "default" or route.get("dev") != "lo":
                raise GateFailure("network", "default or non-loopback route is present")
            try:
                network = ipaddress.ip_network(destination, strict=False)
            except ValueError:
                raise GateFailure("network", "route destination could not be parsed") from None
            if network.version != version or not network.subnet_of(allowed):
                raise GateFailure("network", "route destination is outside loopback ranges")
    return {"links": links, "addresses": addresses, "routes4": routes4, "routes6": routes6}


def safe_environment():
    path = "/home/btnt51/.bun/bin:" + os.environ.get("PATH", "")
    return {"PATH": path, "TMPDIR": os.environ.get("TMPDIR", "/tmp")}


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--attempt1", action="store_true", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    root = None
    evidence = {}
    results = []
    first_failure = None
    try:
        evidence["namespaces"] = namespace_proof()
        evidence["network"] = network_proof()
        bun = shutil.which("bun", path="/home/btnt51/.bun/bin:" + os.environ.get("PATH", ""))
        if not bun:
            raise GateFailure("setup", "required Bun executable unavailable")
        evidence["bun"] = bun
        if args.run:
            root = Path(tempfile.mkdtemp(prefix="vertex-adc-attempt1-"))
            env_base = safe_environment()
            deadline = started + 180
            for case_id in IDS:
                case_root = root / case_id
                case_root.mkdir()
                env = dict(env_base)
                env["DR_TEST_CASE_ROOT"] = str(case_root)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise GateFailure("deadline", "target total deadline exceeded")
                child = subprocess.Popen([bun, str(HERE / "runner.ts"), case_id, str(case_root)], cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                timed_out = False
                try:
                    child_out, child_err = child.communicate(timeout=min(remaining, 20))
                except subprocess.TimeoutExpired:
                    timed_out = True
                    child.terminate()
                    try:
                        child_out, child_err = child.communicate(timeout=3)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child_out, child_err = child.communicate()
                cleanup_path = case_root / "receiver-cleanup.json"
                try:
                    cleanup = json.loads(cleanup_path.read_text())
                except (OSError, json.JSONDecodeError):
                    cleanup = {}
                if not cleanup.get("stopped") or not cleanup.get("tcpRefused"):
                    raise GateFailure("cleanup", f"{case_id}: receiver shutdown could not be verified")
                if timed_out:
                    raise GateFailure("deadline", f"{case_id}: child deadline exceeded")
                result_path = case_root / "result.json"
                try:
                    raw = result_path.read_bytes()
                    result = json.loads(raw)
                except (OSError, json.JSONDecodeError):
                    raise GateFailure("evidence", f"{case_id}: result evidence unavailable") from None
                if result.get("id") != case_id or result.get("scopeMs", 999999) > 10000 or not result.get("receiverStopped") or not result.get("tcpRefused"):
                    raise GateFailure("evidence", f"{case_id}: scope or receiver cleanup failed")
                results.append({"id": case_id, "expected": result.get("expected"), "actual": result.get("actual"), "requests": result.get("requests"), "captureCount": len(result.get("requests", [])), "scopeMs": result.get("scopeMs"), "sha256": hashlib.sha256(raw).hexdigest()})
                if child.returncode or result.get("requestFailure") or len(result.get("requests", [])) != result.get("expectedRequests"):
                    raise GateFailure("case", f"{case_id}: public projection or request assertion failed")
        evidence["elapsedSeconds"] = round(time.monotonic() - started, 3)
    except GateFailure as failure:
        first_failure = {"stage": failure.stage, "detail": failure.detail}
    finally:
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)
            if root.exists() and first_failure is None:
                first_failure = {"stage": "cleanup", "detail": "owned test root could not be removed"}
    elapsed = time.monotonic() - started
    if elapsed > 180 and first_failure is None:
        first_failure = {"stage": "deadline", "detail": "target total deadline exceeded"}
    summary = {"mode": "run" if args.run else "check", "cases": results, "firstFailure": first_failure, "evidence": evidence, "cleanup": {"ownedRootRemoved": root is None or not root.exists()}}
    print(json.dumps(summary, sort_keys=True))
    return 1 if first_failure else 0


if __name__ == "__main__":
    sys.exit(main())
