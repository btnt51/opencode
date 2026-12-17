"""Public refresh outcomes. A/B and R1/R2 are labels, never token values."""
from pathlib import Path
import gzip
import json

src=Path(__file__).parent
records=json.loads(gzip.decompress((src/'reference.json.gz').read_bytes()))
profiles={}
for case in records['profiles']:
    assert case['version']=='2.3.2' and case['result']['status']=='complete'
    assert case['streams_redacted'] and case['redacted'] and case['callback_still_closed']
    assert case['files_unchanged'] and case['exit_code']==130 and case['reaped'] and not case['remaining']
    assert case['provider_stopped'] and case['temporary_profile_removed'] and not case['forced_kill']
    variant=case['variant']
    operations=[]
    profiles[variant]={'operations':operations}
    offset=case['operations'][0]['offset']
    assert len(case['after']['connections'])==1 and case['after']==case['updated_list'][0]
    for row in case['operations']:
        assert row['offset']==offset and row['servers']==row['servers_after'] and row['login']==case['result']
        assert row['http']==204 and not row['body'] and row['listed']==[row['detail']]
        server,=row['servers']
        assert server['integrationID']==case['before']['id']==row['detail']['id'] and server['name']=='echo'
        assert row['detail'] in (case['before'],case['after'])
        requests=case['requests'][offset:row['stop']]
        operations.append(dict(phase=row['phase'],command=row['operation'],http=row['http'],status=server['status'],
                               connections='same' if row['detail']==case['after'] else 'empty',
                               requests=[r for r in requests if not (r['method']=='GET' and r['path']=='/mcp')]))
        offset=row['stop']
    profiles[variant]['close']=case['requests'][offset:]
assert set(profiles)=={'success','failure'}
output=json.dumps(dict(version='2.3.2',profiles=profiles),indent=2)+'\n'
path=src/'public.json'
if path.exists():
    assert path.read_text()==output
else:
    path.write_text(output)
