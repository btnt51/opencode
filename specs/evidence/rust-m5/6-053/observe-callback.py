"""Одно наблюдение вызова пользовательского провайдера VCS в одноразовом репозитории в сети только с loopback."""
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
out = Path(sys.argv[1]) / 'original.json'
doc = dict(source_revision=binding['sourceRevision'], binary_sha256=binding['binary']['sha256'],
           platform=binding['platform'], observer_sha256=sha(Path(__file__)), network='loopback',
           git=subprocess.check_output(['git', '--version'], text=True).strip(), cases=[])


def save():
    serialized = json.dumps(doc, ensure_ascii=False, indent=2)
    assert password not in serialized and auth not in serialized
    out.write_text(serialized + '\n')


with tempfile.TemporaryDirectory(prefix='vcs-callback-232-') as tmp:
    owned = Path(tmp)
    root = owned / 'source'
    selected = owned / 'trees' / 'selected-a'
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

    fixture = Path(__file__).with_name('provider.ts')
    doc['plugin_sha256'] = sha(fixture)
    assert doc['plugin_sha256'] == '197baba10891f00c57e010200ea6e19325e4cfcd5d69e2d39d076056b4cc8c5d'
    package = owned / 'plugins' / 'callback'
    package.mkdir(parents=True)
    lib = Path('rust/target/continuation-worktree/packages/plugin').resolve()
    modules = package.parent / 'node_modules'
    (modules / '@opencode').mkdir(parents=True)
    (modules / '@opencode/plugin').symlink_to(lib, target_is_directory=True)
    (modules / 'effect').symlink_to((lib / 'node_modules/effect').resolve(), target_is_directory=True)
    (package / 'server.ts').write_bytes(fixture.read_bytes())
    (package / 'package.json').write_text(json.dumps({'name': 'test-vcs', 'version': '1.0.0', 'type': 'module',
                                                     'exports': {'./server': './server.ts'}}))
    external = owned / 'trusted.json'
    external.write_text(json.dumps({'plugins': [str(package)]}))
    env['OPENCODE_CONFIG'] = str(external)
    config_hash = sha(external)

    def marker(directory):
        path = directory / 'callback.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def git(directory, *args):
        return subprocess.check_output(['git', '--no-optional-locks', '-c', 'user.name=Fixture', '-c',
                                        'user.email=fixture@example.invalid', *args], cwd=directory,
                                       env=env, text=True, timeout=15).rstrip('\n')

    def snapshot(directory):
        return dict(head=git(directory, 'rev-parse', 'HEAD'), refs=git(directory, 'show-ref', '--heads').splitlines(),
                    index=sha(Path(git(directory, 'rev-parse', '--path-format=absolute', '--git-path', 'index'))),
                    status=[row for row in git(directory, 'status', '--porcelain=v1', '-uall').splitlines()
                            if row != '?? callback.jsonl'],
                    files={str(p.relative_to(directory)): sha(p) for p in sorted(directory.rglob('*'))
                           if '.git' not in p.relative_to(directory).parts and p.is_file()
                           and p != directory / 'callback.jsonl'})

    git(root, 'init', '-q', '-b', 'main')
    text = ''.join(f'line-{n:02d}\n' for n in range(20))
    (root / 'story.txt').write_text(text)
    (root / 'obsolete.txt').write_text('remove one\nremove two\n')
    git(root, 'add', '--', 'story.txt', 'obsolete.txt')
    git(root, 'commit', '-qm', 'A')
    git(root, 'branch', 'baseline-a')
    (root / 'main-only.txt').write_text('only on main\n')
    git(root, 'add', '--', 'main-only.txt')
    git(root, 'commit', '-qm', 'C')
    doc['source'] = str(root)
    doc['selected'] = str(selected)
    doc['initial_source'] = snapshot(root)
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

            def request(path, directory=None, body=None, query=None):
                if directory:
                    path += '?' + urllib.parse.urlencode({'location[directory]': str(directory), **(query or {})})
                req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body else None,
                                             headers={'Authorization': auth, 'Accept': 'application/json',
                                                      'Content-Type': 'application/json'})
                try:
                    with urllib.request.urlopen(req, timeout=45) as response:
                        return response.status, json.loads(response.read())
                except urllib.error.HTTPError as error:
                    return error.code, json.loads(error.read())

            def wait_provider(directory):
                deadline = time.monotonic() + 50
                while time.monotonic() < deadline:
                    status, reply = request('/api/vcs', directory)
                    if status == 200 and reply.get('data', {}).get('provider') == 'callback-vcs':
                        return reply
                    time.sleep(.2)
                raise RuntimeError('Git provider unavailable')

            def record(name, directory=selected, **query):
                initial = marker(directory)
                other = selected if directory == root else root
                untouched = marker(other)
                status, reply = request('/api/vcs/diff', directory, query=query)
                final = marker(directory)
                doc['cases'].append(dict(case=name, location='source' if directory == root else 'selected',
                                         query=query, http=status, body=reply, before=len(initial),
                                         calls=final[len(initial):], other_unchanged=untouched == marker(other),
                                         prior_unchanged=initial == final[:len(initial)]))
                save()

            doc['version'] = request('/api/info')[1]['version']
            assert doc['version'] == '2.3.2'
            project = request('/api/location', root)[1]['project']
            doc['create_request'] = {'projectID': project['id'], 'from': str(root), 'directory': str(selected.parent),
                                     'name': selected.name, 'branch': 'baseline-a'}
            doc['create_response'] = request('/api/worktree', body=doc['create_request'])
            save()
            assert doc['create_response'] == (200, {'directory': str(selected)})
            assert git(selected, 'rev-parse', 'HEAD') == git(root, 'rev-parse', 'baseline-a')
            doc['providers'] = [wait_provider(root), wait_provider(selected)]
            doc['before'] = dict(source=snapshot(root), selected=snapshot(selected))
            doc['before_markers'] = [marker(root), marker(selected)]
            save()
            record('source', root, mode='branch', base=git(root, 'rev-parse', 'baseline-a'),
                   context=7, untracked='folders')
            record('selected', selected, mode='committed', base='refs/heads/main', context=0, untracked='files')
            record('default', selected, mode='working')
            record('invalid', root, mode='unstaged')
            doc['after'] = dict(source=snapshot(root), selected=snapshot(selected))
            doc['markers'] = [marker(root), marker(selected)]
            doc['unchanged'] = doc['before'] == doc['after'] and config_hash == sha(external)
            doc['unchanged_plugin'] = sha(package / 'server.ts') == doc['plugin_sha256']
            doc['redacted'] = password not in json.dumps(doc) and auth not in json.dumps(doc)
            doc['service_alive'] = proc.poll() is None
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
doc['profile_removed'] = not owned.exists()
deadline = time.monotonic() + 3
while time.monotonic() < deadline:
    try:
        pid, _ = os.waitpid(-1, os.WNOHANG)
    except ChildProcessError:
        break
    if not pid:
        time.sleep(.025)
doc['remaining'] = [p.parent.name for p in Path('/proc').glob('[0-9]*/stat') if p.parent.name != str(os.getpid()) and p.exists()]
save()
print(doc['version'], len(doc['cases']), doc['unchanged'], doc['exit_code'], doc['profile_removed'], doc['remaining'])
for row in doc['cases']:
    print(row['case'], row['http'], len(row['calls']), row['body'].get('data') == [x['row'] for x in row['calls']])
assert doc['unchanged'] and doc['unchanged_plugin'] and doc['before_markers'] == [[], []]
assert all(row['prior_unchanged'] and row['other_unchanged'] for row in doc['cases'])
assert all(row['http'] == 200 and len(row['calls']) == 1 and row['body']['data'] == [row['calls'][0]['row']]
           for row in doc['cases'][:3])
assert doc['cases'][3]['http'] == 400 and not doc['cases'][3]['calls']
assert not doc['remaining'] and doc['profile_removed'] and doc['reaped'] and not doc['forced_kill']
