import json,hashlib,subprocess,datetime
from pathlib import Path
from collections import Counter
root=Path('/home/btnt51/ai/opencode');out=root/'specs/evidence/rust-m0r1-media-route-inventory';baseline=root/'rust/target/v2-baseline'
read=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proof=read(out/'source-proof1.json');expected=read(out/'expected1.json');index=read(out/'source-evidence-public1.json');evidence={x['id']:x for x in index['evidence']};checks=[]
def check(name,condition):checks.append({'check':name,'pass':bool(condition)})
constants={
 'specs/evidence/rust-m0r1-media-declaration-reconciliation/catalog1.json':'b9f259a857b6d4ccc2ac9c6d8661ca7f610b70b7dd52c8e217f1493055610b33',
 'specs/evidence/rust-m0r1-media-declaration-reconciliation/shapes1.json':'f501b70ce203e2a998422d4a2fe4751c9f516f3cfff3a2c2750b63840db14394',
 'specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json':'8e53b237dc3e1db56fe8d0e16c597fbdbdba8ed013756acfd3beaebe27704165',
 'specs/rust-m0r1-media-declaration-reconciliation-qualification.json':'aad609c1b05142058259583e48b961e78bed63703121ab6e97c6ea8e8319e859',
 'specs/rust-m0r1-provider-media-closeout-qualification.json':'d2f277e09be03312bc96501164fb92b88801b0dd237c2a48a418879f3cf4548f'}
for p,h in constants.items():check('accepted-authority:'+p,sha(root/p)==h)
dependency=read(root/expected['dependency']['path']);check('accepted-source-closeout',dependency.get('task')=='M0.31.r06' and dependency.get('attempt')==2 and dependency.get('status')=='accepted' and dependency.get('accepted') is True)
for key,row in proof['sources'].items():
 p=root/row['path'];raw=p.read_bytes();module=row['path'].removeprefix('rust/target/v2-baseline/');git=subprocess.run(['git','show',proof['baseline']+':'+module],cwd=baseline,capture_output=True)
 check(key+':hash',sha(p)==row['sha256']);check(key+':pinned-object',git.returncode==0 and git.stdout==raw);e=evidence.get(key,{})
 check(key+':public-K-authority',e.get('classification')=='K' and e.get('authority_sha256')==row['sha256'] and e.get('authority_id')==proof['baseline']+':'+module)
catalog=read(root/'specs/evidence/rust-m0r1-media-declaration-reconciliation/catalog1.json');mapping=read(root/'specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json');maps={x['id']:x for x in mapping['media']};rows={x['id']:x for x in expected['routes']}
check('source-identity-universe',len(rows)==23 and set(rows)=={x['id'] for x in catalog['media_rows']}==set(maps))
for original in catalog['media_rows']:
 row=rows[original['id']];m=original['metadata'];key=row['id']
 for field in ['adapter_id','provider_id','modality','kind']:check(key+':'+field,row[field]==m[field])
 check(key+':export',row['public_protocol']=={'import':'@opencode/ai/protocols/'+Path(original['module']).stem,'entry':original['export_name']})
 check(key+':implementation-module',row['implementation_module_id']=='media-module:'+Path(original['module']).stem)
 check(key+':unsupported',set(row['unsupported_fields'])==set(m['unsupported']))
 check(key+':cancel-method',row['cancel_method']==m['cancel_method'])
 actions={x['path'] for x in maps[key]['action_slots'] if x['declared_in_this_adapter']}
 if m['kind']=='queued':actions.add('token')
 if m['cancel_method'] is not None:actions.add('cancel.method')
 check(key+':actions',set(row['declared_actions'])==actions)
 for slot,source in [(n,m[n]) for n in ['base_url','start_path','status_path','result_path','cancel_path']]:
  value=row['paths'][slot];check(key+':'+slot+':resolution',value['resolution']==source['resolution']);check(key+':'+slot+':literal',value['value']==(source['value'] if source['resolution']=='literal' else None));check(key+':'+slot+':rule',isinstance(value['rule'],str) and bool(value['rule']) if source['resolution']=='dynamic' else value['rule'] is None)
 check(key+':no-runtime',row['runtime_refs']==[])
def refs(value):
 if isinstance(value,dict):
  for k,v in value.items():
   if k=='source_refs':
    for x in v:check('source-reference:'+x,x in evidence)
   else:refs(v)
 elif isinstance(value,list):
  for v in value:refs(v)
refs(expected)
check('module-count',len({x['implementation_module_id'] for x in rows.values()})==22)
check('kind-counts',dict(Counter(x['kind'] for x in rows.values()))=={'inline':6,'stream':8,'queued':9})
check('modality-counts',dict(Counter(x['modality'] for x in rows.values()))=={'image':10,'speech':5,'transcription':4,'video':4})
receipt={'task':'M0.34.r01','attempt':2,'verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':len(checks),'failed':[x for x in checks if not x['pass']],'pinned_sources':len(proof['sources']),'source_only':True,'new_Original_runs':0,'new_runtime_tests':0,'Original_modules_imported':False,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()};(out/'source-gate2.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt));raise SystemExit(0 if receipt['verdict']=='PASS' else 1)
