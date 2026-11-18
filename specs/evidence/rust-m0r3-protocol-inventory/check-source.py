import json, hashlib, subprocess, datetime
from pathlib import Path

root=Path('/home/btnt51/ai/opencode'); out=root/'specs/evidence/rust-m0r3-protocol-inventory'
proof=json.loads((out/'source-proof1.json').read_text());oracle=json.loads((out/'public-oracle1.json').read_text())
checks=[]
def check(name,condition): checks.append({'check':name,'pass':bool(condition)})
for key,row in proof['sources'].items():
    p=root/row['path']; raw=p.read_bytes()
    check(key+':sha256',hashlib.sha256(raw).hexdigest()==row['sha256'])
    module=row['path'].removeprefix('rust/target/v2-baseline/')
    git=subprocess.run(['git','show',proof['baseline']+':'+module],cwd=root/'rust/target/v2-baseline',capture_output=True)
    check(key+':pinned-git-object',git.returncode==0 and git.stdout==raw)
    entry=next((x for x in oracle['evidence_index'] if x['id']==key),None)
    check(key+':authority',entry is not None and entry['classification']=='K' and entry['authority_sha256']==row['sha256'] and entry['authority_id']==proof['baseline']+':'+module)
for row in proof['accepted_inputs']:
    check(row['path']+':accepted-hash',hashlib.sha256((root/row['path']).read_bytes()).hexdigest()==row['sha256'])
catalog=json.loads((root/'specs/evidence/rust-m0r1-ai-subpath-reconciliation/catalog1.json').read_text())
keys={ 'ai-key:'+r['key'] for r in catalog['effective_keys'] if r['key']=='./protocols' or r['key'].startswith('./protocols/')}
check('accepted-protocol-key-universe',len(keys)==67 and keys==set(oracle['required_scope_ids']))
assigned={v for k in ['expected_protocols','expected_aliases','expected_variants','expected_media_handoffs','expected_auxiliary_dispositions'] for r in oracle[k] for v in r.get('scope_ids',[])}
check('source-key-dispositions',assigned==keys)
mappings=json.loads((root/'specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json').read_text())
check('accepted-provider-identities',{r['id'] for r in mappings['providers']}=={r['provider_id'] for r in oracle['expected_provider_bindings']})
check('accepted-media-identities',{r['id'] for r in mappings['media']}=={r['id'] for r in oracle['expected_media_handoffs']})
exposures=json.loads((root/'specs/evidence/rust-m0r1-provider-media-capabilities/exposures5.json').read_text())
modules={r['module']:r for r in exposures['modules']}
for row in oracle['expected_protocols']+oracle['expected_aliases']:
    for exposure in row['public_exposures']:
        if exposure['import']=='@opencode/ai/protocols':
            module='packages/ai/src/protocols/index.ts';entry=exposure['entry'].split('.')[0]
        else:
            module='packages/ai/src/'+exposure['import'].removeprefix('@opencode/ai/')+'.ts';entry=exposure['entry']
        check(row['id']+':exposure:'+exposure['import'],module in modules and entry in {x['name'] for x in modules[module]['exports']})
receipt={'task':'M0.33.r01','attempt':3,'verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':len(checks),'failed':[x for x in checks if not x['pass']],'pinned_sources':len(proof['sources']),'source_only':True,'new_Original_runs':0,'Original_modules_imported':False,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(out/'source-gate3.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt));raise SystemExit(0 if receipt['verdict']=='PASS' else 1)
