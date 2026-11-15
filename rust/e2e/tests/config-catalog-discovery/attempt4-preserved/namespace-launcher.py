import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time


suite = pathlib.Path(__file__).resolve().parent
artifacts = suite / "attempt4-artifacts"
home = suite / "attempt4-runtime-home"
if artifacts.exists() or home.exists():
    raise SystemExit("attempt3 output path already exists; refusing to overwrite")
for path in (artifacts, home / "data", home / "cache", home / "config", home / "state", home / "tmp", home / "bin", home / "log", home / "repos", home / "project"):
    path.mkdir(parents=True, exist_ok=True)

safe_path = "/usr/bin:/bin:/usr/sbin"
env = {
    "PATH": safe_path,
    "LANG": "C.UTF-8",
    "XDG_DATA_HOME": str(home / "data"),
    "XDG_CACHE_HOME": str(home / "cache"),
    "XDG_CONFIG_HOME": str(home / "config"),
    "XDG_STATE_HOME": str(home / "state"),
    "TMPDIR": str(home / "tmp"),
    "OPENCODE_TEST_HOME": str(home),
    "CG_TEST_ARTIFACTS": str(artifacts),
    "CG_TEST_CWD": str(home / "project"),
    "CG_EXPECTED_INDEX": "/home/btnt51/ai/opencode/specs/evidence/rust-m0r2-config-catalog-discovery/expected-index2.json",
}

def run_checked(args):
    return subprocess.run(args, check=True, capture_output=True, text=True, env=env)


stage = "preflight"
code = 125
child = None
try:
    run_checked(["/usr/sbin/ip", "link", "set", "dev", "lo", "up"])
    links = json.loads(run_checked(["/usr/sbin/ip", "-j", "link", "show"]).stdout)
    routes = json.loads(run_checked(["/usr/sbin/ip", "-j", "route", "show", "table", "all"]).stdout)
    namespaces = {}
    for name in ("user", "mnt", "pid", "net"):
        namespaces[name] = os.readlink(f"/proc/self/ns/{name}")
    az_path = shutil.which("az", path=safe_path)
    facts = {"namespaces": namespaces, "links": links, "routes": routes, "path": safe_path, "az_resolved": az_path, "az_executed": False}
    (artifacts / "namespace-preflight.json").write_text(json.dumps(facts, indent=2))
    if {item.get("ifname") for item in links} != {"lo"}:
        raise ValueError("interfaces_not_loopback_only")
    if any(route.get("dev") != "lo" or route.get("gateway") is not None or route.get("dst") == "default" for route in routes):
        raise ValueError("routes_not_loopback_only")
    if az_path is not None:
        raise ValueError("az_resolved_on_constrained_path")

    command = [
        "/home/btnt51/.bun/bin/bun", "test", "--no-env-file", "--no-install",
        "--config", str(suite / "bunfig.toml"), "--timeout", "240000", "--bail=1",
        str(suite / "config-catalog.test.ts"),
    ]
    if set(env) != {"PATH", "LANG", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "TMPDIR", "OPENCODE_TEST_HOME", "CG_TEST_ARTIFACTS", "CG_TEST_CWD", "CG_EXPECTED_INDEX"} or env["PATH"] != safe_path or "HOME" in env or "CODEX_HOME" in env:
        raise ValueError("launcher_environment_not_exact")
    stage = "bun-launching"
    with (artifacts / "bun-raw.log").open("wb") as output:
        child = subprocess.Popen(command, cwd=home / "project", env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        stage = "bun-launched"
        (artifacts / "launcher-stage.json").write_text(json.dumps({"stage": stage, "pid": child.pid}, indent=2))
        outer_deadline = time.monotonic() + 230
        close_start_file = artifacts / "scope-close-start.json"
        close_end_file = artifacts / "scope-close-end.json"
        while child.poll() is None:
            if close_start_file.exists() and not close_end_file.exists():
                close_start = json.loads(close_start_file.read_text())["startedAtEpochMs"] / 1000
                if time.time() - close_start > 10:
                    signals = ["SIGTERM"]
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        signals.append("SIGKILL")
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait(timeout=2)
                    code = child.returncode
                    (artifacts / "scope-watchdog.json").write_text(json.dumps({"timed_out": True, "start_epoch_ms": close_start * 1000, "detected_epoch_ms": int(time.time() * 1000), "signals": signals, "process_exited": child.poll() is not None, "poll_result": child.poll()}, indent=2))
                    break
            if time.monotonic() >= outer_deadline:
                signals = ["SIGTERM"]
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    signals.append("SIGKILL")
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=2)
                code = child.returncode
                (artifacts / "outer-watchdog.json").write_text(json.dumps({"timed_out": True, "signals": signals, "process_exited": child.poll() is not None, "poll_result": child.poll()}, indent=2))
                break
            time.sleep(0.05)
        if code == 125:
            code = child.wait()
    progress_file = artifacts / "test-progress.json"
    progress = json.loads(progress_file.read_text()) if progress_file.exists() else {"started_cases": [], "completed_cases": []}
    stage = "cases-executed" if progress["completed_cases"] else "cases-started" if progress["started_cases"] else "bun-launched"
    forced = (artifacts / "scope-watchdog.json").exists() or (artifacts / "outer-watchdog.json").exists()
    (artifacts / "launcher-result.json").write_text(json.dumps({"stage": stage, "bun_exit_code": code, "process_exited": child.poll() is not None, "progress": progress, "forced_termination": forced}, indent=2))
except Exception as error:
    stage = "preflight-failed" if stage == "preflight" else "bun-launch-failed"
    if code == 125:
        code = 125
    (artifacts / "launcher-result.json").write_text(json.dumps({"stage": stage, "error_type": type(error).__name__, "reason": str(error) if isinstance(error, ValueError) else None, "process_exited": child is None or child.poll() is not None}, indent=2))
finally:
    exited = child is None or child.poll() is not None
    if child is not None and not exited:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=2)
        exited = child.poll() is not None
    shutil.rmtree(home, ignore_errors=True)
    (artifacts / "cleanup.json").write_text(json.dumps({"process_exited": exited, "runtime_root_removed": not home.exists(), "forced_termination": (artifacts / "scope-watchdog.json").exists() or (artifacts / "outer-watchdog.json").exists()}, indent=2))

print(json.dumps({"stage": stage, "exit_code": code, "artifacts": str(artifacts), "runtime_home_removed": not home.exists()}))
sys.exit(code)
