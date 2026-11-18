"""Bounded pinned-source method audit, not an independent oracle/runtime test.
Exact command and input hashes are saved before execution. Failures retain the
method identity, source span/header and any completed comparisons.
"""
from pathlib import Path
import hashlib,json,re,sys
ROOT=Path('specs/evidence/rust-m0r1-plugin-surface/extraction')
COMMAND='python3 specs/evidence/rust-m0r1-plugin-surface/extraction/generated-method-source-gate.py'
MANIFEST=ROOT/'generated-method-gate-inputs.json'
RESULT=ROOT/'generated-method-source-check.json'
context={'entity':None,'declaration':None,'source':'packages/client/src/promise/generated/client.ts','raw_header':None,'member_span':None,'parameter_index':None,'segment':None}
checks=[]
def require(condition,message):
    if not condition:raise AssertionError(message)
def lex(code):
    pattern=r'\s+|/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|[A-Za-z_$][\w$]*|=>|\.\.\.|[^\s]'
    return [(m.group(),m.start(),m.end()) for m in re.finditer(pattern,code) if not m.group().isspace() and not m.group().startswith(('/*','//'))]
def balanced(ts,start,left,right):
    depth=0
    for position in range(start,len(ts)):
        if ts[position][0]==left:depth+=1
        if ts[position][0]==right:
            depth-=1
            if depth==0:return position
    raise AssertionError('Unclosed pinned-source delimiter')
def boundary(ts,start):
    stack=[]
    for position in range(start,len(ts)):
        value=ts[position][0]
        if not stack and value in [',','}']:return position
        if value in ['(','[','{','<']:stack.append(value)
        elif value in [')',']','}','>'] and stack:stack.pop()
    raise AssertionError('Source member boundary unavailable')
def return_of(signature):
    ts=lex(signature);position=0
    if ts[position][0]=='<':position=balanced(ts,position,'<','>')+1
    require(ts[position][0]=='(','Candidate method has no outer parameter list')
    close=balanced(ts,position,'(',')')
    require(ts[close+1][0] in [':','=>'],'Candidate method outer return separator missing')
    return signature[ts[close+1][2]:].strip()
try:
    require(MANIFEST.exists(),'Pre-run manifest is missing')
    manifest_bytes=MANIFEST.read_bytes();manifest=json.loads(manifest_bytes)
    require(manifest['command']==COMMAND,'Saved command mismatch')
    for entry in manifest['inputs']:
        context['source']=entry['path']
        require(hashlib.sha256(Path(entry['path']).read_bytes()).hexdigest()==entry['sha256'],'Saved input hash mismatch')
    candidate=json.loads((ROOT/'inventory-draft.json').read_text())
    extracted=json.loads((ROOT/'generated-methods-private.json').read_text())
    wrapper=json.loads((ROOT/'wrapped-client-inference-private.json').read_text())
    prior_generics=json.loads((ROOT/'generic-member-source-check.json').read_text())
    sources={source['path']:source for source in json.loads((ROOT/'source-index.json').read_text())['sources']}
    path='packages/client/src/promise/generated/client.ts';code=(ROOT/sources[path]['capture']).read_text();ts=lex(code)
    roots=list(re.finditer(r'^  return \{',code,re.M))
    require(len(roots)==1,'Generated public return object is not uniquely located')
    opening=next(position for position,token in enumerate(ts) if token[1]==roots[0].end()-1)
    actual={}
    def object_members(position,prefix):
        cursor=position+1
        while ts[cursor][0]!='}':
            if ts[cursor][0]==',':cursor+=1;continue
            name=ts[cursor][0].strip('"\'');start=cursor
            context.update({'entity':None,'declaration':'.'.join([*prefix,name]),'source':path,'raw_header':None,'member_span':None,'parameter_index':None,'segment':None})
            require(ts[cursor+1][0]==':','Unsupported generated public property syntax')
            value=cursor+2
            if ts[value][0]=='{':cursor=object_members(value,[*prefix,name])+1;continue
            if ts[value][0]=='async':value+=1
            generic_start=value
            if ts[value][0]=='<':value=balanced(ts,value,'<','>')+1
            require(ts[value][0]=='(','Generated public value is not a parsed method/group')
            close=balanced(ts,value,'(',')');end=boundary(ts,generic_start);after=close+1;annotation=None;arrow=None
            if ts[after][0]=='=>':arrow=after
            elif ts[after][0]==':':
                levels=[]
                for at in range(after+1,end):
                    token=ts[at][0]
                    if token=='=>' and not levels:arrow=at;annotation=code[ts[after][2]:ts[at][1]].strip();break
                    if token in ['(','[','{','<']:levels.append(token)
                    elif token in [')',']','}','>'] and levels:levels.pop()
            require(arrow is not None and arrow+1<end,'Owning arrow missing before same-member boundary')
            parameters=code[ts[value][2]:ts[close][1]];generic=code[ts[generic_start][1]:ts[value][1]].strip();body_start=arrow+1
            returned=annotation;body=code[ts[body_start][1]:ts[end][1]].strip()
            if returned is None:
                helper=ts[body_start][0]
                require(helper in ['request','sse'] and ts[body_start+1][0]=='<','Unannotated generated method lacks same-member root helper inference')
                type_end=balanced(ts,body_start+1,'<','>')
                require(type_end<end,'Helper type argument escaped owning member')
                output=code[ts[body_start+1][2]:ts[type_end][1]].strip()
                unwrap=re.search(r'\.then\(\s*\(\s*(\w+)\s*\)\s*=>\s*\1\.data\s*\)',body)
                if unwrap and output.startswith('{ readonly data: ') and output.endswith(' }'):output=output[len('{ readonly data: '):-2]
                returned=('AsyncIterable' if helper=='sse' else 'Promise')+'<'+output+'>'
            signature=generic+'('+parameters+') => '+returned
            namepath=tuple([*prefix,name]);header=code[ts[start][1]:ts[arrow][2]]
            context.update({'raw_header':header,'member_span':[ts[start][1],ts[end][1]],'segment':body})
            actual[namepath]={'path':list(namepath),'signature':signature,'annotation':annotation,'return_type':returned,'header':header,'member_span':[ts[start][1],ts[end][1]],'body_span':[ts[body_start][1],ts[end][1]],'owning_arrow_offset':ts[arrow][1]}
            cursor=end
        return cursor
    object_members(opening,[])
    parsed={tuple(member['path']):member for member in extracted['methods']}
    require(not extracted['unresolved_headers'],'Required generated headers remain unresolved')
    require(set(actual)==set(parsed),'Generated method source/candidate path closure differs')
    for namepath,expected in actual.items():
        observed=parsed[namepath];context.update({'entity':None,'declaration':'.'.join(namepath),'source':path,'raw_header':expected['header'],'member_span':expected['member_span'],'segment':None})
        require(observed['signature']==expected['signature'],'Generated method parameter/return signature differs from bounded source')
        require(observed['declared_return_annotation']==expected['annotation'],'Explicit return annotation was lost or invented')
        require(observed['member_span']==expected['member_span'] and observed['body_span']==expected['body_span'] and observed['owning_arrow_offset']==expected['owning_arrow_offset'],'Generated method arrow/body crossed its own source boundary')
        require(expected['member_span'][0]<expected['owning_arrow_offset']<expected['body_span'][0]<expected['member_span'][1],'Invalid owning-arrow/member bounds')
    entities={tuple(entity['literal_path']):entity for entity in candidate['entities']}
    clients=[entity for entity in candidate['entities'] if entity['surface']=='tui' and entity['literal_path'][-1]=='client' and entity.get('declared_type')=='OpenCodeClient']
    require(len(clients)==4,'TUI client facade closure changed')
    overrides={}
    for operand in wrapper['inferred_return'].get('operands',[]):
        if operand['kind']=='object':overrides.update(operand['properties'])
    def carries_raw(node,prefix):
        if node['kind']=='raw-client':return node.get('prefix',[])==prefix
        return any(carries_raw(operand,prefix) for operand in node.get('operands',[]))
    facade_count=0;annotated_count=0;annotated_source=[member for member in actual.values() if member['annotation'] is not None]
    for client in clients:
        for namepath,expected in actual.items():
            prefix=client['literal_path'];override=overrides.get(namepath[0]);preserved=override is None or carries_raw(override,[namepath[0]])
            entity=entities.get(tuple([*prefix,*namepath]));context.update({'entity':entity['id'] if entity else None,'declaration':'.'.join(namepath),'source':path,'raw_header':expected['header'],'member_span':expected['member_span'],'segment':None})
            require(entity is not None and entity['kind']=='callable','Generated method missing from TUI client facade')
            if preserved:require(entity['signature_or_type_identity']==expected['signature'],'Preserved TUI client method signature differs from source')
            elif expected['annotation'] is not None:
                require(return_of(entity['signature_or_type_identity'])==expected['annotation'],'Wrapped annotated stream return lost its connector binding')
            if expected['annotation'] is not None:annotated_count+=1
            facade_count+=1
            checks.append({'entity':entity['id'],'generated_path':list(namepath),'annotated_return':expected['annotation'],'wrapper_disposition':'raw preserved' if preserved else 'source wrapper override','evidence_refs':entity['evidence_refs']})
    require(('session','log') in actual and actual[('session','log')]['annotation']=='AsyncIterable<SessionLogOutput>','Pinned annotated session.log source case missing')
    for specifier in ['@opencode/plugin','@opencode/plugin/effect']:
        require((specifier,'Plugin','Context','session','log') not in entities,'Server SessionDomain Pick restriction was widened')
    for surface in ['promise','effect']:
        require(('@opencode/plugin/'+surface+'/session','SessionDomain','log') not in entities,'Exported server SessionDomain unexpectedly includes log')
        source=(ROOT/sources['packages/plugin/src/'+surface+'/session.ts']['capture']).read_text()
        require('export type SessionDomain = Pick<' in source and '| "log"' not in source,'Pinned server SessionDomain restriction witness changed')
    template_ids={template['id'] for template in candidate['generic_declaration_templates']}
    require(prior_generics['generic_declarations_checked']==22 and prior_generics['generic_aliases_checked']==13,'Prior generic positive evidence missing')
    for previous in prior_generics['checks']:require(previous['template'] in template_ids,'Prior generic declaration template disappeared')
    counts=candidate['counts'];require((counts['modules'],counts['direct_export_occurrences'],counts['expanded_export_occurrences'])==(63,329,355),'Module/export counters changed')
    require(all(residual['requirement']=='PS06' for residual in candidate['residuals']),'Required extraction residual remains')
    result={'task':'M0.53.r01','attempt':9,'outcome':'passed','evidence_kind':'K','command':COMMAND,'input_manifest':'generated-method-gate-inputs.json','input_manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),'generated_source_methods_checked':len(actual),'annotated_source_methods':annotated_source,'tui_client_facades':len(clients),'client_method_occurrences_checked':facade_count,'annotated_method_occurrences_checked':annotated_count,'checks':checks,'server_SessionDomain_restrictions_retained':True,'prior_generic_declarations_retained':22,'prior_generic_aliases_retained':13,'runtime_executed':False,'qualification':'Own affected source audit only; not an independent oracle or runtime/application execution.'}
    RESULT.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ['outcome','generated_source_methods_checked','client_method_occurrences_checked','annotated_method_occurrences_checked']}))
except Exception as error:
    result={'task':'M0.53.r01','attempt':9,'outcome':'failed','evidence_kind':'K','command':COMMAND,'error_type':type(error).__name__,'error':str(error),'failure_context':context,'completed_checks':checks,'runtime_executed':False}
    RESULT.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'outcome':'failed','artifact':str(RESULT),'error':str(error),'failure_context':context}))
    sys.exit(1)
