"""Validate the frozen public action boundary before starting containment."""
import base64
from pathlib import PurePosixPath

PATHS = ['/sandbox/config/.opencode/opencode.json', '/sandbox/config/.opencode/opencode.jsonc', '/sandbox/config/cli.json', '/sandbox/config/opencode.json', '/sandbox/config/opencode.jsonc', '/sandbox/markers/browser.log', '/sandbox/markers/form-answer.json']


def require(condition):
    if not condition:
        raise ValueError('fixture_unverified')


def keys(value, names):
    require(isinstance(value, dict) and all(name in value for name in names))


def encoded(value):
    require(isinstance(value, str))
    require(base64.b64encode(base64.b64decode(value, validate=True)).decode() == value)


def output(value):
    keys(value, ['mode', 'contains', 'exact_base64', 'json', 'rows'])
    mode = value['mode']
    require(mode in ['logical', 'exact', 'json', 'table'])
    require(isinstance(value['contains'], list) and all(isinstance(item, str) for item in value['contains']))
    if mode == 'logical':
        require(all(value[key] is None for key in ['exact_base64', 'json', 'rows']))
        return
    require(value['contains'] == [])
    if mode == 'exact':
        encoded(value['exact_base64'])
        require(value['json'] is None and value['rows'] is None)
    if mode == 'json':
        require(value['exact_base64'] is None and value['rows'] is None)
    if mode == 'table':
        require(value['exact_base64'] is None and value['json'] is None and isinstance(value['rows'], list))
        for row in value['rows']:
            keys(row, ['integration', 'source', 'type'])
            require(isinstance(row['integration'], str) and isinstance(row['source'], str) and row['type'] in ['stored', 'environment'])


def accounts(value):
    require(isinstance(value, list))
    for integration in value:
        keys(integration, ['id', 'name', 'connections'])
        require(isinstance(integration['id'], str) and isinstance(integration['name'], str) and isinstance(integration['connections'], list) and integration['connections'])
        for connection in integration['connections']:
            keys(connection, ['type'])
            if connection['type'] == 'credential':
                keys(connection, ['id', 'label', 'method'])
                require(isinstance(connection['id'], str) and connection['id'].startswith('{{credential:') and connection['id'].endswith('}}') and isinstance(connection['label'], str) and connection['method'] in ['key', 'oauth'])
            else:
                require(connection['type'] == 'env' and isinstance(connection.get('name'), str))


def environment(value, allowed):
    require(isinstance(value, dict) and all(key in allowed and (item is None or isinstance(item, str)) for key, item in value.items()))


def validate(manifest):
    require(manifest['contract_version'] == '1.5')
    for fixture in manifest['fixtures']:
        require(fixture['observation_paths'] == PATHS)
        require(fixture['initial_accounts'] == [])
        environment(fixture['environment_overlay'], ['BROWSER', 'XDG_CURRENT_DESKTOP', 'OWNED_AUTH_TOKEN'])
        require(fixture['environment_overlay']['BROWSER'] == '/sandbox/config/owned-browser' and fixture['environment_overlay']['XDG_CURRENT_DESKTOP'] == 'X-Generic')
        actions = fixture['steps']
        by_id = {action['id']: (index, action) for index, action in enumerate(actions)}
        require(len(by_id) == len(actions))
        require(sum(action['kind'] == 'server_launch' for action in actions) == (0 if fixture['case_id'] in ['A01', 'I07'] else 1))
        for index, action in enumerate(actions):
            kind = action['kind']
            require(isinstance(action['expected'], dict))
            expected = action['expected']
            if kind == 'server_launch':
                require(index == 0 and action['argv'] == ['serve', '--service'])
                require(expected['exit_codes'] == [130] and expected['signals'] == [None])
            elif kind == 'http':
                require(action['method'] in ['GET', 'POST', 'PATCH', 'DELETE'] and action['authentication'] == 'owned_service')
                require(isinstance(action['path'], str) and action['path'].startswith('/api/') and '#' not in action['path'] and '://' not in action['path'])
                require('body' in action and '{{service_password}}' not in str(action['body']))
                keys(expected, ['status', 'body_mode', 'json', 'accounts'])
                require(isinstance(expected['status'], int) and expected['body_mode'] in ['empty', 'json', 'readiness', 'accounts'])
                if expected['body_mode'] == 'accounts':
                    require(expected['json'] is None); accounts(expected['accounts'])
                else:
                    require(expected['accounts'] is None)
                if expected['body_mode'] in ['empty', 'readiness']:
                    require(expected['json'] is None)
            else:
                require(kind == 'cli' and action['argv'][0] == 'auth' and all(isinstance(item, str) and '{{service_password}}' not in item for item in action['argv']))
                environment(action['environment_overlay'], ['OPENCODE_PASSWORD', 'OPENCODE_SERVER_PASSWORD'])
                require(action['stream_mode'] in ['pipe', 'pty'])
                if action['stream_mode'] == 'pipe':
                    require(action['pty'] is None)
                else:
                    require(action['pty']['rows'] == 24 and action['pty']['columns'] == 100 and action['pty']['term'] == 'xterm-256color' and action['pty']['echo'] is False)
                    for item in action['pty']['inputs']:
                        require(isinstance(item['wait'], str) and item['wait']); encoded(item['bytes_base64'])
                keys(expected, ['exit_code', 'signal', 'stdout', 'stderr', 'files', 'state_checks'])
                require((isinstance(expected['exit_code'], int) and expected['signal'] is None) or (expected['exit_code'] is None and isinstance(expected['signal'], str)))
                output(expected['stdout']); output(expected['stderr'])
                for item in expected['files']:
                    keys(item, ['path', 'exists', 'bytes_base64', 'json'])
                    require(item['path'] in PATHS and isinstance(item['exists'], bool))
                    require(item['exists'] or (item['bytes_base64'] is None and item['json'] is None))
                    if item['bytes_base64'] is not None:
                        encoded(item['bytes_base64'])
                for check in expected['state_checks']:
                    require(check['confirmation_id'] in by_id and check['source'] in ['http_body', 'cli_stdout'])
                    accounts(check['accounts'])
        names = set()
        for alias in fixture['aliases']:
            keys(alias, ['name', 'integration_id', 'label', 'method', 'producer_id', 'confirmation'])
            require(isinstance(alias['name'], str) and alias['name'] and alias['name'] not in names and alias['method'] in ['key', 'oauth'])
            names.add(alias['name'])
            producer_index, producer = by_id[alias['producer_id']]
            confirmation_index, confirmation = by_id[alias['confirmation']['id']]
            require(producer_index < confirmation_index)
            require((producer['kind'] == 'cli' and producer['argv'][:2] == ['auth', 'login']) or (producer['kind'] == 'http' and producer['method'] == 'POST' and '/connect/key' in producer['path']))
            require((alias['confirmation']['source'] == 'http_body' and confirmation['kind'] == 'http' and confirmation['method'] == 'GET' and alias['confirmation']['pointer'] == '/data/connections/0/id') or (alias['confirmation']['source'] == 'cli_stdout' and confirmation['kind'] == 'cli' and alias['confirmation']['pointer'] == '/0/connections/0/id'))
        for file in fixture['files']:
            require(isinstance(file['mode'], int) and 0 <= file['mode'] <= 511)
            require(str(PurePosixPath(file['sandbox_path'])) == file['sandbox_path'] and '..' not in PurePosixPath(file['sandbox_path']).parts)
