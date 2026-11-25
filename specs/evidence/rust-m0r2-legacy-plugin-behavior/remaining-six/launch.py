#!/usr/bin/env python3
"""Execute a hash-bound, tester-staged Legacy fixture in the outer owned root.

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
import time


BASELINE = 'e51fc3232e41bfaa73e7d324f0d40112337b04a0'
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
    if binding['baseline'] != BASELINE or binding['runtimeProfile'] != 'core-focused-bun-test':
        raise ValueError('Unexpected pinned Legacy profile')
    if package.parts[-2:] != ('packages', 'opencode'):
        raise ValueError('Bound cwd must be pinned packages/opencode')
    if binding.get('outerCapSeconds', CAP_SECONDS) != CAP_SECONDS:
        raise ValueError('Expected 180-second outer cap')
    names = binding['caseNames']
    if not isinstance(names, list) or len(names) != 3 or len(set(names)) != 3 or not all(isinstance(n, str) and n.strip() == n and n for n in names):
        raise ValueError('Exactly three distinct case names are required')
    workspace = root / 'workspace'
    if not workspace.is_dir() or workspace.is_symlink() or any(workspace.iterdir()):
        raise ValueError('A fresh owned workspace is required')
    if Path(os.environ['TMPDIR']).resolve() != root / 'tmp':
        raise ValueError('TMPDIR must belong to the isolated root')
    if (root / 'node_modules').exists() or (root / 'node_modules').is_symlink():
        raise ValueError('Owned dependency path already exists')
    identities = {str(args.binding.resolve()): identity(args.binding),
                  str(Path(__file__).resolve()): identity(Path(__file__).resolve())}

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
    spec = importlib.util.spec_from_file_location('legacy_remaining_six_stage', stage_path)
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
    if dependency_link.is_symlink():
        if dependency_link.resolve(strict=True) != (package / 'node_modules').resolve(strict=True):
            raise ValueError('Stager linked unexpected dependencies')
    elif dependency_link.exists():
        raise ValueError('Stager created unexpected dependency path')
    else:
        dependency_link.symlink_to(package / 'node_modules', target_is_directory=True)
    identities[str(staged)] = identity(staged)
    version = subprocess.run([str(binary), '--version'], capture_output=True, timeout=5, check=True)
    if version.stdout.decode().strip() != binding['bunVersion'] or version.stderr:
        raise ValueError('Pinned Bun version mismatch')
    argv = [str(binary), 'test', '--timeout', '30000', str(staged)]
    logs = {name: root / ('remaining-six-' + name + '.log') for name in ('stdout', 'stderr')}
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
              and totals['pass'] == [3] and totals['fail'] == [0]
              and not any(totals['skip']) and not any(totals['todo'])
              and len(cases) == 3 and all(case['status'] == 'pass' for case in cases)
              and sorted(case['name'] for case in cases) == sorted(names))
    report = dict(schemaVersion=1, task=binding['task'], baseline=BASELINE,
                  runtimeProfile=binding['runtimeProfile'], status='passed' if passed else 'failed',
                  caseNames=names, argv=argv, cwd=str(package),
                  binding=dict(path=str(args.binding.resolve()), **identity(args.binding)),
                  inputIdentities=identities, stagedTest=dict(path=str(staged), **identity(staged)),
                  stage=dict(path=str(stage_path), **identity(stage_path)),
                  diagnostics=diagnostics, summary=dict(counts=totals, caseResults=cases),
                  process=dict(pid=child.pid, exitCode=child.returncode, timedOut=timed_out,
                               reaped=child.poll() is not None, elapsedSeconds=time.monotonic() - started),
                  inputsUnchanged=unchanged,
                  assertionAuthority='Independent tester-owned fixture; pass markers certify only its exact assertions, including return-value checks.',
                  cleanup=dict(owner='outer isolated launcher', receipt='launch-exit.json'),
                  wholeStoryAccepted=False)
    (root / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
