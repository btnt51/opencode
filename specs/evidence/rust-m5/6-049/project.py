"""Public observations after rotating the MCP token, including two restarts."""
from pathlib import Path
import gzip
import json
import hashlib

src=Path(__file__).parent
record=json.loads(gzip.decompress((src/'reference.json.gz').read_bytes()))
a, b, c = record["profiles"]
assert [p["variant"] for p in (a,b,c)]==["A","B","C"] and len({p["pid"] for p in (a,b,c)})==3
assert record['provider_stopped'] and record['temporary_profile_removed']
server=record["config"]["mcp"]["servers"]["echo"]
identity="mcp_"+hashlib.sha1(("echo\0"+server["url"]).encode()).hexdigest()[:16]
assert all(p['files_unchanged'] and p['streams_redacted'] and p['redacted'] and p['exit_code']==130
           and p['reaped'] and not p['forced_kill'] and p['version']=='2.3.2' and not p['remaining']
           and p['before']['id']==identity==p['before']['methods'][0]['id'] for p in (a,b,c))
assert a["before"]==c["before"] and not c["before"]["connections"]
assert a["after"]==b["before"] and len(a["after"]["connections"])==1
assert b["restored"]["integration"]==a["after"] and b["restored"]["listed"]==[a["after"]]
assert b["restored"]["servers"]==a["connected"] and c["after_restart"]["servers"]==a["initial_mcp"]
assert c["after_restart"]["listed"]==[c["before"]] and c["after_restart"]["integration"]==c["before"]
events=record['requests']
def project(start,end):
    return [entry for entry in events[start:end] if not (entry['method']=='GET' and entry['path']=='/mcp' and entry['status']==405)]
refresh=json.loads((src.parent/'6-048/public.json').read_bytes())['profiles']['success']['operations'][:2]
for confirmed, expected in zip(a['operations'],refresh,strict=True):
    assert confirmed['phase']==expected['phase'] and confirmed['http']==expected['http']
    assert expected['requests']==project(confirmed['offset'],confirmed['stop'])
    assert confirmed['detail']==a['after'] and confirmed['servers_after'][0]['status']==expected['status']
assert a['end']==b['offset'] and b['end']==c['offset'] and c['end']==len(events)
assert a['stop_offset']==a['operations'][-1]['stop']
assert b['stop_offset']==b['logout'][-1]['end']==b['end'] and c['stop_offset']==c['end']
operations=[]
for op in b['logout']:
    assert op['status']==204 and not op['response'] and op['settled']==op['again']==c['after_restart']
    operations.append(dict(phase=op['phase'],http=op['status'],connections='empty',
                           status=op['settled']['servers'][0]['status'],requests=project(op['offset'],op['end'])))
output=dict(version='2.3.2',
    A=dict(operations=refresh,close=project(a['stop_offset'],a['end'])),
    B=dict(connections='same',status=b['restored']['servers'][0]['status'],requests=project(b['offset'],b['logout'][0]['offset']),
           operations=operations,close=project(b['stop_offset'],b['end'])),
    C=dict(connections='empty',status=c['after_restart']['servers'][0]['status'],requests=project(c['offset'],c['end']),close=[]))
data=json.dumps(output,indent=2)+'\n'
path=src/'public.json'
if path.exists():
    assert path.read_text()==data
else:
    path.write_text(data)
