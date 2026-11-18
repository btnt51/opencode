"""Static TS declaration/export closure inventory. No production imports/execution.
Exact source signatures remain authoritative; expansions retain proof chains.
"""
from pathlib import Path,PurePosixPath
from urllib.parse import quote
from collections import Counter
from bisect import bisect_left
import hashlib,json,re
ROOT=Path('specs/evidence/rust-m0r1-plugin-surface/extraction')
PIN='3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
sindex=json.loads((ROOT/'source-index.json').read_text());mods=json.loads((ROOT/'module-index.json').read_text())
source={s['path']:s for s in sindex['sources']};texts={p:(ROOT/s['capture']).read_text() for p,s in source.items() if p.endswith('.ts')}
proofs={};entities={};relations=[];boundaries={};residuals=[];entity_type_origins={};generic_projections={};generic_projection_origins={}

def proof(path,start,end,claim):
 key=json.dumps([path,start,end,claim],separators=(',',':'));pid='K-'+hashlib.sha256(key.encode()).hexdigest()[:20]
 prooftext=texts[path] if path in texts else (ROOT/source[path]['capture']).read_text()
 proofs[pid]={'id':pid,'baseline_commit':PIN,'path':path,'git_blob':source[path]['git_blob'],'sha256':source[path]['sha256'],'symbol_or_claim':claim,'line_start':prooftext.count('\n',0,start)+1,'line_end':prooftext.count('\n',0,end)+1}
 return pid

def lex(code):
 pattern=r'\s+|/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|=>|\.\.\.|\?\.|[^\s]'
 return [(m.group(),m.start(),m.end()) for m in re.finditer(pattern,code) if not m.group().isspace() and not m.group().startswith(('/*','//'))]

def balanced_end(ts,start,opening='{',closing='}'):
 n=0
 for i in range(start,len(ts)):
  if ts[i][0]==opening:n+=1
  if ts[i][0]==closing:
   n-=1
   if n==0:return i
 return None

def split_top(expr,separator):
 ts=lex(expr);stack=[];start=0;parts=[]
 for value,a,b in ts:
  if value in ['(','[','{','<']:stack.append(value)
  elif value in [')',']','}','>'] and stack:stack.pop()
  if value==separator and not stack:parts.append(expr[start:a].strip());start=b
 parts.append(expr[start:].strip());return parts

def members(code):
 ts=lex(code);result=[];start=0;stack=[]
 for i,t in enumerate(ts):
  value,a,b=t
  if i>start and not stack and '\n' in code[ts[i-1][2]:a] and value not in ['|','&',',',';',')',']','}','extends','? ',':','=>']:
   result.append((code[ts[start][1]:ts[i-1][2]].rstrip(';,'),ts[start][1],ts[i-1][2]));start=i
  if value in ['(','[','{','<']:stack.append(value)
  elif value in [')',']','}','>'] and stack:stack.pop()
  if value==';' and not stack:
   if i>start:result.append((code[ts[start][1]:a],ts[start][1],a))
   start=i+1
 if start<len(ts):result.append((code[ts[start][1]:ts[-1][2]].rstrip(';,'),ts[start][1],ts[-1][2]))
 output=[]
 for raw,a,b in result:
  mt=lex(raw)
  if not mt:continue
  n=1 if mt[0][0]=='readonly' else 0
  name=mt[n][0].strip('"\'')
  if name in ['(','<']:name='$call'
  if name=='new' or name=='abstract' and len(mt)>n+1 and mt[n+1][0]=='new':name='$construct'
  rest=raw[mt[n][2]:].lstrip()
  optional=rest.startswith('?')
  if optional:rest=rest[1:].lstrip()
  method=name in ['$call','$construct'] or rest.startswith(('(','<'))
  signature=raw.strip() if name in ['$call','$construct'] else rest[1:].strip() if rest.startswith(':') else rest
  output.append({'name':name,'signature':signature,'raw':raw,'optional':optional,'readonly':n==1,'method':method,'start':a,'end':b})
 return output

# Parse every source declaration, retaining originals; public reachability below
# decides which declaration identities belong in the plugin export inventory.
declarations={};imports={};export_records={}
for path,code in texts.items():
 imports[path]={}
 for m in re.finditer(r'import\s+(?:type\s+)?\{([\s\S]*?)\}\s+from\s+["\']([^"\']+)["\']',code):
  # A preceding unrelated import is excluded by forbidding nested import braces.
  if 'import ' in m.group(1):continue
  for item in m.group(1).split(','):
   words=item.strip().removeprefix('type ').split(' as ')
   if words and words[0]:imports[path][words[-1].strip()]=(m.group(2),words[0].strip())
 for m in re.finditer(r'import\s+(?:type\s+)?\*\s+as\s+(\w+)\s+from\s+["\']([^"\']+)["\']',code):imports[path][m.group(1)]=(m.group(2),'*')
 for m in re.finditer(r'import\s+(?:type\s+)?(\w+)\s+from\s+["\']([^"\']+)["\']',code):imports[path][m.group(1)]=(m.group(2),'default')
 declarations[path]={}
 starts=list(re.finditer(r'^(export\s+)?(?:declare\s+)?(?:async\s+)?(interface|type|function|class|const|let|enum)\s+([\w$]+)',code,re.M))
 for pos,m in enumerate(starts):
  end=starts[pos+1].start() if pos+1<len(starts) else len(code)
  raw=code[m.start():end].rstrip();kind=m.group(2);name=m.group(3);tail=code[m.end():end];ts=lex(tail)
  if kind in ['interface','class','function']:
   depth=0;opening=None
   for i,t in enumerate(ts):
    if t[0] in ['<','(' ,'[']:depth+=1
    elif t[0] in ['>',')',']']:depth-=1
    elif t[0]=='{' and depth==0:opening=i;break
   if opening is not None:
    closing=balanced_end(ts,opening)
    if closing is not None:
     head=tail[:ts[opening][1]].strip();body=tail[ts[opening][2]:ts[closing][1]];bodyoffset=m.end()+ts[opening][2]
    else:head=tail.strip();body='';bodyoffset=m.end()
   else:head=tail.strip();body='';bodyoffset=m.end()
  else:
   equals=None;depth=0
   for ti,t in enumerate(ts):
    if t[0]=='=' and depth==0:equals=ti;break
    if t[0] in ['<','(','[','{']:depth+=1
    elif t[0] in ['>',')',']','}']:depth-=1
   head=tail[:ts[equals][1]].strip() if equals is not None else tail.strip()
   body=tail[ts[equals][2]:].strip().rstrip(';') if equals is not None else ''
   bodyoffset=m.end()+(ts[equals][2] if equals is not None else 0)
  declarations[path][name]={'name':name,'kind':kind,'exported':bool(m.group(1)),'head':head,'body':body,'bodyoffset':bodyoffset,'raw':raw,'start':m.start(),'end':end,'proof':proof(path,m.start(),end,name+' declaration')}
 export_records[path]=[]
 for name,d in declarations[path].items():
  if d['exported']:export_records[path].append({'kind':'local','name':name,'target_name':name,'path':path,'start':d['start'],'end':d['end']})
 for m in re.finditer(r'export\s+(type\s+)?\*\s*(?:as\s+(\w+)\s*)?from\s+["\']([^"\']+)["\']',code):
  export_records[path].append({'kind':'namespace' if m.group(2) else 'star','name':m.group(2),'module':m.group(3),'type_only':bool(m.group(1)),'start':m.start(),'end':m.end()})
 for m in re.finditer(r'export\s+(type\s+)?\{([^}]+)\}(?:\s+from\s+["\']([^"\']+)["\'])?',code):
  for item in m.group(2).split(','):
   words=item.strip().removeprefix('type ').split(' as ')
   if not words[0]:continue
   export_records[path].append({'kind':'named','name':words[-1].strip(),'target_name':words[0].strip(),'module':m.group(3) or '', 'type_only':bool(m.group(1)) or item.strip().startswith('type '),'start':m.start(),'end':m.end()})

def resolve_path(path,module):
 if module.startswith('.'):
  parts=list(PurePosixPath(path).parent.parts)
  for p in module.split('/'):
   if p=='.':continue
   if p=='..':parts.pop()
   else:parts.append(p)
  target='/'.join(parts)
  options=[target.removesuffix('.js')+'.ts',target+'.ts',target+'/index.ts']
 elif module.startswith('@opencode/'):
  package,_,sub=module[len('@opencode/'):].partition('/')
  if not sub:sub='index'
  options=[f'packages/{package}/src/{sub}.ts',f'packages/{package}/src/{sub}/index.ts']
 else:return None
 return next((x for x in options if x in texts),None)

def lookup(path,name,seen=()):
 key=(path,name)
 if key in seen:return None
 if name in declarations.get(path,{}):return (path,declarations[path][name])
 if name in imports.get(path,{}):
  module,target=imports[path][name];rp=resolve_path(path,module)
  if rp:return lookup(rp,target,(*seen,key))
 for e in export_records.get(path,[]):
  if e['kind']=='named' and e['name']==name:
   rp=resolve_path(path,e['module']) if e.get('module') else path
   if rp:return lookup(rp,e['target_name'],(*seen,key))
 # Explicit reexports win over star exports even when the star occurs earlier
 # in the file (Effect's callable RpcApi overrides the generated HTTP RpcApi).
 for e in export_records.get(path,[]):
  if e['kind']=='star':
   rp=resolve_path(path,e['module'])
   if rp:
    got=lookup(rp,name,(*seen,key))
    if got:return got
 return None

def substitution(value,bindings):
 for key,repl in bindings.items():value=re.sub(r'\b'+re.escape(key)+r'\b',lambda _:repl,value)
 return value

def generic(head,args):
 declaration=generic_declaration(head)
 if declaration.get('unresolved'):raise ValueError(json.dumps({'raw_header':declaration['parameters'],'issues':declaration.get('issues',[])}))
 out={}
 for position,parameter in enumerate(declaration['declarations']):
  out[parameter['name']]=substitution(args[position] if position<len(args) else parameter['default'] if parameter['default'] is not None else parameter['name'],out)
 return out

def generic_declaration(head):
 ts=lex(head)
 if not ts or ts[0][0]!='<':return {'parameters':'','declarations':[]}
 end=balanced_end(ts,0,'<','>')
 if end is None:return {'parameters':head,'declarations':[],'unresolved':'unclosed generic parameter declaration'}
 raw=head[ts[0][1]:ts[end][2]];parameters=[];issues=[]
 segments=split_top(raw[1:-1],',')
 # A final empty/comment-only segment is legal only after a real terminal
 # separator. Empty interiors and an entirely empty parameter list stay errors.
 if len(segments)>1 and not lex(segments[-1]):segments=segments[:-1]
 for position,declaration in enumerate(segments):
  parameter_tokens=lex(declaration);modifiers=[];name_index=0;issue=None
  while name_index<len(parameter_tokens) and parameter_tokens[name_index][0] in ['const','in','out']:
   modifiers.append(parameter_tokens[name_index][0]);name_index+=1
  if not parameter_tokens:issue='empty interior generic parameter'
  elif name_index>=len(parameter_tokens) or not re.match(r'^[A-Za-z_$][\w$]*$',parameter_tokens[name_index][0]):issue='generic parameter name unavailable'
  elif len(set(modifiers))!=len(modifiers):issue='duplicate generic parameter modifier'
  if issue:
   issues.append({'parameter_index':position,'segment':declaration,'reason':issue});continue
  name=parameter_tokens[name_index];pieces=split_top(declaration[name[2]:].strip(),'=');constraint_tokens=lex(pieces[0]);constraint=None
  if constraint_tokens:
   if constraint_tokens[0][0]!='extends':issue='unparseable nonempty generic parameter constraint'
   else:
    constraint=pieces[0][constraint_tokens[0][2]:].strip()
    if not lex(constraint):issue='missing generic constraint'
  if len(pieces)>2 or len(pieces)>1 and not lex(pieces[1]):issue='unparseable generic default'
  if issue:
   issues.append({'parameter_index':position,'segment':declaration,'reason':issue});continue
  parameters.append({'name':name[0],'const':'const' in modifiers,'modifiers':modifiers,'constraint':constraint,'default':pieces[1].strip() if len(pieces)>1 else None,'declaration':declaration})
 result={'parameters':raw,'declarations':parameters}
 if issues:result.update({'unresolved':'malformed generic parameter declaration','issues':issues})
 return result

def generic_projection(caller_path,path,declaration,expression,args,canonical):
 if declaration['kind'] not in ['type','interface']:return None
 parameters=generic_declaration(declaration['head'])
 if not parameters['declarations']:return None
 values=generic(declaration['head'],args)
 defaults=[parameter['name'] for position,parameter in enumerate(parameters['declarations']) if position>=len(args) and parameter['default'] is not None]
 missing=[parameter['name'] for position,parameter in enumerate(parameters['declarations']) if position>=len(args) and parameter['default'] is None]
 kind='canonical-declaration' if canonical else 'default-use-site' if defaults else 'explicit-use-site'
 identity='generic-projection-'+hashlib.sha256(json.dumps([declaration['proof'],expression,args,kind,caller_path]).encode()).hexdigest()[:20]
 generic_projections[identity]={'id':identity,'projection_kind':kind,'source_symbol':declaration['name'],'declaration_kind':declaration['kind'],'generic_parameters':parameters['parameters'],'generic_parameter_declarations':parameters['declarations'],'arguments':args,'bindings':values,'defaults_applied':defaults,'missing_required_arguments':missing,'original_body':declaration['body'],'resolved_body':substitution(declaration['body'],values),'declaration_refs':[declaration['proof']],'caller_scope_refs':[proof(caller_path,0,len(texts[caller_path]),'generic projection '+expression+' as '+kind)]}
 generic_projection_origins[identity]={'caller_path':caller_path,'declaration_path':path}
 return identity

resolution_notes=[]
def expand(path,expr,seen=(),bindings=None,canonical=False):
 expr=substitution(expr.strip(),bindings or {})
 # Top-level intersection combines structural members; later own declarations
 # remain visible (the declaration is never erased by an assumed alias).
 parts=split_top(expr,'&')
 if len(parts)>1:
  return [m for p in parts for m in expand(path,p,seen)]
 if expr.startswith('{'):
  ts=lex(expr);closing=balanced_end(ts,0)
  if closing is not None:return [{**m,'source_path':path,'via':expr} for m in members(expr[1:ts[closing][1]])]
 pick=re.match(r'^(Pick|Omit)\s*<([\s\S]*)>$',expr)
 if pick:
  args=split_top(pick.group(2),',')
  if len(args)==2:
   keys=re.findall(r'["\']([^"\']+)["\']',args[1]);base=expand(path,args[0],seen)
   return [m for m in base if m['name'] not in ['$call','$construct'] and (m['name'] in keys)==(pick.group(1)=='Pick')]
 named=re.match(r'^(\w+)(?:<([\s\S]*)>)?$',expr)
 if not named:return []
 name=named.group(1);found=lookup(path,name)
 if not found:return []
 sp,d=found;key=(sp,name,expr)
 if key in seen:return []
 args=split_top(named.group(2),',') if named.group(2) else []
 if canonical:args=[parameter['name'] for parameter in generic_declaration(d['head'])['declarations']]
 binding=generic(d['head'],args)
 projection=generic_projection(path,sp,d,expr,args,canonical)
 if d['kind']=='interface':
  origin_bindings={parameter:{'expression':args[position] if position<len(args) else value,'path':path if position<len(args) else sp,'bindings':{}} for position,(parameter,value) in enumerate(binding.items())}
  own=[{**m,'original_signature':m['signature'],'signature':substitution(m['signature'],binding),'generic_origin_bindings':origin_bindings,'generic_bindings':binding,'generic_projection':projection,'source_path':sp,'declaration':name,'evidence_refs':[d['proof']]} for m in members(d['body'])]
  ext=re.sub(r'^<[\s\S]*?>\s*','',d['head']).strip()
  base=[]
  if 'extends ' in ext:
   for parent in split_top(ext.split('extends ',1)[1],','):base.extend(expand(sp,substitution(parent,binding),(*seen,key)))
  names={m['name'] for m in own}
  return [m for m in base if m['name'] not in names]+own
 if d['kind']=='type':return [{**member,'alias_projection_chain':[*([projection] if projection else []),*member.get('alias_projection_chain',[])]} for member in expand(sp,substitution(d['body'],binding),(*seen,key))]
 return []

# Promise API Client[domain] aliases are resolved by a source-level view of the
# generated return-object leaves. The shared event override is handled separately.
generated='packages/client/src/promise/generated/client.ts'
gen=texts[generated]
# Effect API is already a generated declaration boundary. Promise operations
# carry generated input/output aliases and requestOptions as their source types.
api_effect='packages/client/src/effect/api/api.ts'
for apiname,d in declarations[api_effect].items():
 if d['kind']!='interface' or not apiname.endswith('Api'):continue
 domain=apiname[:-3];domain=domain[:1].lower()+domain[1:]
 if domain=='websearch':domain='websearch'
 # Exact generated method heads, indexed by Input alias; nested method names
 # are reconstructed from source indentation levels in the return object.
 # The whole generated source remains linked for independently reviewing shape.

# Build Promise generated object member signatures by indentation, keeping
# scopes only from the returned public object (not request payload internals).
client_members={};generated_method_issues=[];inside=False;stack=[]
generated_tokens=lex(gen);generated_token_offsets=[token[1] for token in generated_tokens]

def generated_function_member(member_start,value_start):
 position=bisect_left(generated_token_offsets,value_start)
 if position>=len(generated_tokens):return None
 first=position
 if generated_tokens[position][0]=='<':
  close=balanced_end(generated_tokens,position,'<','>')
  if close is None:return {'issue':'unclosed generated method generics','member_start':member_start}
  position=close+1
 if generated_tokens[position][0]!='(':return None
 opening=position;closing=balanced_end(generated_tokens,opening,'(',')')
 if closing is None:return {'issue':'unclosed generated parameter list','member_start':member_start}
 # Stop at this property's own root comma/closing object, before examining its
 # arrow or body. Inference can never search into a later generated method.
 nesting=[];end=None
 for cursor in range(opening,len(generated_tokens)):
  token=generated_tokens[cursor][0]
  if not nesting and token in [',','}']:end=cursor;break
  if token in ['(','[','{','<']:nesting.append(token)
  elif token in [')',']','}','>'] and nesting:nesting.pop()
 if end is None:return {'issue':'generated member boundary unavailable','member_start':member_start}
 after=closing+1;annotation=None;annotation_span=None;arrow=None
 if after<end and generated_tokens[after][0]=='=>':arrow=after
 elif after<end and generated_tokens[after][0]==':':
  nesting=[]
  for cursor in range(after+1,end):
   token=generated_tokens[cursor][0]
   if token=='=>' and not nesting:
    arrow=cursor;annotation_span=[generated_tokens[after][2],generated_tokens[cursor][1]]
    annotation=gen[annotation_span[0]:annotation_span[1]].strip();break
   if token in ['(','[','{','<']:nesting.append(token)
   elif token in [')',']','}','>'] and nesting:nesting.pop()
 if arrow is None or arrow+1>=end:return {'issue':'generated owning arrow unavailable inside member boundary','member_start':member_start,'member_end':generated_tokens[end][1]}
 body_start=arrow+1;body_end=end;body=gen[generated_tokens[body_start][1]:generated_tokens[end][1]].strip()
 returned=annotation;inference='declared return annotation' if annotation else None
 if not returned:
  helper=generated_tokens[body_start][0]
  if helper in ['request','sse'] and body_start+1<body_end and generated_tokens[body_start+1][0]=='<':
   type_end=balanced_end(generated_tokens,body_start+1,'<','>')
   if type_end is not None and type_end<body_end:
    result=gen[generated_tokens[body_start+1][2]:generated_tokens[type_end][1]].strip()
    unwrap=re.search(r'\.then\(\s*\(\s*(\w+)\s*\)\s*=>\s*\1\.data\s*\)',body)
    if unwrap and result.startswith('{ readonly data: ') and result.endswith(' }'):result=result[len('{ readonly data: '):-2]
    returned=('AsyncIterable' if helper=='sse' else 'Promise')+'<'+result+'>';inference='same-member root request/SSE generic argument'
 if not returned:returned='UnresolvedRequiredReturn';inference='unresolved required generated return'
 parameters=gen[generated_tokens[opening][2]:generated_tokens[closing][1]]
 prefix=gen[generated_tokens[first][1]:generated_tokens[opening][1]].strip()
 return {'signature':prefix+'('+parameters+') => '+returned,'return_inference':inference,'declared_return_annotation':annotation,'member_span':[member_start,generated_tokens[end][1]],'parameter_span':[generated_tokens[opening][1],generated_tokens[closing][2]],'return_annotation_span':annotation_span,'owning_arrow_offset':generated_tokens[arrow][1],'body_span':[generated_tokens[body_start][1],generated_tokens[end][1]]}

lines=gen.splitlines(keepends=True);offset=0
for line in lines:
 if line=='  return {\n':inside=True;stack=[];offset+=len(line);continue
 if not inside:offset+=len(line);continue
 indent=len(line)-len(line.lstrip());clean=line.strip()
 object_match=re.match(r'(\w+): \{$',clean)
 if object_match and indent>=4:
  while stack and stack[-1][0]>=indent:stack.pop()
  # Request descriptors are deeper than the method's expression and do not
  # become public nested groups; only depth <= public groups are accepted.
  if indent<=8:stack.append((indent,object_match.group(1)))
 method=re.match(r'(\w+):\s*(?:async\s*)?',clean)
 if method and stack and indent<=10:
  member=generated_function_member(offset+indent,offset+indent+method.end())
  if member:
   while stack and stack[-1][0]>=indent:stack.pop()
   public=[n for _,n in stack]+[method.group(1)]
   if 'issue' in member:generated_method_issues.append({**member,'path':public})
   elif len(public)>=2:
    client_members[tuple(public)]={**member,'name':public[-1],'optional':False,'readonly':False,'method':True,'source_path':generated,'evidence_refs':[proof(generated,member['member_span'][0],member['member_span'][1],'generated client '+'.'.join(public))]}
 if line.startswith('  }\n') or line.startswith('  }\r'):inside=False
 offset+=len(line)

def generated_members(prefix):
 out=[];groups={}
 for keys,member in client_members.items():
  if tuple(keys[:len(prefix)])!=tuple(prefix):continue
  remaining=keys[len(prefix):]
  if len(remaining)==1:out.append(member)
  elif remaining:groups.setdefault(remaining[0],[]).append((remaining[1:],member))
 for name,items in groups.items():
  out.append({'name':name,'signature':'RawClient'+''.join('["'+part+'"]' for part in [*prefix,name]),'optional':False,'readonly':True,'method':False,'source_path':generated,'evidence_refs':list(dict.fromkeys(ref for _,member in items for ref in member['evidence_refs']))})
 return out

def scoped_return(body):
 """Find root-scope declarations and return, ignoring nested function bodies."""
 ts=lex(body);stack=[];starts=[]
 for index,(token,start,end) in enumerate(ts):
  if not stack and token in ['const','let','return']:starts.append(index)
  if token in ['(','[','{']:stack.append(token)
  elif token in [')',']','}'] and stack:stack.pop()
 scope={};returned=None
 for position,index in enumerate(starts):
  end=ts[starts[position+1]][1] if position+1<len(starts) else len(body)
  if ts[index][0]=='return':returned=body[ts[index][2]:end].strip().rstrip(';')
  elif index+2<len(ts) and ts[index+2][0]=='=':
   scope[ts[index+1][0]]=body[ts[index+2][2]:end].strip().rstrip(';')
 return scope,returned

def root_pair(expression,separator):
 stack=[]
 for token,start,end in lex(expression):
  if token==separator and not stack:return expression[:start].strip(),expression[end:].strip()
  if token in ['(','[','{','<']:stack.append(token)
  elif token in [')',']','}','>'] and stack:stack.pop()
 return None

def factory_reference(path,reference):
 if '.' not in reference:return lookup(path,reference)
 namespace,name=reference.split('.',1)
 if namespace not in imports.get(path,{}):return None
 module,imported=imports[path][namespace];target=resolve_path(path,module)
 if not target:return None
 export=next((item for item in export_records.get(target,[]) if item['kind']=='namespace' and item['name']==imported),None)
 if export:target=resolve_path(target,export['module']) or target
 return lookup(target,name)

def node_members(node):
 kind=node['kind']
 if kind=='typed':return expand(node['source_path'],node['type'])
 if kind=='raw-client':return generated_members(node.get('prefix',[]))
 if kind=='object':
  result=[]
  for name,child in node['properties'].items():
   result.append({'name':name,'signature':node_type(child),'original_signature':child.get('original_type',node_type(child)),'generic_origin_bindings':child.get('generic_origin_bindings',{}),'generic_bindings':child.get('type_bindings',{}),'optional':False,'readonly':False,'method':False,'source_path':child['source_path'],'evidence_refs':child.get('evidence_refs',[]),'inferred_node':child})
  return result
 if kind=='intersection':
  # Object.assign retains target callability; later own properties override
  # earlier own properties, while call signatures are not assignment keys.
  result={};calls=[]
  for position,operand in enumerate(node['operands']):
   for member in node_members(operand):
    if member['name'] in ['$call','$construct']:
     if node.get('composition')!='object-spread' and (node.get('composition')!='object-assign' or position==0):calls.append(member)
    else:result[member['name']]=member
  return [*calls,*result.values()]
 return []

def node_type(node):
 if node['kind']=='typed':return node['type']
 if node['kind']=='raw-client':return 'RawClient'+''.join('["'+part+'"]' for part in node.get('prefix',[]))
 if node['kind']=='intersection':return ' & '.join('('+node_type(part)+')' for part in node['operands'])
 if node['kind']=='object':return '{ '+ '; '.join(name+': '+node_type(value) for name,value in node['properties'].items())+' }'
 return 'UnresolvedInferredValue'

def node_references(node):
 children=node.get('operands',[]) if node['kind']=='intersection' else list(node.get('properties',{}).values())
 return list(dict.fromkeys([*node.get('evidence_refs',[]),*[ref for child in children for ref in node_references(child)]]))

def infer_value(path,expression,scope=None,bindings=None,seen=()):
 expression=unparenthesized(expression);scope=scope or {};bindings=bindings or {}
 key=(path,expression)
 if key in seen:return {'kind':'unresolved','source_path':path,'expression':expression,'reason':'recursive value inference'}
 seen=(*seen,key)
 if expression in scope:return infer_value(path,scope[expression],scope,bindings,seen)
 if expression.startswith('Object.assign(') and expression.endswith(')'):
  return {'kind':'intersection','composition':'object-assign','source_path':path,'operands':[infer_value(path,arg,scope,bindings,seen) for arg in split_top(expression[len('Object.assign('):-1],',')],'evidence_refs':[proof(path,0,len(texts[path]),'Object.assign inferred intersection: '+expression)]}
 ts=lex(expression)
 if ts and ts[0][0]=='{' and balanced_end(ts,0)==len(ts)-1:
  properties={};spreads=[]
  for field in split_top(expression[ts[0][2]:ts[-1][1]],','):
   if not field:continue
   if field.startswith('...'):spreads.append(infer_value(path,field[3:],scope,bindings,seen));continue
   pair=root_pair(field,':')
   # Returned object methods have a parameter list before the return colon.
   method=re.match(r'^(\w+)\s*(\([^\n]*|<[\s\S]*)',field)
   if method:
    ft=lex(field);depth=0;opening=None
    for i,(token,_,_) in enumerate(ft[1:],1):
     if token in ['(','[','<']:depth+=1
     elif token in [')',']','>']:depth-=1
     elif token=='{' and depth==0:opening=i;break
    head=field[len(method.group(1)):ft[opening][1] if opening is not None else len(field)].strip()
    properties[method.group(1)]={'kind':'typed','source_path':path,'type':substitution(head,bindings),'original_type':head,'type_bindings':dict(bindings),'evidence_refs':[proof(path,0,len(texts[path]),'inferred returned method '+method.group(1))]};continue
   if pair:properties[pair[0].strip('"\'')]=infer_value(path,pair[1],scope,bindings,seen)
   else:properties[field]=infer_value(path,field,scope,bindings,seen)
  own={'kind':'object','source_path':path,'properties':properties}
  return {'kind':'intersection','composition':'object-spread','source_path':path,'operands':[*spreads,own]} if spreads else own
 # Calls use the callee's declared return or its root returned object. This is
 # source inference only: no function is imported or evaluated.
 call=re.match(r'^([\w$.]+)\(([\s\S]*)\)$',expression)
 if call:
  reference=call.group(1);arguments=split_top(call.group(2),',')
  found=factory_reference(path,reference)
  if found:
   target,declaration=found
   refs=[declaration['proof']]
   if target==generated and declaration['name']=='make':return {'kind':'raw-client','source_path':target,'prefix':[],'evidence_refs':refs}
   head=call_shape(declaration['head'])
   if head:return {'kind':'typed','source_path':target,'type':substitution(head['return_type'],bindings),'evidence_refs':refs}
   # Infer simple callback-result generic bindings from matching containers,
   # e.g. SharedEvents.make's AsyncIterable<A> connector result.
   inferred=dict(bindings);inferred_origins={};synthetic=call_shape(declaration['head']+': __inferred_return')
   if synthetic:
    for parameter,argument in zip(split_top(synthetic['parameters'],','),arguments):
     pair=root_pair(parameter,':');expected=call_shape(pair[1]) if pair else None;actual=call_shape(argument)
     if expected and actual:
      actual_node=infer_value(path,actual['return_type'],scope,bindings,seen)
      wanted=re.match(r'^(\w+)<(\w+)>$',expected['return_type']);observed=re.match(r'^(\w+)<([\s\S]*)>$',node_type(actual_node))
      if wanted and observed and wanted.group(1)==observed.group(1):
       inferred[wanted.group(2)]=observed.group(2)
       inferred_origins[wanted.group(2)]={'path':actual_node['source_path'],'expression':observed.group(2),'bindings':actual_node.get('generic_origin_bindings',{})}
   local,returned=scoped_return(declaration['body'])
   if returned is not None:
    result=infer_value(target,returned,local,inferred,seen)
    def retain_scoped_arguments(node):
     if node['kind']=='typed' and node['source_path']==target:node['generic_origin_bindings']=dict(inferred_origins)
     for child in node.get('operands',[]) if node['kind']=='intersection' else node.get('properties',{}).values():retain_scoped_arguments(child)
    retain_scoped_arguments(result)
    result['evidence_refs']=list(dict.fromkeys([*result.get('evidence_refs',[]),*refs]));return result
  # A method on a scoped inferred value is read structurally, then its outer
  # return type supplies the invocation result.
  receiver=root_pair(reference,'.')
  if receiver:
   base=infer_value(path,receiver[0],scope,bindings,seen)
   for name in receiver[1].split('.'):
    member=next((member for member in node_members(base) if member['name']==name),None)
    if member is None:break
    base=member.get('inferred_node') or {'kind':'typed','source_path':member['source_path'],'type':member['signature'],'evidence_refs':member.get('evidence_refs',[])}
   else:
    shape=call_shape(node_type(base))
    if shape:return {'kind':'typed','source_path':base['source_path'],'type':substitution(shape['return_type'],bindings),'evidence_refs':base.get('evidence_refs',[])}
 member_access=re.match(r'^(\w+)\.(\w+)$',expression)
 if member_access:
  base=infer_value(path,member_access.group(1),scope,bindings,seen)
  if base['kind']=='raw-client':return {**base,'prefix':[*base.get('prefix',[]),member_access.group(2)]}
  member=next((member for member in node_members(base) if member['name']==member_access.group(2)),None)
  if member:return member.get('inferred_node') or {'kind':'typed','source_path':member['source_path'],'type':member['signature'],'evidence_refs':member.get('evidence_refs',[])}
 return {'kind':'unresolved','source_path':path,'expression':expression,'reason':'required inferred value has no resolved declaration/return shape'}

wrapped_client_model=None
def wrapped_client_members():
 global wrapped_client_model
 if wrapped_client_model is None:
  path='packages/client/src/promise/client.ts';declaration=declarations[path]['make'];scope,returned=scoped_return(declaration['body'])
  wrapped_client_model=infer_value(path,returned,scope)
 return node_members(wrapped_client_model)

old_expand=expand
def expand(path,expr,seen=(),bindings=None,canonical=False):
 expr=substitution(expr.strip(),bindings or {})
 qualified=re.match(r'^(\w+)\.(\w+)(<([\s\S]*)>)?$',expr)
 if qualified and qualified.group(1) in imports.get(path,{}):
  namespace,target=imports[path][qualified.group(1)];resolved=resolve_path(path,namespace)
  if resolved:return expand(resolved,qualified.group(2)+(qualified.group(3) or ''),seen,bindings)
 raw=re.match(r'^RawClient((?:\["[^"\]]+"\])*)$',expr)
 if raw:return generated_members(re.findall(r'\["([^"\]]+)"\]',raw.group(1)))
 indexed=re.match(r'^(.+?)((?:\["[^"\]]+"\])+)$',expr)
 if indexed and not expr.startswith('Client['):
  keys=re.findall(r'\["([^"\]]+)"\]',indexed.group(2));current=expand(path,indexed.group(1),seen,bindings)
  for key in keys:
   found=next((m for m in current if m['name']==key),None)
   if found is None:return []
   current=expand(found.get('source_path',path),found['signature'],seen,bindings)
  return current
 if expr in ['OpenCodeClient','ReturnType<typeof OpenCode.make>']:return wrapped_client_members()
 # The public Promise client wraps raw.event with SharedEvents.make and rpc
 # with Object.assign(makeRpc(...),raw.rpc). Domain aliases inherit that result.
 match=re.match(r'^Client\["([^"\]]+)"\]$',expr)
 if match:
  domain=match.group(1)
  member=next((member for member in wrapped_client_members() if member['name']==domain),None)
  if member:return node_members(member['inferred_node']) if 'inferred_node' in member else expand(member['source_path'],member['signature'],seen,bindings)
  return []
 if expr.startswith('OpenCodeClient['):
  keys=re.findall(r'\["([^"\]]+)"\]',expr)
  return [m for k,m in client_members.items() if list(k[:-1])==keys]
 return old_expand(path,expr,seen,bindings,canonical)

# Persist a private inspectable declaration model independently of facade counts.
(ROOT/'declarations-private.json').write_text(json.dumps({'declarations':declarations,'imports':imports,'promise_generated_members':[{**m,'path':list(k)} for k,m in client_members.items()]},indent=2)+'\n')
(ROOT/'generated-methods-private.json').write_text(json.dumps({'baseline_commit':PIN,'source':source[generated],'methods':[{**member,'path':list(path)} for path,member in client_members.items()],'unresolved_headers':generated_method_issues,'policy':'Balanced parameter/annotation/owning-arrow parsing with one-property body bounds; explicit return annotations win; inference uses only the same member root request/SSE call.'},indent=2)+'\n')

def surface(module):
 tail=module['specifier'].removeprefix('@opencode/plugin')
 if tail in ['', '/promise/index'] or tail.startswith('/promise/'):return 'promise'
 if tail=='/effect' or tail.startswith('/effect/'):return 'effect'
 if tail=='/tui' or tail.startswith('/tui/'):return 'tui'
 if tail=='/host':return 'host'
 return 'auxiliary'

def eid(surf,kind,segments):return 'v2.plugin/'+surf+'/'+kind+'/'+ '/'.join(quote(str(s),safe='') for s in segments)

def unparenthesized(expression):
 expression=expression.strip()
 while expression:
  ts=lex(expression)
  if not ts or ts[0][0]!='(':break
  end=balanced_end(ts,0,'(',')')
  if end!=len(ts)-1:break
  expression=expression[ts[0][2]:ts[end][1]].strip()
 return expression

def call_shape(expression):
 """Read only the outer parameter list and its following return separator.

 Arrows in a parameter, object property, generic argument, or returned value
 never make the containing type callable. The same grammar accepts explicit
 interface call/construct signatures and generic/parenthesized function types.
 """
 expression=unparenthesized(expression)
 ts=lex(expression)
 if not ts:return None
 position=0;construct=False
 if ts[position][0]=='abstract':position+=1
 if position<len(ts) and ts[position][0]=='new':construct=True;position+=1
 if position<len(ts) and ts[position][0]=='<':
  end=balanced_end(ts,position,'<','>')
  if end is None:return None
  position=end+1
 if position>=len(ts) or ts[position][0]!='(':return None
 end=balanced_end(ts,position,'(',')')
 if end is None or end+1>=len(ts) or ts[end+1][0] not in ['=>',':']:return None
 if end+2>=len(ts):return None
 return {'kind':'constructor' if construct else 'callable',
         'parameters':expression[ts[position][2]:ts[end][1]],
         'return_type':expression[ts[end+1][2]:ts[-1][2]].strip(),
         'signature':expression}

def resolved_shape(path,expression,seen=()):
 """Resolve the containing type before classifying its outer capabilities."""
 expression=unparenthesized(expression)
 direct=call_shape(expression)
 if direct:return {**direct,'resolution':'outer call/construct grammar'}
 key=(path,expression)
 if key in seen:return {'kind':'member','effective_type':expression,'resolution':'recursive typed value'}
 seen=(*seen,key)
 intersections=split_top(expression,'&')
 if len(intersections)>1:
  shapes=[resolved_shape(path,part,seen) for part in intersections]
  calls=[shape for shape in shapes if shape['kind'] in ['callable','callable-object','constructor']]
  if calls:
   return {'kind':'callable-object' if any(shape['kind']=='member' for shape in shapes) or any(shape['kind']=='callable-object' for shape in calls) else calls[0]['kind'],
           'effective_type':expression,'call_signatures':[shape.get('signature',shape.get('effective_type')) for shape in calls],
           'resolution':'resolved intersection; call signatures and properties remain separate'}
  return {'kind':'member','effective_type':expression,'resolution':'noncallable intersection'}
 unions=split_top(expression,'|')
 if len(unions)>1:
  shapes=[resolved_shape(path,part,seen) for part in unions]
  present=[shape for part,shape in zip(unions,shapes) if part not in ['undefined','null','never']]
  callable_present=present and all(shape['kind'] in ['callable','callable-object'] for shape in present)
  return {'kind':'callable' if callable_present else 'member','effective_type':expression,
          'variants':[{'type':part,'kind':shape['kind']} for part,shape in zip(unions,shapes)],
          'resolution':'union capabilities; a callable variant does not make an object/value union callable'}
 qualified=re.match(r'^(\w+)\.(\w+)(<([\s\S]*)>)?$',expression)
 if qualified and qualified.group(1) in imports.get(path,{}):
  namespace,target=imports[path][qualified.group(1)];target_path=resolve_path(path,namespace)
  if target_path:return resolved_shape(target_path,qualified.group(2)+(qualified.group(3) or ''),seen)
 named=re.match(r'^(\w+)(?:<([\s\S]*)>)?$',expression)
 if named:
  found=lookup(path,named.group(1))
  if found:
   declaration_path,declaration=found
   if declaration['kind']=='type':
    args=split_top(named.group(2),',') if named.group(2) else []
    projection=generic_projection(path,declaration_path,declaration,expression,args,False)
    body=substitution(declaration['body'],generic(declaration['head'],args))
    shape=resolved_shape(declaration_path,body,seen)
    return {**shape,'effective_type':shape.get('effective_type',body),'type_projection':projection,'evidence_refs':[*shape.get('evidence_refs',[]),declaration['proof']]}
 # This is top-level structural membership, not a search inside child types.
 structural=expand(path,expression)
 calls=[m for m in structural if m['name']=='$call']
 constructs=[m for m in structural if m['name']=='$construct']
 if calls or constructs:
  properties=[m for m in structural if m['name'] not in ['$call','$construct']]
  return {'kind':'callable-object' if calls else 'constructable-object',
          'effective_type':expression,'call_signatures':[m['signature'] for m in calls],
          'construct_signatures':[m['signature'] for m in constructs],
          'separate_properties':[m['name'] for m in properties],
          'resolution':'explicit/inherited structural call signatures; separate properties retained'}
 return {'kind':'member','effective_type':expression,'resolution':'typed value with no outer call or construct signature'}

def inferred_shape(node):
 if node['kind']=='unresolved':return {'kind':'unresolved-member','resolution':node['reason'],'effective_type':node_type(node)}
 if node['kind']=='typed':return resolved_shape(node['source_path'],node['type'])
 structural=node_members(node)
 calls=[member['signature'] for member in structural if member['name']=='$call']
 constructs=[member['signature'] for member in structural if member['name']=='$construct']
 properties=[member['name'] for member in structural if member['name'] not in ['$call','$construct']]
 return {'kind':'callable-object' if calls else 'constructable-object' if constructs else 'member',
         'effective_type':node_type(node),'call_signatures':calls,'construct_signatures':constructs,
         'separate_properties':properties,'resolution':'source-inferred returned value; each Object.assign operand retains its declaration scope',
         'evidence_refs':node_references(node)}

def value_category(expression):
 expression=unparenthesized(expression)
 if call_shape(expression):return 'callable-return'
 variants=split_top(expression,'|')
 if len(variants)>1:
  categories=list(dict.fromkeys(value_category(part) for part in variants))
  return categories[0] if len(categories)==1 else ' | '.join(categories)
 for prefix,label in [('Effect.Effect','Effect'),('Stream.Stream','Stream'),('AsyncIterable','AsyncIterable'),('PromiseLike','PromiseLike'),('Promise','Promise')]:
  if re.match(r'^'+re.escape(prefix)+r'\s*<',expression):return label
 return 'synchronous-value'

def category(signature):
 shape=call_shape(signature)
 if shape:return value_category(shape['return_type'])
 value=value_category(signature)
 return 'typed-value' if value=='synchronous-value' else value+'-value'

def add(module,kind,segments,signature,owner=None,optional=False,refs=None,extra=None,origin_path=None,origin_expression=None,origin_bindings=None):
 surf=surface(module);identity=eid(surf,kind,[module['specifier'],*segments]);obj={'id':identity,'surface':surf,'kind':kind,'owner':owner,'literal_path':[module['specifier'],*segments],'signature_or_type_identity':signature,'optionality':'optional' if optional else 'required','export_occurrences':[module['specifier']],'evidence_refs':refs or [],'return_category':category(signature)}
 if origin_path:
  origin={'path':origin_path,'expression':origin_expression if origin_expression is not None else signature,'bindings':origin_bindings or {}}
  origins=entity_type_origins.setdefault(identity,[])
  if origin not in origins:origins.append(origin)
 if extra:obj.update(extra)
 if identity in entities:
  previous=entities[identity]
  signatures=previous.setdefault('overload_signatures',[previous['signature_or_type_identity']])
  if signature not in signatures:signatures.append(signature)
  previous['evidence_refs']=list(dict.fromkeys([*previous['evidence_refs'],*obj['evidence_refs']]))
  previous['signature_composition']='explicit overload/intersection source signatures; no last-write overwrite'
  return identity
 entities[identity]=obj
 if owner:relations.append({'kind':'parent/member','parent':owner,'member':identity,'evidence_refs':obj['evidence_refs']})
 return identity

def descend(module,path,name,segments,seen=(),owner=None):
 found=lookup(path,name)
 if not found:return None
 sp,d=found
 kind='callable' if d['kind']=='function' else 'type' if d['kind'] in ['type','interface'] else 'value'
 signature=d['head'] if kind=='callable' else d['body'] if d['kind']=='type' else d['head'] if d['kind']=='interface' else d['raw']
 inferred={
  ('promise/plugin.ts','define'):'(plugin: Plugin) => Plugin',
  ('effect/plugin.ts','define'):'<R = Scope.Scope>(plugin: Plugin<R>) => Plugin<R>',
  ('tui/plugin.ts','define'):'(plugin: Definition) => Definition',
  ('tui/solid.ts','PluginContextProvider'):'(props: { readonly value: Context; readonly children: JSX.Element }) => JSX.Element',
  ('tui/solid.ts','usePlugin'):'() => Context',
  ('promise/adapter.ts','fromPromise'):'(plugin: PromisePlugin) => EffectPlugin<Scope.Scope>',
  ('source.package.ts','missingPackageTarget'):'(specifier: string, importer: string) => string | undefined',
  ('source.ts','createPluginSources'):'(watch: (file: string) => Promise<void>) => { read: (entrypoint: string) => Promise<{ version: string; module: unknown }>; dispose: () => void }',
  ('source.ts','localSource'):'(spec: string, directory: string) => URL | undefined',
  ('source.bun.ts','prepareSource'):'(entrypoint: string, track: (file: string, directory?: boolean) => void) => Promise<{ version: string; load: () => Promise<unknown> }>',
  ('source.node.ts','prepareSource'):'(entrypoint: string, track: (file: string, directory?: boolean) => void) => Promise<{ version: string; load: () => Promise<unknown>; dispose: () => void }>',
 }
 if kind=='callable':signature=inferred.get((sp.removeprefix('packages/plugin/src/'),name),signature)
 generics=generic_declaration(d['head'])
 extra={'declaration_kind':d['kind'],'declared_symbol':name,'generic_parameters':generics['parameters'],'generic_parameter_declarations':generics['declarations']}
 if d['kind']=='type':extra['complete_declaration_signature']='type '+d['name']+d['head']+' = '+d['body']
 ident=add(module,kind,segments,signature,owner,refs=[d['proof']],extra=extra,origin_path=sp)
 if generics['parameters']:
  entity_type_origins.setdefault(ident,[]).append({'path':sp,'expression':generics['parameters'],'bindings':{}})
 if (sp,name) in seen:return ident
 seen=(*seen,(sp,name))
 ms=expand(sp,name,canonical=True)
 declaration_context={'kind':'canonical-declaration','root_entity':ident,'declaration_refs':[d['proof']],'own_parameters':[parameter['name'] for parameter in generics['declarations']]}
 entities[ident]['declaration_expansion']=declaration_context
 walk_members(module,ms,segments,ident,seen,declaration_context)
 return ident

def walk_members(module,ms,segments,parent,seen=(),declaration_context=None):
 for m in ms:
  signature=m['signature'];sp=m.get('source_path','');refs=m.get('evidence_refs',[])
  if not refs and sp:refs=[proof(sp,0,len(texts[sp]),'member '+m['name']+' with declared type '+signature)]
  shape=inferred_shape(m['inferred_node']) if 'inferred_node' in m else resolved_shape(sp,signature)
  kind=shape['kind']
  # Generic registration aliases resolve before classification. Their callback
  # parameters do not turn a containing object into a callable.
  alias=re.match(r'^(\w+)(?:<([\s\S]*)>)?$',signature)
  refs=list(dict.fromkeys([*refs,*shape.get('evidence_refs',[])]))
  effective=shape.get('signature',shape.get('effective_type',signature)) if kind in ['callable','constructor'] else signature
  member_context={'source_signature':m.get('original_signature',signature),'source_bindings':m.get('generic_bindings',{}),'projection':m.get('generic_projection'),'alias_projection_chain':m.get('alias_projection_chain',[]),'root_declaration_context':declaration_context}
  ident=add(module,kind,[*segments,m['name']],effective,parent,m['optional'],refs,{'declared_type':signature,'readonly':m['readonly'],'type_classification':shape,'member_expansion':member_context},origin_path=sp,origin_expression=m.get('original_signature',signature),origin_bindings=m.get('generic_origin_bindings'))
  children=node_members(m['inferred_node']) if 'inferred_node' in m else m.get('nested_members') or expand(sp,signature) if sp else []
  if kind=='unresolved-member':
   residuals.append({'id':'required-inference-'+hashlib.sha256(ident.encode()).hexdigest()[:16],'requirement':'PS03','entity':ident,'unknown':shape['resolution'],'owner':'coordinator','acceptance_impact':'blocks required wrapped-client declaration closure; not a foreign-value boundary'})
  if kind in ['callable-object','constructable-object']:
   if not any(child['name']=='$call' for child in children):
    children=[*children,*[{'name':'$call','signature':call,'optional':False,'readonly':False,'method':True,'source_path':sp,'evidence_refs':refs} for call in shape.get('call_signatures',[])]]
   if not any(child['name']=='$construct' for child in children):
    children=[*children,*[{'name':'$construct','signature':call,'optional':False,'readonly':False,'method':True,'source_path':sp,'evidence_refs':refs} for call in shape.get('construct_signatures',[])]]
  key=(sp,signature)
  if key not in seen and children:walk_members(module,children,[*segments,m['name']],ident,(*seen,key),declaration_context)
  if alias and alias.group(1) in ['Hooks','ModelHooks','Transform'] and sp:
   args=split_top(alias.group(2),',') if alias.group(2) else []
   if args:
    model=expand(sp,args[0])
    for hook in model:
     hookkind='hook' if alias.group(1)!='Transform' else 'editor-member'
     failures=expand(sp,args[1]) if len(args)>1 else []
     failure=next((f['signature'] for f in failures if f['name']==hook['name']),'never')
     hookinput=expand(hook.get('source_path',sp),hook['signature'])
     hasmodel=any(f['name']=='model' for f in hookinput)
     h=add(module,hookkind,[*segments,m['name'],hook['name']],hook['signature'],ident,hook['optional'],hook.get('evidence_refs',refs),{'hook_data':{'registration_generic':signature,'input_type':hook['signature'],'callback_return':'Promise<void> | void' if surface(module)=='promise' else 'Effect.Effect<void, Failures[Name]>' if alias.group(1)!='Transform' else 'void','model_options':('optional ModelHookOptions { providerID?: string }' if hasmodel else 'never') if alias.group(1)=='ModelHooks' else None,'bound_hook_name':hook['name'],'bound_callback_signature':'(input: '+hook['signature']+') => '+('Promise<void> | void' if surface(module)=='promise' else 'void' if alias.group(1)=='Transform' else 'Effect.Effect<void, '+failure+'>'),'bound_failure':failure if surface(module)=='effect' else None}},origin_path=hook.get('source_path',sp))
     sub=expand(hook.get('source_path',sp),hook['signature'])
     if sub:walk_members(module,sub,[*segments,m['name'],hook['name']],h,seen,declaration_context)

# Export closure records retain public facade identity. Schema namespace/type
# exports are deliberately bounded foreign value identities, not plugin domains.
def exports(path,seen=()):
 if path in seen:return []
 out=[];explicit=[]
 for e in export_records.get(path,[]):
  if e['kind']=='star':
   rp=resolve_path(path,e['module'])
   if rp:out.extend(exports(rp,(*seen,path)))
   else:out.append({**e,'name':'*','unresolved':True})
  else:explicit.append(e)
 # Explicit names take precedence over star collisions; duplicate declarations
 # of type/value share one public export name but retain their own proof records.
 return list({e['name']:e for e in [*out,*explicit]}.values())

module_output=[]
for module in mods['modules']:
 path=module['path'];exports_here=exports(path);ids=[];dispositions=[]
 for e in exports_here:
  refs=[proof(path,e['start'],e['end'],'public export '+str(e['name']))] if path in texts else []
  rp=resolve_path(path,e['module']) if e.get('module') else path
  name=e.get('target_name',e['name'])
  foreign=e.get('module','').startswith('@') and not e.get('module','').startswith('@opencode/plugin')
  if e['kind']=='namespace':
   ident=add(module,'namespace',[e['name']],e['module'],refs=refs);ids.append(ident)
   if rp and rp.startswith('packages/plugin/'):
    for sub in exports(rp):
     if sub['kind'] in ['local','named']:
      child_path=resolve_path(rp,sub['module']) if sub.get('module') else rp
      child=descend(module,child_path or rp,sub['target_name'],[e['name'],sub['name']],owner=ident)
      if child:ids.append(child)
   elif rp:
    boundary='boundary-'+hashlib.sha256((module['specifier']+'/'+e['name']).encode()).hexdigest()[:16]
    boundaries[boundary]={'id':boundary,'exact_value_or_export':ident,'classification':'schema namespace reexport','dependency_identity':e['module'],'version':json.loads((ROOT/'pinned/packages/schema/package.json.txt').read_text())['version'],'expansion_policy':'retain namespace export identity; schema exports are foreign typed values, not plugin domain methods','residual':None,'owner':'coordinator','evidence_refs':refs}
   dispositions.append({'name':e['name'],'disposition':'namespace facade; local plugin closure expanded or foreign namespace bounded','entity':ident});continue
  if foreign:
   declaration=lookup(rp,name) if rp else None
   extra={}
   if declaration:
    declaration_path,original=declaration;generics=generic_declaration(original['head'])
    extra={'generic_parameters':generics['parameters'],'generic_parameter_declarations':generics['declarations'],'declaration_kind':original['kind'],'canonical_declaration_refs':[original['proof']]}
    if original['kind']=='type':extra['complete_declaration_signature']='type '+original['name']+original['head']+' = '+original['body']
   ident=add(module,'schema-reexport' if e['module'].startswith('@opencode/schema') else 'type-reexport',[e['name']],e['module']+'#'+name,refs=refs,extra=extra);ids.append(ident)
   if declaration and generics['parameters']:entity_type_origins.setdefault(ident,[]).append({'path':declaration_path,'expression':generics['parameters'],'bindings':{}})
   bid='boundary-'+hashlib.sha256(ident.encode()).hexdigest()[:16]
   package='/'.join(e['module'].split('/')[:2]);manifest='packages/'+package.split('/')[-1]+'/package.json'
   version=json.loads((ROOT/('pinned/'+manifest+'.txt')).read_text())['version'] if manifest in source else 'declared dependency range; see package identity'
   boundaries[bid]={'id':bid,'exact_value_or_export':ident,'classification':'foreign explicit reexport','dependency_identity':package,'version':version,'expansion_policy':'preserve export occurrence and declared foreign symbol identity; do not invent plugin domains from schema value/type members','residual':None,'owner':'coordinator','evidence_refs':refs}
   dispositions.append({'name':e['name'],'disposition':'foreign identity boundary','entity':ident});continue
  target=rp or path
  ident=descend(module,target,name,[e['name']])
  if ident:
   ids.append(ident);dispositions.append({'name':e['name'],'disposition':'declaration/member closure','entity':ident})
  else:
   ident=add(module,'unresolved-export',[e['name']],(e.get('module') or target)+'#'+name,refs=refs);ids.append(ident)
   residuals.append({'id':'residual-'+str(len(residuals)+1),'requirement':'PS02/PS03','entity':ident,'unknown':'public export declaration closure unresolved','owner':'coordinator','acceptance_impact':'blocks exact closure acceptance'})
   dispositions.append({'name':e['name'],'disposition':'unresolved (acceptance blocker)','entity':ident})
 module_output.append({**module,'exported_identities':ids,'disposition':dispositions,'evidence_refs':[proof(path,0,len(texts[path]),'module export closure')]})

# Record dependencies/peer boundaries separately from plugin context expansion.
manifest=json.loads((ROOT/'pinned/packages/plugin/package.json.txt').read_text());workspace=json.loads((ROOT/'pinned/package.json.txt').read_text());catalog=workspace.get('workspaces',{}).get('catalog',{}) if isinstance(workspace.get('workspaces'),dict) else {}
for package,version in {**manifest['dependencies'],**manifest['peerDependencies']}.items():
 bid='dependency-'+quote(package,safe='')
 boundaries[bid]={'id':bid,'exact_value_or_export':package,'classification':'workspace dependency' if version=='workspace:*' else 'external peer' if package in manifest['peerDependencies'] else 'external dependency','dependency_identity':package,'version':version,'catalog_resolution':catalog.get(package) if version=='catalog:' else None,'expansion_policy':'client-derived plugin members expanded; schema/AI payload identities retain declared boundary; renderer/theme/JSX/Store are foreign typed values, no recursive plugin-domain expansion','residual':None,'owner':'coordinator','evidence_refs':[proof('packages/plugin/package.json',0,source['packages/plugin/package.json']['bytes'],'declared dependency '+package),proof('package.json',0,source['package.json']['bytes'],'pinned workspace catalog applicability')]}
# A foreign occurrence is resolved in its original declaring scope, never from
# a global spelling table or the facade that reexports the declaration.
lock_text=(ROOT/'pinned/bun.lock.txt').read_text();lock_tokens=lex(lock_text)
trailing_commas={start for position,(token,start,end) in enumerate(lock_tokens[:-1]) if token==',' and lock_tokens[position+1][0] in ['}',']']}
lock=json.loads(''.join(character for position,character in enumerate(lock_text) if position not in trailing_commas))
manifest_cache={path:json.loads((ROOT/record['capture']).read_text()) for path,record in source.items() if path.endswith('package.json')}

def package_parts(module):
 parts=module.split('/');length=2 if module.startswith('@') else 1
 return '/'.join(parts[:length]),'/'.join(parts[length:]) or '.'

def package_identity(module,declaring_path):
 package,subpath=package_parts(module)
 consumer_manifest='/'.join(declaring_path.split('/')[:2])+'/package.json'
 consumer=manifest_cache.get(consumer_manifest,{})
 section=next((section for section in ['peerDependencies','dependencies','devDependencies','optionalDependencies'] if package in consumer.get(section,{})),None)
 declared=consumer.get(section,{}).get(package) if section else None
 workspace_manifest=next((path for path,value in manifest_cache.items() if value.get('name')==package),None)
 workspace_version=manifest_cache[workspace_manifest].get('version') if workspace_manifest else None
 locked=lock.get('packages',{}).get(package)
 locator=locked[0] if isinstance(locked,list) and locked else None
 locked_version=locator[len(package)+1:] if locator and locator.startswith(package+'@') else None
 refs=[]
 if consumer_manifest in source:refs.append(proof(consumer_manifest,0,source[consumer_manifest]['bytes'],'consumer declaration '+package+' in '+str(section)))
 if declared=='catalog:':refs.append(proof('package.json',0,source['package.json']['bytes'],'workspace catalog resolution '+package))
 if workspace_manifest:refs.append(proof(workspace_manifest,0,source[workspace_manifest]['bytes'],'pinned workspace identity '+package))
 if locator:
  offset=lock_text.find('"'+package+'": [')
  refs.append(proof('bun.lock',max(offset,0),lock_text.find('\n',offset) if offset>=0 else len(lock_text),'pinned lock locator '+locator))
 return {'dependency_identity':package,'module_subpath':subpath,'import_module':module,
         'consumer_declared_range':declared,'consumer_dependency_section':section,
         'resolved_catalog_range':catalog.get(package) if declared=='catalog:' else None,
         'pinned_workspace_resolution':workspace_version if workspace_version else catalog.get(package),
         'pinned_lock_resolution':{'locator':locator,'version':workspace_version if locked_version and locked_version.startswith('workspace:') else locked_version},
         'identity_evidence_refs':refs,
         'identity_unresolved':None if declared is not None and locator is not None else 'consumer dependency range or pinned lock locator unavailable'}

def imported_foreign(path,name,seen=()):
 key=(path,name)
 if key in seen:return None
 seen=(*seen,key)
 if name in imports.get(path,{}):
  module,target=imports[path][name]
  code=texts[path]
  match=next((match for match in re.finditer(r'import\s+(?:type\s+)?\{([\s\S]*?)\}\s+from\s+["\']([^"\']+)["\']',code) if match.group(2)==module and re.search(r'\b'+re.escape(name)+r'\b',match.group(1))),None)
  refs=[proof(path,match.start(),match.end(),'declaring-scope import '+name+' from '+module)] if match else [proof(path,0,len(code),'declaring-scope import '+name)]
  if not module.startswith('.'):
   return {'module':module,'exported_name':target,'evidence_refs':refs,'declaring_path':path}
  resolved=resolve_path(path,module)
  if resolved:
   found=imported_foreign(resolved,target,seen)
   if found:return {**found,'evidence_refs':[*refs,*found['evidence_refs']]}
 for item in export_records.get(path,[]):
  if item['kind']=='named' and item['name']==name:
   module=item.get('module');refs=[proof(path,item['start'],item['end'],'declaring-scope reexport '+name)]
   if module and not module.startswith('.'):return {'module':module,'exported_name':item['target_name'],'evidence_refs':refs,'declaring_path':path}
   resolved=resolve_path(path,module) if module else path
   if resolved:
    found=imported_foreign(resolved,item['target_name'],seen)
    if found:return {**found,'evidence_refs':[*refs,*found['evidence_refs']]}
 for item in export_records.get(path,[]):
  if item['kind']=='star':
   resolved=resolve_path(path,item['module'])
   if resolved:
    found=imported_foreign(resolved,name,seen)
    if found:return found
 return None

def foreign_occurrences(path,expression,bindings=None,seen=()):
 bindings=bindings or {};key=(path,expression)
 if key in seen:return []
 seen=(*seen,key);result=[];ts=lex(expression)
 for position,(token,start,end) in enumerate(ts):
  if not re.match(r'^[A-Za-z_$][\w$]*$',token) or position and ts[position-1][0]=='.':continue
  if position+1<len(ts) and ts[position+1][0]==':':continue
  if token in bindings:
   origin=bindings[token]
   if not (origin['path']==path and origin['expression']==token):result.extend(foreign_occurrences(origin['path'],origin['expression'],origin.get('bindings'),seen))
   continue
  suffix=[];last=position
  while last+2<len(ts) and ts[last+1][0]=='.' and re.match(r'^[A-Za-z_$][\w$]*$',ts[last+2][0]):suffix.append(ts[last+2][0]);last+=2
  foreign=imported_foreign(path,token)
  if foreign:
   exported_path=suffix if foreign['exported_name']=='*' else [foreign['exported_name'],*suffix]
   result.append({**foreign,'literal_type':expression[start:ts[last][2]],'exported_type':'.'.join(exported_path) if exported_path else '*','type_arguments_scope':'original declaration; generic arguments are resolved independently in their own scoped bindings','occurrence_offset':start})
   continue
  # Relative/local type aliases are expanded with scoped generic arguments;
  # foreign payload declarations themselves remain at their explicit boundary.
  found=lookup(path,token)
  if not found or found[1]['kind']!='type':continue
  target,declaration=found;args=[]
  if last+1<len(ts) and ts[last+1][0]=='<':
   close=balanced_end(ts,last+1,'<','>')
   if close is not None:args=split_top(expression[ts[last+1][2]:ts[close][1]],',')
  values=generic(declaration['head'],args)
  scoped={parameter:{'path':path if index<len(args) else target,'expression':args[index] if index<len(args) else value,'bindings':bindings if index<len(args) else {}} for index,(parameter,value) in enumerate(values.items())}
  result.extend(foreign_occurrences(target,declaration['body'],scoped,seen))
 return result

foreign_private=[]
for entity in entities.values():
 for origin in entity_type_origins.get(entity['id'],[]):
  for occurrence in foreign_occurrences(origin['path'],origin['expression'],origin['bindings']):
   identity=package_identity(occurrence['module'],occurrence['declaring_path'])
   key=[entity['id'],origin['path'],occurrence['declaring_path'],occurrence['literal_type'],occurrence['exported_type'],occurrence['occurrence_offset']]
   bid='foreign-occurrence-'+hashlib.sha256(json.dumps(key).encode()).hexdigest()[:20]
   refs=list(dict.fromkeys([*occurrence['evidence_refs'],*identity['identity_evidence_refs'],*entity['evidence_refs']]))
   boundaries[bid]={'id':bid,'exact_value_or_export':entity['id'],'classification':'scoped foreign type occurrence','foreign_type':occurrence['exported_type'],**identity,'exported_type':occurrence['exported_type'],'literal_type':occurrence['literal_type'],'declaring_scope_refs':occurrence['evidence_refs'],'expansion_policy':'preserve exact imported package/subpath/exported type identity and generic arguments; foreign value members are not invented plugin domains; required client-derived members remain independently expanded','residual':identity['identity_unresolved'],'owner':'coordinator','evidence_refs':refs}
   relations.append({'kind':'foreign-type-boundary','entity':entity['id'],'boundary':bid,'evidence_refs':refs})
   foreign_private.append({'boundary':bid,'entity':entity['id'],'entity_origin':origin,'occurrence':occurrence})
   if identity['identity_unresolved']:residuals.append({'id':'required-'+bid,'requirement':'PS03/PS05','entity':entity['id'],'unknown':identity['identity_unresolved'],'owner':'coordinator','acceptance_impact':'required foreign identity unresolved; not a settled foreign boundary'})
for boundary in boundaries.values():
 if boundary['classification'] not in ['foreign explicit reexport','schema namespace reexport']:continue
 entity=entities.get(boundary['exact_value_or_export'])
 if not entity:continue
 public_module=next(module for module in module_output if module['specifier']==entity['export_occurrences'][0])
 signature=entity['signature_or_type_identity'];module,symbol=signature.split('#',1) if '#' in signature else (signature,entity['literal_path'][-1])
 boundary.update(package_identity(module,public_module['path']));boundary['exported_type']=symbol
 boundary['evidence_refs']=list(dict.fromkeys([*boundary['evidence_refs'],*boundary['identity_evidence_refs']]))
 boundary.pop('version',None)
(ROOT/'foreign-origins-private.json').write_text(json.dumps({'entity_type_origins':entity_type_origins,'occurrences':foreign_private,'policy':'Origin paths are private; candidate boundary records retain opaque declaring-scope proof references.'},indent=2)+'\n')
grouped={}
for entity in entities.values():
 if not entity.get('declared_symbol') or not entity['evidence_refs']:continue
 key=(entity['surface'],entity['declared_symbol'],entity['signature_or_type_identity'],tuple(entity['evidence_refs']))
 grouped.setdefault(key,[]).append(entity['id'])
logicalgroups=[]
for key,ids in grouped.items():
 if len(ids)<2:continue
 groupid='logical-'+hashlib.sha256(json.dumps(key).encode()).hexdigest()[:20]
 logicalgroups.append({'id':groupid,'members':ids,'proof':'identical pinned declaration identity, signature and evidence; facade identities remain separate','evidence_refs':list(key[-1])})
 relations.append({'kind':'logical-grouping','group':groupid,'members':ids,'evidence_refs':list(key[-1])})
for module in module_output:
 for identity in module['exported_identities']:
  relations.append({'kind':'reexport-or-public-occurrence','module':module['specifier'],'entity':identity,'evidence_refs':module['evidence_refs']})
def inference_unknowns(node,path=()):
 if node['kind']=='unresolved':return [{'path':list(path),'expression':node['expression'],'reason':node['reason']}]
 if node['kind']=='object':return [item for name,child in node['properties'].items() for item in inference_unknowns(child,(*path,name))]
 if node['kind']=='intersection':return [item for position,child in enumerate(node['operands']) for item in inference_unknowns(child,(*path,'operand:'+str(position)))]
 return []
wrapped_unknowns=inference_unknowns(wrapped_client_model)
for issue in generated_method_issues:
 residuals.append({'id':'required-generated-header-'+hashlib.sha256(json.dumps(issue,sort_keys=True).encode()).hexdigest()[:16],'requirement':'PS03','entity':None,'unknown':issue,'owner':'coordinator','acceptance_impact':'blocks generated method signature closure; no cross-member inference fallback'})
for unknown in wrapped_unknowns:
 residuals.append({'id':'required-wrapped-return-'+hashlib.sha256(json.dumps(unknown,sort_keys=True).encode()).hexdigest()[:16],'requirement':'PS03','entity':None,'unknown':unknown,'owner':'coordinator','acceptance_impact':'blocks complete inferred client return; not a legitimate foreign boundary'})
for keys,member in client_members.items():
 if member['return_inference'].startswith('unresolved'):
  residuals.append({'id':'required-generated-return-'+hashlib.sha256(json.dumps(keys).encode()).hexdigest()[:16],'requirement':'PS03','entity':None,'unknown':{'path':list(keys),'reason':member['return_inference']},'owner':'coordinator','acceptance_impact':'blocks generated client signature closure; source unknown is not a parser fallback'})
counts={'modules':len(module_output),'export_occurrences':sum(len(m['exported_identities']) for m in module_output),'entities':len(entities),'facade_by_surface_kind':dict(sorted(Counter(e['surface']+'/'+e['kind'] for e in entities.values()).items())),'callables':sum(e['kind']=='callable' for e in entities.values()),'logical_groups':len(logicalgroups),'boundaries':len(boundaries),'residuals':len(residuals)}
header={'schema_version':'1.0','contract_version':'1.0','task':'M0.53.r01','baseline_commit':PIN,'package_name':manifest['name'],'package_version':manifest['version'],'evidence_kind':'K','scope':'source-derived export/member/signature draft; no runtime success/order/effect qualification','modules':module_output,'entities':list(entities.values()),'generic_projection_records':list(generic_projections.values()),'relationships':relations,'logical_groups':logicalgroups,'boundaries':list(boundaries.values()),'counts':counts,'residuals':residuals,'scope_exclusions':['r02success','r03errors/order','r04effects/unchangedplugins','r05reconciliation'],'qualification':'Draft requires independent oracle comparison and final review. No equivalence grouping asserted solely from spelling/signature similarity.'}
(ROOT/'inventory-draft.json').write_text(json.dumps(header,indent=2)+'\n')
(ROOT/'generic-projections-private.json').write_text(json.dumps({'origins':generic_projection_origins,'records':list(generic_projections.values())},indent=2)+'\n')
(ROOT/'proofs-private.json').write_text(json.dumps({'evidence_kind':'K','proofs':list(proofs.values())},indent=2)+'\n')
(ROOT/'wrapped-client-inference-private.json').write_text(json.dumps({'baseline_commit':PIN,'evidence_kind':'K','factory':'packages/client/src/promise/client.ts#make','inferred_return':wrapped_client_model,'required_unknowns':wrapped_unknowns,'indexed_members':[{'name':member['name'],'type':member['signature'],'classification':inferred_shape(member['inferred_node']) if 'inferred_node' in member else resolved_shape(member['source_path'],member['signature'])} for member in wrapped_client_members()],'policy':'Source-only inferred return closure; unresolved inferred nodes are required PS03 blockers, never foreign-value boundaries.'},indent=2)+'\n')
print(json.dumps(counts))
