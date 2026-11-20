#!/usr/bin/env python3
"""Run the bound session workload while collecting public procfs samples."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def require_file(root, spec, label):
    path = root / spec["path"]
    data = path.read_bytes()
    if (("bytes" in spec and len(data) != spec["bytes"])
            or hashlib.sha256(data).hexdigest() != spec["sha256"]):
        raise ValueError(f"{label} does not match its declared bytes and SHA-256")
    return path


def repository_root():
    return Path(__file__).resolve().parents[4]


def proc_stat(pid):
    try:
        raw = Path("/proc", str(pid), "stat").read_text()
        # The command field may contain spaces and parentheses; fields after its
        # final ')' begin with process state (field 3).
        rest = raw[raw.rfind(")") + 2 :].split()
        return {
            "pid": pid,
            "ppid": int(rest[1]),
            "starttime": int(rest[19]),
            "utime": int(rest[11]),
            "stime": int(rest[12]),
        }
    except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError):
        return None


def proc_exe(pid):
    try:
        return os.readlink(f"/proc/{pid}/exe")
    except OSError:
        return None


def descendants(root_pid):
    rows = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        row = proc_stat(int(entry.name))
        if row:
            rows[row["pid"]] = row
    found = {root_pid}
    changed = True
    while changed:
        changed = False
        for pid, row in rows.items():
            if row["ppid"] in found and pid not in found:
                found.add(pid)
                changed = True
    return {pid: rows[pid] for pid in found if pid in rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--owned-root", required=True, type=Path)
    args = parser.parse_args()
    root = args.owned_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    stage = "binding"
    try:
        return run(args, root)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        write_failure(root, stage, error)
        print("session-resources: setup or observation failed", file=sys.stderr)
        return 2


def write_failure(root, stage, error):
    try:
        path = root / "result.json"
        path.write_text(json.dumps({"passed": False, "failure": {
            "class": type(error).__name__, "stage": stage,
        }}, separators=(",", ":")))
    except OSError:
        pass


def run(args, root):
    binding = json.loads(args.binding.read_text())
    repo = repository_root()
    runner = require_file(repo, binding["workloadRunner"], "workload runner")
    workload_binding = require_file(repo, binding["workloadBinding"], "workload binding")
    binary = args.binary.resolve()
    binary_spec = binding["binary"]
    if binary.stat().st_size != binary_spec["bytes"] or digest(binary) != binary_spec["sha256"]:
        raise ValueError("binary does not match its declared bytes and SHA-256")
    fixture = require_file(repo, binding["fixture"], "fixture")
    if fixture.resolve() != (repo / binding["fixture"]["path"]).resolve():
        raise ValueError("fixture path mismatch")
    workload = json.loads(workload_binding.read_text())
    if workload.get("tupleId") != "B01" or binding.get("tupleId") != "B01":
        raise ValueError("binding is not for tuple B01")
    if binding.get("sampleIntervalSeconds") != 0.02:
        raise ValueError("unexpected sampling interval")
    benchmark = binding["benchmark"]
    if (benchmark.get("serialWarmups"), benchmark.get("serialSamples"),
            benchmark.get("batchWarmups"), benchmark.get("batchSamples"),
            benchmark.get("batchSize")) != (2, 10, 1, 5, 4):
        raise ValueError("workload benchmark counts do not match B01")

    command = [sys.executable, "-B", str(runner), "--binding", str(workload_binding),
               "--binary", str(binary), "--owned-root", str(root)]
    proc = subprocess.Popen(command, cwd=repo / "rust" / "e2e", env=os.environ.copy(),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    samples = []
    backend_candidates = {}
    backend = {"pid": None, "path": None, "sha256": None, "matched_server_pid": False}
    stop = threading.Event()
    start = time.monotonic()
    hz = os.sysconf("SC_CLK_TCK")
    page_size = os.sysconf("SC_PAGE_SIZE")

    def sample_loop():
        while not stop.is_set():
            now = time.monotonic()
            tree = descendants(proc.pid)
            for pid, row in tree.items():
                path = proc_exe(pid)
                if path == str(binary):
                    backend_candidates.setdefault((pid, row["starttime"]), path)
            observed = []
            for pid, row in tree.items():
                path = proc_exe(pid)
                if pid == proc.pid or (path and "python" in Path(path).name.lower()):
                    continue
                try:
                    statm = Path("/proc", str(pid), "statm").read_text().split()
                    rss_pages = int(statm[1])
                except (OSError, ValueError, IndexError):
                    continue
                observed.append({"pid": pid, "starttime": row["starttime"], "ppid": row["ppid"],
                                 "executable_path": path, "provenance": "workload descendant",
                                 "rss_pages": rss_pages, "utime_ticks": row["utime"],
                                 "stime_ticks": row["stime"]})
            aggregate_pages = sum(item["rss_pages"] for item in observed)
            samples.append({"monotonic_seconds": now, "offset_milliseconds": round((now - start) * 1000),
                            "aggregate_rss_pages": aggregate_pages, "processes": observed})
            stop.wait(binding["sampleIntervalSeconds"])

    thread = threading.Thread(target=sample_loop, daemon=True)
    thread.start()
    try:
        return_code = proc.wait(timeout=binding["operationCapSeconds"])
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        return_code = 124
    stop.set()
    thread.join()

    workload_result_path = root / "result.json"
    if not workload_result_path.is_file():
        raise ValueError("bound workload did not produce its required result.json")
    workload_result = json.loads(workload_result_path.read_text())
    server_pid = workload_result.get("server", {}).get("pid")
    server_key = next((key for key in backend_candidates if key[0] == server_pid), None)
    if server_key:
        backend.update(pid=server_pid, path=str(binary),
                       sha256=binary_spec["sha256"],
                       provenance="workload result server.pid matched to sampled exact executable")
        backend["matched_server_pid"] = True
        for sample in samples:
            rows = sample["processes"]
            included = {server_pid}
            changed = True
            while changed:
                changed = False
                for row in rows:
                    if row["ppid"] in included and row["pid"] not in included:
                        included.add(row["pid"])
                        changed = True
            sample["processes"] = [row for row in rows if row["pid"] in included]
            sample["aggregate_rss_pages"] = sum(row["rss_pages"] for row in sample["processes"])
    serial_samples = workload_result.get("serial", {}).get("samples", [])
    batch_samples = workload_result.get("batches", {}).get("samples", [])
    if (len(workload_result.get("serial", {}).get("warmups", [])) != 2
            or len(serial_samples) != 10
            or not isinstance(workload_result.get("batches", {}).get("warmup"), dict)
            or len(batch_samples) != 5
            or workload_result.get("provider", {}).get("request_count") != 36
            or workload_result.get("cleanup", {}).get("exit_code") != 0
            or workload_result.get("cleanup", {}).get("reaped") is not True):
        raise ValueError("workload results do not satisfy the public B01 sample and cleanup contract")
    if (any(item.get("excluded_warmup") is True for item in serial_samples)
            or any(item.get("excluded_warmup") is True for item in batch_samples)
            or any(len(item.get("sessions", [])) != 4 for item in batch_samples)
            or any(len(item.get("session_ids", [])) != 4 for item in batch_samples)):
        raise ValueError("measured workload windows do not match the public B01 contract")
    if workload_result.get("result") != "passed":
        raise ValueError("bound workload result is not passed")

    def resource_window(begin_key, end_key, window):
        begin = float(window[begin_key])
        end = float(window[end_key])
        before = [sample for sample in samples if sample["monotonic_seconds"] <= begin]
        after = [sample for sample in samples if sample["monotonic_seconds"] >= end]
        left = before[-1] if before else None
        right = after[0] if after else None
        cpu = 0
        left_cpu = {}
        right_cpu = {}
        valid = left is not None and right is not None
        if valid:
            left_cpu = {(v["pid"], v["starttime"]): (v["utime_ticks"], v["stime_ticks"])
                        for v in left["processes"]}
            right_cpu = {(v["pid"], v["starttime"]): (v["utime_ticks"], v["stime_ticks"])
                         for v in right["processes"]}
            if set(left_cpu) != set(right_cpu):
                valid = False
            else:
                cpu = sum((right_cpu[key][0] - value[0]) + (right_cpu[key][1] - value[1])
                          for key, value in left_cpu.items())
                if cpu < 0:
                    valid = False
        backend_bracketed = bool(valid and backend["matched_server_pid"]
                                 and server_key in left_cpu and server_key in right_cpu)
        valid = backend_bracketed
        return {begin_key: begin, end_key: end, "bracketed": valid,
                "backend_bracketed": backend_bracketed,
                "left_bracket_monotonic": left["monotonic_seconds"] if left else None,
                "right_bracket_monotonic": right["monotonic_seconds"] if right else None,
                "rss_peak_bytes": max((sum(v["rss_pages"] for v in sample["processes"])
                                        for sample in samples
                                        if begin <= sample["monotonic_seconds"] <= end), default=0) * page_size,
                "cpu_ticks": cpu if valid else None,
                "cpu_seconds": cpu / hz if valid else None}

    serial_windows = [resource_window("admission_monotonic", "idle_monotonic", item)
                      for item in serial_samples if not item.get("excluded_warmup")]
    batch_windows = [resource_window("started_monotonic", "finished_monotonic", item)
                     for item in batch_samples if not item.get("excluded_warmup")]
    gaps = [samples[i]["offset_milliseconds"] - samples[i - 1]["offset_milliseconds"] for i in range(1, len(samples))]
    required_windows = serial_windows + batch_windows
    valid_windows = sum(item["bracketed"] for item in required_windows)
    result = {
        "passed": return_code == 0 and workload_result.get("result") == "passed"
                  and backend["matched_server_pid"] and valid_windows == len(required_windows),
        "observation_status": "complete" if valid_windows == len(required_windows)
                             and backend["matched_server_pid"] else "pending_observation",
        "workload_return_code": return_code,
        "workload_result": workload_result,
        "backend": backend,
        "units": {"page_size_bytes": page_size, "clock_ticks_per_second": hz},
        "sample_interval_seconds": binding["sampleIntervalSeconds"],
        "sample_count": len(samples),
        "sampling_origin_monotonic": start,
        "window_counts": {"valid": valid_windows, "incomplete": len(required_windows) - valid_windows,
                          "required": len(required_windows)},
        "actual_sample_gap_ms": {"min": min(gaps) if gaps else None,
                                  "max": max(gaps) if gaps else None},
        "sampled_aggregate_rss_peak_bytes": max((s["aggregate_rss_pages"] for s in samples), default=0) * page_size,
        "host": workload_result.get("host", {}),
        "serial": {"warmups": workload_result["serial"]["warmups"],
                   "samples": serial_samples},
        "batches": {"warmup": workload_result["batches"]["warmup"],
                    "samples": batch_samples},
        "provider": workload_result.get("provider", {}),
        "cleanup": workload_result.get("cleanup", {}),
        "serial_windows": serial_windows,
        "batch_windows": batch_windows,
        "samples": samples,
        "limitations": [
            "Sampling can miss short-lived processes and RSS peaks.",
            "Sampled RSS sums resident pages and can count shared pages more than once.",
            "Exact CPU cannot be claimed where process samples or window brackets are missing, deltas are negative, or a process exits before a window ends.",
            "Warmup windows are not included in the measured window lists.",
        ],
    }
    # Retain the workload's result as a sanitized member, then replace the outer
    # result file with this wrapper's report.
    (root / "workload-result.json").write_text(json.dumps(workload_result, separators=(",", ":")))
    workload_result_path.write_text(json.dumps(result, separators=(",", ":")))
    if len(workload_result_path.read_bytes()) > 500_000:
        raise ValueError("sample evidence exceeds the 500 KB result limit")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"session-resources: {error}", file=sys.stderr)
        raise SystemExit(2)
