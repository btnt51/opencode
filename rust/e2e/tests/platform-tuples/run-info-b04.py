#!/usr/bin/env python3
"""Run the pinned B01 public lifecycle assertions for the B04 binary."""

import json
import runpy
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]
    if "--help" in args:
        print("usage: run-info-b04.py --tuple B04 --binary PATH --result PATH --lifecycle PATH")
        return 0
    if args.count("--tuple") != 1:
        raise SystemExit("expected exactly one --tuple B04")
    tuple_index = args.index("--tuple")
    if tuple_index + 1 >= len(args) or args[tuple_index + 1] != "B04":
        raise SystemExit("--tuple must be B04")

    args[tuple_index + 1] = "B01"
    sys.argv = [str(Path(__file__).with_name("run-info.py")), *args]
    runner = runpy.run_path(sys.argv[0], run_name="platform_tuple_b01_runner")
    status = runner["main"]()

    result_index = args.index("--result")
    result_path = Path(args[result_index + 1])
    result = json.loads(result_path.read_text(encoding="utf-8"))
    result["tupleID"] = "B04"
    result["assertionProfile"] = "B01"
    result_path.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n",
                           encoding="utf-8")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
