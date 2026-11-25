#!/usr/bin/env python3
"""Execute a hash-bound, tester-staged TUI HTTP client fixture in the outer owned root.

The tester owns stage.py and the TypeScript fixture. This launcher never writes
or rewrites either; stage() must preserve the fixture's exact original bytes.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import socket
import time


BASELINE = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
CAP_SECONDS = 180


def identity(path):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return dict(bytes=path.stat().st_size, sha256=digest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binding', required=True, type=Path)
    parser.add_argument('--binary', required=True, type=Path)
    parser.add_argument('--owned-root', required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    repo = Path(__file__).resolve().parents[4]
    binding = json.loads(args.binding.read_text())
    root = args.owned_root.resolve(strict=True)
    package = Path(binding['cwd']).resolve(strict=True)
    binary = args.binary.resolve(strict=True)
    if binding['baseline'] != BASELINE or binding['bunVersion'] != '1.4.4':
        raise ValueError('Unexpected pinned TUI HTTP client profile')
    if package.parts[-2:] != ('packages', 'client'):
        raise ValueError('Bound cwd must be pinned packages/client')
    if binding.get('outerCapSeconds', CAP_SECONDS) != CAP_SECONDS:
        raise ValueError('Expected 180-second outer cap')
    names = binding['caseNames']
    if not isinstance(names, list) or len(names) != 60 or len(set(names)) != 60 or not all(isinstance(n, str) and n.strip() == n and n for n in names):
        raise ValueError('Exactly sixty distinct case names are required')
    crosswalk_path = Path(__file__).with_name('crosswalk.json')
    crosswalk = json.loads(crosswalk_path.read_text())
    expected_names = {row['sdkPath']+' '+case for row in crosswalk['rows'] if row['disposition']=='exact-wire-match' for case in ('success','unauthorized','unexpected','transport')}
    if set(names) != expected_names:
        raise ValueError('Bound case names differ from the fifteen exact-wire client cards')
    workspace = root / 'workspace'
    if not workspace.is_dir() or workspace.is_symlink() or any(workspace.iterdir()):
        raise ValueError('A fresh owned workspace is required')
    if [name for _,name in socket.if_nameindex()] != ['lo']:
        raise ValueError('Runner requires an isolated loopback-only network namespace')
    if Path(os.environ['TMPDIR']).resolve() != root / 'tmp':
        raise ValueError('TMPDIR must belong to the isolated root')
    if (root / 'node_modules').exists() or (root / 'node_modules').is_symlink():
        raise ValueError('Owned dependency path already exists')
    identities = {str(args.binding.resolve()): identity(args.binding),
                  str(Path(__file__).resolve()): identity(Path(__file__).resolve()),
                  str(crosswalk_path.resolve()): identity(crosswalk_path)}

    def verify(item):
        path = Path(item['path'])
        path = (path if path.is_absolute() else repo / path).resolve(strict=True)
        observed = identity(path)
        if observed != dict(bytes=item['bytes'], sha256=item['sha256']):
            raise ValueError('Bound input identity mismatch: ' + str(path))
        identities[str(path)] = observed
        return path

    bound_binary = verify(binding['binary'])
    if binary != bound_binary:
        raise ValueError('Requested binary differs from binding')
    fixture = verify(binding['test'])
    stage_path = verify(binding['stage'])
    if not fixture.name.endswith('.test.ts') or stage_path != fixture.with_name('stage.py'):
        raise ValueError('Expected tester-owned .test.ts and adjacent stage.py')
    for item in binding['pinnedSources']:
        verify(item)
    # No Python cache files may be written alongside the tester's stage adapter.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('tui_http_client_stage', stage_path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    staged = Path(adapter.stage(fixture, root, package)).absolute()
    if not staged.is_relative_to(root) or staged.is_symlink() or not staged.name.endswith('.test.ts'):
        raise ValueError('Staged test must be a regular owned test file')
    if not staged.resolve(strict=True).is_relative_to(root):
        raise ValueError('Staged test resolves outside owned root')
    if identity(staged) != identities[str(fixture)] or identity(fixture) != identities[str(fixture)]:
        raise ValueError('Tester staging changed fixture bytes')
    dependency_link = root / 'node_modules'
    client_link = dependency_link / '@opencode' / 'client'
    if not client_link.is_symlink() or client_link.resolve(strict=True) != package:
        raise ValueError('Tester stage must link public @opencode/client to pinned packages/client')
    if dependency_link.is_symlink() and dependency_link.resolve(strict=True) not in (
        (package / 'node_modules').resolve(strict=True),
        (package.parent / 'tui/node_modules').resolve(strict=True),
    ):
        raise ValueError('Unexpected pinned dependency directory')
    identities[str(staged)] = identity(staged)
    version = subprocess.run([str(binary), '--version'], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding['bunVersion'] or version.stderr:
        raise ValueError('Pinned Bun version mismatch')
    argv = [str(binary), 'test', '--timeout', '30000', str(staged)]
    logs = {name: root / ('tui-http-client-' + name + '.log') for name in ('stdout', 'stderr')}
    env = {**os.environ, 'NO_COLOR': '1', 'FORCE_COLOR': '0',
           'OPENCODE_DISABLE_AUTOUPDATE': '1', 'OPENCODE_DISABLE_MODELS_FETCH': '1',
           'OPENCODE_CONFIG_CONTENT': '{}'}
    with logs['stdout'].open('xb') as stdout, logs['stderr'].open('xb') as stderr:
        with subprocess.Popen(argv, cwd=package, env=env, stdout=stdout, stderr=stderr) as child:
            try:
                child.wait(timeout=max(0.1, CAP_SECONDS - 10 - (time.monotonic() - started)))
                timed_out = False
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                timed_out = True
    diagnostics = {}
    text = []
    for name, path in logs.items():
        entry = identity(path)
        with path.open('rb') as stream:
            stream.seek(max(0, entry['bytes'] - 16000))
            tail = stream.read().decode('utf-8', 'replace')
        diagnostics[name] = dict(entry, tail=tail, retainedBoundary='Last 16000 bytes; digest and bytes cover complete stream')
        text.append(tail)
    output = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', '\n'.join(text))
    cases = [dict(status=status, name=name.strip()) for status, name in re.findall(
        r'(?m)^\s*\((pass|fail|skip|todo)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$', output)]
    totals = {name: [int(value) for value in re.findall(r'(?m)^\s*(\d+) ' + name + r'\s*$', output)]
              for name in ('pass', 'fail', 'skip', 'todo')}
    unchanged = all(identity(Path(path)) == expected for path, expected in identities.items())
    passed = (child.returncode == 0 and not timed_out and unchanged
              and totals['pass'] == [60] and totals['fail'] == [0]
              and not any(totals['skip']) and not any(totals['todo'])
              and len(cases) == 60 and all(case['status'] == 'pass' for case in cases)
              and sorted(case['name'] for case in cases) == sorted(names))
    report = dict(schemaVersion=1, task=binding['task'], baseline=BASELINE,
                  runtimeProfile=binding.get('runtimeProfile','client-http-fixture'), status='passed' if passed else 'failed',
                  caseNames=names, argv=argv, cwd=str(package),
                  binding=dict(path=str(args.binding.resolve()), **identity(args.binding)),
                  inputIdentities=identities, stagedTest=dict(path=str(staged), **identity(staged)),
                  stage=dict(path=str(stage_path), **identity(stage_path)),
                  diagnostics=diagnostics, summary=dict(counts=totals, caseResults=cases),
                  process=dict(pid=child.pid, exitCode=child.returncode, timedOut=timed_out,
                               reaped=child.poll() is not None, elapsedSeconds=time.monotonic() - started),
                  inputsUnchanged=unchanged,
                  assertionAuthority='Independent tester-owned public fetch oracle; sixty exact SDK path/case assertions. Client-request facets only; no server effects or extra alias runtime.',
                  cleanup=dict(owner='outer isolated launcher', receipt='launch-exit.json'),
                  wholeStoryAccepted=False)
    (root / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
