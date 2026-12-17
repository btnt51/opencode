"""Независимый аудит процессов публичной проверки команды на Linux."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


output = Path(sys.argv[1])
binary = Path(os.environ["OPENCODE_RUST_BIN"]).resolve()
with tempfile.TemporaryDirectory(prefix="invocation-audit-") as directory:
    trace = Path(directory) / "trace"
    result = subprocess.run([
        "/usr/bin/strace", "--decode-pids=pidns", "-ff", "-qq", "-s", "2048",
        "-e", "trace=execve,execveat,unshare,clone,clone3,fork,vfork,exit_group,chdir,connect",
        "-o", str(trace), *sys.argv[2:],
    ])
    if result.returncode:
        sys.exit(result.returncode)
    parents = {}
    programs = {}
    lines = {}
    for path in Path(directory).glob("trace.*"):
        pid = int(path.suffix[1:])
        lines[pid] = path.read_text(errors="replace").splitlines()
        for line in lines[pid]:
            # Внутри bwrap номер ребёнка отличается от номера файла трассы.
            child = re.search(r"^(?:clone3?|v?fork)\(.*\)\s+= (\d+)(?: /\* (\d+) in strace's PID NS \*/)?$", line)
            if child:
                parents[int(child[2] or child[1])] = pid
            program = re.search(r'^execve\("([^"]+)", .*\)\s+= 0$', line)
            if program:
                programs.setdefault(pid, []).append((program[1], line))

    def lineage(pid):
        chain = []
        while pid and pid not in chain:
            chain.append(pid)
            pid = parents.get(pid)
        return chain

    servers = {pid for pid, calls in programs.items()
               if any(path == str(binary) and '"serve"' in line for path, line in calls)}
    shells = []
    cats = []
    for pid, calls in programs.items():
        for path, line in calls:
            if Path(path).name in {"bash", "sh", "dash", "zsh"}:
                chain = lineage(pid)
                wrapper = [text for task in chain for name, text in programs.get(task, [])
                           if Path(name).name == "bwrap"]
                shells.append({
                    "pid": pid,
                    "executable": path,
                    "server_ancestors": sorted(servers.intersection(chain)),
                    "parent_chain": chain,
                    "command_flag": '"-c"' in line,
                    "source_matches": "invocation-marker.txt" in line and "invocation-input.txt" in line,
                    "bubblewrap": bool(wrapper),
                    "private_network_requested": any('"--unshare-all"' in text or '"--unshare-net"' in text
                                                     for text in wrapper),
                    "private_network_created": any("CLONE_NEWNET" in entry and re.search(r"= \d+$", entry)
                                                   for task in chain for entry in lines.get(task, [])),
                    "exit_zero": any("exit_group(0)" in entry for entry in lines[pid]),
                })
            if Path(path).name == "cat" and '"invocation-input.txt"' in line:
                cats.append({"pid": pid, "executable": path,
                             "exit_zero": any("exit_group(0)" in entry for entry in lines[pid])})
    record = {
        "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "public_servers": len(servers),
        "traced_tasks": len(lines),
        "shells": shells,
        "reads": cats,
        "network_connections": sum(1 for pid, rows in lines.items()
                                   if any(item["pid"] in lineage(pid) for item in shells)
                                   for entry in rows if entry.startswith("connect(")
                                   and "AF_INET" in entry),
    }
    (output / "operation.json").write_text(json.dumps(record, indent=2) + "\n")
    assert len(servers) == 5 and len(shells) == len(cats) == 1
    shell, = shells
    assert len(shell["server_ancestors"]) == 1
    assert shell["command_flag"] and shell["source_matches"] and shell["exit_zero"]
    assert shell["bubblewrap"] and shell["private_network_requested"] and shell["private_network_created"]
    assert shell["pid"] in lineage(cats[0]["pid"]) and cats[0]["exit_zero"]
    assert record["network_connections"] == 0
