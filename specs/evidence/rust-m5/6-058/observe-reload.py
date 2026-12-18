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


with tempfile.TemporaryDirectory(prefix='reload-232-') as tmp:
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

    fixture = Path(__file__).parent
    doc['fixtures'] = {v:sha(fixture/(v+'.js')) for v in 'AB'}
    package = owned / 'plugins' / 'callback'
    package.mkdir(parents=True)
    lib = Path('rust/target/continuation-worktree/packages/plugin').resolve()
    modules = package.parent / 'node_modules'
    (modules / '@opencode').mkdir(parents=True)
    (modules / '@opencode/plugin').symlink_to(lib, target_is_directory=True)
    (modules / 'effect').symlink_to((lib / 'node_modules/effect').resolve(), target_is_directory=True)
    def install(version, entry):
        data = (fixture / (version+'.js')).read_bytes()
        (package / entry).write_bytes(data)
        (package / 'package.json').write_text(json.dumps(dict(name='fixture-reload', version='1.0.0' if version=='A' else '2.0.0',type='module')))
        return dict(entry=entry, sha256=sha(package/entry), manifest=sha(package/'package.json'))
    initial = install('A','server.js')
    external = owned / 'trusted.json'
    external.write_text(json.dumps({'plugins': [str(package)]}))
    env['OPENCODE_CONFIG'] = str(external)
    config_hash = sha(external)

    def markers():
        log = root / 'reload.jsonl'
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    doc['directory'] = str(root)
    doc['source'] = str(package)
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
                req = urllib.request.Request(base + path, method='POST' if body or path=='/api/location/reload' else 'GET', data=json.dumps(body).encode() if body else None,
                                             headers={'Authorization': auth, 'Accept': 'application/json',
                                                      'Content-Type': 'application/json'})
                try:
                    with urllib.request.urlopen(req, timeout=45) as response:
                        return response.status, json.loads(response.read() or 'null')
                except urllib.error.HTTPError as error:
                    return error.code, json.loads(error.read())

            def phase(name, source):
                row=dict(name=name,source=source,before=markers())
                doc['cases'].append(row)
                if name!='initial':
                    row['reload']=request('/api/location/reload')
                    row['at_response']=markers()
                end=time.monotonic()+35
                while True:
                    status,body=request('/api/plugin',root)
                    inventory=[p for p in body['data'] if p.get('id')=='fixture.reload' or p.get('source',{}).get('path')==str(package)]
                    if inventory and inventory[0]['state']['status'] in ['active','failed']:break
                    if time.monotonic()>end:raise TimeoutError('no plugin')
                    time.sleep(.1)
                row['inventory']=inventory
                row['ready']=markers()
                row['rpc']={key:request('/api/rpc/fixture.reload/'+key,root,{'input':dict(phase=name)})for key in ['version','onlyA','onlyB']}
                row['after']=markers()
                row['unchanged']=source['sha256']==sha(package/source['entry']) and sha(external)==config_hash
                save()
                return row['rpc']['version'][1].get('output',{}).get('revision')
            doc['version']=request('/api/info')[1]['version']
            assert doc['version']=='2.3.2'
            assert phase('initial',initial)=='A'
            if phase('same',install('B','server.js'))=='A':
                (package/'server.js').rename(package/'index.js')
                phase('replacement',install('B','index.js'))
            doc['service_alive']=proc.poll() is None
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
            doc['final_markers']=markers()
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

for row in doc['cases']:
    print(row['name'],row.get('reload'),row['rpc'],row['after'])
print(doc['exit_code'], doc['remaining'], doc['final_markers'])
