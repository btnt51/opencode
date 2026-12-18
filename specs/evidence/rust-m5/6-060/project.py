"""Public expectations for a failed command transform and an identical nonthrowing control."""
from pathlib import Path
import gzip
import json
import re

root = Path(__file__).parent
public = {}
for key, name in [('failure','reference'),('control','control')]:
    p = json.load(gzip.open(root/(name+'.json.gz')))
    assert p['control'] == (key == 'control')
    assert p['cases'][0]['plugins'] == p['cases'][1]['plugins']
    for case in p['cases']:
        for plugin in case['plugins']:
            source = plugin['source']
            assert source['path'] in p['sources']
            source['path'] = Path(source['path']).name
            if 'ref' in plugin['state']:
                assert re.fullmatch('err_[a-f0-9]{8}',plugin['state']['ref'])
                plugin['state']['ref'] = '<ref>'
    public[key] = {k:p[k] for k in ['version','fixtures','control','cases','final_markers']}
(root/'public.json').write_text(json.dumps(public,indent=2,ensure_ascii=False)+'\n')
