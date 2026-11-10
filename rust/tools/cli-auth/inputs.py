"""Owned synthetic input definitions from public annex 1.5, never observations."""
from pathlib import Path
import json

PIN = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
CASES = [f'{prefix}{index:02}' for prefix, count in [('A', 8), ('S', 16), ('N', 8), ('K', 6), ('F', 20), ('O', 10), ('C', 7), ('I', 7), ('E', 4), ('D', 2)] for index in range(1, count + 1)]
OPTIONS = [dict(value='a', label='A'), dict(value='b', label='B')]


def form(number):
    fields = [dict(key='v', type='string')]
    answers = []
    if number in [1, 2, 3, 4, 5, 8]:
        fields[0]['required'] = True
    if number in [2, 12, 13, 14]:
        fields[0]['type'] = 'number'
    if number in [3, 15]:
        fields[0]['type'] = 'integer'
    if number == 4:
        fields[0]['type'] = 'boolean'
    if number in [5, 18]:
        fields[0].update(type='multiselect', options=OPTIONS)
    if number in [6, 7]:
        fields[0].update(hidden=True, default='base')
    if number in [11, 20]:
        fields = [dict(key='gate', type='string', hidden=True, default='off' if number == 11 else 'on'), dict(key='v', type='string', required=True, when=[dict(key='gate', op='eq', value='on')])]
    if number == 14:
        fields[0]['minimum'] = 2
    if number == 16:
        fields[0]['minLength'] = 2
    if number == 17:
        fields[0].update(options=OPTIONS, custom=False)
    if number == 18:
        fields[0]['maxItems'] = 1
    if number == 19:
        fields[0].update(type='external', url='http://127.0.0.1:49378/authorize')
    answers = {1: ['v=a=b'], 2: ['v=2.5'], 3: ['v=2'], 4: ['v=false'], 5: ['v=["a","b"]'], 6: [], 7: ['v=override'], 8: ['v=first', 'v=last'], 9: ['broken'], 10: ['other=x'], 11: ['v=x'], 12: ['v=oops'], 13: ['v="2"'], 14: ['v=1'], 15: ['v=1.5'], 16: ['v=x'], 17: ['v=c'], 18: ['v=["a","b"]'], 19: ['v=true'], 20: ['v=ok']}[number]
    return fields, answers


def configuration(identifier):
    settings = dict(methods=['key', 'command', 'auto', 'failed', 'expired', 'code'], environment=identifier in ['A06', 'A07', 'A08', 'S15'], ambiguousIntegration=identifier == 'S04', keyLabel='Owned key' if identifier == 'K03' else None, fields=None)
    extras = {'O04': 'pending', 'O08': 'start-fail', 'C02': 'progress', 'C03': 'nonzero', 'C04': 'empty', 'C05': 'missing', 'C06': 'pending-command'}
    if identifier in extras:
        settings['methods'].append(extras[identifier])
    if identifier == 'O10':
        settings['methods'].extend(['dup1', 'dup2'])
    if identifier.startswith('F'):
        settings['fields'] = form(int(identifier[1:]))[0]
    if identifier == 'N08':
        settings['fields'] = [dict(key='v', type='string')]
    return settings


def files(identifier, home):
    """Return bytes/modes destined only for the coordinator's new input directory."""
    settings = configuration(identifier)
    browser = b'#!/bin/sh\nprintf \'%s\\n\' "$@" >> /sandbox/markers/browser.log\nexit 0\n'
    command = b'process.stderr.write("Owned authentication progress\\n")\nawait new Promise((resolve) => setTimeout(resolve, 1700))\nprocess.stdout.write("owned-command-key\\n")\n'
    pending = b'process.stderr.write("Owned pending command progress\\n")\nawait new Promise((resolve) => setTimeout(resolve, 600000))\n'
    config = dict(plugins=['/sandbox/config/auth-fixture'])
    return {
        '/sandbox/config/opencode.json': ((json.dumps(config, indent=2) + '\n').encode(), 0o600),
        '/sandbox/config/auth-fixture/package.json': ((json.dumps(dict(name='owned-auth-qualification', version='1.0.0', type='module', exports={'./server': './server.js'}), indent=2) + '\n').encode(), 0o600),
        '/sandbox/config/auth-fixture/server.js': ((Path(__file__).with_name('plugin.js')).read_bytes(), 0o600),
        '/sandbox/config/auth-fixture/input.json': ((json.dumps(settings, indent=2) + '\n').encode(), 0o600),
        '/sandbox/config/owned-browser': (browser, 0o700),
        '/sandbox/config/command.js': (command, 0o600),
        '/sandbox/config/progress.js': (command, 0o600),
        '/sandbox/config/pending-command.js': (pending, 0o600),
        '/sandbox/config/nonzero.js': (b'process.stderr.write("Owned command failed\\n"); process.exit(7)\n', 0o600),
        '/sandbox/config/empty.js': (b'process.exit(0)\n', 0o600),
    }
