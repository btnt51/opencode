import json
import os
import pathlib
import subprocess
import sys


suite = pathlib.Path(__file__).resolve().parent
artifacts = suite / "attempt4-offline-artifacts"
if artifacts.exists():
    raise SystemExit("offline replay output already exists; refusing to overwrite")
artifacts.mkdir(parents=True)
env = {
    "PATH": "/usr/bin:/bin:/usr/sbin",
    "LANG": "C.UTF-8",
    "CG_TEST_ARTIFACTS": str(artifacts),
    "CG_EXPECTED_INDEX": "/home/btnt51/ai/opencode/specs/evidence/rust-m0r2-config-catalog-discovery/expected-index2.json",
    "CG_RETAINED_C1": str(suite / "attempt3-artifacts" / "full-responses.json"),
    "CG_ATTEMPT3_HOME": str(suite / "attempt3-runtime-home"),
}
command = [
    "/home/btnt51/.bun/bin/bun", "test", "--no-env-file", "--no-install",
    "--config", str(suite / "bunfig.toml"), "--timeout", "30000", "--bail=1",
    str(suite / "offline-c1.test.ts"),
]
try:
    with (artifacts / "offline-raw.log").open("wb") as output:
        child = subprocess.Popen(command, cwd=suite, env=env, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = child.wait(timeout=35)
        except subprocess.TimeoutExpired:
            import signal
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=2)
            code = child.returncode
    (artifacts / "offline-launch-result.json").write_text(json.dumps({"exit_code": code, "process_exited": child.poll() is not None}, indent=2))
except Exception as error:
    code = 125
    (artifacts / "offline-launch-result.json").write_text(json.dumps({"error_type": type(error).__name__, "process_exited": True}, indent=2))
print(json.dumps({"stage": "offline-replay-complete", "exit_code": code, "artifacts": str(artifacts)}))
sys.exit(code)
