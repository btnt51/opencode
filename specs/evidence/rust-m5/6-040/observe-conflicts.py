"""Одно наблюдение коллизий рабочего дерева в одноразовом репозитории в сети только с loopback."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


binding = json.loads(Path('specs/evidence/rust-epic1-v232-reference/fork-linux-arm64-verified.json').read_bytes())
binary = Path(binding['binary']['path']).resolve()
assert sha(binary) == binding['binary']['sha256'] == '8dc3e064962c7c5cedfcbd2c80a550c6c5523fd692f2383a51fb41f1e8d5452f'
assert not json.loads(subprocess.check_output(['ip', '-j', 'route', 'show', 'default']))
assert [i['ifname'] for i in json.loads(subprocess.check_output(['ip', '-j', 'address', 'show']))] == ['lo']
out = Path(sys.argv[1])
doc = dict(source_revision=binding['sourceRevision'], binary_sha256=binding['binary']['sha256'],
           platform=binding['platform'], observer_sha256=sha(Path(__file__)), network='loopback',
           git=subprocess.check_output(['git', '--version'], text=True).strip())


def save():
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n')


with tempfile.TemporaryDirectory(prefix='worktree-conflict-232-') as tmp:
    owned = Path(tmp)
    root = owned / 'source'
    selected = owned / 'partial' / 'task-3'
    root.mkdir()
    env = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8', OPENCODE_DISABLE_MODELS_FETCH='1',
               OPENCODE_DISABLE_AUTOUPDATE='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1',
               GIT_TERMINAL_PROMPT='0', GIT_AUTHOR_DATE='2001-02-03T04:05:06Z',
               GIT_COMMITTER_DATE='2001-02-03T04:05:06Z')
    for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'TMPDIR'):
        folder = owned / key.lower()
        folder.mkdir(mode=0o700)
        env[key] = str(folder)
    env['OPENCODE_TEST_HOME'] = env['HOME']

    def git(directory, *args):
        return subprocess.check_output(['git', '--no-optional-locks', '-c', 'user.name=Fixture', '-c',
                                        'user.email=fixture@example.invalid', *args], cwd=directory,
                                       env=env, text=True, timeout=15).rstrip('\n')

    def snapshot(directory):
        return dict(head=git(directory, 'rev-parse', 'HEAD'), refs=git(directory, 'show-ref', '--heads').splitlines(),
                    index=sha(Path(git(directory, 'rev-parse', '--path-format=absolute', '--git-path', 'index'))),
                    status=git(directory, 'status', '--porcelain=v1', '-uall').splitlines(),
                    files={str(p.relative_to(directory)): sha(p) for p in sorted(directory.rglob('*'))
                           if '.git' not in p.relative_to(directory).parts and p.is_file()})

    git(root, 'init', '-q', '-b', 'main')
    keep = owned / 'keep'
    (root / 'sample.txt').write_text('A\n')
    git(root, 'add', '--', 'sample.txt')
    git(root, 'commit', '-qm', 'A')
    git(root, 'worktree', 'add', '--detach', '--', str(keep), 'HEAD')
    (keep / 'other.txt').write_text('preserve other checkout\n')
    (root / 'sample.txt').write_text('staged\n')
    git(root, 'add', '--', 'sample.txt')
    (root / 'sample.txt').write_text('unstaged\n')
    markers = []
    for group, count in [('partial', 2), ('full', 10)]:
        for i in range(1, count + 1):
            directory = owned / group / ('task' if i == 1 else f'task-{i}')
            directory.mkdir(parents=True)
            marker = directory / 'keep.txt'
            marker.write_text(f'{group}-{i}\n')
            markers.append(marker)

    doc['paths'] = dict(source=str(root), keep=str(keep), target=str(selected), partial=str(selected.parent),
                        full=str(owned / 'full'), invalid=str(owned / 'invalid'))

    def retained():
        return dict(source=snapshot(root), keep=snapshot(keep),
                    main=git(root, 'symbolic-ref', 'HEAD'), staged=git(root, 'show', ':sample.txt'),
                    markers={str(p.relative_to(owned)): sha(p) for p in markers},
                    occupied={str(p.parent.relative_to(owned)): sorted(x.name for x in p.parent.iterdir()) for p in markers})

    def listing():
        return git(root, 'worktree', 'list', '--porcelain').splitlines()

    doc['initial_files'] = retained()
    doc['initial_git'] = listing()
    doc['cases'] = []
    password = secrets.token_hex(24)
    auth = 'Basic ' + base64.b64encode(('opencode:' + password).encode()).decode()
    with tempfile.TemporaryFile() as logs:
        proc = subprocess.Popen([binary, 'serve', '--hostname', '127.0.0.1', '--port', '0'],
                                env={**env, 'OPENCODE_PASSWORD': password}, cwd=root,
                                stdin=subprocess.DEVNULL, stdout=logs, stderr=logs)
        try:
            until = time.monotonic() + 70
            while proc.poll() is None and time.monotonic() < until:
                match = re.search(rb'server listening on (http://127\.0\.0\.1:\d+)', os.pread(logs.fileno(), 1000000, 0))
                if match:
                    break
                time.sleep(.15)
            else:
                raise RuntimeError('server readiness')
            base = match[1].decode()

            def request(path, directory=None, body=None):
                if directory:
                    path += '?' + urllib.parse.urlencode({'location[directory]': str(directory)})
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                             headers={'Authorization': auth, 'Accept': 'application/json',
                                                      'Content-Type': 'application/json'})
                try:
                    with urllib.request.urlopen(req, timeout=45) as response:
                        raw = response.read()
                        return response.status, json.loads(raw)
                except urllib.error.HTTPError as error:
                    return error.code, json.loads(error.read())

            doc['version'] = request('/api/info')[1]['version']
            assert doc['version'] == '2.3.2'
            project = request('/api/location', root)[1]['project']
            pid = project['id']

            def inventory():
                code, result = request('/api/worktree?' + urllib.parse.urlencode({'projectID': pid}))
                assert code == 200
                return result

            doc['initial_inventory'] = inventory()
            for group, name, branch in [('partial', 'task', 'main'), ('full', 'task', 'main'),
                                        ('invalid', 'missing', 'missing-fixture-ref'),
                                        ('invalid', 'option', '--no-checkout')]:
                parent = owned / group
                body = dict(projectID=pid, directory=str(parent), name=name, branch=branch, **{'from': str(root)})
                status, result = request('/api/worktree', body=body)
                record = dict(group=group, request=body, status=status, reply=result, inventory=inventory(),
                              git=listing(), retained=retained(),
                              entries=sorted(p.name for p in parent.iterdir()) if parent.exists() else None)
                if selected.is_dir():
                    record['selected'] = snapshot(selected)
                    record['symbolic_exit'] = subprocess.run(['git', 'symbolic-ref', '--quiet', 'HEAD'],
                                                              env=env, cwd=selected, capture_output=True, timeout=10).returncode
                    record['sample'] = (selected / 'sample.txt').read_text()
                doc['cases'].append(record)
                save()
            doc['service_alive'] = proc.poll() is None and request('/api/info')[1]['version'] == doc['version']
            save()
        finally:
            doc['forced_kill'] = False
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
            try:
                proc.wait(20)
            except subprocess.TimeoutExpired:
                doc['forced_kill'] = True
                proc.kill()
                proc.wait(5)
            doc['exit_code'] = proc.returncode
            doc['reaped'] = proc.poll() is not None
            save()
    doc['after_stop'] = dict(retained=retained(), git=listing(), present=selected.exists())
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            break
        if not pid:
            time.sleep(.025)
    doc['remaining_before_cleanup'] = [p.parent.name for p in Path('/proc').glob('[0-9]*/stat')
                                      if p.parent.name != str(os.getpid()) and p.exists()]
    doc['tmp_after_stop'] = [p.name for p in (owned / 'tmpdir').iterdir()]
doc['profile_removed'] = not owned.exists()
save()
print(doc['version'],len(doc['cases']),doc['service_alive'],doc['exit_code'],doc['profile_removed'],doc['remaining_before_cleanup'])
for row in doc['cases']:
    print(row['group'], row['status'], row['reply'], row['retained'] == doc['initial_files'])
