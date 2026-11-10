"""Plugin-specific fixture/capture adapter over the accepted lifecycle transport."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import selectors
import subprocess
import time

LIFECYCLE = Path(__file__).resolve().parent.parent / 'cli-lifecycle'
spec = importlib.util.spec_from_file_location('accepted_plugin_transport', LIFECYCLE / 'capture.py')
transport = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transport)
manifest = None

# Reuse accepted CLI execution and reaping, with plugin-only persistent-server
# controls. The accepted agent and its dispatch loop remain immutable.
AGENT = r'''
import sys
from pathlib import Path
source = Path(sys.argv[1]).read_text()
# Importing executes the accepted stdin loop. Reuse only its definitions and
# initialization, with a unique checked boundary before that loop begins.
boundary = "emit(dict(event='boot'"
if source.count(boundary) != 1: raise ValueError('accepted agent boundary changed')
exec(compile(source.split(boundary, 1)[0], sys.argv[1], 'exec'))
import threading
server = None
streams = [bytearray(), bytearray()]
limited = False
threads = []
accepted_reap = reap
def reap(active=()):
    accepted_reap(list(active) + ([server.pid] if server else []))
def drain(pipe, index):
    global limited
    while True:
        data = pipe.read(65536)
        if not data: break
        available = LIMIT - len(streams[index])
        streams[index].extend(data[:available])
        if len(data) > available:
            limited = True
            server.kill()
    pipe.close()
def launch(request):
    global server, started, threads
    profile = request['profile']
    started = time.monotonic()
    server = subprocess.Popen([profile['executable'], '--no-env-file', '--preload', request['preload'], profile['entrypoint'], 'serve', '--service'], env=dict(os.environ), cwd='/sandbox/cwd', stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    threads = [threading.Thread(target=drain, args=(pipe, index), daemon=True) for index, pipe in enumerate([server.stdout, server.stderr])]
    for thread in threads: thread.start()
    return dict(namespace_pid=server.pid)
def finish():
    if server.poll() is None: server.terminate()
    timed_out = False
    try: code = server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        timed_out = True
        server.kill()
        code = server.wait()
    for thread in threads: thread.join(timeout=1)
    if any(thread.is_alive() for thread in threads): raise ValueError('undrained server output')
    return dict(stdout_base64=base64.b64encode(streams[0]).decode(), stderr_base64=base64.b64encode(streams[1]).decode(), exit_code=code if code >= 0 else None, signal=signal.Signals(-code).name if code < 0 else None, timed_out=timed_out, output_limited=limited, elapsed_ms=int((time.monotonic()-started)*1000))
def request_plugin_http(request):
    started = time.monotonic(); status = None; body = b''; error = None; connection = None
    chunks = []
    try:
        parsed = urlsplit(request['url'])
        if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', '127.0.0.2', '::1'): raise ValueError('nonprivate destination')
        deadline = started + request['timeout_ms']/1000
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=max(.001, deadline-time.monotonic()))
        connection.request('GET', parsed.path + '?' + request['query'], headers=dict(request['headers']))
        if connection.sock: connection.sock.settimeout(max(.001, deadline-time.monotonic()))
        response = connection.getresponse(); status = response.status
        while True:
            if time.monotonic() >= deadline: raise TimeoutError()
            if connection.sock: connection.sock.settimeout(max(.001, deadline-time.monotonic()))
            chunk = response.read1(min(65536, LIMIT + 1 - sum(map(len, chunks))))
            if not chunk: break
            chunks.append(chunk)
            if sum(map(len, chunks)) > LIMIT: error = 'output_limit'; break
        body = b''.join(chunks)[:LIMIT]
    except (TimeoutError, socket.timeout): error = 'timeout'
    except (OSError, http.client.HTTPException, ValueError): error = 'transport'
    finally:
        body = b''.join(chunks)[:LIMIT]
        if connection: connection.close()
    return dict(status=status, body_base64=base64.b64encode(body).decode(), error=error, elapsed_ms=int((time.monotonic()-started)*1000))
emit(dict(event='boot', namespace_pid=os.getpid(), pid_namespace=os.readlink('/proc/self/ns/pid'), network_namespace=os.readlink('/proc/self/ns/net')))
for line in sys.stdin:
    try:
        request = json.loads(line); reap([server.pid] if server else ())
        if request['action'] == 'cli': result = cli(request)
        elif request['action'] == 'server': result = launch(request)
        elif request['action'] == 'server_finish': result = finish()
        elif request['action'] == 'plugin_http': result = request_plugin_http(request)
        else: raise ValueError('unknown action')
        emit(dict(event='result', value=result))
    except Exception: emit(dict(event='failure', code='capture_failed'))
'''


class Scenario(transport.Scenario):
    def __init__(self, fixture, report, supervisor, command, state, env, deadline):
        self.fixture = fixture
        self.id = fixture['case_id']
        self.profiles = {item['id']: item for item in report['identity']['profiles']}
        self.source_preload = next((item['realpath'] for item in report['identity']['resolved_dependencies'] if item['specifier'] == '@opentui/solid/preload' and item['from'] == str(Path(report['identity']['baseline_root']) / 'packages/cli')), None)
        if self.source_preload is None:
            raise transport.Failure('identity_unverified')
        self.supervisor = supervisor
        self.seen = {}
        self.cli_pids = set()
        self.fixture_pids = set()
        self.controller = None
        self.namespace = None
        self.network = None
        self.cli_number = 0
        self.operations = []
        self.buffer = bytearray()
        self.stderr = bytearray()
        self.epoch = time.monotonic()
        self.deadline = min(self.epoch + 600, deadline)
        self.attempted = False
        self.pending = []
        self.mappings = []
        self.server_operation = None
        self.lifetime_start = set(supervisor.observed)
        argv = command(self.id, runtime=True)
        self.directory = state / self.id / 'sandbox'
        for item in fixture['files']:
            destination = self.directory / Path(item['sandbox_path']).relative_to('/sandbox')
            data = Path(item['source_path']).read_bytes()
            if hashlib.sha256(data).hexdigest() != item['sha256']:
                raise transport.Failure('fixture_unverified')
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as handle:
                handle.write(data)
            destination.chmod(item['mode'])
        (self.directory / 'markers').mkdir(exist_ok=True)
        # Only C05 extends the ordinary allowlist; no inherited overlay is admitted.
        environment = dict(env)
        if self.id == 'C05':
            environment['OPENCODE_CLI_CONFIG_CONTENT'] = '{"plugins":[]}'
        self.environment = environment
        self.child = subprocess.Popen(argv + ['/usr/bin/python3', '-I', '-B', '-c', AGENT, str(LIFECYCLE / 'agent.py')], env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        supervisor.active.add(self.child)
        supervisor.roots.pop(self.child.pid, None)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.child.stdout, selectors.EVENT_READ, 'stdout')
        self.selector.register(self.child.stderr, selectors.EVENT_READ, 'stderr')
        boot = self.message()
        if boot.get('event') != 'boot':
            raise transport.Failure('capture_failed')
        self.namespace = boot['pid_namespace']
        self.ownership_label = self.id + ':' + self.namespace
        self.network = boot['network_namespace']
        self.collect()
        controllers = [item for item in self.seen.values() if item['namespace_pid'] == boot['namespace_pid'] and item['alive']]
        if len(controllers) != 1:
            raise transport.Failure('capture_failed')
        self.controller = transport.generation(controllers[0])
        self.controller_namespace = dict(pid=controllers[0]['namespace_pid'], start_identity=controllers[0]['start_identity'])
        self.mappings.append(dict(namespace=self.controller_namespace, host=self.controller, parent_host=transport.generation(transport.proc(controllers[0]['parent_pid'])), role='control', capture_id=None, operation_id=None))
        self.case = dict(id=self.id, fixture=self.id, namespace_id=self.ownership_label, steps=[], operations=self.operations)

    def launch_server(self):
        result = self.rpc(dict(action='server', profile=self.profiles['s'], preload=self.source_preload))
        self.collect()
        matches = [item for item in self.seen.values() if item['namespace_pid'] == result['namespace_pid'] and item['alive']]
        if len(matches) != 1:
            raise transport.Failure('capture_failed')
        measured = matches[0]
        identity = dict(pid=measured['namespace_pid'], start_identity=measured['start_identity'])
        self.server_operation = dict(id=self.id + '-server-launch', case_id=self.id, phase='run', namespace_id=self.ownership_label, kind='server_launch', profile_id='s', argv=['serve', '--service'], cwd='/sandbox/cwd', process_identity=identity, stdout_base64='', stderr_base64='', exit_code=None, signal=None, timed_out=False, output_limited=False, elapsed_ms=0)
        self.operations.append(self.server_operation)
        self.mappings.append(dict(namespace=identity, host=transport.generation(measured), parent_host=self.controller, role='server', capture_id=None, operation_id=self.server_operation['id']))
        deadline = min(self.deadline, time.monotonic() + 15)
        while time.monotonic() < deadline:
            registration = self.registration()
            if registration and registration['pid'] == identity['pid'] and self.daemon():
                return
            self.collect()
            time.sleep(.02)
        raise transport.Failure('capture_failed')

    def inventory_ready(self, data, step):
        if not any(item.get('id') == 'opencode.plan' and item.get('features', {}).get('server') is True and item.get('source', {}).get('type') == 'builtin' and item.get('state', {}).get('status') == 'active' for item in data):
            return False
        for package in self.fixture['packages']:
            if package['runtime'] in ['tui', 'none']:
                if any(item.get('source', {}).get('target') == package['target'] for item in data):
                    return False
                continue
            source = dict(type='local', path=package['server_path']) if package['key'] in ['J', 'TS'] else dict(type='package', target=package['target'])
            matches = [item for item in data if all(item.get('source', {}).get(key) == value for key, value in source.items())]
            if len(matches) != 1:
                return False
            item = matches[0]
            if item.get('features', {}).get('server') is not True:
                return False
            if package['runtime'] == 'invalid':
                if 'id' in item or 'version' in item['source'] or item['state'].get('status') != 'failed' or not isinstance(item['state'].get('error'), str) or not item['state']['error']:
                    return False
                continue
            if item.get('id') != package['id'] or item['state'].get('status') != 'active':
                return False
            if source['type'] == 'package':
                repo = next((repo for repo in self.fixture['repositories'] if repo['key'] == package['repository_key']), None)
                version = repo['revision_b' if self.id == 'U01' and step['id'] >= 'U01-05' else 'revision_a'] if repo else package['version']
                if item['source'].get('version') != version:
                    return False
        return True

    def prepare_inventory(self, step):
        if self.server_operation is None:
            self.launch_server()
        deadline = min(self.deadline, time.monotonic() + 15)
        attempt = 0
        while time.monotonic() < deadline:
            attempt += 1
            for endpoint in ['integration', 'plugin']:
                registration = self.registration()
                if not registration or not self.daemon():
                    raise transport.Failure('capture_failed')
                remaining = int((deadline - time.monotonic()) * 1000)
                if remaining <= 0:
                    raise transport.Failure('capture_timeout')
                result = self.rpc(dict(action='plugin_http', url=registration['url'] + '/api/' + endpoint, query='location%5Bdirectory%5D=%2Fsandbox%2Fcwd', headers=[['authorization', 'Basic ' + transport.encoded(('opencode:' + registration['password']).encode())], ['accept-encoding', 'identity']], timeout_ms=min(5000, remaining)))
                self.operations.append(dict(id=step['id'] + '-ready-' + str(attempt).zfill(4) + '-' + endpoint, case_id=self.id, phase='run', namespace_id=self.ownership_label, kind='http_preparation', capture_id=step['id'], attempt=attempt, endpoint=endpoint, process_identity=self.controller_namespace, request=dict(method='GET', path='/api/' + endpoint, location=dict(directory='/sandbox/cwd'), authentication='owned_service'), result=result))
                if result['error'] is not None or result['status'] != 200 or time.monotonic() > deadline:
                    raise transport.Failure('capture_failed')
                try:
                    value = json.loads(base64.b64decode(result['body_base64']))
                    if not isinstance(value, dict) or not isinstance(value.get('location'), dict) or value['location'].get('directory') != '/sandbox/cwd' or not isinstance(value.get('data'), list):
                        raise ValueError('invalid envelope')
                    if endpoint == 'plugin' and any(not isinstance(item, dict) or not isinstance(item.get('source'), dict) or not isinstance(item.get('features'), dict) or not isinstance(item.get('state'), dict) for item in value['data']):
                        raise ValueError('invalid inventory')
                except (ValueError, TypeError):
                    raise transport.Failure('capture_failed')
            if self.inventory_ready(value['data'], step):
                return
            time.sleep(min(.05, max(0, deadline - time.monotonic())))
        raise transport.Failure('capture_timeout')

    def close(self):
        try:
            if self.server_operation is not None:
                self.server_operation.update(self.rpc(dict(action='server_finish')))
                if self.server_operation['timed_out'] or self.server_operation['output_limited']:
                    raise transport.Failure('capture_failed')
        finally:
            super().close()

    def snapshot(self):
        files = []
        for path in sorted(set(self.fixture['config_files'] + self.fixture['marker_files'])):
            target = self.directory / Path(path).relative_to('/sandbox')
            try:
                metadata = target.lstat()
                if target.is_symlink() or not target.is_file():
                    raise transport.Failure('capture_failed')
                data = target.read_bytes()
                files.append(dict(path=path, mode=metadata.st_mode & 0o7777, bytes_base64=transport.encoded(data), sha256=hashlib.sha256(data).hexdigest()))
            except FileNotFoundError:
                files.append(dict(path=path, mode=None, bytes_base64=None, sha256=None))
        return dict(files=files)

    def invocation(self, argv, profile):
        previous = set(self.seen)
        result = self.rpc(dict(action='cli', members=[dict(profile=profile, argv=argv, preload=self.source_preload if profile['id'] == 's' else None)], epoch=self.epoch))[0]
        self.collect()
        processes = [item for key, item in self.seen.items() if key not in previous and item['namespace_pid'] in self.cli_pids]
        if len(processes) != 1:
            raise transport.Failure('capture_failed')
        measured = processes[0]
        try:
            parent = transport.generation(transport.proc(measured['parent_pid']))
        except OSError:
            parent = next((transport.generation(item) for item in self.seen.values() if item['pid'] == measured['parent_pid']), None)
        mapping = dict(namespace=dict(pid=measured['namespace_pid'], start_identity=measured['start_identity']), host=transport.generation(measured), parent_host=parent)
        self.mappings.append(mapping)
        return result, mapping['namespace']

    def advance(self, step):
        change = step['advance_before']
        repo = next(item for item in self.fixture['repositories'] if item['key'] == change['repository_key'])
        ref = self.directory / Path(repo['sandbox_path']).relative_to('/sandbox') / '.git/refs/heads/moving'
        before = ref.read_text().strip()
        if before != change['from']:
            raise transport.Failure('fixture_unverified')
        argv = ['-c', 'core.hooksPath=/sandbox/empty-hooks', '-c', 'safe.directory=' + repo['sandbox_path'], '-C', repo['sandbox_path'], 'update-ref', 'refs/heads/moving', change['to'], change['from']]
        # Accepted RPC emits launch before draining; the observed generation is
        # shared by the short Python launcher and exec'd Git process.
        launcher = 'import os,time;time.sleep(.05);os.execv("/usr/bin/git",' + repr(['/usr/bin/git'] + argv) + ')'
        result, identity = self.invocation(['-I', '-B', '-c', launcher], dict(id='git', executable='/usr/bin/python3'))
        self.mappings[-1].update(role='git', capture_id=None, operation_id=step['id'] + '-advance')
        after = ref.read_text().strip()
        self.operations.append(dict(id=step['id'] + '-advance', case_id=self.id, phase='run', namespace_id=self.ownership_label, kind='git', argv=argv, cwd='/sandbox/cwd', process_identity=identity, exit_code=result['exit_code'], stdout_base64=result['stdout_base64'], stderr_base64=result['stderr_base64'], elapsed_ms=result['elapsed_ms'], repository_key=repo['key'], before_revision=before, after_revision=after))
        if result['exit_code'] != 0 or result['signal'] or result['timed_out'] or result['output_limited'] or after != change['to']:
            raise transport.Failure('capture_failed')

    def markers(self, step):
        # Admission itself does not load a server plugin. Observe activation only
        # on real inventory/check/update calls, without adding application polls.
        if step['argv'][1:2] not in [['list'], ['check'], ['update']]:
            return
        for package in self.fixture['packages']:
            if package['id'] is None:
                continue
            path = '/sandbox/markers/' + package['key'].lower() + '.json'
            revision = 'b' if self.id == 'U01' and step['id'] >= 'U01-04' else 'a'
            expected = (json.dumps(dict(id=package['id'], revision=revision, options=package['options']), indent=2) + '\n').encode()
            digest = hashlib.sha256(expected).hexdigest()
            target = self.directory / Path(path).relative_to('/sandbox')
            started = time.monotonic()
            observed = None
            while time.monotonic() - started < 5:
                if target.is_file():
                    observed = hashlib.sha256(target.read_bytes()).hexdigest()
                    if observed == digest:
                        break
                self.collect()
                time.sleep(.02)
            self.operations.append(dict(id=step['id'] + '-marker-' + package['key'], case_id=self.id, phase='run', namespace_id=self.ownership_label, kind='marker_wait', path=path, expected_sha256=digest, observed_sha256=observed, elapsed_ms=max(0, int((time.monotonic() - started) * 1000))))

    def execute(self):
        for step in self.fixture['steps']:
            if step['advance_before'] is not None:
                self.advance(step)
            if step['argv'][1:2] in [['list'], ['check'], ['update']]:
                self.prepare_inventory(step)
            before = self.snapshot()
            result, identity = self.invocation(step['argv'], self.profiles['s'])
            self.mappings[-1].update(role='cli', capture_id=step['id'], operation_id=None)
            self.markers(step)
            self.case['steps'].append(dict(id=step['id'], argv=step['argv'], qualification='unproven', stdout_base64=result['stdout_base64'], stderr_base64=result['stderr_base64'], exit_code=result['exit_code'], signal=result['signal'], timed_out=result['timed_out'], output_limited=result['output_limited'], elapsed_ms=result['elapsed_ms'], process_identity=identity, before=before, after=self.snapshot()))
            if result['timed_out']:
                raise transport.Failure('capture_timeout')
            if result['output_limited']:
                raise transport.Failure('capture_output_limit')


def run(report, supervisor, command, state, env, failure):
    transport.Failure = failure
    deadline = time.monotonic() + 3600
    ownership = {}
    observations = []
    try:
        for fixture in manifest['fixtures']:
            if time.monotonic() > deadline:
                raise failure('capture_timeout')
            scenario = None
            try:
                scenario = Scenario(fixture, report, supervisor, command, state, env, deadline)
                report['cases'].append(scenario.case)
                scenario.execute()
            finally:
                if scenario:
                    try:
                        scenario.collect()
                        scenario.close()
                    finally:
                        namespace_init = next((transport.generation(item) for item in scenario.seen.values() if item['namespace_pid'] == 1), None)
                        lifetime = set(supervisor.observed) - scenario.lifetime_start
                        observations.append(dict(case_id=scenario.id, namespace_id=scenario.ownership_label, controller_host=scenario.controller, namespace_host=namespace_init, mappings=scenario.mappings, observed_processes=[scenario.seen[key] for key in sorted(scenario.seen)], lifetime_generations=[dict(pid=pid, start_identity=start) for pid, start in sorted(lifetime)]))
                        # The accepted supervisor discovers outer launchers and
                        # late descendants during stop as well as ordinary polls.
                        # Bind its measured generations within this sequential
                        # case lifetime, never by a recyclable namespace inode.
                        for key in lifetime | set(scenario.seen):
                            ownership[key] = scenario.ownership_label
                        report.setdefault('_path_namespaces', {})[str(state / fixture['case_id'])] = scenario.ownership_label
    finally:
        report['_process_namespaces'] = {str(pid) + ':' + str(start): namespace for (pid, start), namespace in ownership.items()}
        report['_producer_observations'] = observations
