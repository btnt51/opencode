"""Capture tracked workspace value-type declarations; no runtime loading."""
from pathlib import Path
import hashlib,json,re,subprocess
ROOT=Path('specs/evidence/rust-m0r1-plugin-surface/extraction');PIN='3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
def git(*args):return subprocess.run(['git',*args],check=True,stdout=subprocess.PIPE).stdout
index=json.loads((ROOT/'source-index.json').read_text());paths=git('ls-tree','-r','--name-only',PIN,'packages/schema/src','packages/ai/src').decode().splitlines()
selected=[p for p in paths if p.endswith('.ts')]
for path in selected:
 if any(x['path']==path for x in index['sources']):continue
 data=git('show',f'{PIN}:{path}');local='pinned/'+path+'.txt';(ROOT/local).parent.mkdir(parents=True,exist_ok=True);(ROOT/local).write_bytes(data)
 index['sources'].append({'path':path,'commit':PIN,'git_blob':git('rev-parse',f'{PIN}:{path}').decode().strip(),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'lines':len(data.splitlines()),'capture':local})
(ROOT/'source-index.json').write_text(json.dumps(index,indent=2)+'\n')
print(json.dumps({'sources':len(index['sources'])}))
