import json,hashlib,subprocess,datetime,re
from pathlib import Path
ROOT=Path('/home/btnt51/ai/opencode');OUT=ROOT/'specs/evidence/rust-m0r1-legacy-source-pin';read=lambda p:json.loads(p.read_text());sha=lambda b:hashlib.sha256(b).hexdigest();expected=read(OUT/'expected1.json');proof=read(OUT/'source-proof1.json');checks=[]
def check(name,condition):checks.append({'check':name,'pass':bool(condition)})
def git(*args):return subprocess.run(['git',*args],cwd=ROOT,capture_output=True)
check('immutable-pin',expected['pin']=={'commit':'e51fc3232e41bfaa73e7d324f0d40112337b04a0','tree':'84d6f72829128f6b2f08fbd0578cd53e96acf3ce','committed_at':'2026-09-23T12:15:45+03:00'})
p=git('show','-s','--format=%T%n%cI',expected['pin']['commit']);check('git-tree-and-date',p.returncode==0 and p.stdout.decode().strip().splitlines()==[expected['pin']['tree'],expected['pin']['committed_at']])
allrows=expected['sources']+expected['supporting_sources']+[expected['corroboration']];bykey={(x['path'],x['commit']):x for x in allrows};check('finite-proof-set',len(expected['sources'])==8 and len(expected['supporting_sources'])==2 and len(bykey)==11)
raws={}
for row in proof['objects']:
 identity=row['identity'];key=(identity['path'],identity['commit']);public=bykey.get(key,{});raw=(ROOT/row['raw_path']).read_bytes();p=git('show',identity['commit']+':'+identity['path']);blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest();raws[identity['path']]=raw
 check(identity['path']+':git-object-bytes',p.returncode==0 and p.stdout==raw)
 check(identity['path']+':sha256',sha(raw)==identity['sha256']==row['raw_sha256']==public.get('sha256'))
 check(identity['path']+':blob',blob==identity['git_blob']==public.get('git_blob'))
 check(identity['path']+':source-class',public.get('evidence_class')=='К')
 check(identity['path']+':claim-association',identity['claim_ids']==public.get('claim_ids') and len(public.get('claim_ids',[]))==len(set(public.get('claim_ids',[])))>0)
 check(identity['path']+':hash-shapes',re.fullmatch('[0-9a-f]{40}',public.get('git_blob','')) is not None and re.fullmatch('[0-9a-f]{64}',public.get('sha256','')) is not None)
rootpkg=json.loads(raws['package.json']);package=json.loads(raws['packages/opencode/package.json']);cli=json.loads(raws['packages/cli/package.json']);plugin=json.loads(raws['packages/plugin/package.json']);sdk=json.loads(raws['packages/sdk/js/package.json'])
check('manifest-package',expected['package']=={k:package[k] for k in ['name','version','private']}=={'name':'opencode','version':'1.18.31','private':True})
entry={x['id']:x for x in expected['entrypoints']};declarations={'root-dev':rootpkg['scripts']['dev'],'package-dev':package['scripts']['dev'],'package-temporary':package['scripts']['dev:temporary'],'package-bin':'opencode → '+package['bin']['opencode'],'package-exports':'./* → '+package['exports']['./*']}
check('entrypoint-identity-set',set(entry)==set(declarations) and len(expected['entrypoints'])==5)
for key,value in declarations.items():check('entrypoint:'+key,entry[key]['declaration']==value)
for name,pkg in [('sdk',sdk),('plugin',plugin)]:
 lane=expected['lanes'][name];check(name+':package',lane['package']==pkg['name'] and lane['version']==pkg['version']);check(name+':export-coverage',set(lane['legacy_facing']+lane['v2_facing'])==set(pkg['exports']))
check('excluded-v2-cli',expected['lanes']['excluded_v2_cli']=={'package':cli['name'],'version':cli['version'],'bin':cli['bin'],'legacy_baseline':False} and cli['name']=='@opencode-ai/cli')
check('source-and-documentation-pins-distinct',all(x['commit']==expected['pin']['commit'] for x in expected['sources']+expected['supporting_sources']) and expected['corroboration']['commit']=='3b0a75e90c37527de52ecd3221cf9401e8fce4b2' and expected['corroboration']['commit']!=expected['pin']['commit'])
check('discovery-only',set(expected['discovery_refs'])==set(proof['discovery_ref_resolutions'])=={'dev','origin/dev'} and set(proof['discovery_ref_resolutions'].values())=={expected['pin']['commit']})
check('local-tag-claim',proof['local_tags_pointing_at_pin']==[] and expected['limits']['matching_local_tag_established'] is False)
check('no-runtime-or-parent-promotion',expected['source_only'] is True and expected['new_Original_runs']==0 and expected['new_runtime_tests']==0 and expected['Original_modules_imported'] is False and all(expected['limits'][x] is False for x in ['Original_executed','runtime_qualified','lifecycle_qualified','compatibility_qualified','whole_M035_accepted','whole_M0_accepted','whole_epic_accepted']))
result={'task':'M0.35.r01','attempt':1,'verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':len(checks),'failed':[x for x in checks if not x['pass']],'git_objects':11,'source_only':True,'new_Original_runs':0,'new_runtime_tests':0,'Original_modules_imported':False,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()};(OUT/'source-gate1.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));raise SystemExit(0 if result['verdict']=='PASS' else 1)
