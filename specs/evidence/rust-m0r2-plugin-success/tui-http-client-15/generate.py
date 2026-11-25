#!/usr/bin/env python3
"""Rebuild the frozen TUI HTTP wire crosswalk from immutable Git objects."""
import collections
import hashlib
import gzip
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
OLD = '3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
FORK = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
INVENTORY = 'specs/evidence/rust-m0r1-plugin-surface/public/expected-inventory.json'
DOCS = {'description','summary','title','examples','externalDocs'}
MAPS = {'properties','$defs','definitions','patternProperties','dependentSchemas','responses','content','headers','encoding','securitySchemes','schemas','discriminator','mapping'}
references = {}


def git_bytes(revision, path):
    raw = subprocess.check_output(['git','show',revision+':'+path],cwd=ROOT)
    key = revision+':'+path
    references[key] = dict(revision=revision,path=path,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    return raw


def canonical(value, document, active=(), keymap=False):
    if isinstance(value,list):
        return [canonical(item,document,active) for item in value]
    if not isinstance(value,dict):
        return value
    if not keymap and '$ref' in value:
        target = value['$ref']
        if not target.startswith('#/'):
            raise ValueError('Nonlocal schema reference: '+target)
        if target in active:
            resolved = {'$cycle':target}
        else:
            resolved = document
            for token in target[2:].split('/'):
                resolved = resolved[token.replace('~1','/').replace('~0','~')]
            resolved = canonical(resolved,document,(*active,target))
        siblings = canonical({k:v for k,v in value.items() if k!='$ref'},document,active)
        if not siblings:
            return resolved
        if isinstance(resolved,dict) and not set(resolved).intersection(siblings):
            return {**resolved,**siblings}
        return {'allOf':[resolved,siblings]}
    return {key:(child if not keymap and key in {'const','default','enum'} else [canonical(item,document,active,True) for item in child] if not keymap and key=='security' and isinstance(child,list) else canonical(child,document,active,key in MAPS if not keymap else False))
            for key,child in value.items() if keymap or key not in DOCS}


def operation_wire(document,path,verb):
    item = document['paths'][path]
    op = item[verb]
    # Keep status/media/schema keys intact; response documentation is removed.
    return canonical(dict(parameters=[*item.get('parameters',[]),*op.get('parameters',[])],
        requestBody=op.get('requestBody'),responses=op.get('responses',{}),
        security=op.get('security',document.get('security',[]))),document)


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


old = json.loads(git_bytes(OLD,'packages/protocol/openapi.json'))
fork = json.loads(git_bytes(FORK,'packages/protocol/openapi.json'))
raw = (ROOT/INVENTORY).read_bytes()
inventory = json.loads(raw)
references[INVENTORY] = dict(path=INVENTORY,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
groups = collections.defaultdict(list)
for index,entity in enumerate(inventory['entities']):
    if entity['surface']=='tui' and entity['kind']=='callable' and '/client/' in entity['id']:
        name = '.'.join(entity['literal_path'][entity['literal_path'].index('client')+1:])
        groups[name].append(dict(id=entity['id'],pointer=f'/entities/{index}'))
assert len(groups)==135 and all(len(ids)==4 for ids in groups.values())
verbs = {'get','put','post','delete','patch','head','options','trace'}
old_operations = {op['operationId']:(verb,path) for path,item in old['paths'].items() for verb,op in item.items() if verb in verbs}
rows = []
for sdk,ids in sorted(groups.items()):
    if sdk in {'session.log','event.subscribe','rpc.$call'}:
        continue
    candidates = {sdk} if sdk in old_operations else {sdk,'experimental.'+sdk,'session.'+sdk,'server.'+sdk}
    for name in tuple(candidates):
        if name.startswith('file.'):
            candidates.add('fs.'+name[5:])
        if name.startswith('experimental.file.'):
            candidates.add('experimental.fs.'+name[len('experimental.file.'):])
    matches = candidates & old_operations.keys()
    if len(matches)!=1:
        raise ValueError('Ambiguous public operation correspondence: '+sdk+' '+str(matches))
    operation_id = next(iter(matches))
    verb,path = old_operations[operation_id]
    before = operation_wire(old,path,verb)
    current = fork['paths'].get(path,{}).get(verb)
    after = operation_wire(fork,path,verb) if current is not None else None
    rows.append(dict(sdkPath=sdk,operationId=operation_id,verb=verb.upper(),path=path,inventory=ids,
        frozenOperationPointer='/paths/'+path.replace('~','~0').replace('/','~1')+'/'+verb,
        forkOperationId=current.get('operationId') if current else None,
        disposition='absent' if current is None else 'exact-wire-match' if before==after else 'changed-wire',
        frozenWireSHA256=digest(before),forkWireSHA256=digest(after) if after is not None else None,
        frozenWire=before,forkWire=after))
public_client_text = git_bytes(OLD,'packages/client/src/promise/generated/client.ts').decode()
for row in rows:
    # The generated public declaration and implementation bind old SDK routes.
    route = row['path'].split('{')[0]
    row['historicalPublicClientRef'] = OLD+':packages/client/src/promise/generated/client.ts'
    row['historicalRouteLines'] = [i for i,line in enumerate(public_client_text.splitlines(),1) if 'path:' in line and route in line]
bridges=[]
for revision in (OLD,FORK):
    evidence=[]
    for path,needle in [('packages/plugin/src/tui/context.ts','readonly client: OpenCodeClient'),
                        ('packages/tui/src/plugin/api.tsx','client: host.client.api'),
                        ('packages/tui/src/context/client.tsx','api: OpenCodeClient'),
                        ('packages/client/src/promise/index.ts','OpenCodeClient'),
                        ('packages/client/package.json','./src/promise/index.ts')]:
        text=git_bytes(revision,path).decode()
        evidence.append(dict(ref=revision+':'+path,lines=[i for i,line in enumerate(text.splitlines(),1) if needle in line] if needle else None))
    bridges.append(dict(revision=revision,proof=evidence,scope='Context.client is the host OpenCodeClient API. Request-client facet only; no server-side effect or additional facade runtime credit.'))
counts = dict(collections.Counter(row['disposition'] for row in rows))
result=dict(schemaVersion=1,requirements=['TC01','TC02','TC06'],frozenBaseline=OLD,runtimeBaseline=FORK,bunVersion='1.4.4',
    inventoryRef=INVENTORY,ordinaryPaths=len(rows),ordinaryIds=sum(len(row['inventory']) for row in rows),excluded=['session.log','event.subscribe','rpc.$call'],
    comparison=dict(documentationKeywords=sorted(DOCS),referencePolicy='Resolve local references; retain siblings; cycle guards preserve reference identity.',
        mapPolicy='Preserve property/definition/status/media/key-map names including title and description; strip documentation only at object keyword positions.'),
    counts=counts,rows=rows,hostBridge=bridges,references=references,
    boundaries=['Changed-version rows receive no runtime credit from exact-match fixture executions.','Only proven Context.client request facets may use matching wire evidence.','No server effects, arbitrary alias equivalence, SSE, WebSocket or generic RPC coverage.'],wholeStoryAccepted=False,newOriginalExecutions=0)
wire = json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
compressed = gzip.compress(wire,compresslevel=9,mtime=0)
(OUT/'crosswalk-wire.json.gz').write_bytes(compressed)
result['rows'] = [{k:v for k,v in row.items() if k not in {'frozenWire','forkWire'}} for row in rows]
result['wireArtifact'] = dict(path=str((OUT/'crosswalk-wire.json.gz').relative_to(ROOT)),sha256=hashlib.sha256(compressed).hexdigest(),bytes=len(compressed),uncompressedSHA256=hashlib.sha256(wire).hexdigest())
(OUT/'crosswalk.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(paths=len(rows),ids=result['ordinaryIds'],counts=counts)))
