"""Retain the loaded plugin's handshake evidence before the isolated root is removed."""

import json
import os
from pathlib import Path
import runpy


def main():
    root = Path(os.environ["OPENCODE_TEST_ROOT"])
    launch = Path(__file__).resolve().parents[1] / "sdk-tui-success-v232/launch.py"
    code = runpy.run_path(str(launch))["main"]()
    path = root / "result.json"
    result = json.loads(path.read_text())
    result["fixtureSignals"] = sorted(item.name for item in root.glob("continue-*") if item.is_file())
    result["fixtureObservations"] = {}
    for name in ["baseline", "permission-a", "session-a", "sessions-a", "project-permission",
                 "location", "session", "message", "permission", "shell", "form-calls-complete",
                 "cancel", "reply", "setup-error"]:
        item = root / (name + ".json")
        if item.is_file() and item.stat().st_size < 16384:
            result["fixtureObservations"][name] = json.loads(item.read_bytes())
    path.write_text(json.dumps(result, indent=2) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
