# Replay of the fixed CLI service reference profile

This recipe requires the service qualification artifact and replays its saved
observations alongside public argument/configuration-negative tests. It never
starts a new application capture or contacts a user service.

Use the recorded Linux/aarch64/uid1000/Bun1.4.2 profile and unchanged actual HOME.
From the continuation worktree's `rust/e2e`, with `OPENCODE_BUN` set to the
recorded absolute Bun executable, run:

```sh
python3 -B - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

qualification = json.loads(Path("../../specs/rust-m0r1-service-qualification.json").read_text())
for name, digest in qualification["source_bindings"].items():
    assert hashlib.sha256((Path("../..") / name).read_bytes()).hexdigest() == digest, name
profile = qualification["profile"]
assert os.environ["HOME"] == profile["preserved_home"], "Recorded HOME context required"
assert os.getuid() == profile["uid"] and os.getgid() == profile["gid"]
bun = Path(os.environ["OPENCODE_BUN"])
assert str(bun) == qualification["identity_manifest"]["bun"]["path"]
assert hashlib.sha256(bun.read_bytes()).hexdigest() == qualification["identity_manifest"]["bun"]["sha256"]
with tempfile.TemporaryDirectory(prefix="m0r1-service-replay-") as directory:
    env = os.environ | {
        "OPENCODE_REPO": str(Path("../..").resolve()),
        "OPENCODE_BUN": str(bun),
        "OPENCODE_M0R1_SERVICE_ALLOW_PREFLIGHT": "1",
    }
    for name, key in (
        ("OPENCODE_M0R1_SERVICE_REPORT", "capture_observation"),
        ("OPENCODE_M0R1_SERVICE_PREFLIGHT_REPORT", "preflight_observation"),
        ("OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST", "identity_manifest"),
    ):
        data = (json.dumps(qualification[key], ensure_ascii=False, indent=2) + "\n").encode()
        assert hashlib.sha256(data).hexdigest() == qualification["embedded_sha256"][key]
        path = Path(directory) / (name + ".json")
        path.write_bytes(data)
        env[name] = str(path)
    raise SystemExit(subprocess.call([
        "python3", "-B", "-m", "unittest", "discover", "-v",
        "-s", "tests/cli-service", "-p", "test_*.py",
    ], env=env))
PY
```

Service startup, healthy discovery, actual daemon stop/restart, other platforms,
native Rust parity and full CLI/M0 remain separate requirements. Read the
[service status](rust-m0r1-service-status.md) for the actual acceptance state.
