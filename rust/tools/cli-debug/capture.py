"""Debug-only discovery over immutable accepted auth and lifecycle boundaries."""
import base64
import importlib.util
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

directory = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('accepted_debug_auth', directory.parent / 'cli-auth' / 'capture.py')
auth = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)
transport = auth.transport
plugin = auth.plugin
manifest = None
boot = "emit(dict(event='boot', namespace_pid="
if plugin.AGENT.count(boot) != 1:
    raise ValueError('accepted boot boundary changed')
plugin.AGENT = plugin.AGENT.replace(boot, directory.joinpath('agent.py').read_text() + '\n' + boot)
route = "elif request['action'] == 'reserved_port': result = reserved_port(request)"
if plugin.AGENT.count(route) != 1:
    raise ValueError('accepted dispatch boundary changed')
plugin.AGENT = plugin.AGENT.replace(route, route + "\n        elif request['action'] == 'explicit_server': result = explicit_launch(request)\n        elif request['action'] == 'explicit_finish': result = explicit_finish()")


class Scenario(auth.Scenario):
    def __init__(self, *args):
        self.explicit_capture = None
        super().__init__(*args)
        if self.environment != self.fixture['server_launch_environment']:
            raise transport.Failure('fixture_unverified')
        self.case.update(probe_id=self.fixture['probe_id'], subcase_id=self.fixture['subcase_id'], status='incomplete', failure_code=None, ordered_actions=[dict(id=step['id'], kind=step['kind'], literal_inputs=step, status='not_attempted', failure_code=None) for step in self.fixture['steps']])

    def substitute(self, value, password=False):
        if isinstance(value, str):
            value = value.replace('{{explicit_url}}', (self.explicit_registration() or {}).get('url', '{{explicit_url}}'))
        return super().substitute(value, password)

    def explicit_registration(self):
        path = self.directory / 'explicit-state/opencode/service-local.json'
        if not path.is_file():
            return None
        return json.loads(path.read_bytes())

    def launch(self, step, index):
        super().launch(step, index)
        self.server_capture['environment'] = self.environment
        self.server_capture['before'] = self.launch_before
        self.server_capture['after'] = self.snapshot()

    def launch_explicit(self, step, index):
        before = self.snapshot()
        result = self.rpc(dict(action='explicit_server', profile=self.profiles['s'], preload=self.source_preload, environment_overlay=step['environment_overlay']))
        self.collect()
        matches = [item for item in self.seen.values() if item['namespace_pid'] == result['namespace_pid'] and item['alive']]
        if len(matches) != 1:
            raise transport.Failure('capture_failed')
        measured = matches[0]
        identity = dict(pid=measured['namespace_pid'], start_identity=measured['start_identity'])
        capture = dict(id=step['id'], sequence_index=index, kind='explicit_server_launch', argv=step['argv'], environment=dict(self.environment, **step['environment_overlay']), cwd='/sandbox/cwd', process_identity=identity, before=before, result=None)
        self.explicit_capture = capture
        self.operations.append(capture)
        self.mappings.append(dict(namespace=identity, host=transport.generation(measured), parent_host=self.controller, role='server', capture_id=None, operation_id=step['id']))
        deadline = min(self.deadline, time.monotonic() + 15)
        while time.monotonic() < deadline:
            self.collect()
            registration = self.explicit_registration()
            if registration and registration['pid'] == identity['pid']:
                capture['after'] = self.snapshot()
                return
            time.sleep(.02)
        raise transport.Failure('capture_timeout')

    def request(self, step, index):
        registration = self.explicit_registration() if step['target'] == 'explicit' else self.registration()
        if not registration:
            raise transport.Failure('capture_failed')
        before = self.snapshot()
        parsed = urlsplit(step['path'])
        result = self.rpc(dict(action='plugin_http', url=registration['url'] + parsed.path, query=parsed.query, method='GET', body_base64='', headers=[['authorization', 'Basic ' + base64.b64encode(('opencode:' + registration['password']).encode()).decode()], ['accept-encoding', 'identity']], timeout_ms=step.get('timeout_ms', 10000)))
        capture = dict(id=step['id'], sequence_index=index, kind='http', method='GET', url=registration['url'] + step['path'], path=step['path'], target=step['target'], authentication='owned_service', body_base64='', before=before, result=result, after=self.snapshot(), process_identity=self.controller_namespace)
        self.operations.append(capture)
        if 'action_id' in step:
            capture.update(action_id=step['action_id'], startup_attempt=step['startup_attempt'])
        if result['error']:
            raise transport.Failure('capture_' + result['error'])
        if manifest['task'] == 'M0-R1-CLI-DEBUG-REFERENCE' and step['path'].startswith('/api/plugin?'):
            if result['status'] != 200:
                raise transport.Failure('activation_boundary_failed')
            inventory = json.loads(base64.b64decode(result['body_base64']))['data']
            states = {item['id']: item.get('state', {}).get('status') for item in inventory}
            if 'failed' in states.values() or not all(states.get(identifier) == 'active' for identifier in ['opencode.agent', 'opencode.config.agent', 'opencode.config.reference', 'opencode.config.compatibility', 'opencode.config.worktree']):
                raise transport.Failure('activation_boundary_failed')
        return capture

    def activation_boundary(self, step, index, action):
        boundary = dict(action_id=step['id'], observation_ids=[], succeeded=False, first_attempt_succeeded=False, had_failed_responses=False, exhausted=False)
        self.case['activation_boundary'] = boundary
        action['observation_ids'] = boundary['observation_ids']
        for attempt in range(1, step['startup_attempts'] + 1):
            identifier = step['id'] + '-attempt-' + str(attempt).zfill(2)
            boundary['observation_ids'].append(identifier)
            capture = self.request(dict(step, id=identifier, action_id=step['id'], startup_attempt=attempt), index)
            if capture['result']['status'] == 200:
                boundary['succeeded'] = True
                boundary['first_attempt_succeeded'] = attempt == 1
                return
            boundary['had_failed_responses'] = True
            if attempt < step['startup_attempts']:
                time.sleep(step['retry_delay_ms'] / 1000)
        boundary['exhausted'] = True
        if manifest['task'] == 'M0-R1-CLI-DEBUG-REFERENCE':
            raise transport.Failure('activation_boundary_failed')

    def execute(self):
        self.case['initial'] = self.snapshot()
        for index, step in enumerate(self.fixture['steps']):
            action = self.case['ordered_actions'][index]
            action['status'] = 'incomplete'
            try:
                if step['kind'] == 'server_launch':
                    self.launch_before = self.snapshot()
                    self.launch(step, index)
                elif step['kind'] == 'explicit_server_launch':
                    self.launch_explicit(step, index)
                elif step['kind'] == 'http':
                    if step.get('activation_boundary'):
                        self.activation_boundary(step, index, action)
                    else:
                        self.request(step, index)
                else:
                    self.cli(step, index)
                action['status'] = 'captured'
            except transport.Failure as error:
                action['failure_code'] = str(error)
                raise
        self.case['status'] = 'captured'

    def close(self):
        try:
            self.case['final'] = self.snapshot()
            self.case['generated_physical_paths'] = [dict(path=str(path), kind='symlink' if path.is_symlink() else 'directory' if path.is_dir() else 'file') for path in sorted(self.directory.parent.rglob('*'))]
            if self.explicit_capture is not None:
                self.explicit_capture['result'] = self.rpc(dict(action='explicit_finish'))
                if self.explicit_capture['result']['timed_out'] or self.explicit_capture['result']['output_limited']:
                    raise transport.Failure('capture_failed')
        finally:
            try:
                super().close()
            finally:
                self.case['generated_physical_paths'] = [dict(path=str(path), kind='symlink' if path.is_symlink() else 'directory' if path.is_dir() else 'file') for path in sorted(self.directory.parent.rglob('*'))]


def run(report, supervisor, command, state, env, failure):
    transport.Failure = failure
    deadline = time.monotonic() + 3600
    ownership = {}
    observations = []
    try:
        for fixture in manifest['fixtures']:
            scenario = None
            failure_code = None
            try:
                scenario = Scenario(fixture, report, supervisor, command, state, env, deadline)
                report['cases'].append(scenario.case)
                scenario.execute()
            except Exception as error:
                failure_code = str(error) if isinstance(error, failure) else 'capture_failed'
            finally:
                if scenario:
                    try:
                        scenario.collect()
                        scenario.close()
                    except Exception as error:
                        failure_code = str(error) if isinstance(error, failure) else 'capture_failed'
                    finally:
                        lifetime = set(supervisor.observed) - scenario.lifetime_start
                        observations.append(dict(case_id=scenario.id, namespace_id=scenario.ownership_label, controller_host=scenario.controller, mappings=scenario.mappings, observed_parent_generations=scenario.case.get('observed_parent_generations', []), observed_processes=[scenario.seen[key] for key in sorted(scenario.seen)], lifetime_generations=[dict(pid=pid, start_identity=start) for pid, start in sorted(lifetime)]))
                        for key in lifetime | set(scenario.seen):
                            ownership[key] = scenario.ownership_label
                        report.setdefault('_path_namespaces', {})[str(state / ('auth-' + fixture['case_id']))] = scenario.ownership_label
                        if failure_code:
                            scenario.case.update(status='incomplete', failure_code=failure_code)
                else:
                    report['cases'].append(dict(id=fixture['case_id'], probe_id=fixture['probe_id'], subcase_id=fixture['subcase_id'], status='incomplete', failure_code=failure_code, ordered_actions=[dict(id=step['id'], kind=step['kind'], literal_inputs=step, status='not_attempted', failure_code=None) for step in fixture['steps']]))
                if failure_code:
                    report['failure_code'] = report['failure_code'] or failure_code
        if report['failure_code']:
            raise failure(report['failure_code'])
    finally:
        report['_process_namespaces'] = {str(pid) + ':' + str(start): namespace for (pid, start), namespace in ownership.items()}
        report['_producer_observations'] = observations
