"""Public selection outcomes and model conversation, with dynamic addresses removed."""
from pathlib import Path
import gzip
import json

root = Path(__file__).parent
profile, = json.loads(gzip.decompress((root / 'reference.json.gz').read_bytes()))['profiles']
public = {key:profile[key] for key in ['version','config','default','traffic']}
public['direct'] = []
for step in profile['direct']:
    item = {key:step[key] for key in ['method','input','status','response']}
    item['path'] = step['path'].split('?')[0]
    public['direct'].append(item)
public['cases'] = []
for row in profile['cases']:
    item = {key:row[key] for key in ['name','model','mode','status','switch','reset'] if key in row}
    for phase in ['initial','selected','failure','recovered']:
        if phase not in row:
            continue
        p = row[phase]
        result = {key:p[key] for key in ['status','text','terminal','inbox','active'] if key in p}
        result['session'] = {key:p['session'][key] for key in ['title','model','agent'] if key in p['session']}
        result['messages'] = [{k:v for k,v in m.items() if k in ['type','text','model','previous','agent','content','finish','error','outcome']} for m in p['messages']]
        if 'terminal' in result:
            result['terminal']['data']['sessionID'] = 'SESSION_ID'
        item[phase] = result
    public['cases'].append(item)
public['requests'] = [dict(path=q['path'], model=q['body']['model'],stream=q['body']['stream'],response=q['response'],
                            messages=[m for m in q['body']['messages'] if m['role']!='system']) for q in profile['requests']['a']]
text = json.dumps(public, ensure_ascii=False, indent=2)
for key in 'ab':
    text = text.replace(profile['config']['providers']['fixture-'+key]['settings']['baseURL'], 'URL_'+key.upper())
assert '/tmp/' not in text and '127.0.0.1' not in text
(root / 'public.json').write_text(text+'\n')
