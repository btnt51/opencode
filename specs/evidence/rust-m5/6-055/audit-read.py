"""Сводка системных вызовов открытия одного тестового файла при публичном сценарии GB."""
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
parents = {}
programs = {}
servers = {}
opened = []
with tempfile.TemporaryDirectory(prefix="goal-read-audit-") as directory:
    trace = Path(directory) / "trace"
    result = subprocess.run([
        "/usr/bin/strace", "--decode-pids=pidns", "-ff", "-qq", "-ttt", "-s", "1024",
        "-e", "trace=execve,execveat,open,openat,openat2,clone,clone3,fork,vfork",
        "-o", str(trace), *sys.argv[2:],
    ])
    if result.returncode:
        sys.exit(result.returncode)
    for path in Path(directory).glob("trace.*"):
        pid = int(path.suffix[1:])
        for line in path.read_text(errors="replace").splitlines():
            timestamp, _, call = line.partition(" ")
            child = re.search(r"^(?:clone3?|v?fork)\(.*\)\s+= (\d+)(?: /\* (\d+) in strace's PID NS \*/)?$", call)
            if child:
                parents[int(child[2] or child[1])] = pid
            program = re.search(r'^execve\("([^"]+)", .*\)\s+= 0$', call)
            if program:
                programs[pid] = Path(program[1]).name
                if program[1] == str(binary) and '"serve"' in call:
                    servers[pid] = float(timestamp)
            attempt = re.match(r'^open(?:at2?)?\([^"]*"([^"]*goal-sentinel\.txt)", (.*)\)\s+= (.*)$', call)
            if attempt:
                opened.append((pid, attempt[1], attempt[2], attempt[3]))

order = sorted(servers, key=servers.get)
audit = [{"profile": n+1, "rust": [], "other": []} for n in range(len(order))]
paths = set()
harness = 0
for pid, name, flags, result in opened:
    chain = []
    while pid and pid not in chain:
        chain.append(pid)
        pid = parents.get(pid)
    owner = next((p for p in chain if p in servers), None)
    if owner is None:
        harness += 1
        continue
    paths.add(name)
    executable = next((programs[p] for p in chain if p in programs), None)
    actor = "rust" if executable == binary.name else "other"
    audit[order.index(owner)][actor].append(dict(
        opened=result.split()[0].isdigit(), read_only='O_RDONLY' in flags, path_only='O_PATH' in flags,
    ))
record = dict(binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
              profiles=audit, distinct_product_paths=len(paths), harness_calls=harness)
(output / 'reader-audit.json').write_text(json.dumps(record, indent=2) + '\n')
assert len(audit) == 6 and harness > 0 and len(paths) == 1
assert all(not row['other'] for row in audit)
reads = [(row['profile'], operation) for row in audit for operation in row['rust'] if not operation['path_only']]
assert len(reads) == 1 and reads[0][0] == 4 and reads[0][1]['opened'] and reads[0][1]['read_only']
