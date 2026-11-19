import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

evidence = Path('specs/evidence/rust-m0r2-platform-tuples').resolve()
prior = json.loads((evidence / 'build-N01-attempt2-intent.json').read_text())
interrupted = json.loads((evidence / 'build-N01-attempt2-interrupted.json').read_text())
toolchain = json.loads((evidence / 'toolchain-N01-attempt1.json').read_text())
cwd = Path(prior['cwd'])
source = cwd.parents[1]
root = Path(prior['environment']['TMPDIR']).parent
case = root / 'node-attempt5-work'
outdir = root / 'node-attempt5'
attempt = 5

def bind(path):
    with path.open('rb') as inp:
        digest = hashlib.file_digest(inp, 'sha256').hexdigest()
    return {'path': str(path), 'sha256': digest, 'bytes': path.stat().st_size}

def save(name, value):
    path = evidence / (name + '.json')
    tmp = path.with_suffix('.json.tmp')
    with tmp.open('x', encoding='utf-8') as file:
        json.dump(value, file, indent=2)
        file.write('\n')
        file.flush()
        os.fsync(file.fileno())
    tmp.replace(path)

def anchors():
    return {path: bind(source / path)['sha256'] for path in prior['source_sha256_before']}

def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def execute(name, argv, timeout, environment):
    started = time.monotonic()
    record = {'task': 'M0.36.r02', 'tupleID': 'N01', 'attempt': attempt, 'id': name,
              'baselineCommit': prior['baselineCommit'], 'argv': argv,
              'capSeconds': timeout, 'cwd': str(cwd), 'startedAt': timestamp(),
              'isolation': isolation}
    save(name + '-intent', record)
    output = evidence / (name + '.stdout')
    errors = evidence / (name + '.stderr')
    expired = False
    with output.open('xb') as stdout, errors.open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=cwd, env=environment, start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
        identity = Path(f'/proc/{process.pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
        save(name + '-spawn', {'pid': process.pid, 'pgid': os.getpgid(process.pid), 'procStartTicks': identity})
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            expired = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait(timeout=10)
    record.update(exitCode=code if code >= 0 else None, signal=-code if code < 0 else None,
                  timedOut=expired, reaped=True, elapsedMs=round((time.monotonic()-started)*1000),
                  stdout=bind(output), stderr=bind(errors))
    save(name, record)
    return record, output

isolation = {'namespaces': {name: os.readlink('/proc/self/ns/' + name) for name in ('user','mnt','pid','net')},
             'routes': Path('/proc/net/route').read_text(),
             'netInterfaces': sorted(line.split(':', 1)[0].strip() for line in Path('/proc/net/dev').read_text().splitlines()[2:])}
assert len(isolation['routes'].strip().splitlines()) == 1
assert isolation['netInterfaces'] == ['lo']
case.mkdir(exist_ok=False)
assert anchors() == prior['source_sha256_before']
bundle = cwd / 'dist-node/opencode.mjs'
node = Path(toolchain['node']['path'])
assert bind(bundle)['sha256'] == interrupted['bundle']['sha256']
assert bind(node)['sha256'] == toolchain['node']['sha256']
preserved = root / 'node-attempt4-work/attempt2-dist-node'
assert bind(preserved / bundle.name)['sha256'] == interrupted['bundle']['sha256']
environment = prior['environment'].copy()
for variable, subdir in [('XDG_CONFIG_HOME','config'),('XDG_STATE_HOME','state'),
                         ('XDG_DATA_HOME','data'),('XDG_CACHE_HOME','cache'),
                         ('TMPDIR','tmp'),('OPENCODE_TEST_HOME','home')]:
    directory = case / subdir
    directory.mkdir()
    environment[variable] = str(directory)
save('n01-attempt5-inputs', {'bundle': bind(bundle), 'node': bind(node), 'preservedBundle': bind(preserved / bundle.name),
                            'sourceBefore': anchors(), 'environment': environment, 'isolation': isolation})
flags = ['--experimental-ffi','--use-system-ca','--disable-warning=ExperimentalWarning']
version = json.loads((evidence / 'diagnostic-N01-attempt4-version.json').read_text())
prior_inputs = json.loads((evidence / 'n01-attempt4-inputs.json').read_text())
assert version['exitCode'] == 0 and not version['timedOut'] and version['reaped']
assert version['argv'] == [str(node), *flags, str(bundle), '--version']
assert prior_inputs['bundle'] == bind(bundle) and prior_inputs['node'] == bind(node)
assert bind(Path(version['stdout']['path'])) == version['stdout']
assert bind(Path(version['stderr']['path'])) == version['stderr']
assert Path(version['stdout']['path']).read_bytes() == b'opencode2-node v2.0.16\n'
assert version['stderr']['bytes'] == 0
save('n01-attempt5-reused-version', {'attempt': 4, 'receipt': bind(evidence / 'diagnostic-N01-attempt4-version.json'),
                                     'outcome': 'exact Node bundle --version validated under v1.2; attempt4 remains unsuccessful'})
name = 'diagnostic-N01-attempt5-help'
result, stdout = execute(name, [str(node), *flags, str(bundle), '--help'], 30, environment)
success = result['exitCode'] == 0 and not result['timedOut'] and stdout.stat().st_size > 0
print(name, 'PASS' if success else 'FAIL', flush=True)
if not success:
    raise SystemExit(1)
argv = prior['argv'][:-1] + [f'--outdir={outdir}']
result, stdout = execute('build-N01-attempt5', argv, 600, environment)
if result['exitCode'] != 0 or result['timedOut']:
    print('stock N01 build failed', flush=True)
    raise SystemExit(1)
package = outdir / 'cli-node-linux-arm64/package.json'
binary = outdir / 'cli-node-linux-arm64/bin/opencode2-node'
metadata = json.loads(package.read_text())
after = anchors()
assert after == prior['source_sha256_before'] and metadata['version'] == '2.0.16'
save('build-N01-attempt5-artifact', {'artifact': bind(binary), 'package': bind(package), 'appVersion': metadata['version'],
                                     'webIndex': bind(source / 'packages/app/dist/index.html'), 'sourceAfter': after})
print('stock N01 build PASS', flush=True)
