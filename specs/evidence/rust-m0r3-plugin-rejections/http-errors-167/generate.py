#!/usr/bin/env python3
"""Build independent error-request cards from pinned public OpenAPI and SDK types."""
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
refs = {}


def source(path):
    raw = subprocess.check_output(['git','show',REV+':'+path],cwd=ROOT)
    refs[path] = dict(revision=REV,path=path,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
    return raw.decode()


doc = json.loads(source('packages/protocol/openapi.json'))
public = source('packages/client/src/promise/generated/client.ts')
types = source('packages/client/src/promise/generated/types.ts')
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


# Read public signature names/types only; never use generated encoder expressions.
stack=[]
methods=[]
active=False
for number,line in enumerate(public.splitlines(),1):
    if line=='  const client = {':
        active=True
        continue
    if not active:
        continue
    if line=='  }':
        break
    match=re.match(r'^(\s+)([\w$]+):\s*(\{|\()',line)
    if not match:
        continue
    indent=len(match[1]);stack=[item for item in stack if item[0]<indent]
    if match[3]=='{':
        stack.append((indent,match[2]))
    else:
        arg=re.search(r'\(input(\?)?:\s*(\w+)',line)
        methods.append(dict(sdkPath='.'.join([item[1] for item in stack]+[match[2]]),inputType=arg[2] if arg else None,signatureLine=number))
operations={op['operationId']:(verb,path,op,item) for path,item in doc['paths'].items() for verb,op in item.items() if verb in {'get','post','put','patch','delete','head','options'}}


def fields(name):
    if not name:
        return set()
    match=re.search(r'export type '+re.escape(name)+r' = (.*?)(?=\nexport type |\Z)',types,re.S)
    if not match:
        raise ValueError('Missing public input declaration '+name)
    text=match[1];depth=0;result=set()
    for match in re.finditer(r'[{}]|readonly\s+(\w+)\??\s*:',text):
        if match[0]=='{':depth+=1
        elif match[0]=='}':depth-=1
        elif depth==1:result.add(match[1])
    return result


def required_fields(name):
    if not name:return set()
    match=re.search(r'export type '+re.escape(name)+r' = (.*?)(?=\nexport type |\Z)',types,re.S)
    depth=0;result=set()
    for token in re.finditer(r'[{}]|readonly\s+(\w+)(\?)?\s*:',match[1]):
        if token[0]=='{':depth+=1
        elif token[0]=='}':depth-=1
        elif depth==1 and not token[2]:result.add(token[1])
    return result


def query_items(key,value):
    if isinstance(value,dict):
        return [pair for name,child in value.items() for pair in query_items(key+'['+name+']',child)]
    if isinstance(value,list):
        return [pair for child in value for pair in query_items(key,child)]
    return [[key,'null' if value is None else str(value).lower() if isinstance(value,bool) else str(value)]]


cards=[]
issues=[]
excluded=[]
for method in methods:
    sdk=method['sdkPath']
    candidates={sdk} if sdk in operations else {sdk,'experimental.'+sdk,'session.'+sdk,'server.'+sdk}
    for name in tuple(candidates):
        if name.startswith('file.'):candidates.add('fs.'+name[5:])
        if name.startswith('experimental.file.'):candidates.add('experimental.fs.'+name[len('experimental.file.'):])
    matches=candidates&operations.keys()
    try:
        if len(matches)!=1:raise ValueError('Public operation mapping '+str(matches))
        operation_id=next(iter(matches));verb,path,op,item=operations[operation_id]
        if any('text/event-stream' in response.get('content',{}) for response in op.get('responses',{}).values()):
            excluded.append(dict(sdkPath=sdk,operationId=operation_id,reason='SSE stream'))
            continue
        if '401' not in op['responses']:raise ValueError('No declared 401')
        inputs={};query=[];headers={};components=[]
        for param in [*item.get('parameters',[]),*op.get('parameters',[])]:
            param=resolved(param)
            if not param.get('required'):continue
            value=sample(param['schema'])
            if param['in']=='path' and value=='':value='x'
            if not valid(value,param['schema']):raise ValueError('Invalid '+param['name'])
            inputs[param['name']]=value
            components.append(dict(component=param['in'],name=param['name'],value=value,schema=param['schema']))
            if param['in']=='path':
                encoded=quote(str(value),safe='/')
                path=path.replace('{'+param['name']+'}',encoded)
                if '*' in path and param['name']=='path':path=path.replace('*',encoded)
            elif param['in']=='query':query+=query_items(param['name'],value)
            elif param['in']=='header':headers[param['name']]=str(value)
            else:raise ValueError('Unsupported parameter location')
        body=None;body_kind='none';body_schema=None
        request=resolved(op.get('requestBody',{}))
        if request:
            content=request['content'];media='application/json' if 'application/json'in content else next(iter(content))
            body_schema=content[media]['schema'];value=sample(body_schema)
            if not valid(value,body_schema):raise ValueError('Invalid body '+str(value))
            top=fields(method['inputType'])
            if media=='application/octet-stream':
                body_kind='binary';body=list(value.encode());inputs['payload']=body
            elif media=='application/json':
                body_kind='json';body=value
                if isinstance(value,dict) and set(value).issubset(top):inputs.update(value)
                elif 'payload'in top:inputs['payload']=value
                elif 'body'in top:inputs['body']=value
                elif 'data'in top:inputs['data']=value
                else:raise ValueError('Cannot map body to public input fields '+str(top))
            else:raise ValueError('Unsupported media '+media)
            headers['content-type']=media
            components.append(dict(component='body',value=value,schema=body_schema))
        if '*' in path and 'path' in fields(method['inputType']):
            inputs['path']='x'
            path=path.replace('*','x')
            components.append(dict(component='path',name='path',value='x',schema={'type':'string'},provenance='Public SDK Input.path:string plus OpenAPI terminal wildcard; OpenAPI omits an explicit Parameter Object.'))
        if '{'in path or '*'in path:raise ValueError('Unfilled path '+path)
        top=fields(method['inputType'])
        if required_fields(method['inputType'])-set(inputs):raise ValueError('Missing required public input '+str(required_fields(method['inputType'])-set(inputs)))
        if set(inputs)-top:raise ValueError('Fields absent from public input '+str(set(inputs)-top))
        if method['inputType'] is None and inputs:raise ValueError('Input on no-input method')
        cards.append(dict(sdkPath=sdk,operationId=operation_id,input=inputs if method['inputType'] else None,verb=verb.upper(),path=path,query=query,bodyKind=body_kind,body=body,headers=headers,inputType=method['inputType'],signatureLine=method['signatureLine'],validatedComponents=components))
    except Exception as error:
        issues.append(dict(sdkPath=sdk,error=str(error)))
result=dict(schemaVersion=1,baseline=REV,bunVersion='1.4.4',cases=cards,counts=dict(signatures=len(methods),cards=len(cards),excluded=len(excluded),issues=len(issues)),excluded=excluded,issues=issues,references=refs,
    validation='Offline jsonschema Draft202012Validator with local OpenAPI references and FormatChecker; every supplied component validated.',
    boundaries=['SDK declarations supply names and input shape only; OpenAPI supplies all expected wire components.','Binary payload is a public Uint8Array argument represented by byte-array input; tester rehydrates it.','No network, server effects, actual fetch, alias duplicate or broad rejection credit.'])
(OUT/'cards.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result['counts']));print(json.dumps(issues))
