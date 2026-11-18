"""Pinned Git object capture only. No TS import, runtime or network."""
from pathlib import Path
import hashlib,json,subprocess
ROOT=Path('specs/evidence/rust-m0r1-plugin-surface/extraction')
PIN='3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
def git(*args):return subprocess.run(['git',*args],check=True,stdout=subprocess.PIPE).stdout
paths=git('ls-tree','-r','--name-only',PIN).decode().splitlines()
selected=[p for p in paths if
 (p.startswith('packages/plugin/src/') and p.endswith('.ts')) or
 (p.startswith('packages/client/src/') and p.endswith('.ts')) or
 (p.startswith('packages/protocol/src/') and p.endswith('.ts')) or
 p in ['packages/plugin/package.json','packages/plugin/AGENTS.md','package.json','bun.lock'] or
 (p.startswith('packages/') and p.count('/')==2 and p.endswith('package.json') and p.split('/')[1] in ['ai','client','protocol','schema','util','theme'])]
sources=[]
for path in selected:
 data=git('show',f'{PIN}:{path}');local='pinned/'+path+'.txt'
 (ROOT/local).parent.mkdir(parents=True,exist_ok=True);(ROOT/local).write_bytes(data)
 sources.append({'path':path,'commit':PIN,'git_blob':git('rev-parse',f'{PIN}:{path}').decode().strip(),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'lines':len(data.splitlines()),'capture':local})
manifest=json.loads((ROOT/'pinned/packages/plugin/package.json.txt').read_text())
modules=[]
explicit={k:v for k,v in manifest['exports'].items() if '*' not in k}
for rule,target in manifest['exports'].items():
 if '*' not in rule:
  modules.append({'specifier':manifest['name']+('' if rule=='.' else rule[1:]),'export_rule':rule,'path':'packages/plugin/'+target[2:],'precedence':'explicit','classification':'public'})
  continue
 prefix,suffix=target.split('*')
 for path in selected:
  relative='./'+path.removeprefix('packages/plugin/')
  if not path.startswith('packages/plugin/src/') or not relative.startswith(prefix) or not relative.endswith(suffix):continue
  capture=relative[len(prefix):len(relative)-len(suffix)]
  public=rule.replace('*',capture)
  if public in explicit:continue
  modules.append({'specifier':manifest['name']+public[1:],'export_rule':rule,'wildcard_capture':capture,'path':path,'precedence':'wildcard (nested captures included)','classification':'public'})
(ROOT/'source-index.json').write_text(json.dumps({'baseline_commit':PIN,'evidence_kind':'K','sources':sources},indent=2)+'\n')
(ROOT/'module-index.json').write_text(json.dumps({'package_name':manifest['name'],'package_version':manifest['version'],'export_rules':manifest['exports'],'modules':modules,'counts':{'sources':len(sources),'modules':len(modules)}},indent=2)+'\n')
print(json.dumps({'sources':len(sources),'effective_modules':len(modules)}))
