#!/usr/bin/env python3
"""Validate selected public success fixtures and archive bounded coverage joins.

No runtime tests, network requests, or exhausted-story generators are executed.
"""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import warnings
from urllib.parse import quote

warnings.filterwarnings('ignore', category=DeprecationWarning)
from jsonschema import Draft202012Validator, FormatChecker, RefResolver

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
REV = 'ec718a9f9ea590753fd6c88721eff165a9c8a7b7'
DRAFT = 'specs/evidence/rust-m0r3-plugin-rejections/http-errors-167/cards.json'
CROSSWALK = 'specs/evidence/rust-m0r2-plugin-success/tui-http-client-15/crosswalk.json'
references = {}


def file(path):
    raw = (ROOT / path).read_bytes()
    references[path] = dict(path=path,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    return json.loads(raw)


def source(path):
    raw = subprocess.check_output(['git','show',REV+':'+path],cwd=ROOT)
    references[REV+':'+path] = dict(revision=REV,path=path,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    return raw.decode()


public_path = str((OUT/'public-cases.json').relative_to(ROOT))
examples = file(public_path)
draft = file(DRAFT)
crosswalk = file(CROSSWALK)
doc = json.loads(source('packages/protocol/openapi.json'))
types = source('packages/client/src/promise/generated/types.ts')
assert examples['revision'] == REV
assert examples['openapiSha256'] == references[REV+':packages/protocol/openapi.json']['sha256']
assert examples['requestCardsSha256'] == references[DRAFT]['sha256']
assert len(examples['cases']) == len({c['operationId'] for c in examples['cases']}) == len({c['sdkPath'] for c in examples['cases']}) == 93
assert len(draft['cases']) == len({c['operationId'] for c in draft['cases']}) == 167
operations = {op['operationId']:(verb,path,op,item) for path,item in doc['paths'].items() for verb,op in item.items() if verb in {'get','post','put','patch','delete','head','options'}}
resolver = RefResolver.from_schema(doc)
checker = FormatChecker()


def validate(value,schema):
    Draft202012Validator(schema,resolver=resolver,format_checker=checker).validate(value)


def resolved(schema):
    while isinstance(schema,dict) and '$ref' in schema:
        target=doc
        for token in schema['$ref'][2:].split('/'):
            target=target[token.replace('~1','/').replace('~0','~')]
        schema={**target,**{k:v for k,v in schema.items() if k!='$ref'}}
    return schema


def type_fields(name):
    if name is None:return {}
    match=re.search(r'export type '+re.escape(name)+r' = (.*?)(?=\nexport type |\Z)',types,re.S)
    assert match,name
    depth=0;fields={}
    for token in re.finditer(r'[{}]|readonly\s+(\w+)(\?)?\s*:',match[1]):
        if token[0]=='{':depth+=1
        elif token[0]=='}':depth-=1
        elif depth==1:fields[token[1]]=not bool(token[2])
    return fields


def query_pairs(key,value):
    if isinstance(value,dict):return [pair for name,child in value.items() for pair in query_pairs(key+'['+name+']',child)]
    if isinstance(value,list):return [pair for child in value for pair in query_pairs(key,child)]
    return [[key,'null' if value is None else str(value).lower() if isinstance(value,bool) else str(value)]]


checked=[]
for index,case in enumerate(examples['cases']):
    card=next(c for c in draft['cases'] if c['sdkPath']==case['sdkPath'])
    for key in ('operationId','input','verb','path','query','headers','bodyKind','body'):
        assert case[key]==card[key],(case['sdkPath'],key,'draft correspondence')
    verb,path,op,path_item=operations[case['operationId']]
    assert case['verb']==verb.upper()
    inputs=case['input'] if case['input'] is not None else {}
    fields=type_fields(card.get('inputType'))
    assert not set(inputs)-fields.keys(),(case['sdkPath'],'unknown public input field')
    assert all(not required or key in inputs for key,required in fields.items()),(case['sdkPath'],'missing public input field')
    assert case['hasInput']==(case['input'] is not None)
    query=[];headers={};parameters=[]
    for param in [*path_item.get('parameters',[]),*op.get('parameters',[])]:
        param=resolved(param);name=param['name'];parameters.append(name)
        if name not in inputs:
            assert not param.get('required'),(case['sdkPath'],name,'required parameter omitted')
            continue
        value=inputs[name];validate(value,param['schema'])
        if param['in']=='path':
            encoded=quote(str(value),safe='/');path=path.replace('{'+name+'}',encoded)
            if name=='path':path=path.replace('*',encoded)
        elif param['in']=='query':query+=query_pairs(name,value)
        elif param['in']=='header':headers[name]=str(value)
        else:raise ValueError('Unsupported public parameter '+param['in'])
    if '*' in path:
        assert 'path' in fields and isinstance(inputs.get('path'),str),(case['sdkPath'],'wildcard input omitted')
        path=path.replace('*',quote(inputs['path'],safe='/'))
    assert '{' not in path and '*' not in path and path==case['path'],(case['sdkPath'],'encoded path')
    assert query==case['query'],(case['sdkPath'],'encoded query')
    request=resolved(op.get('requestBody',{}))
    if not request:
        assert case['bodyKind']=='none' and case['body'] is None
    else:
        media='application/json' if 'application/json'in request['content'] else next(iter(request['content']))
        schema=request['content'][media]['schema'];headers['content-type']=media
        if media=='application/octet-stream':
            assert case['bodyKind']=='binary' and case['body']==inputs['payload']
            validate(bytes(case['body']).decode(),schema)
        else:
            assert media=='application/json' and case['bodyKind']=='json'
            body_schema=resolved(schema)
            if isinstance(case['body'],dict) and set(case['body']).issubset(fields):
                body={key:inputs[key] for key in body_schema.get('properties',{}) if key in inputs and key not in parameters}
            else:
                name=next(name for name in ('payload','body','data') if name in inputs)
                body=inputs[name]
            assert body==case['body'],(case['sdkPath'],'public body mapping')
            validate(case['body'],schema)
    assert headers==case['headers'],(case['sdkPath'],'headers')
    response=resolved(op['responses'][str(case['status'])])
    if case['status']==204:
        assert not response.get('content') and case['response'] is None and case['expectedResult']=='undefined'
    else:
        assert case['status']==200 and case['expectedResult']=='response'
        validate(case['response'],response['content']['application/json']['schema'])
    checked.append(dict(sdkPath=case['sdkPath'],operationId=case['operationId'],status=case['status'],publicCasePointer=f'/cases/{index}',
        requestValidated=True,responseValidated=True,bodyKind=case['bodyKind']))

selected={c['operationId']:c for c in checked}
coverage=[]
for card in draft['cases']:
    verb,path,op,_=operations[card['operationId']]
    matches=[row for row in crosswalk['rows'] if row['verb']==verb.upper() and row['path']==path and row['forkOperationId']==card['operationId']]
    coverage.append(dict(sdkPath=card['sdkPath'],operationId=card['operationId'],revision=REV,verb=verb.upper(),routeTemplate=path,
        selection='selected-positive-example' if card['operationId'] in selected else 'unselected',
        exampleRef=selected.get(card['operationId']),
        frozenCrosswalk=[dict(sdkPath=row['sdkPath'],frozenOperationId=row['operationId'],disposition=row['disposition'],inventory=row['inventory']) for row in matches],
        crosswalkDisposition='no-crosswalk' if not matches else matches[0]['disposition']))
assert len(coverage)==167 and sum(c['selection']=='unselected' for c in coverage)==74
assert len(crosswalk['rows'])==132 and all(len(row['inventory'])==4 for row in crosswalk['rows'])
result=dict(schemaVersion=1,requirements=['US03','US04','US05','US06'],revision=REV,
    counts=dict(ordinarySdkOperations=167,selected=93,unselected=74,selected200=sum(c['status']==200 for c in checked),selected204=sum(c['status']==204 for c in checked),
        frozenHttpGroups=132,frozenHttpFacadeIds=528,selectedCrosswalk=dict(collections.Counter(c['crosswalkDisposition'] for c in coverage if c['selection']=='selected-positive-example'))),
    operations=coverage,unselectedOperations=[c for c in coverage if c['selection']=='unselected'],
    frozenGroupsWithoutSelectedCurrentOperation=[row for row in crosswalk['rows'] if not any(c['selection']=='selected-positive-example' and c['operationId']==row['forkOperationId'] and c['verb']==row['verb'] and c['routeTemplate']==row['path'] for c in coverage)],
    references=references,
    boundaries=['Schema validation of success examples only; no runtime test outcome claimed here.',
        'Draft r03 request cards are immutable comparison input, not an accepted rejection qualification; its generator is never executed.',
        'Current 2.3.2 selected requests do not close changed-version frozen facets or transfer runtime evidence across aliases.',
        'The HTTP SDK denominator excludes SSE/browser-only/non-SDK routes; non-HTTP plugin callbacks, storage, hooks, rendering, RPC streams and server side effects remain separate.',
        'Wildcard path arguments are independently required by public Input.path:string plus literal OpenAPI terminal wildcard; missing Parameter Objects are not invented protocol schemas.'],
    wholeStoryAccepted=False,newOriginalExecutions=0)
raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n'
(OUT/'coverage.json.gz').write_bytes(gzip.compress(raw,compresslevel=9,mtime=0))
print(json.dumps(result['counts'],sort_keys=True))
