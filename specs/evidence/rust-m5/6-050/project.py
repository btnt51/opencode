"""Public session-loss scenario. IDs are local to each connection and compared by correlation."""
from pathlib import Path
import gzip
import json

src=Path(__file__).parent
records=json.loads(gzip.decompress((src/'reference.json.gz').read_bytes()))
profile,=records['profiles']
assert profile['exit_code']==130 and profile['reaped'] and not profile['remaining'] and profile['provider_stopped']
assert profile['callback_closed'] and profile['redacted'] and profile['streams_redacted'] and not profile['forced_kill']
assert profile['files_unchanged'] and profile['temporary_profile_removed'] and profile['forgotten']=='S1'
events=profile['requests']
models=profile['models']
assert len(models)==6 and profile['executions']==['MCP_FIRST','MCP_RESTORE','MCP_NEXT']
assert [ev.get('issued') for ev in events if 'issued' in ev]==['S1','S2']
assert len([ev for ev in events if ev['path']=='/authorize'])==1
assert len([ev for ev in events if ev['path']=='/token'])==1

def exchange(rows,sid):
    out=[]
    for event in rows:
        assert event['path']=='/mcp'
        if event['method']=='GET':
            assert event['status']==405
            continue
        row=dict(event)
        assert row.pop('bearer') is True
        if row.pop('rpc',None)=='tools/call':
            assert row.pop('meta')=={'ai.opencode/sessionID':sid,'progressToken':event['id']}
            assert isinstance(event['id'],int)
        row.pop('id',None)
        row.pop('phase')
        if 'rpc' in event:
            row['rpc']=event['rpc']
        out.append(row)
    return out

cases=[]
start=profile['calls'][0]['start']
assert [x['rpc'] for x in events[:start] if x.get('bearer')]==['initialize','notifications/initialized','tools/list']
for idx,action in enumerate(profile['calls']):
    assert action['post']==200 and not action['active']
    assert action['detail']==profile['after'] and action['integrations']==[action['detail']]
    assert action['servers']==profile['connected']
    assert action['start']==start and action['start_model']==2*idx and action['end_model']==2*idx+2
    start=action['end']
    first,follow=models[2*idx:2*idx+2]
    assert all(row['clean'] and row['tools'].count('echo_echo')==1 for row in [first,follow])
    assert not first['tool_results'] and len(follow['tool_results'])==1
    user,tool,reply,idle=action['history']
    assert [user['type'],tool['type'],reply['type'],idle['type']]==['user','assistant','assistant','idle']
    assert tool['finish']=='tool-calls' and reply['finish']=='stop' and idle['outcome']=='succeeded'
    part,=tool['content']
    assert part['type']=='tool' and part['name']=='echo_echo'
    assert part['state']['status']=='completed' and part['state']['input']=={'message':action['message']}
    value=part['state']['content'][0]['text']
    assert follow['tool_results']==[dict(role='tool',tool_call_id=part['id'],content=value)]
    cases.append(dict(message=action['message'],prompt=user['text'],call_id=part['id'],name=part['name'],
                      result=value,finish=reply['content'][0]['text'],outcome=idle['outcome'],
                      requests=exchange(events[action['start']:action['end']],action['sid'])))
assert start==profile['at_close']
out=dict(version=profile['version'],cases=cases,executions=profile['executions'],close=exchange(events[start:],None))
data=json.dumps(out,indent=2)+'\n'
path=src/'public.json'
if path.exists():
    assert path.read_text()==data
else:
    path.write_text(data)
