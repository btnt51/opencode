"""v0.3 public inputs. Values here are inputs, never expected observations."""
import hashlib
import json
from pathlib import Path

PIN = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
PRIOR_SHA = '80117f166f4750f874710243154c4aa635a4a4d953463e4e84587f9839cf911d'
IDS = ['E01', 'E02-new', 'E02-legacy', 'E02-precedence', 'E03', 'E04', 'E05']


def encoded(value):
    return (json.dumps(value, separators=(',', ':'), ensure_ascii=False) + '\n').encode()


def prior_inputs(path, digest):
    source = Path(path)
    if digest != PRIOR_SHA or not source.is_absolute() or source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError('prior manifest unverified')
    manifest = json.loads(source.read_bytes())
    if manifest['task'] != 'M0-R1-CLI-DEBUG-DISCOVERY' or manifest['contract_version'] != '0.2' or manifest['baseline_commit'] != PIN:
        raise ValueError('prior manifest identity mismatch')
    fixture = next(item for item in manifest['fixtures'] if item['case_id'] == 'P03')
    for item in fixture['files']:
        original = Path(item['source_path'])
        if original != source.parent / 'P03' / Path(item['sandbox_path']).relative_to('/sandbox') or original.is_symlink() or not original.is_file() or original.stat().st_mode & 0o7777 != item['mode'] or hashlib.sha256(original.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('prior P03 input unverified')
    return fixture


def prepare(destination, prior_path, prior_sha, home):
    prior = prior_inputs(prior_path, prior_sha)
    destination.mkdir(mode=0o700)
    fixtures = []
    for identifier in IDS:
        environment = dict(OPENCODE_CONFIG_DIR='/sandbox/config', OPENCODE_MODELS_PATH='/sandbox/xdg/cache/opencode/models.json', OPENCODE_CONFIG=None, OPENCODE_CONFIG_CONTENT=None, OPENCODE_CONFIG_PROJECT_DISABLE=None, OPENCODE_DISABLE_PROJECT_CONFIG=None, OWNED_DEBUG_PRESENT=None, OWNED_DEBUG_ABSENT=None)
        launch = dict(HOME=home, LANG='C.UTF-8', LC_ALL='C.UTF-8', NO_COLOR='1', OPENCODE_CONFIG_DIR='/sandbox/config', OPENCODE_TEST_HOME='/sandbox/test-home', OPENCODE_DISABLE_FFF='1', OPENCODE_DISABLE_FILEWATCHER='1', OPENCODE_DISABLE_MODELS_FETCH='1', PATH='/usr/bin:/bin', PWD='/sandbox/cwd', TEMP='/tmp', TERM='dumb', TMP='/tmp', TMPDIR='/tmp', XDG_CACHE_HOME='/sandbox/xdg/cache', XDG_CONFIG_HOME='/sandbox/xdg/config', XDG_DATA_HOME='/sandbox/xdg/data', XDG_STATE_HOME='/sandbox/xdg/state')
        files = {'/sandbox/config/opencode.json': b'{}\n', '/sandbox/config/service-local.json': b'{"port":49375,"password":"owned-debug-managed"}\n', '/sandbox/xdg/cache/opencode/models.json': b'{}\n'}
        links = {}
        if identifier == 'E01':
            environment.update(OPENCODE_CONFIG_DIR='/sandbox/custom-config', OPENCODE_CONFIG='relative/explicit.json', OPENCODE_CONFIG_CONTENT='{"username":"owned-inline"}', OWNED_DEBUG_PRESENT='owned-env')
            del files['/sandbox/config/opencode.json']
            files['/sandbox/custom-config/service-local.json'] = files.pop('/sandbox/config/service-local.json')
            files.update({'/sandbox/custom-config/opencode.json': encoded({'username': 'owned-custom'}), '/sandbox/cwd/relative/explicit.json': encoded({'username': 'owned-{env:OWNED_DEBUG_PRESENT}-{env:OWNED_DEBUG_ABSENT}', 'providers': {'owned': {'body': {'file': '{file:./owned-text.txt}'}}}}), '/sandbox/cwd/relative/owned-text.txt': b'\n  owned "quoted" \\ path  \n'})
        if identifier.startswith('E02-'):
            files = {item['sandbox_path']: Path(item['source_path']).read_bytes() for item in prior['files']}
            links = {item['sandbox_path']: dict(source_path=item['source_path'], sha256=item['sha256'], mode=item['mode'], prior_case_id='P03', manifest_path=prior_path, manifest_sha256=prior_sha) for item in prior['files']}
            environment.update(prior['environment_overlay'])
            environment.update(OPENCODE_CONFIG_PROJECT_DISABLE=None, OPENCODE_DISABLE_PROJECT_CONFIG=None)
            if identifier == 'E02-new':
                environment['OPENCODE_CONFIG_PROJECT_DISABLE'] = '1'
            if identifier == 'E02-legacy':
                environment['OPENCODE_DISABLE_PROJECT_CONFIG'] = 'TrUe'
            if identifier == 'E02-precedence':
                environment.update(OPENCODE_CONFIG_PROJECT_DISABLE='0', OPENCODE_DISABLE_PROJECT_CONFIG='true')
        if identifier == 'E03':
            files.update({'/sandbox/config/opencode.json': encoded({'username': 'owned-kept', 'shell': 7, 'owned_unknown': 'owned-drop'}), '/sandbox/config/opencode.jsonc': b'[1]\n', '/sandbox/opencode.json': encoded({'username': 'owned-security', 'sandbox': {'network': {'surprise': True}}}), '/sandbox/cwd/opencode.jsonc': b'// owned comment\n{"username":"owned-jsonc","snapshot":false,}\n'})
        if identifier == 'E04':
            files.update({'/sandbox/config/opencode.json': encoded({'default_agent': 'zeta', 'agents': {'build': {'disabled': True}, 'alpha': {'mode': 'subagent', 'hidden': True, 'system': 'owned-global', 'description': 'owned-global'}, 'zeta': {'mode': 'primary'}, 'plan': {'description': 'owned-plan', 'request': {'headers': {'Authorization': 'owned-agent-header'}, 'body': {'token': 'owned-agent-body'}}}}}), '/sandbox/cwd/.opencode/opencode.json': encoded({'agents': {'alpha': {'description': 'owned-project', 'request': {'headers': {'X-Owned': 'owned-project-header'}}}}})})
        if identifier == 'E05':
            for path, fields, body in [('/sandbox/config/agents/owned.md', 'description: owned-global\nhidden: true', 'owned global body'), ('/sandbox/cwd/.opencode/agents/owned.md', 'description: owned-project', 'owned project body'), ('/sandbox/cwd/.opencode/agents/nested/leaf.md', 'mode: subagent', 'owned nested body'), ('/sandbox/cwd/.opencode/modes/primary.md', 'mode: subagent', 'owned mode body')]:
                files[path] = ('---\n' + fields + '\n---\n\n' + body + '\n').encode()
        launch.update({key: value for key, value in environment.items() if value is not None})
        declared = []
        for sandbox, data in files.items():
            path = destination / identifier / Path(sandbox).relative_to('/sandbox')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
            mode = links[sandbox]['mode'] if sandbox in links else 0o600
            path.chmod(mode)
            declaration = dict(source_path=str(path), sandbox_path=sandbox, mode=mode, sha256=hashlib.sha256(data).hexdigest(), meaning='copied immutable P03 input' if sandbox in links else 'v0.3 public annex owned input')
            if sandbox in links:
                declaration['source_reference'] = links[sandbox]
            declared.append(declaration)
        steps = []
        for kind, values in [('server_launch', dict(argv=['serve', '--service'])), ('http', dict(path='/api/config?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('http', dict(path='/api/agent?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('cli', dict(argv=['debug', 'config'])), ('cli', dict(argv=['debug', 'agents'])), ('http', dict(path='/api/config?location%5Bdirectory%5D=%2Fsandbox%2Fcwd')), ('http', dict(path='/api/agent?location%5Bdirectory%5D=%2Fsandbox%2Fcwd'))]:
            step = dict(id=identifier + '-' + str(len(steps) + 1).zfill(3), kind=kind, **values)
            if kind == 'http':
                step.update(method='GET', body=None, target='managed')
            if kind == 'cli':
                step.update(stream_mode='pipe', environment_overlay={}, pty=None)
            steps.append(step)
        fixture = dict(case_id=identifier, probe_id=identifier[:3], subcase_id=identifier[4:] or 'default', provenance='owned_synthetic', files=declared, environment_overlay=environment, server_launch_environment=launch, observation_paths=sorted(set(files) | {'/sandbox/xdg/state/opencode/service-local.json'}), aliases=[], steps=steps)
        if identifier.startswith('E02-'):
            fixture['prior_environment_reference'] = dict(manifest_path=prior_path, manifest_sha256=prior_sha, case_id='P03', environment_overlay=prior['environment_overlay'], server_launch_environment=prior['server_launch_environment'])
        fixtures.append(fixture)
    return dict(schema_version=1, task='M0-R1-CLI-DEBUG-DISCOVERY', contract_version='0.3', discovery_profile='extension', baseline_commit=PIN, fixtures=fixtures, prior_input_manifest=dict(path=prior_path, sha256=prior_sha, case_id='P03'))
