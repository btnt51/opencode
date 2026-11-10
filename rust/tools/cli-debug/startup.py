"""Fixed reference preparation and controller-side public projection.

Expected data never enters the application filesystem or environment.
"""
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parsed(record, key, text):
    try:
        record[key] = json.loads(text)
    except ValueError:
        pass


def validate_files(manifest):
    for fixture in manifest['fixtures']:
        for item in fixture['files']:
            path = Path(item['source_path'])
            if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o7777 != item['mode'] or digest(path.read_bytes()) != item['sha256']:
                raise ValueError('fixture_unverified')


def prepare(request):
    destination = Path(request['preparation_output'])
    destination.mkdir(mode=0o700)
    fixtures = []
    for group in request['inputs']['data']['groups']:
        files = []
        for item in group['files']:
            relative = Path(item['sandbox_path']).relative_to('/sandbox')
            if '..' in relative.parts:
                raise ValueError('fixture_unverified')
            data = base64.b64decode(item['bytes_base64'], validate=True)
            if digest(data) != item['sha256']:
                raise ValueError('fixture_unverified')
            path = destination / group['id'] / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
            path.chmod(item['mode'])
            files.append(dict(sandbox_path=item['sandbox_path'], source_path=str(path), mode=item['mode'], sha256=item['sha256']))
        fixtures.append(dict(case_id=group['id'], probe_id=group['id'], subcase_id='startup', source_case_id=group['source_case_id'], source_manifest_sha256=group['source_manifest_sha256'], files=files, environment_overlay=group['environment_overlay'], server_launch_environment=group['server_launch_environment'], environment_absent=group['environment_absent'], observation_paths=group['observation_paths'], aliases=[], steps=group['actions']))
    manifest = dict(schema_version='1.0.1', task=request['report']['task'], contract_version='1.0.1', profile='startup', baseline_commit=request['inputs']['data']['baseline_commit'], home=request['home'], identity=request['report']['identity'], fixtures=fixtures, prior_input_manifest={key: request['inputs'][key] for key in ['path', 'sha256']})
    data = (json.dumps(manifest, indent=2) + '\n').encode()
    path = destination / 'manifest.json'
    with path.open('xb') as handle:
        handle.write(data)
    path.chmod(0o600)
    return manifest, dict(path=str(path), sha256=digest(data))


def equal(record, expected):
    return all(record.get(key) == value for key, value in expected.items() if key not in ['id', 'attempt', 'raw_stderr_sha256', 'raw_stderr_bytes'])


def project(raw, request):
    public = copy.deepcopy(request['report'])
    public['cleanup'] = raw['cleanup']
    public['preservation'] = dict(verified=raw.get('_declared_inputs_verified', False), unchanged=raw.get('_declared_inputs_verified', False), input_manifest_sha256=request['inputs']['sha256'], expected_fixture_sha256=request['expected']['sha256'])
    complete = raw['status'] in ['captured', 'preflight_verified', 'prepared'] and raw['cleanup']['complete'] and raw.get('failure_code') is None
    public['failure_code'] = raw.get('failure_code')
    public['fixture_manifest'] = raw.get('fixture_manifest')
    if raw.get('fixture_manifest'):
        public['inputs']['prepared_manifest_path'] = raw['fixture_manifest']['path']
        public['inputs']['prepared_manifest_sha256'] = raw['fixture_manifest']['sha256']
    if public['mode'] != 'qualify':
        public.update(status='complete' if complete else 'incomplete', infrastructure_complete=complete)
        return public
    expected = {group['id']: group for group in request['expected']['data']['groups']}
    matches = {}
    for source, case in zip(request['inputs']['data']['groups'], raw.get('cases', [])):
        if case['id'] != source['id']:
            complete = False
        before = {item['path']: item for item in case.get('initial', {}).get('files', [])}
        after = {item['path']: item for item in case.get('final', {}).get('files', [])}
        group = dict(id=source['id'], server_launch_environment=source['server_launch_environment'], environment_absent=source['environment_absent'], files=[{key: item[key] for key in ['sandbox_path', 'mode', 'sha256']} for item in source['files']], input_hashes_before={item['sandbox_path']: before.get(item['sandbox_path'], {}).get('sha256') for item in source['files']}, input_hashes_after={item['sandbox_path']: after.get(item['sandbox_path'], {}).get('sha256') for item in source['files']}, cli=[], http=[], ordered_actions=[])
        actions = {item['id']: item for item in source['actions']}
        captures = {item['id']: item for item in case.get('steps', [])}
        for operation in case.get('operations', []):
            captures[operation['id']] = operation
        for action in source['actions']:
            records = [item for identifier, item in captures.items() if identifier == action['id'] or item.get('action_id') == action['id']]
            if not records:
                complete = False
                group['ordered_actions'].append(dict(id=action['id'], kind='server' if action['kind'] == 'server_launch' else action['kind'], status='failed'))
            for capture in records:
                result = capture.get('result') or {}
                bounded = not result.get('timed_out', False) and not result.get('output_limited', False)
                if action['kind'] == 'cli':
                    stdout = base64.b64decode(result['stdout_base64']).decode('utf8')
                    stderr = base64.b64decode(result['stderr_base64'])
                    text = stderr.decode('utf8')
                    omitted = '\n    at ' in text or '\n  at ' in text
                    if omitted:
                        text = text.splitlines()[0] + '\n'
                    record = dict(id=capture['id'], argv=capture['argv'], stdout_text=stdout, stderr_public=text, stderr_private_trace_omitted=omitted, raw_stderr_sha256=digest(stderr), raw_stderr_bytes=len(stderr), exit_code=result['exit_code'], signal=result['signal'], timed_out=result['timed_out'], output_limited=result['output_limited'])
                    parsed(record, 'stdout_json', stdout)
                    if 'stdout_json' in record:
                        record['two_space_JSON_with_final_LF'] = stdout == json.dumps(record['stdout_json'], ensure_ascii=False, indent=2) + '\n'
                    group['cli'].append(record)
                    bounded = bounded and (record['exit_code'] is not None or record['signal'] is not None)
                elif action['kind'] == 'http':
                    body = base64.b64decode(result['body_base64']).decode('utf8')
                    record = dict(id=capture['id'], method='GET', path=capture['path'], status=result['status'], body_text=body, timed_out=result.get('timed_out', False), output_limited=result.get('output_limited', False), attempt=capture.get('startup_attempt', 1))
                    parsed(record, 'body_json', body)
                    for key in ['expectation_source_action_id', 'action_provenance']:
                        if key in action:
                            record[key] = action[key]
                    group['http'].append(record)
                    bounded = bounded and record['status'] is not None and not result.get('error')
                group['ordered_actions'].append(dict(id=capture['id'], kind='server' if action['kind'] == 'server_launch' else action['kind'], status='captured' if bounded else 'failed'))
                complete = complete and bounded
        if case.get('status') != 'captured' or (case.get('activation_boundary') and not case['activation_boundary']['succeeded']):
            complete = False
        target = expected[source['id']]
        group.update(source_group=source['source_group'], ordering=source['ordering'])
        unchanged = all(before.get(item['sandbox_path'], {}).get('sha256') == item['sha256'] and after.get(item['sandbox_path'], {}).get('sha256') == item['sha256'] and before.get(item['sandbox_path'], {}).get('mode') == item['mode'] and after.get(item['sandbox_path'], {}).get('mode') == item['mode'] for item in source['files'])
        public['preservation']['unchanged'] = public['preservation']['unchanged'] and unchanged
        valid = unchanged
        possible = {0}
        coverage = [dict(rank=rank, matching_capture_ids=[], definite_capture_ids=[], classification='source_derived_only') for rank in range(4)]
        for ordered in group['ordered_actions']:
            identifier = ordered['id']
            record = next((item for item in group['http'] + group['cli'] if item['id'] == identifier), None)
            if record is None:
                continue
            kind = 'http' if ordered['kind'] == 'http' else 'cli'
            if identifier.endswith(('-early-http', '-early-cli', '-final-http', '-final-cli')):
                ranks = [phase['rank'] for phase in target['phases'] if equal(record, phase[kind])]
                record['matching_phase_ranks'] = ranks
                final = '-final-' in identifier
                effective = [3] if final and 3 in ranks else [] if final else ranks
                possible = {rank for rank in effective if any(previous <= rank for previous in possible)}
                valid = valid and bool(possible)
                for rank in ranks:
                    coverage[rank]['matching_capture_ids'].append(identifier)
                definite = [3] if final and 3 in ranks else ranks if len(ranks) == 1 else []
                for rank in definite:
                    coverage[rank]['definite_capture_ids'].append(identifier)
                if final:
                    valid = valid and equal(record, target['final_' + kind])
            elif identifier.endswith(('-config-http', '-config-cli')):
                valid = valid and equal(record, target['config_' + kind])
            elif kind == 'http' and record['path'].startswith('/api/info'):
                record['location_headers'] = captures[identifier].get('location_headers', [])
            elif kind == 'http' and record['path'].startswith('/api/plugin?'):
                states = {item['id']: item.get('state', {}).get('status') for item in record.get('body_json', {}).get('data', [])}
                healthy = record['status'] == 200 and 'failed' not in states.values() and all(states.get(key) == 'active' for key in ['opencode.agent', 'opencode.config.agent', 'opencode.config.reference', 'opencode.config.compatibility', 'opencode.config.worktree'])
                complete = complete and healthy
                valid = valid and healthy
        for item in coverage:
            item['classification'] = 'definitely_observed' if item['definite_capture_ids'] else 'ambiguous_match_only' if item['matching_capture_ids'] else 'source_derived_only'
        group['phase_coverage'] = coverage
        matches[source['id']] = valid
        public['groups'].append(group)
    complete = complete and len(public['groups']) == 20
    public['preservation']['verified'] = public['preservation']['verified'] and len(public['groups']) == 20
    public['preservation']['unchanged'] = public['preservation']['unchanged'] and public['preservation']['verified']
    public['assertions'] = [dict(id=item['id'], group=item['group'], result='pass' if matches.get(item['group'], False) else 'fail') for item in request['expected']['data']['assertions']]
    public.update(status='complete' if complete else 'incomplete', infrastructure_complete=bool(complete), functional_pass=all(item['result'] == 'pass' for item in public['assertions']) if complete else None)
    return public


request = json.load(sys.stdin)
try:
    if request['preparation_output']:
        manifest, reference = prepare(request)
        raw = dict(request['report'], status='prepared', fixture_manifest=reference, cases=[], cleanup=dict(processes=[], owned_paths=[], retained_artifacts=[reference] + [dict(path=item['source_path'], sha256=item['sha256']) for fixture in manifest['fixtures'] for item in fixture['files']], complete=True))
    else:
        manifest = request['fixture']['data']
        if manifest.get('task') != request['report']['task'] or manifest.get('profile') != 'startup' or manifest.get('baseline_commit') != request['inputs']['data']['baseline_commit'] or manifest['schema_version'] != '1.0.1' or manifest['contract_version'] != '1.0.1' or manifest['identity'] != request['report']['identity'] or manifest['home'] != request['home'] or manifest['prior_input_manifest'] != {key: request['inputs'][key] for key in ['path', 'sha256']}:
            raise ValueError('fixture_unverified')
        validate_files(manifest)
        for fixture, group in zip(manifest['fixtures'], request['inputs']['data']['groups']):
            if fixture['case_id'] != group['id'] or fixture['steps'] != group['actions'] or fixture['environment_overlay'] != group['environment_overlay'] or fixture['server_launch_environment'] != group['server_launch_environment'] or fixture['environment_absent'] != group['environment_absent'] or fixture['observation_paths'] != group['observation_paths']:
                raise ValueError('fixture_unverified')
            if [{key: item[key] for key in ['sandbox_path', 'mode', 'sha256']} for item in fixture['files']] != [{key: item[key] for key in ['sandbox_path', 'mode', 'sha256']} for item in group['files']]:
                raise ValueError('fixture_unverified')
            for item in fixture['files']:
                if Path(item['source_path']) != Path(request['fixture']['path']).parent / group['id'] / Path(item['sandbox_path']).relative_to('/sandbox'):
                    raise ValueError('fixture_unverified')
        if len(manifest['fixtures']) != 20:
            raise ValueError('fixture_unverified')
        report = dict(request['report'], schema_version='1.0.1', contract_version='1.0.1', fixture_manifest={key: request['fixture'][key] for key in ['path', 'sha256']}, cases=[], mode='discover' if request['report']['mode'] == 'qualify' else 'preflight', cleanup=dict(processes=[], owned_paths=[], retained_artifacts=[], complete=True))
        child = subprocess.run(['/usr/bin/python3', '-I', '-B', str(Path(__file__).with_name('startup_supervisor.py'))], input=json.dumps(dict(report=report, records=request['records'], output=None, fixtures=manifest, audit_output=request['audit_output'])), text=True, capture_output=True, env=dict(os.environ))
        if child.stderr or child.returncode not in [0, 1]:
            raise ValueError('capture_failed')
        raw = json.loads(child.stdout)
    try:
        validate_files(manifest)
        raw['_declared_inputs_verified'] = True
        if request['fixture'] and digest(Path(request['fixture']['path']).read_bytes()) != request['fixture']['sha256']:
            raise ValueError('fixture_unverified')
    except (OSError, ValueError):
        raw['_declared_inputs_verified'] = False
        raw.update(status='incomplete', failure_code='fixture_unverified')
    for name in ['inputs', 'expected']:
        if digest(Path(request[name]['path']).read_bytes()) != request[name]['sha256']:
            raw.update(status='incomplete', failure_code='fixture_unverified')
            raw['_declared_inputs_verified'] = False
        raw['cleanup']['retained_artifacts'].append(dict(path=request[name]['path'], sha256=request[name]['sha256'], reason='frozen public reference fixture'))
    public = project(raw, request)
except (OSError, ValueError, KeyError, TypeError) as error:
    raw = dict(request['report'], failure_code=str(error), cases=[])
    public = dict(request['report'], failure_code='capture_failed')
print(json.dumps(dict(raw=raw, public=public), ensure_ascii=False))
sys.exit(0 if public['infrastructure_complete'] and public['functional_pass'] is not False else 1)
