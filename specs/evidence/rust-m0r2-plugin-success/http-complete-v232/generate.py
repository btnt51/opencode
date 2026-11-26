#!/usr/bin/env python3
"""Construct complete success cards offline from pinned public contracts."""
import copy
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
raw = subprocess.check_output(['git', 'show', REV + ':packages/protocol/openapi.json'], cwd=ROOT)
doc = json.loads(raw)
cards_raw = (ROOT/'specs/evidence/rust-m0r3-plugin-rejections/http-errors-167/cards.json').read_bytes()
cards = json.loads(cards_raw)['cases']
prior = json.loads((ROOT/'specs/evidence/rust-m0r2-plugin-success/http-positive-v232/public-cases.json').read_bytes())
resolver = RefResolver.from_schema(doc)
checker = FormatChecker()
def valid(value,schema):
    return Draft202012Validator(schema,resolver=resolver,format_checker=checker).is_valid(value)


def resolved(schema):
    while isinstance(schema,dict) and '$ref' in schema:
        target=doc
        for token in schema['$ref'][2:].split('/'):
            target=target[token.replace('~1','/').replace('~0','~')]
        schema={**target,**{k:v for k,v in schema.items() if k!='$ref'}}
    return schema


def sample(schema,depth=0):
    if depth>30:
        raise ValueError('Recursive required schema')
    s=resolved(schema)
    if s is True or not s:
        return None
    if s == {'not': {'type': 'null'}}:
        return {}
    if s is False:
        raise ValueError('Unsatisfiable schema')
    if 'const' in s:
        return s['const']
    if 'enum' in s:
        return s['enum'][0]
    for union in ('anyOf','oneOf'):
        if union in s:
            for branch in s[union]:
                try:
                    value=sample(branch,depth+1)
                    if valid(value,schema):
                        return value
                except ValueError:
                    pass
            raise ValueError('No satisfiable union branch')
    if 'allOf' in s:
        value={}
        for branch in s['allOf']:
            part=sample(branch,depth+1)
            if isinstance(part,dict):
                value.update(part)
            elif part is not None:
                value=part
        if valid(value,schema):
            return value
        raise ValueError('Cannot construct allOf')
    kind=s.get('type','object' if 'properties' in s else None)
    if isinstance(kind,list):
        kind=kind[0]
    if kind=='object':
        value={key:sample(s.get('properties',{}).get(key,{}),depth+1) for key in s.get('required',[])}
        for key,child in s.get('properties',{}).items():
            if len(value)>=s.get('minProperties',0):
                break
            value.setdefault(key,sample(child,depth+1))
        return value
    if kind=='array':
        return [sample(s.get('items',{}),depth+1) for _ in range(s.get('minItems',0))]
    if kind in ('number','integer'):
        value=max(0,s.get('minimum',0))
        if 'exclusiveMinimum' in s:
            value=max(value,s['exclusiveMinimum']+1)
        if 'multipleOf' in s:
            import math
            value=math.ceil(value/s['multipleOf'])*s['multipleOf']
        return int(value) if kind=='integer' else value
    if kind=='boolean':
        return False
    if kind=='null' or kind is None:
        return None
    if kind=='string':
        formats={'date-time':'2000-01-01T00:00:00Z','date':'2000-01-01','time':'00:00:00Z','uuid':'00000000-0000-0000-0000-000000000000','uri':'https://example.invalid','uri-reference':'x','email':'x@example.invalid','hostname':'example.invalid','ipv4':'127.0.0.1','ipv6':'::1','duration':'P0D'}
        candidates=[formats.get(s.get('format'),''),'x','a','a/a','0','1','0ms','#000000','1%','2000-01','rpc.x','0'*64,'video_'+'0'*26,'video_'+'0'*26+'_0']
        pattern=s.get('pattern','')
        prefix=re.match(r'^\^([A-Za-z_]+)',pattern)
        if prefix:
            candidates += [prefix[1],prefix[1]+'0',prefix[1]+'x']
        candidates += ['x'*s.get('minLength',0),'a'*max(1,s.get('minLength',0))]
        for value in candidates:
            if valid(value,schema):
                return value
        raise ValueError('Cannot satisfy string schema '+str(s))
    raise ValueError('Unsupported schema '+str(s))



types = subprocess.check_output(['git','show',REV+':packages/client/src/promise/generated/types.ts'],cwd=ROOT).decode()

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


operations = {op['operationId']: (verb, path, op) for path, item in doc['paths'].items() for verb, op in item.items() if verb in {'get','post','put','patch','delete','head','options'}}
previous = {c['sdkPath']: c for c in prior['cases']}
cases = list(prior['cases'])
for card in cards:
    if card['sdkPath'] in previous:
        continue
    case = {key: copy.deepcopy(card[key]) for key in ('sdkPath','operationId','input','verb','path','query','headers','bodyKind','body')}
    case['hasInput'] = case['input'] is not None
    if case['bodyKind'] == 'binary':
        case['input']['payload'] = case['body']
    verb, template, op = operations[case['operationId']]
    responses = op['responses']
    status = 200 if '200' in responses else 204
    response = resolved(responses[str(status)])
    case['status'] = status
    if status == 204:
        assert not response.get('content')
        case.update(response=None, expectedResult='undefined')
    else:
        content = response['content']
        media = 'application/json' if 'application/json' in content else next(iter(content))
        if media == 'application/json':
            try:
                value = sample(content[media]['schema'])
                Draft202012Validator(content[media]['schema'], resolver=resolver, format_checker=checker).validate(value)
            except Exception as error:
                raise ValueError(case['sdkPath'] + ': ' + str(error)) from error
            case.update(response=value, expectedResult='response')
        else:
            case.update(response=[0,127,255], expectedResult='bytes', responseMedia=media)
    cases.append(case)
assert len(cases) == len({c['sdkPath'] for c in cases}) == len({c['operationId'] for c in cases}) == 167
for case in cases:
    card = next(c for c in cards if c['sdkPath'] == case['sdkPath'])
    assert case['verb'] == operations[case['operationId']][0].upper()
    assert '{' not in case['path'] and '*' not in case['path']
    inputs = case['input'] if case['hasInput'] else {}
    fields = type_fields(card.get('inputType'))
    assert not set(inputs) - fields.keys(), (case['sdkPath'], 'unknown input field')
    assert all(not required or key in inputs for key, required in fields.items()), (case['sdkPath'], 'missing input field')
    verb, path, op = operations[case['operationId']]
    query = []
    for param in [*doc['paths'][path].get('parameters', []), *op.get('parameters', [])]:
        param = resolved(param)
        name = param['name']
        if name not in inputs:
            assert not param.get('required')
            continue
        Draft202012Validator(param['schema'],resolver=resolver,format_checker=checker).validate(inputs[name])
        if param['in'] == 'path':
            path = path.replace('{' + name + '}', quote(str(inputs[name]), safe='/'))
        if param['in'] == 'query':
            query += query_pairs(name, inputs[name])
    if '*' in path:
        assert isinstance(inputs.get('path'),str)
        path = path.replace('*',quote(inputs['path'],safe='/'))
    assert case['path'] == path and case['query'] == query, case['sdkPath']
    if case['bodyKind'] == 'binary':
        assert case['input']['payload'] == case['body']
    for component in card['validatedComponents']:
        Draft202012Validator(component['schema'],resolver=resolver,format_checker=checker).validate(component['value'])
    for key in ('operationId','verb','path','query','headers','bodyKind','body'):
        assert case[key] == card[key], (case['sdkPath'], key)
    response = resolved(operations[case['operationId']][2]['responses'][str(case['status'])])
    if case['expectedResult'] == 'response':
        Draft202012Validator(response['content']['application/json']['schema'],resolver=resolver,format_checker=checker).validate(case['response'])
assert cases[:93] == prior['cases']
result = {**prior, 'cases':cases, 'task':'1-037', 'responseValidation':'All JSON 200 responses and request components validated offline with Draft202012Validator and FormatChecker; binary response media follows pinned OpenAPI; 204 has no content.'}
assert result['openapiSha256'] == hashlib.sha256(raw).hexdigest()
assert result['requestCardsSha256'] == hashlib.sha256(cards_raw).hexdigest()
(OUT/'public-cases.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'cases':len(cases),'retained':93,'added':74}))
