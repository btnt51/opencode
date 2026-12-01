from pathlib import Path
import tempfile, json
from test_m2a_agent import Agent, Provider

out = Path(__file__).resolve().parents[1] / 'denied-tools.json'
rows = []
with tempfile.TemporaryDirectory() as name, Provider() as provider:
    a = Agent(name, provider)
    try:
        a.ready()
        sentinel = a.directory / 'fixture.txt'
        for tool, parameters in [('shell', {'command': 'touch '+str(sentinel)}), ('write', {'path': str(sentinel), 'content': 'fixture'})]:
            sid = 'deny-' + tool
            invocation = {'index': 0, 'id': sid, 'type': 'function', 'function': {'name': tool, 'arguments': json.dumps(parameters)}}
            frames = [{'choices': [{'index': 0, 'delta': delta, 'finish_reason': reason}]} for delta, reason in [({'tool_calls': [invocation]}, None), ({}, 'tool_calls')]]
            provider.responses = [[*(b'data: ' + json.dumps(frame).encode() + b'\n\n' for frame in frames), b'data: [DONE]\n\n']]
            def call(op, **fields):
                reply = a.request({'id': op, 'op': op, 'sessionID': sid, **fields})
                assert reply['ok'], reply
                return reply['result']
            admitted = call('session.create')
            before = len(provider.requests)
            call('session.prompt', itemID=sid, text='Safe profile fixture')
            terminal = a.event('execution.failed')
            call('session.awaitIdle')
            history = call('session.history')
            names = [entry['function']['name'] for entry in provider.requests[-1][2]['tools']]
            assert names == ['echo'] and len(provider.requests) == before + 1 and terminal['code'] == 'PROVIDER_PROTOCOL', (names, terminal)
            assert [m['role'] for m in history['messages']] == ['user'] and not sentinel.exists() and not call('session.execution.isActive'), history
            rows.append({'requested': tool, 'fixtureArguments': {'command':'touch <isolated-project>/fixture.txt'} if tool == 'shell' else {'path':'<isolated-project>/fixture.txt','content':'fixture'}, 'advertised': names, 'providerRequests': len(provider.requests)-before, 'terminal': terminal, 'history': history, 'sentinelCreated': sentinel.exists()})
        assert a.request({'id':'close','op':'close'})['ok'] and a.proc.wait(10) == 0
    finally:
        if a.proc.poll() is None: a.proc.kill(); a.proc.wait()
        a.close_streams()
out.write_text(json.dumps({'story':'3-015','candidate':'c35a133d1dd629189f1d93e62c4819735b253eb2','observations':rows},indent=2)+'\n')
