"""Capture pinned representation declarations; Git read only."""
from pathlib import Path
import hashlib
import json
import subprocess
ROOT=Path('specs/evidence/rust-m0r1-source-schema-fixtures/phase-a')
index=json.loads((ROOT/'source-index.json').read_text())
pins=json.loads((ROOT/'state-index.json').read_text())['pins']
for lineage,pin in pins.items():
    paths=subprocess.run(['git','ls-tree','-r','--name-only',pin,'packages/core/src','packages/schema/src'],check=True,stdout=subprocess.PIPE).stdout.decode().splitlines()
    selected=[p for p in paths if p.endswith('/sql.ts') or p in ['packages/core/src/session/message.ts','packages/core/src/session/schema.ts','packages/schema/src/session-v1.ts','packages/schema/src/v1/session.ts','packages/schema/src/session-message.ts','packages/schema/src/session-inbox.ts','packages/schema/src/session-revert.ts','packages/schema/src/instruction.ts','packages/core/src/database/path.ts']]
    for path in selected:
        if any(s['lineage']==lineage and s['path']==path for s in index['sources']):continue
        data=subprocess.run(['git','show',f'{pin}:{path}'],check=True,stdout=subprocess.PIPE).stdout
        local=f'private-sources/{lineage}/{path}.txt'
        (ROOT/local).parent.mkdir(parents=True,exist_ok=True)
        (ROOT/local).write_bytes(data)
        index['sources'].append({'lineage':lineage,'commit':pin,'path':path,'git_blob':subprocess.run(['git','rev-parse',f'{pin}:{path}'],check=True,stdout=subprocess.PIPE).stdout.decode().strip(),'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'lines':len(data.splitlines()),'capture':local})
(ROOT/'source-index.json').write_text(json.dumps(index,indent=2)+'\n')
print(json.dumps({'total_sources':len(index['sources'])}))
