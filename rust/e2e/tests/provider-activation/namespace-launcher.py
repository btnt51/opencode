#!/usr/bin/python3
import json
import hashlib
import math
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time

suite = pathlib.Path(__file__).resolve().parent
attempt = suite / "artifacts" / "attempt5"
run_artifacts = attempt / "run"
run_artifacts.mkdir()
start_time = time.monotonic()
overall_deadline = start_time + 390
first_failure = None
cleanup = {}
stage = "preflight"


def fail(category, error_type="TestOperationFailure", prerequisite=None, actual=None, expected=None):
    global first_failure
    if first_failure is None:
        first_failure = {"stage": stage, "category": category, "errorType": error_type}
        if prerequisite is not None:
            first_failure.update({"prerequisite": prerequisite, "actual": actual, "expected": expected})


def require(prerequisite, actual, expected, valid):
    if not valid:
        fail("prerequisite_failed", "PublicPrerequisiteFailure", prerequisite, actual, expected)
        raise RuntimeError("public prerequisite failed")


def save(name, value):
    with (run_artifacts / name).open("x") as stream:
        json.dump(value, stream)


def marker(marker_dir, name):
    path = marker_dir / f"{name}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def run_case(case, bound_seconds):
    global first_failure, stage
    stage = f"{case}_root"
    child = None
    forced = False
    signals = []
    root_removed = False
    process_exited = False
    begin = time.monotonic()
    case_status = {}
    root = pathlib.Path(tempfile.mkdtemp(prefix=f"av-{case}-", dir="/tmp"))
    try:
        case_markers = run_artifacts / f"markers-{case}"
        case_markers.mkdir()
        directories = {name: root / name for name in ("cwd", "home", "data", "cache", "config", "state", "tmp", "bin", "log", "repos")}
        for directory in directories.values():
            directory.mkdir()
        config_dir = directories["config"] / "opencode"
        config_dir.mkdir()
        config_file = config_dir / "opencode.json"
        config_file.touch()
        env = {
            "PATH": "/usr/bin:/bin:/usr/sbin",
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "XDG_DATA_HOME": str(directories["data"]),
            "XDG_CACHE_HOME": str(directories["cache"]),
            "XDG_CONFIG_HOME": str(directories["config"]),
            "XDG_STATE_HOME": str(directories["state"]),
            "TMPDIR": str(directories["tmp"]),
            "OPENCODE_TEST_HOME": str(root),
            "OPENCODE_TEST_ARTIFACTS": str(run_artifacts),
            "OPENCODE_MARKER_DIR": str(case_markers),
            "OPENCODE_CONFIG_DIR": str(config_dir),
            "OPENCODE_CONFIG_FILE": str(config_file),
        }
        test_name = "component.test.ts" if case == "component" else "server.test.ts"
        command = [
            "/home/btnt51/.bun/bin/bun", "test", "--no-env-file", "--no-install",
            "--config", str(suite / "bunfig.toml"), "--timeout", str(bound_seconds * 1000),
            "--bail=1", str(suite / test_name),
        ]
        log_path = run_artifacts / f"{case}.raw.log"
        close_deadline = None
        stage = f"{case}_spawn"
        with log_path.open("x") as raw_log:
            child = subprocess.Popen(command, cwd=directories["cwd"], env=env, stdout=raw_log, stderr=subprocess.STDOUT, start_new_session=True)
            while child.poll() is None:
                current = time.monotonic()
                close_start = marker(case_markers, "close-start")
                close_end = marker(case_markers, "close-end")
                if close_start and close_deadline is None:
                    close_deadline = current + 10
                if current >= overall_deadline:
                    stage = f"{case}_overall_deadline"
                    fail("overall_390s")
                    break
                if current - begin >= bound_seconds:
                    stage = f"{case}_deadline"
                    fail(f"{case}_{bound_seconds}s")
                    break
                if close_deadline is not None and close_end is None and current >= close_deadline:
                    stage = f"{case}_scope_close"
                    fail("scope_close_10s")
                    break
                time.sleep(0.1)
            if child.poll() is None:
                forced = True
                try:
                    signals.append("SIGTERM")
                    os.killpg(child.pid, signal.SIGTERM)
                    child.wait(timeout=min(1, max(0, overall_deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    try:
                        signals.append("SIGKILL")
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        child.wait(timeout=min(1, max(0, overall_deadline - time.monotonic())))
                    except subprocess.TimeoutExpired:
                        pass
                except ProcessLookupError:
                    pass
            process_exited = child.poll() is not None
            close_start = marker(case_markers, "close-start")
            close_end = marker(case_markers, "close-end")
            start_at = close_start.get("at") if isinstance(close_start, dict) else None
            end_at = close_end.get("at") if isinstance(close_end, dict) else None
            timestamps_valid = all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) for value in (start_at, end_at))
            elapsed_ms = end_at - start_at if timestamps_valid else None
            case_status = {
                "exit": child.returncode,
                "forcedTermination": forced,
                "signals": signals,
                "closeStart": close_start,
                "closeEnd": close_end,
                "scopeCloseMs": elapsed_ms,
                "elapsedMs": round((time.monotonic() - begin) * 1000),
            }
            if not timestamps_valid or elapsed_ms < 0 or elapsed_ms > 10000:
                if first_failure is None:
                    stage = f"{case}_scope_settlement"
                    fail("scope_marker_invalid", "ScopeMarkerFailure", f"{case}_close_timestamps", {"start": start_at, "end": end_at}, "numeric elapsed 0..10000ms")
            if child.returncode != 0 or forced:
                if first_failure is None:
                    public_failure_path = run_artifacts / "first-failure.json"
                    if public_failure_path.exists():
                        public_failure = json.loads(public_failure_path.read_text())
                        public_failure.setdefault("errorType", "PublicCheckFailure")
                        first_failure = {"stage": case, **public_failure}
                    else:
                        stage = case
                        fail("child_failed")
            if case == "server" and child.returncode == 0:
                settlement_path = run_artifacts / "server-settlement.json"
                settlement = json.loads(settlement_path.read_text()) if settlement_path.exists() else {}
                if settlement.get("listenerResult") != "ECONNREFUSED":
                    if first_failure is None:
                        stage = "server_listener"
                        fail("listener_not_closed")
        save(f"{case}-status.json", case_status)
    finally:
        if child and child.poll() is None:
            forced = True
            try:
                signals.append("SIGTERM")
                os.killpg(child.pid, signal.SIGTERM)
                child.wait(timeout=min(1, max(0, overall_deadline - time.monotonic())))
            except subprocess.TimeoutExpired:
                try:
                    signals.append("SIGKILL")
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    child.wait(timeout=min(1, max(0, overall_deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    pass
            except ProcessLookupError:
                pass
            process_exited = child.poll() is not None
        try:
            shutil.rmtree(root)
            root_removed = not root.exists()
        except OSError:
            stage = f"{case}_cleanup"
            if first_failure is None:
                fail("root_cleanup")
        cleanup[case] = {"processExited": process_exited, "rootRemoved": root_removed, "forcedTermination": forced, "signals": signals}
        if not process_exited and first_failure is None:
            stage = f"{case}_cleanup"
            fail("process_unresolved", "OwnedProcessCleanupFailure")
        if not root_removed and first_failure is None:
            stage = f"{case}_cleanup"
            fail("root_cleanup", "OwnedRootCleanupFailure")
        if not (run_artifacts / f"{case}-status.json").exists():
            save(f"{case}-status.json", case_status)
        save(f"{case}-cleanup.json", cleanup[case])
    return case_status


try:
    setup_error = None
    try:
        subprocess.run(["/usr/sbin/ip", "link", "set", "dev", "lo", "up"], check=True, timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        setup_error = "loopback_setup"
    preflight = {
        "namespaces": {name: pathlib.Path(f"/proc/self/ns/{name}").readlink().as_posix() for name in ("user", "mnt", "pid", "net")},
        "links": json.loads(subprocess.check_output(["/usr/sbin/ip", "-j", "link", "show"], text=True, timeout=10)),
        "routes": json.loads(subprocess.check_output(["/usr/sbin/ip", "-j", "route", "show", "table", "all"], text=True, timeout=10)),
        "az": {path: pathlib.Path(path).exists() for path in ("/usr/bin/az", "/bin/az", "/usr/sbin/az")},
        "azWhich": shutil.which("az", path="/usr/bin:/bin:/usr/sbin"),
        "loopbackSetup": setup_error or "ok",
    }
    save("preflight.json", preflight)
    require("loopback-setup", setup_error or "ok", "ok", setup_error is None)
    links = preflight["links"]
    require("lo-only-interface", [link.get("ifname") for link in links], ["lo"], [link.get("ifname") for link in links] == ["lo"])
    allowed_route_dsts = {"127.0.0.0/8", "127.0.0.1", "127.255.255.255", "::1"}
    invalid_routes = [
        route for route in preflight["routes"]
        if route.get("dev") != "lo" or route.get("gateway") or route.get("dst") == "default" or route.get("dst") not in allowed_route_dsts
    ]
    require("lo-local-broadcast-routes", invalid_routes, [], not invalid_routes)
    require("az-absent", {"paths": preflight["az"], "which": preflight["azWhich"]}, {"paths": {path: False for path in preflight["az"]}, "which": None}, not any(preflight["az"].values()) and preflight["azWhich"] is None)
    reuse_source_attempt = attempt.parent / "attempt4"
    reuse_path = reuse_source_attempt / "component-reuse.json"
    reuse = json.loads(reuse_path.read_text())
    reuse_facts = {
        "status": reuse.get("status"),
        "phases": reuse.get("phases"),
        "phaseCount": reuse.get("phaseCount"),
        "checkCount": reuse.get("checkCount"),
        "settlement": reuse.get("settlement"),
        "cleanup": reuse.get("cleanup"),
    }
    require(
        "component-reuse-positive-result",
        reuse_facts,
        {"status": "reused-pass", "phases": ["none0", "A", "B", "none1"], "phaseCount": 4, "checkCount": 29},
        reuse_facts["status"] == "reused-pass"
        and reuse_facts["phases"] == ["none0", "A", "B", "none1"]
        and reuse_facts["phaseCount"] == 4
        and reuse_facts["checkCount"] == 29
        and reuse_facts["settlement"].get("settled") is True
        and reuse_facts["settlement"].get("failed") is False
        and 0 <= reuse_facts["settlement"].get("scopeCloseMs", -1) <= 10000
        and reuse_facts["cleanup"].get("processExited") is True
        and reuse_facts["cleanup"].get("rootRemoved") is True
        and reuse_facts["cleanup"].get("forcedTermination") is False,
    )
    component_path = suite / "component.test.ts"
    component_hash = hashlib.sha256(component_path.read_bytes()).hexdigest()
    require("component-reuse-code-hash", component_hash, reuse["componentTestSha256"], component_hash == reuse["componentTestSha256"])
    check_files = sorted((attempt.parent / "attempt3" / "run").glob("component-check-*.json"))
    require("component-reuse-check-count", len(check_files), reuse["checkCount"], len(check_files) == reuse["checkCount"])
    check_hash_lines = (reuse_source_attempt / "component-check-output-hashes.sha256").read_text().splitlines()
    require("component-reuse-check-hashes", len(check_hash_lines), reuse["checkCount"], len(check_hash_lines) == reuse["checkCount"])
    for line in check_hash_lines:
        expected_hash, _, output_name = line.partition("  ")
        output_path = attempt.parent / "attempt3" / "run" / pathlib.Path(output_name).name
        output_hash = hashlib.sha256(output_path.read_bytes()).hexdigest()
        require(f"component-reuse-{output_path.name}", output_hash, expected_hash, output_hash == expected_hash)
    for filename, expected_hash in reuse["outputHashes"].items():
        if filename == "component-check-output-hashes.sha256":
            output_path = reuse_source_attempt / filename
        else:
            output_path = attempt.parent / "attempt3" / "run" / filename
        output_hash = hashlib.sha256(output_path.read_bytes()).hexdigest()
        require(f"component-reuse-output-{filename}", output_hash, expected_hash, output_hash == expected_hash)
    reuse_validation = {
        "status": "reused-pass",
        "sourceAttempt": 3,
        "componentExecutedInAttempt4": False,
        "codeSha256": component_hash,
        "checkCount": len(check_files),
        "recordSha256": hashlib.sha256(reuse_path.read_bytes()).hexdigest(),
    }
    save("component-reuse-validation.json", reuse_validation)
    package_root = pathlib.Path("/home/btnt51/ai/opencode/rust/target/v2-baseline/packages")
    links = suite / "node_modules" / "@opencode"
    links.mkdir(parents=True, exist_ok=True)
    for name in ("core", "server", "schema", "util"):
        link = links / name
        if not link.exists() and not link.is_symlink():
            link.symlink_to(package_root / name, target_is_directory=True)
    effect_link = suite / "node_modules" / "effect"
    if not effect_link.exists() and not effect_link.is_symlink():
        effect_link.symlink_to(package_root / "core" / "node_modules" / "effect", target_is_directory=True)
    stage = "server"
    run_case("server", min(240, max(1, overall_deadline - time.monotonic())))
    if time.monotonic() > overall_deadline and first_failure is None:
        stage = "overall_deadline"
        fail("overall_390s", "OverallDeadlineFailure", "elapsed-time", time.monotonic() - start_time, 390)
except BaseException:
    if first_failure is None:
        fail("operation_error", "OwnOperationError")
finally:
    try:
        save("verdict.json", {"firstFailure": first_failure, "componentReuse": reuse_validation if "reuse_validation" in globals() else None, "server": "executed", "cleanup": cleanup, "elapsedMs": round((time.monotonic() - start_time) * 1000)})
    except FileExistsError:
        pass

if first_failure:
    print("PROVIDER_ACTIVATION_FAIL", first_failure["stage"], first_failure["category"])
    sys.exit(1)
print("PROVIDER_ACTIVATION_PASS")
