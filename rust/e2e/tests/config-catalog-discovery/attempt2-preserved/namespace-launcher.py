import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time


suite = pathlib.Path(__file__).resolve().parent
artifacts = suite / "artifacts"
home = suite / "runtime-home"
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


try:
    run_checked(["/usr/sbin/ip", "link", "set", "dev", "lo", "up"])
    links = json.loads(run_checked(["/usr/sbin/ip", "-j", "link", "show"]).stdout)
    routes = json.loads(run_checked(["/usr/sbin/ip", "-j", "route", "show", "table", "all"]).stdout)
    if {item.get("ifname") for item in links} != {"lo"} or routes:
        raise RuntimeError("namespace preflight did not produce loopback-only networking")
    namespaces = {}
    for name in ("user", "mnt", "pid", "net"):
        namespaces[name] = os.readlink(f"/proc/self/ns/{name}")
    az_path = shutil.which("az", path=safe_path)
    if az_path is not None:
        raise RuntimeError("az unexpectedly resolved on the constrained PATH")
    (artifacts / "namespace-preflight.json").write_text(json.dumps({"namespaces": namespaces, "links": links, "routes": routes, "path": safe_path, "az_resolved": az_path, "az_executed": False}, indent=2))

    command = [
        "/home/btnt51/.bun/bin/bun", "test", "--no-env-file", "--no-install",
        "--config", str(suite / "bunfig.toml"), "--timeout", "240000", "--bail=1",
        str(suite / "config-catalog.test.ts"),
    ]
    with (artifacts / "bun-raw.log").open("wb") as output:
        child = subprocess.Popen(command, cwd=home / "project", env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = child.wait(timeout=230)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=2)
            code = 124
    (artifacts / "launcher-result.json").write_text(json.dumps({"bun_exit_code": code, "process_exited": child.poll() is not None}, indent=2))
except Exception as error:
    code = 125
    (artifacts / "launcher-result.json").write_text(json.dumps({"stage": "preflight-or-launch", "error_type": type(error).__name__, "process_exited": True}, indent=2))
finally:
    shutil.rmtree(home, ignore_errors=True)

print(json.dumps({"stage": "bun-complete", "exit_code": code if "code" in locals() else 125, "artifacts": str(artifacts), "runtime_home_removed": not home.exists()}))
sys.exit(code if "code" in locals() else 125)
