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
        self.child = subprocess.Popen(argv + ['/usr/bin/python3', '-I', '-B', str(LIFECYCLE / 'agent.py')], env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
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
        self.case = dict(id=self.id, fixture=self.id, namespace_id=self.ownership_label, steps=[], operations=self.operations)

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
                    scenario.collect()
                    scenario.close()
                    namespace_init = next((transport.generation(item) for item in scenario.seen.values() if item['namespace_pid'] == 1), None)
                    observations.append(dict(case_id=scenario.id, namespace_id=scenario.ownership_label, controller_host=scenario.controller, namespace_host=namespace_init, mappings=scenario.mappings, observed_processes=[scenario.seen[key] for key in sorted(scenario.seen)]))
                    for key in scenario.seen:
                        ownership[key] = scenario.ownership_label
                    ownership[(scenario.child.pid, supervisor.roots.get(scenario.child.pid))] = scenario.ownership_label
                    report.setdefault('_path_namespaces', {})[str(state / fixture['case_id'])] = scenario.ownership_label
    finally:
        report['_process_namespaces'] = {str(pid) + ':' + str(start): namespace for (pid, start), namespace in ownership.items()}
        report['_producer_observations'] = observations
