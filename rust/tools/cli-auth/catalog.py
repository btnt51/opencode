"""Expanded annex 1.5 actions and expectations, defined before capture."""
import base64
import copy
import json
from urllib.parse import quote

G = 'owned-auth'
U = 'owned-other'
LOCATION = '?location%5Bdirectory%5D=%2Fsandbox%2Fcwd'
PATHS = ['/sandbox/config/.opencode/opencode.json', '/sandbox/config/.opencode/opencode.jsonc', '/sandbox/config/cli.json', '/sandbox/config/opencode.json', '/sandbox/config/opencode.jsonc', '/sandbox/markers/browser.log', '/sandbox/markers/form-answer.json']


def encoded(value):
    return base64.b64encode(value.encode()).decode()


def output(mode='exact', value=''):
    return dict(mode=mode, contains=value if mode == 'logical' else [], exact_base64=encoded(value) if mode == 'exact' else None, json=value if mode == 'json' else None, rows=value if mode == 'table' else None)


class Plan:
    def __init__(self, identifier):
        self.id = identifier
        self.steps = []
        self.aliases = []
        self.accounts = []

    def add(self, kind, **values):
        action = dict(id=self.id + '-' + str(len(self.steps) + 1).zfill(3), kind=kind, **values)
        self.steps.append(action)
        return action

    def http(self, method, path, body=None, mode='empty', accounts=None):
        return self.add('http', method=method, path=path + (LOCATION if path.startswith('/api/integration') or path == '/api/model/default' else ''), authentication='owned_service', body=body, expected=dict(status=200 if method == 'GET' else 204, body_mode=mode, json=None, accounts=copy.deepcopy(accounts)))

    def ready(self):
        self.add('server_launch', argv=['serve', '--service'], expected=dict(exit_codes=[130], signals=[None]))
        self.http('GET', '/api/model/default', mode='readiness')
        self.inventory()

    def inventory(self):
        return self.http('GET', '/api/integration', mode='accounts', accounts=self.accounts)

    def connection(self, name, label, method='key'):
        return dict(type='credential', id='{{credential:' + name + '}}', label=label, method=method)

    def put(self, integration, connection):
        match = next((item for item in self.accounts if item['id'] == integration), None)
        if match is None:
            name = 'Owned Form' if integration == 'owned-form' else 'Other Auth' if integration == U else '127.0.0.1' if integration.startswith('http:') else 'Owned Auth'
            if self.id == 'S04' and integration == U:
                name = 'Owned Auth'
            match = dict(id=integration, name=name, connections=[])
            self.accounts.append(match)
            self.accounts.sort(key=lambda item: item['name'].lower())
        match['connections'].insert(0, connection)

    def alias(self, name, target, label, method, producer, confirmation, source='http_body'):
        self.aliases.append(dict(name=name, integration_id=target, label=label, method=method, producer_id=producer['id'], confirmation=dict(id=confirmation['id'], source=source, pointer='/data/connections/0/id' if source == 'http_body' else '/0/connections/0/id')))

    def confirm(self, name, target, label, method, producer):
        expected = [copy.deepcopy(item) for item in self.accounts if item['id'] == target]
        confirmation = self.http('GET', '/api/integration/' + quote(target, safe=''), mode='accounts', accounts=expected)
        self.alias(name, target, label, method, producer, confirmation)

    def seed(self, name):
        target = U if name == 'U' else G
        label = 'Other Account' if name == 'U' else 'Owned ' + name
        key = 'owned-other-key' if name == 'U' else 'owned-key-' + name.lower()
        producer = self.http('POST', '/api/integration/' + target + '/connect/key', dict(key=key, label=label))
        self.put(target, self.connection(name, label))
        self.confirm(name, target, label, 'key', producer)

    def environment(self):
        self.put(G, dict(type='env', name='OWNED_AUTH_TOKEN'))

    def cli(self, argv, code=0, messages=None, terminal=None, stdout=None, stderr=None, overlay=None, marker=None):
        if code == 0 and stdout is None and len(argv) > 1 and argv[1] in ['login', 'logout', 'switch'] and 'Canceled' not in (messages or []):
            name = 'Owned Form' if 'owned-form' in argv else '127.0.0.1' if any(value.startswith('http://127.0.0.1:49378') for value in argv) else 'Owned Auth'
            positive = {'login': 'Connected to ', 'logout': 'Removed account from ', 'switch': 'Switched account for '}[argv[1]] + name
            messages = [value for value in messages or [] if value not in [positive, 'Done']] + [positive, 'Done']
        expected = dict(exit_code=code, signal=None, stdout=stdout if stdout is not None else output('logical', messages or []), stderr=stderr if stderr is not None else output(), files=[], state_checks=[])
        if self.id.startswith('F'):
            expected['files'].append(dict(path='/sandbox/markers/form-answer.json', exists=marker is not None, bytes_base64=None, json=marker))
        return self.add('cli', argv=argv, stream_mode='pty' if terminal is not None else 'pipe', environment_overlay=overlay or {}, pty=dict(rows=24, columns=100, term='xterm-256color', echo=False, inputs=[dict(wait=wait, bytes_base64=encoded(value)) for wait, value in terminal]) if terminal is not None else None, expected=expected)

    def finish(self, action):
        check = self.inventory()
        action['expected']['state_checks'].append(dict(confirmation_id=check['id'], source='http_body', accounts=copy.deepcopy(self.accounts)))

    def login(self, method, terminal=None, code=0, messages=None, answers=None, target=G, name=None, label=None, marker=None):
        argv = ['auth', 'login', target, '--method', method]
        argv += [token for answer in answers or [] for token in ['--answer', answer]]
        action = self.cli(argv, code=code, messages=messages or (['Done'] if code == 0 else []), terminal=terminal, marker=marker)
        if name:
            kind = 'oauth' if target == 'owned-form' or method in ['auto', 'code', 'form'] else 'key'
            label = label or ('Owned Form' if target == 'owned-form' else 'Owned Auth')
            self.put(target, self.connection(name, label, kind))
            self.confirm(name, target, label, kind, action)
        self.finish(action)
        return action

    def account(self, verb, account, target=G, code=0, messages=None, terminal=None):
        argv = ['auth', verb] + ([target] if target is not None else []) + ([account] if account is not None else [])
        return self.cli(argv, code=code, messages=messages or [], terminal=terminal)

    def reorder(self, names):
        group = next(item for item in self.accounts if item['id'] == G)
        by_id = {item['id']: item for item in group['connections']}
        group['connections'] = [by_id['{{credential:' + name + '}}'] for name in names]
        self.accounts = [item for item in self.accounts if item['connections']]


def build(identifier, form):
    p = Plan(identifier)
    if identifier not in ['A01', 'I07']:
        p.ready()
    if identifier in ['A06', 'A07', 'A08', 'S15']:
        p.environment()
        # Readiness inventory already sees environment credentials.
        p.steps[2]['expected']['accounts'] = copy.deepcopy(p.accounts)
    if identifier.startswith('A'):
        if identifier == 'A01':
            p.cli(['auth'], messages=['manage AI providers and credentials', 'opencode auth <subcommand> [flags]', 'SUBCOMMANDS', 'list providers and credentials', 'log in to a provider', 'log out of a saved account', 'switch the active account for an integration'])
            return p
        if identifier in ['A04', 'A05']:
            p.seed('A'); p.seed('B')
        if identifier == 'A08':
            p.seed('A')
        json_mode = identifier in ['A03', 'A05', 'A07', 'A08']
        rows = [dict(integration=item['name'], source=connection['label'] if connection['type'] == 'credential' else connection['name'], type='stored' if connection['type'] == 'credential' else 'environment') for item in p.accounts for connection in item['connections']]
        action = p.cli(['auth', 'list'] + (['--format', 'json'] if json_mode else []), stdout=output('json', copy.deepcopy(p.accounts)) if json_mode else output('table', rows) if rows else output('exact', 'No authenticated integrations\n'))
        p.finish(action)
        return p
    if identifier.startswith('S') or identifier == 'K06':
        n = int(identifier[1:]) if identifier.startswith('S') else 6
        if identifier == 'K06':
            p.seed('A'); p.seed('B')
            action = p.account('switch', '{{credential:B}}'); p.finish(action)
            return p
        if n not in [15, 16]:
            p.seed('A')
        if n not in [4, 5, 13, 15, 16]:
            p.seed('B')
        p.seed('U')
        if n in [9, 14]:
            for name in ['A', 'B']:
                p.http('PATCH', '/api/credential/{{credential:' + name + '}}', dict(label='Duplicate'))
            for connection in next(item for item in p.accounts if item['id'] == G)['connections']:
                connection['label'] = 'Duplicate'
        if n in [11, 12]:
            for target, remaining in ([('{{credential:A}}', ['B']), ('{{credential:B}}', [])] if n == 11 else [('oWnEd B', ['A']), ('Owned A', [])]):
                action = p.account('logout', target); p.reorder(remaining); p.finish(action)
            return p
        target = {2: 'oWnEd AuTh', 3: 'owned-auth///', 4: 'Owned Auth', 5: 'missing-auth'}.get(n, G)
        account = {7: 'oWnEd A', 8: 'missing-account', 9: 'Duplicate', 10: '{{credential:U}}', 13: 'missing-account', 14: 'Duplicate', 15: 'anything', 16: 'anything'}.get(n, '{{credential:A}}')
        diagnostics = {4: ['Integration name "Owned Auth" is ambiguous'], 5: ['Integration not found: missing-auth'], 8: ['Credential not found for Owned Auth: missing-account'], 9: ['Credential label "Duplicate" is ambiguous'], 10: ['Credential not found for Owned Auth:'], 13: ['Credential not found for Owned Auth: missing-account'], 14: ['Credential label "Duplicate" is ambiguous'], 15: ['unset the environment variable'], 16: ['No stored credentials for Owned Auth']}
        action = p.account('logout' if n >= 13 else 'switch', account, target, code=1 if n in diagnostics else 0, messages=diagnostics.get(n))
        if n in [1, 2, 3, 6, 7]:
            p.reorder(['A', 'B'])
        p.finish(action)
        return p
    if identifier.startswith('N'):
        n = int(identifier[1:])
        argv = {1: ['auth', 'login'], 2: ['auth', 'logout'], 3: ['auth', 'switch'], 4: ['auth', 'logout', G], 5: ['auth', 'switch', G], 6: ['auth', 'login', G], 7: ['auth', 'login', G, '--method', 'key'], 8: ['auth', 'login', 'owned-form', '--method', 'form']}[n]
        message = 'Pass an integration ID or name when running without an interactive terminal' if n <= 3 else 'Pass a credential ID or label when running without an interactive terminal' if n <= 5 else 'Pass --method when running without an interactive terminal' if n == 6 else 'interactive terminal'
        action = p.cli(argv, code=1, messages=[message]); p.finish(action)
        return p
    if identifier.startswith('K'):
        n = int(identifier[1:])
        wait = 'Owned key' if n == 3 else 'Enter your Owned Auth API key'
        if n == 4:
            p.login('key', terminal=[(wait, '\x03')], code=130, messages=['Cancelled'])
        elif n == 5:
            p.login('key', terminal=[(wait, '\r'), ('Required', 'owned-key-a\r')], name='A')
        else:
            p.login('oWnEd KeY' if n == 3 else 'key', terminal=[(wait, 'owned-key-a\r')], name='A')
            if n == 2:
                p.login('key', terminal=[(wait, 'owned-key-b\r')], name='B', label='Owned Auth 2')
        return p
    if identifier.startswith('F'):
        n = int(identifier[1:])
        successes = {1: dict(v='a=b'), 2: dict(v=2.5), 3: dict(v=2), 4: dict(v=False), 5: dict(v=['a', 'b']), 6: dict(v='base'), 7: dict(v='override'), 8: dict(v='last'), 20: dict(gate='on', v='ok')}
        errors = {9: 'Expected --answer key=value', 10: 'Unknown form field: other', 11: 'Form field is not active: v', 12: 'Expected a JSON value for form field: v', 13: 'v: Expected a number', 14: 'v: Must be at least 2', 15: 'v: Expected an integer', 16: 'v: Must be at least 2 characters', 17: 'v: Select an available option', 18: 'v: Select at most 1', 19: 'External form field requires interactive confirmation: v'}
        p.login('form', target='owned-form', answers=form(n)[1], code=0 if n in successes else 1, messages=['Done'] if n in successes else [errors[n]], name='A' if n in successes else None, marker=successes.get(n))
        return p
    if identifier.startswith('O'):
        n = int(identifier[1:])
        methods = {1: 'auto', 2: 'failed', 3: 'expired', 4: 'pending', 5: 'code', 6: 'code', 7: 'code', 8: 'start-fail', 9: 'missing-method', 10: 'Duplicate'}
        messages = {2: ['Owned callback rejected'], 3: ['Authorization expired'], 4: ['Canceled'], 6: ['interactive terminal'], 7: ['Authentication failed', 'UnexpectedStatus: 500'], 8: ['Authentication failed'], 9: ['Authentication method not found: missing-method', 'Available:', 'command', 'auto', 'failed', 'expired', 'code', 'key'], 10: ['Authentication method "Duplicate" is ambiguous']}
        terminal = {4: [('Waiting for authorization', '\x03')], 5: [('Paste the authorization code', 'owned-code\r')], 7: [('Paste the authorization code', 'owned-wrong-code\r')]}.get(n)
        p.login(methods[n], terminal=terminal, code=0 if n in [1, 4, 5] else 1, messages=messages.get(n), name='A' if n in [1, 5] else None)
        return p
    if identifier.startswith('C'):
        n = int(identifier[1:])
        methods = {1: 'command', 2: 'progress', 3: 'nonzero', 4: 'empty', 5: 'missing', 6: 'pending-command', 7: 'command'}
        messages = {2: ['Owned authentication progress', 'Connected to Owned Auth', 'Done'], 3: ['Owned command failed'], 4: ['Authentication command returned no credential'], 5: ['Authentication failed'], 6: ['Canceled'], 7: ['Unknown form field: v']}
        p.login(methods[n], code=0 if n in [1, 2, 6] else 1, messages=messages.get(n), terminal=[('Owned pending command progress', '\x03')] if n == 6 else None, answers=['v=x'] if n == 7 else None, name='A' if n in [1, 2] else None)
        return p
    if identifier.startswith('I'):
        n = int(identifier[1:])
        if n in [3, 4, 6]:
            p.seed('A'); p.seed('B')
        if n == 1:
            action = p.cli(['auth', 'login', '--method', 'key'], terminal=[('Select integration', 'Owned Auth'), ('Owned Auth', '\r'), ('Enter your Owned Auth API key', 'owned-key-a\r')], messages=['Done'])
            p.put(G, p.connection('A', 'Owned Auth')); p.confirm('A', G, 'Owned Auth', 'key', action)
        elif n == 2:
            action = p.cli(['auth', 'login', G], terminal=[('Select login method', '\r')], messages=['Done'])
            p.put(G, p.connection('A', 'Owned Auth')); p.confirm('A', G, 'Owned Auth', 'key', action)
        elif n == 3:
            action = p.account('logout', None, target=None, terminal=[('Select integration', 'Owned Auth'), ('Owned Auth', '\r'), ('Select Owned Auth account to log out', '\r')])
            p.reorder(['A'])
        elif n == 4:
            action = p.account('switch', None, terminal=[('Select Owned Auth account to switch to', 'Owned A'), ('Owned A', '\r')]); p.reorder(['A', 'B'])
        elif n == 5:
            action = p.cli(['auth', 'login'], terminal=[('Select integration', '\x03')], code=130, messages=['Cancelled'])
        elif n == 6:
            action = p.account('switch', None, terminal=[('Select Owned Auth account to switch to', '\x03')], code=130, messages=['Cancelled'])
        else:
            producer = p.cli(['auth', 'login', G, '--method', 'command', '--standalone'], messages=['Done'])
            p.put(G, p.connection('A', 'Owned Auth'))
            confirmation = p.cli(['auth', 'list', '--standalone', '--format', 'json'], stdout=output('json', copy.deepcopy(p.accounts)))
            p.alias('A', G, 'Owned Auth', 'key', producer, confirmation, 'cli_stdout')
            producer['expected']['state_checks'].append(dict(confirmation_id=confirmation['id'], source='cli_stdout', accounts=copy.deepcopy(p.accounts)))
            return p
        p.finish(action)
        return p
    if identifier.startswith('E'):
        n = int(identifier[1:])
        if n == 2:
            p.seed('A')
        overlay = dict(OPENCODE_PASSWORD=None, OPENCODE_SERVER_PASSWORD=None)
        if n == 2:
            overlay['OPENCODE_PASSWORD'] = 'owned-incorrect-password'
        if n == 4:
            overlay['OPENCODE_PASSWORD'] = '{{service_password}}'
        # Port 49379 is held bound without listen by the controller for E03.
        url = 'http://127.0.0.1:49379' if n == 3 else '{{server_url}}'
        messages = {1: ['Server at {{server_url}} did not provide a compatible V2 health response'], 2: ['Server at {{server_url}} did not provide a compatible V2 health response'], 3: ['Could not reach server'], 4: ['--server and --standalone cannot be combined']}
        action = p.cli(['auth', 'list', '--server', url] + (['--standalone'] if n == 4 else []) + ['--format', 'json'], code=1, stdout=output(), stderr=output('logical', messages[n]), overlay=overlay)
        p.finish(action)
        if n == 2:
            action = p.cli(['auth', 'list', '--server', '{{server_url}}', '--format', 'json'], stdout=output('json', copy.deepcopy(p.accounts)), overlay=dict(OPENCODE_PASSWORD='{{service_password}}', OPENCODE_SERVER_PASSWORD=None))
            p.finish(action)
        return p
    target = 'http://127.0.0.1:49378' + ('/no-auth' if identifier == 'D02' else '')
    p.login('login', target=target, name='A' if identifier == 'D01' else None, label='127.0.0.1', code=0 if identifier == 'D01' else 1, messages=['Done'] if identifier == 'D01' else ['Discovery failed'])
    return p
