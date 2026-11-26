#!/usr/bin/env python3
"""Run two exact tester-owned core cases against the pinned current fork."""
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

BASELINE = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
REPO = Path(__file__).resolve().parents[4]


def identity(path):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return dict(bytes=path.stat().st_size, sha256=digest)


def capture(path):
    result = identity(path)
    with path.open('rb') as stream:
        stream.seek(max(0, result['bytes'] - 16000))
        tail = stream.read().decode('utf-8', 'replace')
    return dict(result, tail=tail, retainedBoundary='Last 16000 bytes; hash covers complete log')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runner', type=Path)
    parser.add_argument('--owned-root', required=True, type=Path)
    parser.add_argument('--binary', required=True, type=Path)
    parser.add_argument('--binding', required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    root = args.owned_root.resolve(strict=True)
    report = dict(schemaVersion=1, status='failed', baseline=BASELINE, gates=[],
                  inputIdentities={}, setup={}, cleanup=dict(owner='outer isolated launcher', receipt='launch-exit.json'))
    inputs = {}

    def verify(item):
        path = Path(item['path'])
        path = (path if path.is_absolute() else REPO / path).resolve(strict=True)
        observed = identity(path)
        if observed != dict(sha256=item['sha256'], bytes=item['bytes']):
            raise ValueError('Bound input changed: ' + str(path))
        inputs[str(path)] = observed
        return path

    try:
        binding = json.loads(args.binding.read_text())
        report['task'] = binding.get('task')
        inputs[str(args.binding.resolve())] = identity(args.binding)
        inputs[str(Path(__file__).resolve())] = identity(Path(__file__).resolve())
        if binding['baseline'] != BASELINE or binding.get('bunVersion','1.4.4') != '1.4.4':
            raise ValueError('Expected exact current fork and Bun 1.4.4')
        checkout = Path(binding['checkout']).resolve(strict=True)
        head = subprocess.run(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=10, check=True)
        if head.stdout.strip() != BASELINE:
            raise ValueError('Checkout revision differs from pinned fork')
        dirty = subprocess.run(['git', '-C', str(checkout), 'status', '--porcelain', '--untracked-files=no'], capture_output=True, text=True, timeout=15, check=True)
        if dirty.stdout.strip():
            raise ValueError('Pinned checkout has tracked modifications: ' + dirty.stdout[:2000])
        binary = verify(binding['binary'])
        if binary != args.binary.resolve(strict=True):
            raise ValueError('Requested binary differs from binding')
        for item in binding['pinnedSources']:
            verify(item)
        version = subprocess.run([str(binary), '--version'], capture_output=True, text=True, timeout=5, check=True)
        if version.stdout.strip() != binding.get('bunVersion','1.4.4') or version.stderr:
            raise ValueError('Pinned Bun version mismatch')
        names = binding['caseNames']
        if len(names)!=2 or len(set(names))!=2 or not all(isinstance(name,str) and name for name in names):
            raise ValueError('Expected exactly two distinct case names')
        if binding['outerCapSeconds']!=180:
            raise ValueError('Expected 180-second outer cap')
        gates = [dict(package='core',file='staged.test.ts',titles=names,staged=True)]
        if not gates:
            raise ValueError('No bound gates')
        if any(gate.get('staged', False) and index != len(gates)-1 for index,gate in enumerate(gates)):
            raise ValueError('Only the final gate may use tester staging')
        report['setup'] = dict(status='passed', checkout=str(checkout), revision=head.stdout.strip(), bunVersion=version.stdout.strip())
        for index,gate in enumerate(gates):
            gate_report = dict(index=index, status='failed', package=gate['package'], titles=gate['titles'], process={}, diagnostics={})
            report['gates'].append(gate_report)
            try:
                if gate['package'] != 'core':
                    raise ValueError('Unsupported test package')
                package = checkout / 'packages' / gate['package']
                relative = Path(gate['file'])
                if relative.is_absolute() or '..' in relative.parts:
                    raise ValueError('Gate file must be relative to its package')
                titles = gate['titles']
                if not titles or len(set(titles)) != len(titles) or not all(isinstance(title,str) and title for title in titles):
                    raise ValueError('Gate titles must be nonempty and unique')
                if gate.get('staged', False):
                    fixture = verify(binding['test'])
                    stage = verify(binding['stage'])
                    sys.dont_write_bytecode = True
                    spec = importlib.util.spec_from_file_location('storage_worktree_stage', stage)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    workspace = root / 'workspace'
                    if workspace.is_symlink() or not workspace.is_dir() or any(workspace.iterdir()):
                        raise ValueError('Tester staging requires the empty owned workspace')
                    file = Path(module.stage(fixture, workspace, package)).absolute()
                    if file.is_symlink() or not file.resolve(strict=True).is_relative_to(workspace) or not file.name.endswith('.test.ts'):
                        raise ValueError('Tester stage must return an owned regular test file')
                    if identity(file) != inputs[str(fixture)] or identity(fixture) != inputs[str(fixture)]:
                        raise ValueError('Tester stage changed fixture bytes')
                    inputs[str(file)] = identity(file)
                    gate_report['stagedTest'] = dict(path=str(file), **identity(file))
                else:
                    file = (package / relative).resolve(strict=True)
                    if not file.is_relative_to(package.resolve(strict=True)):
                        raise ValueError('Stock test escaped package')
                    if str(file) not in inputs:
                        raise ValueError('Stock gate file is not hash bound in pinnedSources')
                pattern = r'^(?:.* > )?(?:' + '|'.join(re.escape(title) for title in titles) + r')$'
                argv = [str(binary), 'test', '--timeout', '30000', str(file)]
                gate_report.update(argv=argv, cwd=str(package), file=str(file))
                paths = {name: root / f'gate-{index}-{name}.log' for name in ('stdout', 'stderr')}
                gate_started = time.monotonic()
                with paths['stdout'].open('xb') as stdout, paths['stderr'].open('xb') as stderr:
                    with subprocess.Popen(argv, cwd=package, env=os.environ.copy(), stdout=stdout, stderr=stderr) as child:
                        try:
                            child.wait(timeout=max(0.1,170-(time.monotonic()-started)))
                            timed_out = False
                        except subprocess.TimeoutExpired:
                            child.kill()
                            child.wait()
                            timed_out = True
                gate_report['process'] = dict(pid=child.pid, exitCode=child.returncode, reaped=child.poll() is not None, naturalExit=child.returncode==0 and not timed_out,
                                              timedOut=timed_out, elapsedSeconds=time.monotonic()-gate_started)
                actual = []
                totals = dict(passed=[], failed=[])
                for name,path in paths.items():
                    gate_report['diagnostics'][name] = capture(path)
                    # Parse every line before retaining a bounded diagnostic tail.
                    with path.open(encoding='utf-8', errors='replace') as log:
                        for line in log:
                            line = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', line)
                            match = re.match(r'^\s*\((pass|fail|skip|todo)\)\s+(.+?)(?:\s+\[[^\]]+\])?\s*$', line)
                            if match:
                                actual.append(dict(status=match[1], name=match[2].strip()))
                            for word,key in [('pass','passed'),('fail','failed')]:
                                match = re.match(r'^\s*(\d+) '+word+r'\s*$',line)
                                if match:totals[key].append(int(match[1]))
                passed_names = [item['name'] for item in actual if item['status']=='pass']
                matches = {title:sum(name==title or name.endswith(' > '+title) for name in passed_names) for title in titles}
                unchanged = all(identity(Path(path))==expected for path,expected in inputs.items())
                gate_report['summary'] = dict(expected=len(titles), totals=totals, caseResults=actual, matches=matches)
                gate_report['inputsUnchanged'] = unchanged
                if (child.returncode==0 and not timed_out and unchanged and child.poll() is not None
                    and totals['passed']==[len(titles)] and totals['failed']==[0]
                    and len(passed_names)==len(titles) and all(count==1 for count in matches.values())
                    and not any(item['status']=='fail' for item in actual)):
                    gate_report['status']='passed'
                else:
                    gate_report['failure']='Expected exact passing titles/counts, zero failures, clean exit and unchanged inputs'
            except Exception as error:
                gate_report['failure']=str(error)
                gate_report['failureType']=type(error).__name__
            if gate_report['status']!='passed':
                break
        if len(report['gates'])==len(gates) and all(gate['status']=='passed' for gate in report['gates']):
            report['status']='passed'
    except Exception as error:
        report['setup']=dict(status='failed', failure=str(error), failureType=type(error).__name__)
    report['inputIdentities']=inputs
    report['elapsedSeconds']=time.monotonic()-started
    (root/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='passed':
        print(json.dumps(dict(status=report['status'],setup=report['setup'],gates=[dict(index=g['index'],status=g['status'],failure=g.get('failure'),diagnostics=g.get('diagnostics')) for g in report['gates']])),file=sys.stderr)
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
