"""Observe the plugin-owned child and correlate its reap with public bridge responses."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

out = Path(sys.argv[1])
binary = os.environ['OPENCODE_RUST_BIN']
bun = os.environ['OPENCODE_BUN']
host = os.environ['OPENCODE_BRIDGE_HOST']
parents = {}
programs = {}
events = []
with tempfile.TemporaryDirectory(prefix='dispose-audit-') as tmp:
    trace = Path(tmp) / 'process'
    result = subprocess.run([
        'strace', '-ff', '-ttt', '-T', '-s', '2048', '-o', str(trace),
        '-e', 'trace=execve,execveat,clone,clone3,fork,vfork,wait4,waitid,exit_group,write,writev,kill,pidfd_send_signal',
        *sys.argv[2:],
    ])
    if result.returncode:
        sys.exit(result.returncode)
    for file in Path(tmp).glob('process.*'):
        pid = int(file.suffix[1:])
        for line in file.read_text(errors='replace').splitlines():
            start, _, call = line.partition(' ')
            if not start.replace('.', '').isdigit():
                continue
            begin = float(start)
            duration = re.search(r' <([0-9.]+)>$', call)
            end = begin + (float(duration[1]) if duration else 0)
            child = re.match(r'^(?:clone3?|v?fork)\(.*\)\s+= (\d+)', call)
            if child:
                parents[int(child[1])] = pid
            if call.startswith('execve(') and re.search(r'\)\s+= 0 ', call):
                if call.startswith('execve(' + json.dumps(binary) + ','):
                    programs[pid] = 'bridge'
                if call.startswith('execve(' + json.dumps(bun) + ','):
                    if 'dispose-child.js' in call:
                        programs[pid] = 'child'
                    elif host in call:
                        programs[pid] = 'host'
            if call.startswith(('wait4(', 'waitid(', 'write(', 'writev(', 'exit_group(', '+++')):
                events.append((begin, end, pid, call))

def owner(pid):
    while pid in parents and pid not in programs:
        pid = parents[pid]
    return pid

child, = [pid for pid, role in programs.items() if role == 'child']
parent = owner(parents[child])
bridge = owner(parents[parent])
assert programs[parent] == 'host' and programs[bridge] == 'bridge'
ready, reaped, replies = [], [], {}
for begin, end, pid, call in sorted(events):
    if owner(pid) == child and call.startswith(('write(', 'writev(')) and 'READY' in call:
        ready.append(begin)
    if owner(pid) == parent:
        if call.startswith('wait4(') and re.search(r'\)\s+= '+str(child)+r'\b', call):
            reaped.append(end)
        if call.startswith('waitid(') and 'WNOWAIT' not in call and f'si_pid={child},' in call and re.search(r'\)\s+= 0 ', call):
            reaped.append(end)
    if owner(pid) == bridge and call.startswith(('write(1,', 'writev(1,')):
        for request in ('resource-dispose-a', 'resource-b-after'):
            if request in call:
                replies.setdefault(request, []).append(begin)

# Keep the diagnostic strictly to process IDs and timestamps. Discard syscall payloads.
record = dict(binary_sha256=hashlib.sha256(Path(binary).read_bytes()).hexdigest(),
              bridge=bridge, host=parent, child=child, ready=ready, reaped=reaped, replies=replies)
(out/'child-audit.json').write_text(json.dumps(record, indent=2)+'\n')
assert ready and len(reaped) == 1
ack, = replies['resource-dispose-a']
neighbor, = replies['resource-b-after']
assert min(ready) < reaped[0] <= ack < neighbor
