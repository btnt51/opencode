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


with tempfile.TemporaryDirectory(prefix='rollback-232-') as tmp:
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
    names = ['healthy','broken']
    doc['fixtures'] = {name:sha(fixture/(name+'.js')) for name in names}
    assert doc['fixtures']=={'healthy':'63c48bb1a9c6a5ed29a617de5dccaee42c03aaa0945ffa3aad7d16603b55274b','broken':'1a51a9b69cb89a1b69202f73eef4daf69f41cb9395c6905162daab5bef338abf'}
    package = owned / 'plugins'
    package.mkdir()
    packages = [package / name for name in names]
    doc['sources'] = [str(p) for p in packages]
    doc['control'] = 'control' in out.parent.name
    if doc['control']:
        (root/'allow').write_bytes(b'yes')
    lib = Path('rust/target/continuation-worktree/packages/plugin').resolve()
    modules = package / 'node_modules'
    (modules / '@opencode').mkdir(parents=True)
    (modules / '@opencode/plugin').symlink_to(lib, target_is_directory=True)
    (modules / 'effect').symlink_to((lib / 'node_modules/effect').resolve(), target_is_directory=True)
    for folder in packages:
        folder.mkdir()
        (folder/'server.js').write_bytes((fixture/(folder.name+'.js')).read_bytes())
        (folder/'package.json').write_text(json.dumps(dict(name='fixture-'+folder.name,version='1.0.0',type='module')))
    external = owned / 'trusted.json'
    external.write_text(json.dumps({'plugins': doc['sources']}))
    env['OPENCODE_CONFIG'] = str(external)
    def inputs():
        return {str(p.relative_to(owned)):sha(p) for p in [external,root/'allow',*(f/n for f in packages for n in ('server.js','package.json'))] if p.exists()}
    doc['inputs']=inputs()
    def markers():
        return {name:(root/(name+'.log')).read_text().splitlines() if (root/(name+'.log')).exists() else [] for name in names}
    doc['directory']=str(root)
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

            doc['version']=request('/api/info')[1]['version']
            assert doc['version']=='2.3.2'
            def inventory():
                status,body=request('/api/plugin',root)
                assert status==200
                return [p for p in body['data'] if p.get('source',{}).get('path') in doc['sources']]
            def entries(group,field):
                status,body=request('/api/'+group,root)
                assert status==200
                return [entry for entry in body['data'] if entry[field].startswith('fixture-')]
            end=time.monotonic()+35
            while True:
                plugins=inventory()
                commands=entries('command','name')
                if len(plugins)==2 and all(p['state']['status'] in ['active','failed'] for p in plugins):
                    if doc['control'] or any(p['state']['status']=='failed' for p in plugins):break
                if time.monotonic()>end:break
                time.sleep(.15)
            doc['at_inventory']=markers()
            for n in range(2):
                row=dict(plugins=inventory(),commands=entries('command','name'),integrations=entries('integration','id'))
                row['rpc']={name:request('/api/rpc/fixture.'+name+'/'+method,root,{'input':dict(probe=n)}) for name,method in [('healthy','check'),('broken','leaked')]}
                row['markers']=markers()
                doc['cases'].append(row)
                save()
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
            doc['inputs_after']=inputs()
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


print(doc['version'],doc['control'],doc['at_inventory'],doc['exit_code'], doc['remaining'], doc['final_markers'])
print(doc['cases'][0])
