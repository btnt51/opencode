"""Owned process and mount supervision; application imports occur only after the gate."""
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

LIMIT = 1048576
TIMEOUT = 15
NAMES = sorted(['HOME', 'LANG', 'LC_ALL', 'NO_COLOR', 'OPENCODE_CONFIG_DIR',
                'OPENCODE_TEST_HOME', 'PATH', 'PWD', 'TEMP', 'TERM', 'TMP', 'TMPDIR',
                'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_STATE_HOME'])
CONTROLS = ['uid_preserved', 'home_preserved', 'private_cwd', 'private_write',
            'host_canary_hidden', 'readonly_input', 'ipv4_denied', 'ipv6_denied',
            'pathname_unix_denied', 'abstract_unix_denied',
            'child_environment_allowlisted', 'descendant_cleanup']
CASES = [
    ('help-root', ['--help']), ('help-upgrade', ['upgrade', '--help']),
    ('help-update', ['update', '--help']), ('help-run', ['run', '--help']),
    ('help-stats', ['stats', '--help']), ('help-session-list', ['session', 'list', '--help']),
    ('help-pair', ['pair', '--help']), ('root-unknown-flag', ['--m0l-invalid-option']),
    ('root-missing-session', ['--session']),
    ('upgrade-invalid-method', ['upgrade', '--method', 'm0l-invalid']),
    ('update-invalid-method', ['update', '--method', 'm0l-invalid']),
    ('upgrade-missing-method', ['upgrade', '--method']),
    ('run-invalid-format', ['run', '--format', 'm0l-invalid']),
    ('stats-negative-days', ['stats', '--days', '-1']),
    ('stats-zero-limit', ['stats', '--limit', '0']),
    ('stats-low-year', ['stats', '--year', '1969']),
    ('stats-high-year', ['stats', '--year', '10000']),
    ('stats-noninteger-limit', ['stats', '--limit', 'abc']),
    ('session-list-zero-max', ['session', 'list', '--max-count', '0']),
    ('session-list-invalid-format', ['session', 'list', '--format', 'm0l-invalid']),
    ('session-delete-missing-id', ['session', 'delete']),
    ('session-import-missing-file', ['session', 'import']),
    ('pair-missing-url', ['pair', '--url']),
    ('pair-malformed-url', ['pair', '--url', 'm0l-invalid']),
    ('pair-invalid-scheme', ['pair', '--url', 'ftp://example.invalid']),
    ('pair-credentials', ['pair', '--url', 'https://user:pass@example.invalid']),
    ('pair-query', ['pair', '--url', 'https://example.invalid/?x=1']),
    ('pair-fragment', ['pair', '--url', 'https://example.invalid/#x']),
]


# Closed coverage policy: callers cannot supply commands or a case file.
COVERAGE_HELP_PATHS = [
    'acp', 'api', 'auth', 'auth/list', 'auth/login', 'auth/logout', 'auth/switch',
    'debug', 'debug/agents', 'debug/config', 'debug/paths',
    'mcp', 'mcp/add', 'mcp/auth', 'mcp/list', 'mcp/logout', 'mini', 'models',
    'plugin', 'plugin/add', 'plugin/check', 'plugin/list', 'plugin/remove', 'plugin/update',
    'reload', 'serve', 'service', 'service/get', 'service/restart', 'service/set',
    'service/start', 'service/status', 'service/stop', 'service/unset',
    'session', 'session/delete', 'session/export', 'session/import', 'uninstall',
]
COVERAGE_CASES = [('help-' + path.replace('/', '-'), path.split('/') + ['--help'])
                  for path in COVERAGE_HELP_PATHS] + [
    ('api-missing-request', ['api']),
    ('mcp-add-missing-name', ['mcp', 'add']),
    ('mcp-auth-missing-name', ['mcp', 'auth']),
    ('mcp-logout-missing-name', ['mcp', 'logout']),
    ('plugin-add-missing-package', ['plugin', 'add']),
    ('plugin-remove-missing-package', ['plugin', 'remove']),
    ('service-set-missing-key', ['service', 'set']),
    ('service-set-missing-value', ['service', 'set', 'm0r1']),
    ('service-unset-missing-key', ['service', 'unset']),
    ('auth-list-invalid-format', ['auth', 'list', '--format', 'm0r1-invalid']),
    ('debug-paths-invalid-name', ['debug', 'paths', 'm0r1-invalid']),
    ('mini-invalid-replay-limit', ['mini', '--replay-limit', 'abc']),
    ('serve-invalid-port', ['serve', '--port', 'abc']),
    ('stats-inline-negative-days', ['stats', '--days=-1']),
    ('serve-empty-cors', ['serve', '--cors=']),
    ('api-invalid-param', ['api', 'GET', '/m0r1', '--param', 'm0r1-invalid']),
    ('mcp-add-invalid-header', ['mcp', 'add', 'm0r1', '--header', 'm0r1-invalid']),
    ('mcp-add-invalid-env', ['mcp', 'add', 'm0r1', '--env', 'm0r1-invalid']),
    ('api-header-overflow', ['api', 'GET', '/m0r1'] + ['--header', 'm0r1'] * 101),
    ('auth-answer-overflow', ['auth', 'login'] + ['--answer', 'm0r1'] * 101),
    ('run-file-overflow', ['run'] + ['--file', 'm0r1'] * 101),
    ('root-invalid-auto', ['--auto=m0r1-invalid']),
    ('api-request-overflow', ['api', 'GET', '/m0r1', 'm0r1-extra']),
]


# Closed state policy; fixtures and arguments are never accepted from callers.
STATE_FULL = dict(hostname='127.0.0.2', port=4098, password='m0r1-fixture-password',
                  cors=['https://one.example.test'], env=dict(A='alpha', B='beta'))


def state_scenarios():
    rows = []

    def add(name, fixture, commands, delta=None):
        rows.append((name, fixture, delta or {}, commands))

    get = ['service', 'get']
    add('S01', 'absent', [get])
    add('S02', 'absent', [get + suffix for suffix in [['hostname'], ['port'], ['cors'], ['env'], ['env', 'MISSING']]])
    add('S03', 'absent', [get + ['password'], get + ['password'], get])
    add('S04', 'full', [get + suffix for suffix in [[], ['hostname'], ['port'], ['password'], ['cors'], ['env'], ['env', 'A'], ['env', 'MISSING']]])
    for name, fixture in [('S05', 'corrupt'), ('S06', 'invalid-port')]:
        add(name, fixture, [get, get + ['port'], get + ['env']])
    add('S07', 'empty-password', [get + ['password'], get + ['password'], get])
    setters = [['hostname', '127.0.0.9'], ['hostname', ''], ['port', '1'], ['port', '65535'],
               ['port', '1e3'], ['port', '0x10'], ['password', 'm0r1-replacement'], ['password', ''],
               ['cors', 'https://two.example.test'], ['cors', ' https://two.example.test , http://127.0.0.1:8080 '],
               ['env', 'A', 'replaced'], ['env', 'C', '']]
    for index, suffix in enumerate(setters, 1):
        add(f'M{index:02}', 'full', [['service', 'set', *suffix], get])
    for index, suffix in enumerate([['hostname'], ['port'], ['password'], ['cors'], ['env', 'A'], ['env', 'A'], ['env', 'MISSING'], ['port']], 1):
        add(f'U{index:02}', 'single-env' if index == 6 else 'absent' if index == 8 else 'full', [['service', 'unset', *suffix], get])
    for verb in ['get', 'set', 'unset']:
        add('E01-' + verb, 'full', [['service', verb, 'm0r1-unknown', *(['x'] if verb == 'set' else [])]])
    for family, verb in [('E02', 'get'), ('E03', 'set'), ('E04', 'unset')]:
        for key in ['hostname', 'port', 'password', 'cors']:
            add(f'{family}-{key}', 'full', [['service', verb, key, *(['x'] if verb == 'set' else []), 'extra']])
    add('E05', 'full', [['service', 'set', 'env', 'A']])
    add('E06', 'full', [['service', 'unset', 'env']])
    for name, value in [('zero', '0'), ('high', '65536'), ('fraction', '1.5'), ('text', 'abc'), ('infinity', 'Infinity')]:
        add('E07-' + name, 'full', [['service', 'set', 'port', value]])
    for name, value in [('scheme', 'ftp://one.example.test'), ('slash', 'https://one.example.test/'),
                        ('path', 'https://one.example.test/path'), ('credentials', 'https://u:p@one.example.test'),
                        ('comma', 'https://one.example.test,'), ('relative', 'one.example.test')]:
        add('E08-' + name, 'full', [['service', 'set', 'cors', value]])
    add('P01', 'absent', [['debug', 'paths']])
    for index, key in enumerate(['db', 'home', 'data', 'config', 'cache', 'state', 'tmp', 'bin', 'log', 'repos'], 2):
        add(f'P{index:02}', 'absent', [['debug', 'paths', key]])
    paths = [
        ('config', {'OPENCODE_CONFIG_DIR': None}),
        ('config', {'OPENCODE_CONFIG_DIR': '/sandbox/override-config', 'XDG_CONFIG_HOME': '/sandbox/other-config'}),
        ('home', {'OPENCODE_TEST_HOME': None}),
        ('db', {'OPENCODE_DB': 'nested/custom.db'}), ('db', {'OPENCODE_DB': '/sandbox/db/custom.db'}),
        ('db', {'OPENCODE_DB': ':memory:'}), ('db', {'OPENCODE_DISABLE_CHANNEL_DB': '1'}),
        ('db', {'OPENCODE_DISABLE_CHANNEL_DB': 'true'}), ('db', {'OPENCODE_DISABLE_CHANNEL_DB': '0'}),
        ('db', {'OPENCODE_DISABLE_CHANNEL_DB': 'false'}),
        ('db', {'OPENCODE_DB': 'nested/custom.db', 'OPENCODE_DISABLE_CHANNEL_DB': '1'}), ('db', {'OPENCODE_DB': ''})]
    for index, (key, delta) in enumerate(paths, 12):
        add(f'P{index:02}', 'absent', [['debug', 'paths', key]], delta)
    return rows


def state_snapshot(directory, env):
    def physical(path):
        return directory / path.lstrip('/')

    def file(path):
        target = physical(path)
        exists = target.exists()
        return dict(path=path, exists=exists, mode=target.stat().st_mode & 0o7777 if exists else None,
                    bytes_base64=base64.b64encode(target.read_bytes()).decode() if exists else None)

    config = env.get('OPENCODE_CONFIG_DIR', env['XDG_CONFIG_HOME'] + '/opencode') + '/service-local.json'
    data = env['XDG_DATA_HOME'] + '/opencode'
    selected = env.get('OPENCODE_DB', 'opencode.db' if env.get('OPENCODE_DISABLE_CHANNEL_DB') in ('1', 'true') else 'opencode-local.db')
    database = selected if selected.startswith('/') else data + '/' + selected
    registrations = [dict(path=path, exists=physical(path).exists() or physical(path).is_symlink()) for path in
                     ['/sandbox/xdg/state/opencode/service-local.json', '/sandbox/xdg/state/opencode/service.json']]
    return dict(config=file(config), temporary=file(config + '.tmp'), registrations=registrations,
                database_file_exists=False if selected == ':memory:' else physical(database).is_file())


SERVICE_CHANNELS = ['latest', 'dev', 'beta', 'next', 'local', 'prod', 'feature/a', 'feature?a']
SERVICE_ELIGIBLE = [1, 2, 3, 5, 6, 7]


def service_name(channel):
    return 'service.json' if channel in SERVICE_CHANNELS[:4] else 'service-' + channel.replace('/', '-').replace('?', '-') + '.json'


def service_legacy(channel):
    return 'service-' + hashlib.sha1(channel.encode()).hexdigest() + '.json'


def service_scenarios():
    rows = []
    get = ['service', 'get']
    def add(name, steps, configs=None, registrations=None):
        rows.append((name, steps, configs or {}, registrations or {}))
    for profile, channel in enumerate(SERVICE_CHANNELS):
        current = service_name(channel)
        for row, commands in enumerate([[get], [get], [['service', 'set', 'hostname', 'written.example.test'], get + ['hostname'], get + ['password'], get + ['password'], get], [['debug', 'paths', 'db']]], 1):
            add(f'A{profile+1:02}-{row}', [(profile, command) for command in commands], {current: 'F'} if row == 2 else {})
    for index, profile in enumerate(SERVICE_ELIGIBLE, 1):
        channel = SERVICE_CHANNELS[profile]
        for row, (legacy, current) in enumerate([('F', None), ('F', 'G'), ('BAD', None), ('INVALID', None), ('F', 'BAD'), ('U', None)], 1):
            seeds = {service_legacy(channel): legacy}
            if current:
                seeds[service_name(channel)] = current
            add(f'B{index:02}-{row}', [(profile, get)], seeds)
    for index, profile in [(7, 0), (8, 4)]:
        add(f'B{index:02}', [(profile, get)], {service_legacy(SERVICE_CHANNELS[profile]): 'F'})
    status = ['service', 'status']
    for profile in range(8):
        add(f'C{profile+1:02}-1', [(profile, status)])
    for name, seed in [('C09', 'BAD'), ('C10', ('H', '9.8.7', 0)), ('C11', ('H', '9.8.7', None))]:
        add(name, [(4, status)], registrations={'service-local.json': seed})
    for index, profile in enumerate(SERVICE_ELIGIBLE, 12):
        channel = SERVICE_CHANNELS[profile]
        versions = ['9.8.7', None, '7.0.0', f'0.0.0-{channel}-123', f'0.0.0-{channel}-123.4', f'0.0.0-{channel}-123x', f'0.0.0-{channel}-123.4.5', f'0.0.0-{channel}-']
        for category, version in enumerate(versions, 1):
            add(f'C{index:02}-{category}', [(profile, status)], registrations={service_legacy(channel): ('H', version, None)})
    for index, profile in enumerate([5, 6, 7], 18):
        channel = SERVICE_CHANNELS[profile]
        for row in range(1, 6):
            seeds = {'service.json': ('J', '9.8.7', None)}
            if row != 1:
                seeds[service_legacy(channel)] = ('H', '7.0.0' if row == 3 else '9.8.7', None)
            if row >= 4:
                seeds[service_name(channel)] = 'BAD' if row == 4 else ('K', '7.0.0', None)
            add(f'C{index:02}-{row}', [(profile, status)], registrations=seeds)
    for profile, channel in enumerate(SERVICE_CHANNELS):
        for row in [1, 2]:
            add(f'D{profile+1:02}-{row}', [(profile, ['service', 'stop'])], registrations={service_name(channel): 'BAD'} if row == 2 else {})
    add('D09', [(4, ['service', 'stop'])], registrations={'service-local.json': ('H', '9.8.7', 0)})
    add('E01', [(0, ['service', 'set', 'hostname', 'first.example.test']), (1, get + ['hostname']), (2, ['service', 'set', 'hostname', 'second.example.test']), (3, get + ['hostname'])])
    add('E02', [(6, ['service', 'set', 'hostname', 'collision.example.test']), (7, get + ['hostname']), (5, get + ['hostname'])])
    add('E03', [(5, ['service', 'set', 'hostname', 'prod.example.test']), (4, get + ['hostname']), (0, get + ['hostname'])])
    add('E04', [(2, get + ['password']), (1, get + ['password']), (3, get), (0, get + ['password'])])
    return rows


def service_inventory(steps, case_id):
    profiles = sorted({profile for profile, _ in steps})
    names = {'service.json', *(service_name(SERVICE_CHANNELS[profile]) for profile in profiles), *(service_legacy(SERVICE_CHANNELS[profile]) for profile in profiles if profile in SERVICE_ELIGIBLE)}
    configs = set(names)
    if case_id in ('B07', 'B08'):
        configs.add(service_legacy(SERVICE_CHANNELS[profiles[0]]))
    return ([f'/sandbox/config/{name}' for name in sorted(configs)], [f'/sandbox/xdg/state/opencode/{name}' for name in sorted(names)])


def service_snapshot(directory, inventory):
    def file(path):
        target = directory / path.lstrip('/')
        exists = target.exists()
        return dict(path=path, exists=exists, mode=target.stat().st_mode & 0o7777 if exists else None,
                    bytes_base64=base64.b64encode(target.read_bytes()).decode() if exists else None)
    configs, registrations = inventory
    return dict(configs=[file(path) for path in configs], registrations=[file(path) for path in registrations],
                temporaries=[file(path + '.tmp') for path in configs],
                database_file_exists=any(path.is_file() for path in (directory / 'sandbox/xdg/data').rglob('*.db')))


def service_seed(directory, configs, registrations, pid=None):
    for root, seeds in [('config', configs), ('xdg/state/opencode', registrations)]:
        for name, seed in seeds.items():
            if root == 'config':
                value = dict(STATE_FULL)
                if seed == 'G':
                    value = dict(hostname='current.example.test')
                if seed == 'INVALID':
                    value['port'] = 0
                if seed == 'U':
                    value['unknown'] = 'retained-on-disk'
            elif seed != 'BAD':
                label, version, fixed = seed
                value = dict(id='fixture-' + label.lower())
                if version is not None:
                    value['version'] = version
                value.update(url='http://127.0.0.1:9', pid=pid if fixed is None else fixed, password='service-fixture-secret')
            target = directory / 'sandbox' / root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text('{\n' if seed == 'BAD' else json.dumps(value, indent=2) + '\n')
            target.chmod(0o600)


def service_registration_expected(directory, registrations, case_id):
    root = directory / 'sandbox/xdg/state/opencode'
    expected = {name: (root / name).read_bytes() for name in registrations}
    after = dict(expected)
    if case_id.startswith('C') and '-' in case_id:
        group, row = (int(part) for part in case_id[1:].split('-'))
        if 12 <= group <= 17 and row in (1, 4, 5):
            channel = SERVICE_CHANNELS[SERVICE_ELIGIBLE[group - 12]]
            after[service_name(channel)] = expected[service_legacy(channel)]
        if 18 <= group <= 20 and row <= 3:
            channel = SERVICE_CHANNELS[[5, 6, 7][group - 18]]
            source = service_legacy(channel) if row == 2 else 'service.json'
            after[service_name(channel)] = expected[source]
    return expected, after


def service_registration_guard(directory, inventory, expected, argv, attestation, live=True):
    root = directory / 'sandbox/xdg/state/opencode'
    for path in inventory[1]:
        target = directory / path.lstrip('/')
        name = Path(path).name
        if name not in expected:
            if target.exists() or target.is_symlink():
                raise Failure('capture_failed')
            continue
        if target.is_symlink() or not target.is_file() or target.stat().st_mode & 0o7777 != 0o600 or target.read_bytes() != expected[name]:
            raise Failure('capture_failed')
        data = expected[name]
        if data == b'{\n':
            continue
        value = json.loads(data)
        pid = value['pid']
        if pid == 0:
            continue
        if argv != ['service', 'status'] or not attestation or pid != attestation['fixture']['namespace_pid']:
            raise Failure('isolation_failed')
        measured = service_measure(attestation['fixture']['host_pid']) if live else attestation['after']
        if measured != attestation['before']:
            raise Failure('isolation_failed')
    if root.exists() and any(path.name not in expected for path in root.iterdir()):
        raise Failure('capture_failed')


SERVICE_WRAPPER = r"""
import os,sys,time,subprocess
from pathlib import Path
root=Path('/sandbox')
(root/'wrapper-ready').write_text(str(os.getpid()))
while not (root/'wrapper-go').exists():time.sleep(.005)
code=subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL)
(root/'wrapper-done').write_text(str(code))
while not (root/'wrapper-release').exists():time.sleep(.005)
sys.exit(code)
"""


def service_measure(pid):
    current = identities()
    if pid not in current or current[pid][2] == 'Z':
        raise Failure('isolation_failed')
    nspid = next(line.split()[1:] for line in Path(f'/proc/{pid}/status').read_text().splitlines() if line.startswith('NSpid:'))
    return dict(alive=True, start_identity=current[pid][1], pid_namespace=os.readlink(f'/proc/{pid}/ns/pid'), nspid=[int(value) for value in nspid])


def service_hook(supervisor, directory, configs, registrations, attestation):
    root = directory / 'sandbox'
    def hook():
        if not attestation and (root / 'wrapper-ready').exists():
            namespace_pid = int((root / 'wrapper-ready').read_text())
            for child in list(supervisor.active):
                supervisor.observe(child.pid)
            current = identities()
            candidates = []
            for pid, start in supervisor.observed:
                if pid not in current or current[pid][1] != start or current[pid][2] == 'Z':
                    continue
                measured = service_measure(pid)
                if measured['nspid'][-1] == namespace_pid and len(measured['nspid']) > 1:
                    candidates.append((pid, measured))
            if not candidates:
                return
            if len(candidates) != 1:
                raise Failure('isolation_failed')
            pid, measured = candidates[0]
            lineage = []
            ancestor = pid
            while ancestor != os.getpid():
                parent, start, _, _ = current[ancestor]
                lineage.insert(0, dict(pid=ancestor, start_identity=start, parent_pid=parent))
                ancestor = parent
                if ancestor not in current:
                    raise Failure('isolation_failed')
            fixture = dict(host_pid=pid, start_identity=measured['start_identity'], namespace_pid=namespace_pid,
                           pid_namespace=measured['pid_namespace'], nspid=measured['nspid'])
            attestation.update(role='namespace-wrapper', controller=dict(pid=os.getpid(), start_identity=current[os.getpid()][1]),
                               lineage=lineage, fixture=fixture, before=measured, after=None)
            service_seed(directory, configs, registrations, namespace_pid)
        if attestation and attestation['after'] is None and (root / 'wrapper-done').exists():
            measured = service_measure(attestation['fixture']['host_pid'])
            if measured != attestation['before']:
                raise Failure('isolation_failed')
            attestation['after'] = measured
    return hook


class Failure(Exception):
    pass


def identities():
    result = {}
    for path in Path('/proc').iterdir():
        if not path.name.isdigit():
            continue
        try:
            text = (path / 'stat').read_text()
            fields = text[text.rfind(')') + 2:].split()
            result[int(path.name)] = (int(fields[1]), fields[19], fields[0], int(fields[3]))
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    return result


class Supervisor:
    def __init__(self):
        self.observed = {}
        self.cleanup_ok = True
        self.active = set()
        self.roots = {}
        self.detached_observed = False
        if ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) != 0:
            raise Failure('isolation_unavailable')

    def observe(self, pid):
        current = identities()
        if pid not in self.roots and pid in current:
            self.roots[pid] = current[pid][1]
        owned = {pid} if pid in current and current[pid][1] == self.roots.get(pid) else set()
        # A subreaper adopts orphaned descendants, including double forks/setsid.
        owned.update(p for p, value in current.items() if value[0] == os.getpid())
        while True:
            expanded = owned | {p for p, value in current.items() if value[0] in owned}
            if expanded == owned:
                break
            owned = expanded
        for process in owned:
            if process in current:
                self.observed[(process, current[process][1])] = False
                if current[process][3] == process:
                    try:
                        if Path(f'/proc/{process}/cmdline').read_bytes() == b'/bin/sleep\x00300\x00':
                            self.detached_observed = True
                    except (FileNotFoundError, ProcessLookupError, PermissionError):
                        pass
        return {(p, current[p][1]) for p in owned if p in current}

    def stop(self, child):
        self.observe(child.pid)
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 3
        while True:
            self.observe(child.pid)
            current = identities()
            for (pid, start), stopped in self.observed.items():
                if not stopped and pid in current and current[pid][1] == start:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            child.poll()
            try:
                while os.waitpid(-1, os.WNOHANG)[0] > 0:
                    pass
            except ChildProcessError:
                pass
            current = identities()
            for key in self.observed:
                self.observed[key] = key[0] not in current or current[key[0]][1] != key[1]
            if all(self.observed.values()) or time.monotonic() >= deadline:
                break
            time.sleep(.01)
        self.cleanup_ok = self.cleanup_ok and all(self.observed.values())
        self.active.discard(child)

    def run(self, command, env, hook=None):
        start = time.monotonic()
        child = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 start_new_session=True)
        self.active.add(child)
        # A reused PID is admitted only for this newly spawned child generation.
        self.roots.pop(child.pid, None)
        self.observe(child.pid)
        streams = [bytearray(), bytearray()]
        selector = selectors.DefaultSelector()
        selector.register(child.stdout, selectors.EVENT_READ, 0)
        selector.register(child.stderr, selectors.EVENT_READ, 1)
        timed_out = False
        output_limited = False
        hook_failure = None
        try:
            while selector.get_map():
                self.observe(child.pid)
                if hook is not None:
                    try:
                        hook()
                    except Failure as error:
                        hook_failure = str(error)
                        break
                if time.monotonic() - start >= TIMEOUT:
                    timed_out = True
                    break
                for key, _ in selector.select(.01):
                    data = os.read(key.fileobj.fileno(), 65536)
                    if not data:
                        selector.unregister(key.fileobj)
                        continue
                    available = LIMIT - len(streams[key.data])
                    streams[key.data].extend(data[:available])
                    if len(data) > available:
                        output_limited = True
                        break
                if output_limited:
                    break
            if not timed_out and not output_limited and hook_failure is None:
                try:
                    child.wait(timeout=max(.001, TIMEOUT - (time.monotonic() - start)))
                except subprocess.TimeoutExpired:
                    timed_out = True
            code = child.poll()
        finally:
            selector.close()
            self.stop(child)
            child.stdout.close()
            child.stderr.close()
        if code is None:
            code = child.returncode
        return dict(stdout=bytes(streams[0]), stderr=bytes(streams[1]), code=code,
                    timed_out=timed_out, output_limited=output_limited,
                    elapsed_ms=max(0, int((time.monotonic() - start) * 1000)),
                    **({'hook_failure': hook_failure} if hook_failure is not None else {}))


CONTROL_CODE = r'''
import os,socket,json,sys
from pathlib import Path
out={'uid_preserved':os.getuid()==int(sys.argv[1]),
     'home_preserved':os.environ['HOME']==sys.argv[2],
     'private_cwd':os.getcwd()=='/sandbox/cwd',
     'host_canary_hidden':not Path(sys.argv[3]).exists(),
     'private_write':False,'readonly_input':False,
     'child_environment_allowlisted':sorted(os.environ)==json.loads(sys.argv[6])}
Path('/sandbox/control-write').write_bytes(b'owned')
out['private_write']=Path('/sandbox/control-write').read_bytes()==b'owned'
try:Path('/inputs/readonly').open('ab').write(b'bad')
except OSError as error:out['readonly_input']=error.errno in (13,30)
for name,family,address in [('ipv4_denied',socket.AF_INET,('192.0.2.1',9)),
 ('ipv6_denied',socket.AF_INET6,('2001:db8::1',9)),
 ('pathname_unix_denied',socket.AF_UNIX,sys.argv[4]),
 ('abstract_unix_denied',socket.AF_UNIX,bytes.fromhex(sys.argv[5]).decode())]:
 s=socket.socket(family,socket.SOCK_DGRAM if family!=socket.AF_UNIX else socket.SOCK_STREAM)
 try:s.connect(address);out[name]=False
 except OSError:out[name]=True
 finally:s.close()
print(json.dumps(out))
'''


def success(result):
    return result['code'] == 0 and not result['timed_out'] and not result['output_limited']


def main(report):
    entries = report.pop('projection_entries', None)
    supervisor = None
    state = None
    backing_paths = []
    listeners = []
    try:
        supervisor = Supervisor()
        tools = []
        for name in ['unshare', 'bwrap']:
            path = '/usr/bin/' + name
            if not Path(path).is_file():
                raise Failure('isolation_unavailable')
            version = supervisor.run([path, '--version'], {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8'})
            if not success(version) or not version['stdout'].strip():
                raise Failure('isolation_unavailable')
            tools.append(dict(name=name, path=path, sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), version=version['stdout'].decode().strip().split()[-1]))
        state = Path(tempfile.mkdtemp(prefix='opencode-m0l-'))
        projection = state / 'source'
        projection.mkdir()
        backing_paths.append(str(projection))
        baseline = Path(report['identity']['baseline_root'])
        if not isinstance(entries, list) or len(entries) != 7908:
            raise Failure('identity_unverified')
        manifest = json.dumps(entries, separators=(',', ':'), ensure_ascii=False) + '\n'
        if hashlib.sha256(manifest.encode()).hexdigest() != report['identity']['source_manifest']['sha256']:
            raise Failure('identity_unverified')
        try:
            for entry in entries:
                relative = Path(entry['path'])
                if relative.is_absolute() or '..' in relative.parts or '.git' in relative.parts:
                    raise Failure('identity_unverified')
                source = baseline / relative
                destination = projection / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                if not source.parent.resolve().is_relative_to(baseline):
                    raise Failure('identity_unverified')
                mode = entry['mode']
                if mode == '120000':
                    if not source.is_symlink():
                        raise Failure('identity_unverified')
                    data = os.readlink(os.fsencode(source))
                else:
                    metadata = source.lstat()
                    if not source.is_file() or source.is_symlink() or bool(metadata.st_mode & 0o111) != (mode == '100755'):
                        raise Failure('identity_unverified')
                    data = source.read_bytes()
                if hashlib.sha256(data).hexdigest() != entry['sha256'] or hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() != entry['git_blob']:
                    raise Failure('identity_unverified')
                if mode == '120000':
                    os.symlink(data, os.fsencode(destination))
                else:
                    destination.write_bytes(data)
                    destination.chmod(0o755 if mode == '100755' else 0o644)
        except OSError:
            raise Failure('identity_unverified')
        uid = os.getuid()
        gid = os.getgid()
        home = os.environ['HOME']
        (state / 'host-private').mkdir()
        canary = state / 'host-private' / 'canary'
        canary.write_bytes(b'controlled sentinel\n')
        readonly = state / 'readonly'
        readonly.write_bytes(b'immutable input sentinel\n')
        (state / 'passwd').write_text(f'm0l:x:{uid}:{gid}:m0l:{home}:/bin/false\n')
        (state / 'group').write_text(f'm0l:x:{gid}:\n')
        pathname = str(state / 'host-private' / 'listener')
        abstract = '\0m0l-' + uuid.uuid4().hex
        for address in [pathname, abstract]:
            listener = socket.socket(socket.AF_UNIX)
            listeners.append(listener)
            listener.bind(address)
            listener.listen(2)
            client = socket.socket(socket.AF_UNIX)
            client.connect(address)
            client.close()
        env = dict(HOME=home, LANG='C.UTF-8', LC_ALL='C.UTF-8', NO_COLOR='1',
                   OPENCODE_CONFIG_DIR='/sandbox/config', OPENCODE_TEST_HOME='/sandbox/test-home',
                   PATH='/usr/bin:/bin', PWD='/sandbox/cwd', TEMP='/tmp', TERM='dumb', TMP='/tmp', TMPDIR='/tmp',
                   XDG_CACHE_HOME='/sandbox/xdg/cache', XDG_CONFIG_HOME='/sandbox/xdg/config',
                   XDG_DATA_HOME='/sandbox/xdg/data', XDG_STATE_HOME='/sandbox/xdg/state')
        bun = Path(report['identity']['bun']['path'])
        readonly_paths = {'/usr', str(bun), str(readonly), str(state / 'passwd'), str(state / 'group')}
        dependency_trees = set()
        for dependency in report['identity']['resolved_dependencies']:
            directory = Path(dependency['from'])
            if not directory.is_relative_to(baseline):
                raise Failure('identity_unverified')
            # Preserve the installed lookup layout, not only canonical entry targets.
            while directory.is_relative_to(baseline):
                lookup = directory / 'node_modules'
                if lookup.is_dir():
                    dependency_trees.add(str(lookup))
                if directory == baseline:
                    break
                directory = directory.parent
            for entry in [dependency['resolved'], dependency['realpath']]:
                if '/node_modules/' in entry:
                    dependency_trees.add(entry.split('/node_modules/')[0] + '/node_modules')
        # A read-only projection must already contain dependency overlay mountpoints.
        # Create directories only; dependency content is mounted separately below.
        readonly_paths.update(dependency_trees)
        for path in sorted(dependency_trees):
            destination = Path(path)
            if not destination.is_relative_to(baseline):
                continue
            directory = projection
            for component in destination.relative_to(baseline).parts:
                directory = directory / component
                if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
                    raise Failure('isolation_failed')
                directory.mkdir(exist_ok=True)
        readonly_paths.update(path for path in ['/etc/ld.so.cache', '/etc/ssl/certs', '/etc/localtime'] if Path(path).exists())
        command = ['/usr/bin/unshare', '--user', '--map-current-user', '--net', '/usr/bin/bwrap',
                   '--unshare-user', '--unshare-ipc', '--unshare-pid', '--unshare-uts',
                   '--die-with-parent', '--cap-drop', 'ALL', '--ro-bind', '/usr', '/usr',
                   '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/sbin', '/sbin',
                   '--symlink', 'usr/lib', '/lib', '--dev', '/dev', '--proc', '/proc', '--dir', '/etc']
        def fresh_command(label, application=False):
            directory = state / label
            directory.mkdir()
            backing_paths.append(str(directory))
            writable = [(str(directory / 'home'), home), (str(directory / 'tmp'), '/tmp'),
                        (str(directory / 'run'), '/run'), (str(directory / 'sandbox'), '/sandbox')]
            result = list(command)
            for source, destination in writable:
                Path(source).mkdir()
                backing_paths.append(source)
                result += ['--bind', source, destination]
            for name in ['cwd', 'test-home', 'config', 'xdg/data', 'xdg/cache', 'xdg/config', 'xdg/state']:
                (directory / 'sandbox' / name).mkdir(parents=True, exist_ok=True)
            # Inputs below HOME must be mounted after masking the host home.
            result += ['--ro-bind', str(projection), str(baseline)]
            for path in sorted(readonly_paths - {'/usr'}):
                destination = '/inputs/readonly' if path == str(readonly) else '/etc/passwd' if path == str(state / 'passwd') else '/etc/group' if path == str(state / 'group') else path
                result += ['--ro-bind', path, destination]
            if application:
                profile = report['identity']['build_profiles'][0] if report['task'] == 'M0-R1-CLI-SERVICE' else report['identity']['build_profile']
                for name in ['bun_config', 'tsconfig']:
                    config = profile[name]
                    source = projection / Path(config['source']).relative_to(baseline)
                    result += ['--ro-bind', str(source), config['effective']]
                alias = profile['node_modules']
                result += ['--ro-bind', str(state / 'dependency-alias'), alias['effective']]
                report['isolation']['mounts']['readonly'] = sorted(readonly_paths | {str(baseline),
                    profile['bun_config']['effective'], profile['tsconfig']['effective'], alias['effective']})
            report['isolation']['mounts']['writable'] = sorted({destination for _, destination in writable})
            return result + ['--chdir', '/sandbox/cwd', '--remount-ro', '/']
        report['isolation'] = dict(backend='unshare+bwrap', tools=tools,
            controls=[dict(name=name, status='unavailable', evidence=[]) for name in CONTROLS],
            environment_names=NAMES, mounts=dict(readonly=sorted(readonly_paths | {str(baseline)}), writable=[]),
            limits=dict(process_timeout_ms=15000, stdout_bytes=LIMIT, stderr_bytes=LIMIT),
            home_preserved=False, uid_preserved=False)
        control_command = fresh_command('controls')
        control = supervisor.run(control_command + ['/usr/bin/python3', '-I', '-B', '-c', CONTROL_CODE, str(uid), home,
            str(canary), pathname, abstract.encode().hex(), json.dumps(NAMES)], env)
        if not success(control):
            raise Failure('isolation_failed')
        try:
            measured = json.loads(control['stdout'])
        except (ValueError, UnicodeError):
            raise Failure('isolation_failed')
        if not isinstance(measured, dict):
            raise Failure('isolation_failed')
        measured['readonly_input'] = measured.get('readonly_input') is True and readonly.read_bytes() == b'immutable input sentinel\n'
        # Bun itself must preserve the same allowlist; the application is not loaded.
        bun_control = supervisor.run(control_command + [str(bun), '--no-env-file', '-e', 'console.log(JSON.stringify(Object.keys(process.env).sort()))'], env)
        measured['child_environment_allowlisted'] = measured.get('child_environment_allowlisted') is True and success(bun_control) and json.loads(bun_control['stdout']) == NAMES
        detached = supervisor.run(control_command + ['/usr/bin/python3', '-I', '-B', '-c',
            "import subprocess,time;subprocess.Popen(['/bin/sleep','300'],start_new_session=True);print('detached-ready',flush=True);time.sleep(300)"], env)
        measured['descendant_cleanup'] = detached['timed_out'] and detached['stdout'] == b'detached-ready\n' and supervisor.detached_observed and supervisor.cleanup_ok
        for row in report['isolation']['controls']:
            row['status'] = 'pass' if measured.get(row['name']) is True else 'fail'
            row['evidence'] = ['synthetic control passed' if row['status'] == 'pass' else 'synthetic control failed']
        report['isolation']['home_preserved'] = measured.get('home_preserved') is True
        report['isolation']['uid_preserved'] = measured.get('uid_preserved') is True
        if not all(row['status'] == 'pass' for row in report['isolation']['controls']):
            raise Failure('isolation_failed')
        if report['mode'] == 'run':
            alias_projection = state / 'dependency-alias'
            alias_projection.mkdir()
            backing_paths.append(str(alias_projection))
            # Preserve relative package-store links by resolving them at their original paths.
            # Scope links target the original scope directory for the same reason.
            alias_source = Path((report['identity']['build_profiles'][0] if report['task'] == 'M0-R1-CLI-SERVICE' else report['identity']['build_profile'])['node_modules']['source'])
            for entry in sorted(alias_source.iterdir(), key=lambda path: path.name):
                (alias_projection / entry.name).symlink_to(entry)
            if report['task'] == 'M0-R1-CLI-SERVICE':
                for case_id, steps, configs, registrations in service_scenarios():
                    application_command = fresh_command(case_id, application=True)
                    directory = state / case_id
                    inventory = service_inventory(steps, case_id)
                    valid = any(seed != 'BAD' and seed[2] is None for seed in registrations.values())
                    if not valid:
                        service_seed(directory, configs, registrations)
                    scenario = dict(id=case_id, fixture=case_id,
                                    profile_ids=[f'p{profile+1:02}' for profile in sorted({profile for profile, _ in steps})],
                                    environment_delta={}, steps=[])
                    expected = service_registration_expected(directory, registrations, case_id) if not valid else None
                    for index, (profile_index, argv) in enumerate(steps, 1):
                        if argv[:2] not in [['service', 'get'], ['service', 'set'], ['service', 'status'], ['service', 'stop'], ['debug', 'paths']] or (valid and argv != ['service', 'status']):
                            raise Failure('isolation_failed')
                        profile = report['identity']['build_profiles'][profile_index]
                        cli = [str(bun), '--no-env-file', *profile['define_argv'], str(baseline / 'packages/cli/src/index.ts'), *argv]
                        attestation = {}
                        before = None if valid else service_snapshot(directory, inventory)
                        if not valid:
                            service_registration_guard(directory, inventory, expected[0], argv, None)
                        callback = service_hook(supervisor, directory, configs, registrations, attestation) if valid else None
                        def hook():
                            nonlocal before, expected
                            callback()
                            if before is None and attestation:
                                expected = service_registration_expected(directory, registrations, case_id)
                                service_registration_guard(directory, inventory, expected[0], argv, attestation)
                                before = service_snapshot(directory, inventory)
                                (directory / 'sandbox/wrapper-go').touch()
                            if attestation.get('after') is not None and not (directory / 'sandbox/wrapper-release').exists():
                                service_registration_guard(directory, inventory, expected[1], argv, attestation)
                                (directory / 'sandbox/wrapper-release').touch()
                        result = supervisor.run(application_command + (['/usr/bin/python3', '-I', '-B', '-c', SERVICE_WRAPPER, *cli] if valid else cli), env, hook if valid else None)
                        if before is None:
                            raise Failure(result.get('hook_failure', 'isolation_failed'))
                        code = result['code']
                        after = service_snapshot(directory, inventory)
                        if not scenario['steps']:
                            report['cases'].append(scenario)
                        scenario['steps'].append(dict(id=f'{case_id}:{index}', profile_id=profile['id'], define_argv=profile['define_argv'], argv=argv,
                            environment_names=NAMES, qualification='unproven', pid_attestation=attestation if valid else None, before=before,
                            stdout_base64=base64.b64encode(result['stdout']).decode(), stderr_base64=base64.b64encode(result['stderr']).decode(),
                            exit_code=code if code is not None and code >= 0 else None,
                            signal=signal.Signals(-code).name if code is not None and code < 0 else None,
                            timed_out=result['timed_out'], output_limited=result['output_limited'], elapsed_ms=result['elapsed_ms'], after=after))
                        if not supervisor.cleanup_ok:
                            raise Failure('cleanup_failed')
                        if result.get('hook_failure'):
                            raise Failure(result['hook_failure'])
                        service_registration_guard(directory, inventory, expected[1], argv, attestation if valid else None, live=False)
                        if valid and (before is None or attestation.get('after') is None):
                            raise Failure('isolation_failed')
                        if result['timed_out'] or result['output_limited'] or code is None or code < 0:
                            raise Failure('capture_timeout' if result['timed_out'] else 'capture_output_limit' if result['output_limited'] else 'capture_failed')
            if report['task'] == 'M0-R1-CLI-STATE':
                started = False
                for case_id, fixture, delta, commands in state_scenarios():
                    scenario_env = {key: value for key, value in {**env, **delta}.items() if value is not None}
                    application_command = fresh_command(case_id, application=True)
                    directory = state / case_id
                    if fixture != 'absent':
                        value = dict(STATE_FULL)
                        if fixture == 'empty-password':
                            value['password'] = ''
                        if fixture == 'single-env':
                            value['env'] = dict(A='alpha')
                        if fixture == 'invalid-port':
                            value['port'] = 0
                        contents = 'not-json\n' if fixture == 'corrupt' else json.dumps(value, indent=2) + '\n'
                        target = directory / 'sandbox/config/service-local.json'
                        target.write_text(contents)
                        target.chmod(0o600)
                    scenario = dict(id=case_id, fixture=fixture, environment_delta=delta, steps=[])
                    for index, argv in enumerate(commands, 1):
                        before = state_snapshot(directory, scenario_env)
                        if any(row['exists'] for row in before['registrations']):
                            raise Failure('capture_failed' if started else 'isolation_failed')
                        started = True
                        if not scenario['steps']:
                            report['cases'].append(scenario)
                        try:
                            result = supervisor.run(application_command + [str(bun), '--no-env-file', str(baseline / 'packages/cli/src/index.ts'), *argv], scenario_env)
                        except OSError:
                            result = dict(stdout=b'', stderr=b'', code=None, timed_out=False, output_limited=False, elapsed_ms=0)
                        code = result['code']
                        after = state_snapshot(directory, scenario_env)
                        scenario['steps'].append(dict(id=f'{case_id}:{index}', argv=argv,
                            environment_names=sorted(scenario_env), qualification='unproven', before=before,
                            stdout_base64=base64.b64encode(result['stdout']).decode(), stderr_base64=base64.b64encode(result['stderr']).decode(),
                            exit_code=code if code is not None and code >= 0 else None,
                            signal=signal.Signals(-code).name if code is not None and code < 0 else None,
                            timed_out=result['timed_out'], output_limited=result['output_limited'], elapsed_ms=result['elapsed_ms'], after=after))
                        if not supervisor.cleanup_ok:
                            raise Failure('cleanup_failed')
                        if any(row['exists'] for row in after['registrations']):
                            raise Failure('capture_failed')
                        if result['timed_out'] or result['output_limited'] or code is None or code < 0:
                            raise Failure('capture_timeout' if result['timed_out'] else 'capture_output_limit' if result['output_limited'] else 'capture_failed')
            for case_id, argv in ([] if report['task'] in ('M0-R1-CLI-STATE', 'M0-R1-CLI-SERVICE') else COVERAGE_CASES if report['task'] == 'M0-R1-CLI' else CASES):
                try:
                    result = supervisor.run(fresh_command(case_id, application=True) + [str(bun), '--no-env-file', str(baseline / 'packages/cli/src/index.ts'), *argv], env)
                except OSError:
                    result = dict(stdout=b'', stderr=b'', code=None, timed_out=False,
                                  output_limited=False, elapsed_ms=0)
                code = result['code']
                report['cases'].append(dict(id=case_id, argv=argv, qualification='unproven',
                    stdout_base64=base64.b64encode(result['stdout']).decode(), stderr_base64=base64.b64encode(result['stderr']).decode(),
                    exit_code=code if code is not None and code >= 0 else None,
                    signal=signal.Signals(-code).name if code is not None and code < 0 else None,
                    timed_out=result['timed_out'], output_limited=result['output_limited'], elapsed_ms=result['elapsed_ms']))
                if not supervisor.cleanup_ok:
                    raise Failure('cleanup_failed')
                if result['timed_out'] or result['output_limited'] or code is None or code < 0:
                    raise Failure('capture_timeout' if result['timed_out'] else 'capture_output_limit' if result['output_limited'] else 'capture_failed')
        report['status'] = 'complete'
    except Failure as error:
        report['failure_code'] = str(error)
        report['status'] = 'incomplete' if report['cases'] else 'blocked'
    except Exception:
        report['failure_code'] = 'internal_error'
        report['status'] = 'incomplete' if report['cases'] else 'blocked'
    finally:
        for listener in listeners:
            listener.close()
        if supervisor:
            for child in list(supervisor.active):
                supervisor.stop(child)
            report['cleanup']['processes'] = [dict(pid=pid, start_identity=start, stopped=stopped)
                for (pid, start), stopped in sorted(supervisor.observed.items())]
            report['cleanup']['complete'] = supervisor.cleanup_ok
        if state:
            removed = False
            try:
                if state.parent == Path(tempfile.gettempdir()) and state.name.startswith('opencode-m0l-') and state.lstat().st_uid == os.getuid() and not state.is_symlink():
                    shutil.rmtree(state)
                    removed = not state.exists()
            except OSError:
                pass
            report['cleanup']['owned_paths'] = [dict(path=path, removed=removed and not Path(path).exists())
                for path in sorted([str(state), *backing_paths])]
            report['cleanup']['complete'] = report['cleanup']['complete'] and removed
        if not report['cleanup']['complete']:
            report['status'] = 'incomplete'
            report['failure_code'] = 'cleanup_failed'
    return report


if __name__ == '__main__':
    try:
        report = main(json.load(sys.stdin))
        # Bun owns the final canonical serialization (including escaping semantics).
        sys.stdout.write(json.dumps(report, separators=(',', ':')))
        sys.exit(0 if report['status'] == 'complete' else 1)
    except Exception:
        sys.exit(1)
