"""Frozen discovery inputs only; no expected command output or qualification."""
import hashlib
import json
from pathlib import Path

PIN = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
IDS = ['P01', 'P02', 'P03', 'P04', 'P05', 'P06-malformed-jsonc', 'P06-missing-file', 'P07']


def prepare(destination, payload, home):
    destination.mkdir(mode=0o700)
    fixtures = []
    for identifier in IDS:
        files = {'/sandbox/config/opencode.json': b'{}\n', '/sandbox/config/service-local.json': b'{"port":49375,"password":"owned-debug-managed"}\n', '/sandbox/xdg/cache/opencode/models.json': b'{}\n'}
        environment = {'OPENCODE_DISABLE_PROJECT_CONFIG': '0', 'OPENCODE_CONFIG_DIR': '/sandbox/config', 'OPENCODE_MODELS_PATH': '/sandbox/xdg/cache/opencode/models.json'}
        launch_environment = dict(HOME=home, LANG='C.UTF-8', LC_ALL='C.UTF-8', NO_COLOR='1', OPENCODE_CONFIG_DIR='/sandbox/config', OPENCODE_TEST_HOME='/sandbox/test-home', OPENCODE_DISABLE_FFF='1', OPENCODE_DISABLE_FILEWATCHER='1', OPENCODE_DISABLE_MODELS_FETCH='1', OPENCODE_DISABLE_PROJECT_CONFIG='1', PATH='/usr/bin:/bin', PWD='/sandbox/cwd', TEMP='/tmp', TERM='dumb', TMP='/tmp', TMPDIR='/tmp', XDG_CACHE_HOME='/sandbox/xdg/cache', XDG_CONFIG_HOME='/sandbox/xdg/config', XDG_DATA_HOME='/sandbox/xdg/data', XDG_STATE_HOME='/sandbox/xdg/state')
        meanings = {}
        if identifier == 'P03':
            paths = ['/sandbox/xdg/config/opencode/opencode.json', '/sandbox/xdg/config/opencode/opencode.jsonc', '/sandbox/config/opencode.json', '/sandbox/config/opencode.jsonc', '/sandbox/explicit.json']
            paths += [root + '/' + nested + 'opencode.' + extension for root in ['/sandbox', '/sandbox/cwd'] for nested in ['', '.opencode/'] for extension in ['json', 'jsonc']]
            for index, path in enumerate(paths):
                marker = 'owned-layer-' + str(index).zfill(2)
                files[path] = (json.dumps({'username': marker}) + '\n').encode()
                meanings[path] = marker
            environment.update(OPENCODE_CONFIG='/sandbox/explicit.json', OPENCODE_CONFIG_CONTENT='{"username":"owned-layer-inline"}')
        if identifier == 'P04':
            files['/sandbox/config/opencode.json'] = payload
            meanings['/sandbox/config/opencode.json'] = 'ROOT supplied redaction bytes, copied verbatim'
        if identifier == 'P05':
            environment['OPENCODE_CONFIG'] = '/sandbox/absent-explicit.json'
        if identifier == 'P06-malformed-jsonc':
            files['/sandbox/config/opencode.jsonc'] = b'{"username": invalid-owned-jsonc}\n'
        if identifier == 'P06-missing-file':
            files['/sandbox/config/opencode.json'] = b'{"instructions":["{file:/sandbox/absent-owned-instruction}"]}\n'
        if identifier == 'P07':
            files.update({'/sandbox/explicit-config/opencode.json': b'{"username":"owned-explicit-endpoint"}\n', '/sandbox/explicit-config/service-local.json': b'{"port":49376,"password":"owned-debug-explicit"}\n'})
        steps = []

        def add(kind, **values):
            steps.append(dict(id=identifier + '-' + str(len(steps) + 1).zfill(3), kind=kind, **values))

        def cli(argv):
            add('cli', argv=argv, stream_mode='pipe', environment_overlay={}, pty=None)

        def http(endpoint, target='managed'):
            add('http', method='GET', path='/api/' + endpoint + '?location%5Bdirectory%5D=%2Fsandbox%2Fcwd', body=None, target=target)

        if identifier == 'P01':
            cli(['debug'])
        else:
            add('server_launch', argv=['serve', '--service'])
            http('config')
            if identifier in ['P02', 'P03']:
                http('agent')
            if identifier == 'P07':
                add('explicit_server_launch', argv=['serve', '--service'], environment_overlay={'OPENCODE_CONFIG_DIR': '/sandbox/explicit-config', 'XDG_STATE_HOME': '/sandbox/explicit-state', 'XDG_DATA_HOME': '/sandbox/explicit-data', 'XDG_CACHE_HOME': '/sandbox/explicit-cache', 'XDG_CONFIG_HOME': '/sandbox/explicit-xdg-config', 'TMPDIR': '/sandbox/explicit-tmp', 'TMP': '/sandbox/explicit-tmp', 'TEMP': '/sandbox/explicit-tmp', 'OPENCODE_TEST_HOME': '/sandbox/explicit-home'})
                http('config', 'explicit')
                cli(['debug', 'config', '--server', '{{explicit_url}}'])
                cli(['debug', 'agents', '--standalone'])
            else:
                cli(['debug', 'config'])
                if identifier in ['P02', 'P03']:
                    cli(['debug', 'agents'])
            http('config')
        declared = []
        for sandbox, data in files.items():
            path = destination / identifier / Path(sandbox).relative_to('/sandbox')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(data)
            path.chmod(0o600)
            declared.append(dict(source_path=str(path), sandbox_path=sandbox, mode=0o600, sha256=hashlib.sha256(data).hexdigest(), meaning=meanings.get(sandbox, 'owned isolation or service input')))
        observations = sorted(set(files) | {'/sandbox/absent-explicit.json', '/sandbox/absent-owned-instruction', '/sandbox/xdg/state/opencode/service-local.json', '/sandbox/explicit-state/opencode/service-local.json'})
        launch_environment.update(environment)
        fixtures.append(dict(case_id=identifier, probe_id=identifier[:3], subcase_id=identifier[4:] or 'default', provenance='owned_synthetic', files=declared, environment_overlay=environment, server_launch_environment=launch_environment, observation_paths=observations, aliases=[], steps=steps))
    return dict(schema_version=1, task='M0-R1-CLI-DEBUG-DISCOVERY', contract_version='0.2', baseline_commit=PIN, fixtures=fixtures)
