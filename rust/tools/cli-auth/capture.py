"""Manifest-driven auth collection using accepted process containment primitives."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


directory = Path(__file__).resolve().parent
plugin = load('accepted_auth_transport', directory.parent / 'cli-plugin' / 'capture.py')
transport = plugin.transport
manifest = None
needle = "connection.request('GET', parsed.path + '?' + request['query'], headers=dict(request['headers']))"
replacement = "connection.request(request['method'], parsed.path + (('?' + request['query']) if request['query'] else ''), body=base64.b64decode(request['body_base64']), headers=dict(request['headers']))"
if plugin.AGENT.count(needle) != 1:
    raise ValueError('accepted HTTP boundary changed')
plugin.AGENT = plugin.AGENT.replace(needle, replacement)
boot = "emit(dict(event='boot', namespace_pid="
if plugin.AGENT.count(boot) != 1:
    raise ValueError('accepted boot boundary changed')
plugin.AGENT = plugin.AGENT.replace(boot, directory.joinpath('agent.py').read_text() + '\n' + boot)
route = "if request['action'] == 'cli': result = cli(request)"
if plugin.AGENT.count(route) != 1:
    raise ValueError('accepted dispatch boundary changed')
plugin.AGENT = plugin.AGENT.replace(route, route + "\n        elif request['action'] == 'auth_cli': result = auth_cli(request)\n        elif request['action'] == 'reserved_port': result = reserved_port(request)")


class Scenario(plugin.Scenario):
    def __init__(self, fixture, report, supervisor, command, state, env, deadline):
        self.parent_generations = {}
        environment = dict(env)
        environment.update({key: value for key, value in fixture['environment_overlay'].items() if value is not None})
        for key, value in fixture['environment_overlay'].items():
            if value is None:
                environment.pop(key, None)
        # Give the reusable adapter a private transport label so its unrelated
        # plugin-catalog C05 policy cannot affect the auth case with that ID.
        adapted = dict(fixture, case_id='auth-' + fixture['case_id'], config_files=fixture['observation_paths'], marker_files=[], packages=[], repositories=[])
        super().__init__(adapted, report, supervisor, command, state, environment, deadline)
        self.fixture = fixture
        self.id = fixture['case_id']
        self.ownership_label = self.id + ':' + self.namespace
        self.case.update(id=self.id, fixture=self.id, namespace_id=self.ownership_label, server_url=None, environment_overlay=fixture['environment_overlay'], aliases=[], process_mappings=self.mappings)
        self.captures = {}
        self.values = {}
        self.confirmed = {}
        self.server_capture = None

    def collect(self):
        observe = self.supervisor.observe
        measure = transport.proc
        before = {}

        def observed(pid):
            owned = observe(pid)
            before.clear()
            before.update(owned)
            return owned

        def measured(pid):
            item = measure(pid)
            try:
                # The accepted ownership snapshot precedes this child's proc
                # observation. The same parent generation must still exist
                # afterward, bracketing the observed child's parent PID. The
                # child may exit immediately after measurement without losing
                # this historical edge; no later child reread is necessary.
                parent_pid = item['parent_pid']
                parent_start = (Path('/proc') / str(parent_pid) / 'stat').read_text().rsplit(')', 1)[1].split()[19]
                if item['pid_namespace'] == self.namespace and before.get(pid) == item['start_identity'] and before.get(parent_pid) == parent_start:
                    parent = dict(pid=parent_pid, start_identity=parent_start)
                    self.parent_generations.setdefault((pid, item['start_identity']), {})[(parent_pid, parent_start)] = parent
            except (OSError, IndexError):
                pass
            return item

        # Scope measurement hooks to one synchronous accepted collection. The
        # accepted helper files and ordinary process observation stay unchanged.
        self.supervisor.observe = observed
        transport.proc = measured
        try:
            super().collect()
        finally:
            transport.proc = measure
            self.supervisor.observe = observe

    def owned_parent(self, key, actors, visiting=()):
        if key in visiting:
            return None
        for parent_key, parent in self.parent_generations.get(key, {}).items():
            if parent_key in actors:
                return [parent], actors[parent_key]
            inherited = self.owned_parent(parent_key, actors, visiting + (key,))
            if inherited is not None:
                return [parent] + inherited[0], inherited[1]
        return None

    def snapshot(self):
        paths = self.fixture.get('observation_paths', self.fixture.get('config_files', []))
        files = []
        for path in paths:
            target = self.directory / Path(path).relative_to('/sandbox')
            try:
                metadata = target.lstat()
                if target.is_symlink() or not target.is_file():
                    raise transport.Failure('capture_failed')
                data = target.read_bytes()
                files.append(dict(path=path, mode=metadata.st_mode & 0o7777, bytes_base64=base64.b64encode(data).decode(), sha256=hashlib.sha256(data).hexdigest()))
            except FileNotFoundError:
                files.append(dict(path=path, mode=None, bytes_base64=None, sha256=None))
        return dict(files=files)

    def substitute(self, value, password=False):
        if isinstance(value, str):
            def replace(match):
                key = match.group(1)
                if key == 'server_url':
                    if self.case['server_url'] is None:
                        raise transport.Failure('capture_failed')
                    return self.case['server_url']
                if key == 'service_password':
                    if not password:
                        raise transport.Failure('fixture_unverified')
                    registration = self.registration()
                    if not registration:
                        raise transport.Failure('capture_failed')
                    return registration['password']
                if key.startswith('credential:') and key[11:] in self.values:
                    return self.values[key[11:]]
                raise transport.Failure('fixture_unverified')
            return re.sub(r'\{\{([^{}]+)\}\}', replace, value)
        if isinstance(value, list):
            return [self.substitute(item, password) for item in value]
        if isinstance(value, dict):
            return {key: self.substitute(item, password) for key, item in value.items()}
        return value

    def launch(self, step, index):
        super().launch_server()
        original = self.operations.pop()
        self.case['server_url'] = self.registration()['url']
        self.server_capture = dict(id=step['id'], sequence_index=index, purpose='catalog', kind='server_launch', profile_id='s', argv=step['argv'], cwd='/sandbox/cwd', process_identity=original['process_identity'], result={key: original[key] for key in ['stdout_base64', 'stderr_base64', 'exit_code', 'signal', 'timed_out', 'output_limited', 'elapsed_ms']})
        self.operations.append(self.server_capture)
        self.mappings[-1]['operation_id'] = step['id']
        if self.id == 'E03':
            self.rpc(dict(action='reserved_port', port=49379))

    def request(self, step, index):
        registration = self.registration()
        if not registration or not self.daemon():
            raise transport.Failure('capture_failed')
        path = self.substitute(step['path'])
        parsed = urlsplit(path)
        body = self.substitute(step['body'])
        raw = json.dumps(body, separators=(',', ':'), ensure_ascii=False).encode() if body is not None else b''
        headers = [['authorization', 'Basic ' + base64.b64encode(('opencode:' + registration['password']).encode()).decode()], ['accept-encoding', 'identity']]
        if body is not None:
            headers.append(['content-type', 'application/json'])
        result = self.rpc(dict(action='plugin_http', url=registration['url'] + parsed.path, query=parsed.query, method=step['method'], body_base64=base64.b64encode(raw).decode(), headers=headers, timeout_ms=5000))
        capture = dict(id=step['id'], sequence_index=index, purpose='catalog', kind='http', method=step['method'], path=path, url=registration['url'] + path, authentication='owned_service', body_base64=base64.b64encode(raw).decode(), process_identity=self.controller_namespace, result=result)
        self.operations.append(capture)
        self.captures[step['id']] = capture
        if result['error']:
            raise transport.Failure('capture_' + result['error'])
        return capture

    def cli(self, step, index):
        previous = set(self.seen)
        before = self.snapshot()
        self.pending = []
        argv = self.substitute(step['argv'])
        result = self.rpc(dict(action='auth_cli', profile=self.profiles['s'], preload=self.source_preload, argv=argv, stream_mode=step['stream_mode'], environment_overlay=self.substitute(step['environment_overlay'], password=True), input_actions=step['pty']['inputs'] if step['pty'] else [], epoch=self.epoch, timeout_ms=40000 if self.id == 'O03' else 60000))
        result.setdefault('pty', None)
        self.collect()
        matches = [row for key, row in self.seen.items() if key not in previous and row['namespace_pid'] in self.cli_pids]
        if len(matches) != 1:
            raise transport.Failure('capture_failed')
        measured = matches[0]
        identity = dict(pid=measured['namespace_pid'], start_identity=measured['start_identity'])
        self.mappings.append(dict(namespace=identity, host=transport.generation(measured), parent_host=self.controller, role='cli', capture_id=step['id'], operation_id=None))
        capture = dict(id=step['id'], sequence_index=index, argv=argv, stream_mode=step['stream_mode'], environment_overlay=step['environment_overlay'], process_identity=identity, before=before, result=result, after=self.snapshot())
        self.case['steps'].append(capture)
        self.captures[step['id']] = capture
        if result['timed_out'] or result['output_limited']:
            raise transport.Failure('capture_timeout' if result['timed_out'] else 'capture_output_limit')
        return capture

    def bind(self, step):
        for declaration in self.fixture['aliases']:
            confirmation = declaration['confirmation']
            if confirmation['id'] != step['id']:
                continue
            capture = self.captures[step['id']]
            producer = self.captures[declaration['producer_id']]
            if ('status' in producer['result'] and producer['result']['status'] != 204) or ('exit_code' in producer['result'] and producer['result']['exit_code'] != 0):
                raise transport.Failure('alias_unverified')
            data = json.loads(base64.b64decode(capture['result']['body_base64'] if confirmation['source'] == 'http_body' else capture['result']['stdout_base64']))
            current = data
            for segment in confirmation['pointer'].split('/')[1:]:
                key = segment.replace('~1', '/').replace('~0', '~')
                current = current[int(key)] if isinstance(current, list) else current[key]
            if not isinstance(current, str) or not current.startswith('cred_') or current in self.values.values():
                raise transport.Failure('alias_unverified')
            integration = data['data'] if confirmation['source'] == 'http_body' else next(item for item in data if item['id'] == declaration['integration_id'])
            connections = [item for item in integration['connections'] if item['type'] == 'credential']
            previous = self.confirmed.get(declaration['integration_id'], set())
            new = [item for item in connections if item['id'] not in previous]
            if integration['id'] != declaration['integration_id'] or len(new) != 1 or new[0]['id'] != current or new[0]['label'] != declaration['label'] or new[0]['method'] != declaration['method']:
                raise transport.Failure('alias_unverified')
            self.values[declaration['name']] = current
            self.confirmed[declaration['integration_id']] = {item['id'] for item in connections}
            self.case['aliases'].append(dict(declaration, value=current))

    def execute(self):
        for index, step in enumerate(self.fixture['steps']):
            if step['kind'] == 'server_launch':
                self.launch(step, index)
            elif step['kind'] == 'http':
                self.request(step, index)
            else:
                self.cli(step, index)
            self.bind(step)

    def close(self):
        try:
            super().close()
        finally:
            if self.server_capture is not None:
                self.server_capture['result'].update({key: self.server_operation[key] for key in self.server_capture['result']})
            self.collect()
            known = {(item['host']['pid'], item['host']['start_identity']) for item in self.mappings}
            actors = {(item['host']['pid'], item['host']['start_identity']): item for item in self.mappings if item['role'] in ['cli', 'server']}
            for key, item in sorted(self.seen.items()):
                if key in known or item['namespace_pid'] == 1:
                    continue
                parentage = self.owned_parent(key, actors)
                if parentage is None:
                    raise transport.Failure('auxiliary_owner_unverified')
                chain, actor = parentage
                role = 'browser' if any('owned-browser' in arg or 'xdg-open' in arg for arg in item['argv']) else 'command' if any('/sandbox/config/' in arg and arg.endswith('.js') for arg in item['argv']) else 'descendant'
                self.mappings.append(dict(namespace=dict(pid=item['namespace_pid'], start_identity=item['start_identity']), host=transport.generation(item), parent_host=chain[0], role=role, capture_id=actor['capture_id'], operation_id=actor['operation_id'], observed_parent_chain=chain))
            self.case['observed_parent_generations'] = [dict(child=dict(pid=key[0], start_identity=key[1]), parents=list(parents.values())) for key, parents in sorted(self.parent_generations.items())]


def run(report, supervisor, command, state, env, failure):
    transport.Failure = failure
    deadline = time.monotonic() + 3600
    ownership = {}
    observations = []
    try:
        for fixture in manifest['fixtures']:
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
                        lifetime = set(supervisor.observed) - scenario.lifetime_start
                        observations.append(dict(case_id=scenario.id, namespace_id=scenario.ownership_label, controller_host=scenario.controller, mappings=scenario.mappings, observed_parent_generations=scenario.case.get('observed_parent_generations', []), observed_processes=[scenario.seen[key] for key in sorted(scenario.seen)], lifetime_generations=[dict(pid=pid, start_identity=start) for pid, start in sorted(lifetime)]))
                        for key in lifetime | set(scenario.seen):
                            ownership[key] = scenario.ownership_label
                        report.setdefault('_path_namespaces', {})[str(state / ('auth-' + fixture['case_id']))] = scenario.ownership_label
    finally:
        report['_process_namespaces'] = {str(pid) + ':' + str(start): namespace for (pid, start), namespace in ownership.items()}
        report['_producer_observations'] = observations
