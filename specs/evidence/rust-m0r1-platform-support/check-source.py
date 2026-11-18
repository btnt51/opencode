import json,hashlib,subprocess,datetime
from pathlib import Path
from collections import Counter
ROOT=Path('/home/btnt51/ai/opencode');OUT=ROOT/'specs/evidence/rust-m0r1-platform-support';read=lambda p:json.loads(p.read_text());bundle=read(OUT/'expected-bundle1.json');proof=read(OUT/'source-proof1.json');inventory=bundle['inventory'];anchors={a['anchor_id']:a for a in bundle['anchors']};checks=[]
def check(name,value):checks.append({'check':name,'pass':bool(value)})
for source in proof['anchors']:
 a=anchors.get(source['anchor_id'],{});raw=(ROOT/source['raw_path']).read_bytes();p=subprocess.run(['git','show',source['document_commit']+':'+source['path']],cwd=ROOT,capture_output=True);blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
 check(source['anchor_id']+':git-bytes',p.returncode==0 and p.stdout==raw)
 check(source['anchor_id']+':sha',hashlib.sha256(raw).hexdigest()==source['sha256']==a.get('sha256'))
 check(source['anchor_id']+':blob',blob==source['git_blob_oid']==a.get('git_blob_oid'))
 for field in ['authority_kind','document_commit','declared_baseline_commit','claim_ids','facts']:check(source['anchor_id']+':'+field,source[field]==a.get(field))
 check(source['anchor_id']+':path-private','path' not in a and 'raw_path' not in a)
check('anchor-identities',set(anchors)=={f'S{i:02}' for i in range(1,10)} and len(bundle['anchors'])==9)
for id,a in anchors.items():check(id+':authority-commit',a['document_commit']==('e2015c50a85436a992c0997bcd9259e6dd344692' if id=='S09' else inventory['baseline']['commit']))
check('baseline',inventory['baseline']=={'commit':'3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a','application_version':'2.0.16'})
rows=inventory['rows'];ids={r['id'] for r in rows};check('24-unique',len(rows)==len(ids)==24)
check('lane-counts',dict(Counter(r['lane'] for r in rows))=={'bun-cli':12,'node-sea-cli':5,'desktop':6,'sdk-workerd':1})
bun=[r for r in rows if r['lane']=='bun-cli'];canonical=lambda x:json.dumps(x,sort_keys=True)
check('raw-bun-inventory',Counter(canonical(r['raw_build_dimensions']) for r in bun)==Counter(canonical(x) for x in proof['raw_release_targets']))
for r in rows:
 check(r['id']+':anchors',bool(r['anchor_ids']) and set(r['anchor_ids'])<=set(anchors))
 check(r['id']+':unestablished',r['runtime_evidence']=='unestablished')
 check(r['id']+':owners',r['handoff']=={'execution':'M0.36.r02','capabilities':'M0.36.r03','availability':'M0.36.r04'})
 check(r['id']+':bundle',r['bundled_cli_id'] is None or r['bundled_cli_id'] in {x['id'] for x in bun})
 check(r['id']+':windows-darwin-libc',r['os'] not in ['windows','darwin'] or r['libc']=='not-applicable')
 check(r['id']+':non-bun-raw',r['lane']=='bun-cli' or r['raw_build_dimensions'] is None)
check('5-owned-gaps',{g['id'] for g in inventory['gaps']}=={'G01','G02','G03','G04','G05'} and all(g['status']=='open' and set(g['scope_ids'])<=ids for g in inventory['gaps']))
check('node-exclusion',len(inventory['exclusions'])==1 and inventory['exclusions'][0]['id']=='X01' and not any(r['lane']=='node-sea-cli' and r['os']=='darwin' and r['arch']=='x64' for r in rows))
check('snapshot-not-runtime',inventory['qualification']=={'declaration_freeze':'candidate','parent_m036_accepted':False,'platform_runtime_accepted':False} and inventory['source_only'] is True and inventory['new_Original_runs']==inventory['new_runtime_tests']==0 and inventory['Original_modules_imported'] is False)
result={'task':'M0.36.r01','attempt':1,'verdict':'PASS' if all(c['pass'] for c in checks) else 'FAIL','checks':len(checks),'failed':[c for c in checks if not c['pass']],'git_objects':9,'rows':24,'source_only':True,'new_Original_runs':0,'new_runtime_tests':0,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()};(OUT/'source-gate1.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));raise SystemExit(0 if result['verdict']=='PASS' else 1)
