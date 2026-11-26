"""Retain public request and result observations before the isolated profile is removed."""
import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(sys.argv[sys.argv.index("--owned-root") + 1])
    runner = Path(__file__).resolve().parents[1] / "sdk-tui-success-v232/launch.py"
    completed = subprocess.run([sys.executable, "-B", str(runner), *sys.argv[1:]])
    result_path = root / "result.json"
    if not result_path.exists():
        return completed.returncode or 1
    result = json.loads(result_path.read_bytes())
    for key in ("requests", "results"):
        path = root / f"http-complete-{key}.json"
        if path.is_file():
            result[key] = json.loads(path.read_bytes())
    result_path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
