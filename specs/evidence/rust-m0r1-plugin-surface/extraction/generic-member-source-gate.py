"""Reproducible source-artifact qualification gate; not application/runtime tests.
Inputs and this exact command/script must be hashed in the manifest before run.
Every failure writes declaration/parameter context before returning nonzero.
"""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT=Path('specs/evidence/rust-m0r1-plugin-surface/extraction')
COMMAND='python3 specs/evidence/rust-m0r1-plugin-surface/extraction/generic-member-source-gate.py'
MANIFEST=ROOT/'generic-member-gate-inputs.json'
RESULT=ROOT/'generic-member-source-check.json'
context={'entity':None,'declaration':None,'source':None,'raw_header':None,'parameter_index':None,'segment':None}
checks=[]

def require(condition,message):
    if not condition:raise AssertionError(message)

def tokens(code):
    pattern=r'\s+|/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|[A-Za-z_$][\w$]*|=>|[^\s]'
    return [(m.group(),m.start(),m.end()) for m in re.finditer(pattern,code) if not m.group().isspace() and not m.group().startswith(('/*','//'))]

def header_from_source(code,start):
    depth=0
    for token,a,b in tokens(code[start:]):
        if token=='<':depth+=1
        if token=='>':
            depth-=1
            if depth==0:return code[start:start+b]
    raise AssertionError('Pinned generic header is unclosed')

def split_at_root(code,separator):
    stack=[];start=0;parts=[]
    for token,a,b in tokens(code):
        if token==separator and not stack:parts.append(code[start:a].strip());start=b;continue
        if token in ['(','[','{','<']:stack.append(token)
        elif token in [')',']','}','>'] and stack:stack.pop()
    parts.append(code[start:].strip())
    return parts

def parameters_from_source(header):
    segments=split_at_root(header[1:-1],',')
    trailing=len(segments)>1 and not tokens(segments[-1])
    if trailing:segments=segments[:-1]
    parsed=[]
    for index,segment in enumerate(segments):
        context.update({'parameter_index':index,'segment':segment})
        ts=tokens(segment);position=0;modifiers=[]
        require(bool(ts),'Unexplained empty interior generic parameter')
        while position<len(ts) and ts[position][0] in ['const','in','out']:
            modifiers.append(ts[position][0]);position+=1
        require(position<len(ts) and re.fullmatch(r'[A-Za-z_$][\w$]*',ts[position][0]) is not None,'Unparseable nonempty generic parameter')
        require(len(set(modifiers))==len(modifiers),'Duplicate generic modifier')
        name=ts[position];parts=split_at_root(segment[name[2]:].strip(),'=')
        require(len(parts)<=2,'More than one root default separator')
        rest=tokens(parts[0]);constraint=None
        if rest:
            require(rest[0][0]=='extends','Unparseable generic constraint')
            constraint=parts[0][rest[0][2]:].strip()
            require(bool(tokens(constraint)),'Missing constraint type')
        default=parts[1].strip() if len(parts)>1 else None
        require(default is None or bool(tokens(default)),'Missing default type')
        parsed.append({'name':name[0],'const':'const' in modifiers,'modifiers':modifiers,'constraint':constraint,'default':default,'declaration':segment})
    return parsed,trailing

try:
    require(MANIFEST.exists(),'Input manifest must exist before the gate runs')
    manifest_bytes=MANIFEST.read_bytes();manifest=json.loads(manifest_bytes)
    require(manifest['command']==COMMAND,'Saved command differs from exact gate command')
    for item in manifest['inputs']:
        context['source']=item['path']
        require(hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()==item['sha256'],'Input hash differs from saved pre-run manifest')
    candidate=json.loads((ROOT/'inventory-draft.json').read_text())
    private=json.loads((ROOT/'declarations-private.json').read_text())
    proofs={p['id']:p for p in json.loads((ROOT/'proofs-private.json').read_text())['proofs']}
    sources={s['path']:s for s in json.loads((ROOT/'source-index.json').read_text())['sources']}
    entities={e['id']:e for e in candidate['entities']}
    declarations=private['declarations'];selected={}
    # Include all exported plugin generics, independently of RHS shape.
    for path,source in sources.items():
        if not path.startswith('packages/plugin/src/') or not path.endswith('.ts'):continue
        code=(ROOT/source['capture']).read_text()
        for match in re.finditer(r'^export\s+(?:async\s+)?(type|interface|function)\s+(\w+)\s*(<)',code,re.M):
            selected[(path,match.group(2))]=(match.group(1),match.start(3))
    # Also include canonical declarations behind generic public reexports.
    for entity in candidate['entities']:
        if not entity.get('generic_parameters'):continue
        for ref in entity.get('canonical_declaration_refs',[]):
            path=proofs[ref]['path']
            for name,declaration in declarations[path].items():
                if declaration['proof']!=ref:continue
                code=(ROOT/sources[path]['capture']).read_text()
                match=re.search(r'^export\s+(?:async\s+)?'+declaration['kind']+r'\s+'+re.escape(name)+r'\s*(<)',code,re.M)
                context.update({'entity':entity['id'],'declaration':name,'source':path,'raw_header':None,'parameter_index':None,'segment':None})
                require(match is not None,'Generic reexport canonical declaration missing in pinned source')
                selected[(path,name)]=(declaration['kind'],match.start(1))
    for (path,name),(kind,start) in selected.items():
        context.update({'entity':None,'declaration':name,'source':path,'raw_header':None,'parameter_index':None,'segment':None})
        code=(ROOT/sources[path]['capture']).read_text();header=header_from_source(code,start)
        context['raw_header']=header
        declaration=declarations[path][name]
        facades=[e for e in candidate['entities'] if e.get('generic_parameters') and e.get('declaration_kind')==kind and declaration['proof'] in [*e['evidence_refs'],*e.get('canonical_declaration_refs',[])]]
        require(bool(facades),'Exported generic declaration lacks facade metadata')
        context['entity']=facades[0]['id']
        expected,trailing=parameters_from_source(header)
        templates=[t for t in candidate['generic_declaration_templates'] if t['source_symbol']==name and t['declaration_kind']==kind and any(proofs[ref]['path']==path for ref in t['evidence_refs'])]
        require(len(templates)==1,'Generic declaration template coverage mismatch')
        template=templates[0]
        for value in [*facades,template]:
            context['entity']=value.get('id');context['parameter_index']=None;context['segment']=None
            require(value['generic_parameters']==header,'Raw generic header changed')
            actual=value['generic_parameter_declarations']
            require(len(actual)==len(expected),'Ordered generic parameter arity differs from pinned source')
            for index,(observed,wanted) in enumerate(zip(actual,expected)):
                context.update({'parameter_index':index,'segment':wanted['declaration']})
                require(observed==wanted,'Generic name/constraint/default/modifiers differ from pinned source')
            if kind=='type':require(value.get('complete_declaration_signature','').startswith('type '+name+header+' = '),'Alias RHS is not bound by its complete generic declaration')
        if kind=='type':require(sum(t['id']==template['id'] for t in candidate['generic_alias_templates'])==1,'Alias absent from all-generic alias templates')
        checks.append({'source':path,'declaration':name,'declaration_kind':kind,'raw_header':header,'ordered_parameters':expected,'legal_trailing_comma':trailing,'facade_entities':[e['id'] for e in facades],'template':template['id'],'evidence_refs':template['evidence_refs']})
    for path,name,arity in [('packages/client/src/effect/rpc.ts','RpcClient',4),('packages/client/src/promise/rpc.ts','RpcEventPayload',2),('packages/plugin/src/promise/tool.ts','Info',2)]:
        context.update({'entity':None,'declaration':name,'source':path,'raw_header':None,'parameter_index':None,'segment':None})
        case=next((check for check in checks if (check['source'],check['declaration'])==(path,name)),None)
        require(case is not None,'Required trailing-comma reexport/alias case was not covered')
        context['raw_header']=case['raw_header']
        require(len(case['ordered_parameters'])==arity,'Known generic declaration has an extra/missing parameter')
    case=next((check for check in checks if check['source']=='packages/plugin/src/effect/rpc.ts' and check['declaration']=='RpcHandlers'),None)
    require(case is not None and case['ordered_parameters'][0]['name']=='D' and case['ordered_parameters'][0]['constraint']=='Rpc.Definition','Effect RpcHandlers D constraint lost')
    counts=candidate['counts']
    require(tuple(counts[key] for key in ['modules','direct_export_occurrences','expanded_export_occurrences','entities','callables','logical_groups'])==(63,329,355,5147,2065,24),'Unrelated export/entity counters changed')
    for entity in entities.values():require(entity['owner'] is None or entity['owner'] in entities,'Entity owner reference is stale')
    old_checks=json.loads((ROOT/'classification-source-check.json').read_text())['checks']
    for old in old_checks:require(old['entity'] in entities and entities[old['entity']]['kind']==old['classification'],'Prior classified entity ID/kind changed')
    jsx={}
    for boundary in candidate['boundaries']:
        for ref in boundary['evidence_refs']:require(ref in proofs,'Scoped foreign proof reference is stale')
        if boundary.get('exported_type')!='JSX.Element':continue
        module=boundary['import_module'];jsx[module]=jsx.get(module,0)+1
        expected=('solid-js','>=1.9.0','1.9.15') if module=='solid-js' else ('@opentui/solid','>=0.5.10','0.5.10') if module=='@opentui/solid' else None
        require(expected is not None and (module,boundary['consumer_declared_range'],boundary['pinned_lock_resolution']['version'])==expected,'Scoped JSX identity/range/version regressed')
    require(jsx=={'@opentui/solid':13,'solid-js':6},'Scoped JSX occurrence coverage changed')
    require(all(residual['requirement']=='PS06' for residual in candidate['residuals']),'Required source/signature residual remains')
    # Canonical declarations bind their own variables. Use-site applications
    # are checked separately against the actual source header and body.
    projection_origins=json.loads((ROOT/'generic-projections-private.json').read_text())['origins']
    projections={projection['id']:projection for projection in candidate['generic_projection_records']}
    canonical_records=0;default_records=0
    def substituted(value,bindings):
        for parameter,replacement in bindings.items():value=re.sub(r'\b'+re.escape(parameter)+r'\b',lambda match:replacement,value)
        return value
    for identity,projection in projections.items():
        origin=projection_origins[identity];path=origin['declaration_path'];name=projection['source_symbol']
        context.update({'entity':identity,'declaration':name,'source':path,'raw_header':None,'parameter_index':None,'segment':None})
        declaration=declarations[path][name];code=(ROOT/sources[path]['capture']).read_text()
        match=re.search(r'^(?:export\s+)?(?:declare\s+)?'+declaration['kind']+r'\s+'+re.escape(name)+r'\s*(<)',code,re.M)
        require(match is not None,'Projection declaration/header absent in pinned source')
        header=header_from_source(code,match.start(1));context['raw_header']=header
        parameters,trailing=parameters_from_source(header)
        require(projection['generic_parameters']==header and projection['generic_parameter_declarations']==parameters,'Projection parameters differ from pinned declaration')
        arguments=projection['arguments'];bindings={};defaults=[];missing=[]
        for index,parameter in enumerate(parameters):
            context.update({'parameter_index':index,'segment':parameter['declaration']})
            if index<len(arguments):value=arguments[index]
            elif parameter['default'] is not None:value=parameter['default'];defaults.append(parameter['name'])
            else:value=parameter['name'];missing.append(parameter['name'])
            bindings[parameter['name']]=substituted(value,bindings)
        require(projection['bindings']==bindings,'Projection source bindings differ')
        require(projection['defaults_applied']==defaults and projection['missing_required_arguments']==missing,'Projection default/required argument accounting differs')
        require(not missing,'Required generic use-site argument is unresolved')
        require(projection['original_body']==declaration['body'],'Projection source body differs')
        require(projection['resolved_body']==substituted(declaration['body'],bindings),'Projection resolved body differs from source bindings')
        if projection['projection_kind']=='canonical-declaration':
            canonical_records+=1
            names=[parameter['name'] for parameter in parameters]
            require(arguments==names and bindings=={name:name for name in names},'Canonical generic declaration was instantiated')
            require(not defaults and projection['resolved_body']==projection['original_body'],'Defaults changed a canonical declaration body')
        elif projection['projection_kind']=='default-use-site':
            default_records+=1;require(bool(defaults),'Default use-site record has no applied default')
        else:require(projection['projection_kind']=='explicit-use-site' and not defaults,'Use-site projection kind is inconsistent')
    canonical_members=0;plugin_effect_members=0
    for entity in candidate['entities']:
        member=entity.get('member_expansion')
        if not member:continue
        root_context=member.get('root_declaration_context') or {}
        if not root_context.get('own_parameters'):continue
        root_entity=entities[root_context['root_entity']]
        source_ref=projections[member['projection']]['declaration_refs'][0] if member['projection'] in projections else root_context['declaration_refs'][0]
        context.update({'entity':entity['id'],'declaration':root_entity.get('declared_symbol')+'.'+entity['literal_path'][-1],'source':proofs[source_ref]['path'],'raw_header':root_entity.get('generic_parameters'),'parameter_index':None,'segment':member['source_signature']})
        require(root_context['kind']=='canonical-declaration' and root_context['root_entity'] in entities,'Canonical member root context is missing')
        expected=substituted(member['source_signature'],member['source_bindings'])
        require(entity['declared_type']==expected,'Canonical/inherited member differs from its own source bindings')
        for projection_id in [member['projection'],*member['alias_projection_chain']]:
            require(projection_id is None or projection_id in projections,'Member projection reference is stale')
        shape=entity.get('type_classification',{})
        if shape.get('type_projection'):require(shape['type_projection'] in projections,'Resolved member alias projection is stale')
        canonical_members+=1
        if root_entity.get('declared_symbol')=='Plugin' and root_entity['surface']=='effect' and entity['literal_path'][-1]=='effect':
            plugin_effect_members+=1
            require(re.search(r'Effect\.Effect<void,\s*never,\s*R>',entity['signature_or_type_identity']) is not None,'Canonical Effect Plugin.effect lost bound R')
            require(member['source_bindings'].get('R')=='R','Canonical Effect Plugin member applied R default')
    require(plugin_effect_members>0,'Canonical Effect Plugin.effect source case not reached')
    require(canonical_records>0 and default_records>0,'Canonical versus default use-site projections were not both represented')
    result={'task':'M0.53.r01','attempt':8,'evidence_kind':'K','outcome':'passed','command':COMMAND,'input_manifest':'generic-member-gate-inputs.json','input_manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),'generic_declarations_checked':len(checks),'generic_aliases_checked':sum(check['declaration_kind']=='type' for check in checks),'generic_projections_checked':len(projections),'canonical_projection_records':canonical_records,'default_use_site_records':default_records,'canonical_member_entities_checked':canonical_members,'effect_Plugin_effect_members_checked':plugin_effect_members,'checks':checks,'jsx_occurrences_retained':jsx,'required_signature_residuals':0,'runtime_executed':False,'qualification':'Affected static source gate only. Independent complete-signature reconciliation and final review remain pending.'}
    RESULT.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({key:result[key] for key in ['outcome','generic_declarations_checked','generic_aliases_checked','generic_projections_checked','canonical_member_entities_checked','required_signature_residuals']}))
except Exception as error:
    # Canonical declarations bind their own variables. Use-site applications
    # are checked separately against the actual source header and body.
    projection_origins=json.loads((ROOT/'generic-projections-private.json').read_text())['origins']
    projections={projection['id']:projection for projection in candidate['generic_projection_records']}
    canonical_records=0;default_records=0
    def substituted(value,bindings):
        for parameter,replacement in bindings.items():value=re.sub(r'\b'+re.escape(parameter)+r'\b',lambda match:replacement,value)
        return value
    for identity,projection in projections.items():
        origin=projection_origins[identity];path=origin['declaration_path'];name=projection['source_symbol']
        context.update({'entity':identity,'declaration':name,'source':path,'raw_header':None,'parameter_index':None,'segment':None})
        declaration=declarations[path][name];code=(ROOT/sources[path]['capture']).read_text()
        match=re.search(r'^(?:export\s+)?(?:declare\s+)?'+declaration['kind']+r'\s+'+re.escape(name)+r'\s*(<)',code,re.M)
        require(match is not None,'Projection declaration/header absent in pinned source')
        header=header_from_source(code,match.start(1));context['raw_header']=header
        parameters,trailing=parameters_from_source(header)
        require(projection['generic_parameters']==header and projection['generic_parameter_declarations']==parameters,'Projection parameters differ from pinned declaration')
        arguments=projection['arguments'];bindings={};defaults=[];missing=[]
        for index,parameter in enumerate(parameters):
            context.update({'parameter_index':index,'segment':parameter['declaration']})
            if index<len(arguments):value=arguments[index]
            elif parameter['default'] is not None:value=parameter['default'];defaults.append(parameter['name'])
            else:value=parameter['name'];missing.append(parameter['name'])
            bindings[parameter['name']]=substituted(value,bindings)
        require(projection['bindings']==bindings,'Projection source bindings differ')
        require(projection['defaults_applied']==defaults and projection['missing_required_arguments']==missing,'Projection default/required argument accounting differs')
        require(not missing,'Required generic use-site argument is unresolved')
        require(projection['original_body']==declaration['body'],'Projection source body differs')
        require(projection['resolved_body']==substituted(declaration['body'],bindings),'Projection resolved body differs from source bindings')
        if projection['projection_kind']=='canonical-declaration':
            canonical_records+=1
            names=[parameter['name'] for parameter in parameters]
            require(arguments==names and bindings=={name:name for name in names},'Canonical generic declaration was instantiated')
            require(not defaults and projection['resolved_body']==projection['original_body'],'Defaults changed a canonical declaration body')
        elif projection['projection_kind']=='default-use-site':
            default_records+=1;require(bool(defaults),'Default use-site record has no applied default')
        else:require(projection['projection_kind']=='explicit-use-site' and not defaults,'Use-site projection kind is inconsistent')
    canonical_members=0;plugin_effect_members=0
    for entity in candidate['entities']:
        member=entity.get('member_expansion')
        if not member:continue
        root_context=member.get('root_declaration_context') or {}
        if not root_context.get('own_parameters'):continue
        context.update({'entity':entity['id'],'declaration':entity.get('declared_type'),'source':None,'raw_header':None,'parameter_index':None,'segment':member['source_signature']})
        require(root_context['kind']=='canonical-declaration' and root_context['root_entity'] in entities,'Canonical member root context is missing')
        expected=substituted(member['source_signature'],member['source_bindings'])
        require(entity['declared_type']==expected,'Canonical/inherited member differs from its own source bindings')
        for projection_id in [member['projection'],*member['alias_projection_chain']]:
            require(projection_id is None or projection_id in projections,'Member projection reference is stale')
        shape=entity.get('type_classification',{})
        if shape.get('type_projection'):require(shape['type_projection'] in projections,'Resolved member alias projection is stale')
        canonical_members+=1
        root_entity=entities[root_context['root_entity']]
        if root_entity.get('declared_symbol')=='Plugin' and root_entity['surface']=='effect' and entity['literal_path'][-1]=='effect':
            plugin_effect_members+=1
            require(re.search(r'Effect\.Effect<void,\s*never,\s*R>',entity['signature_or_type_identity']) is not None,'Canonical Effect Plugin.effect lost bound R')
            require(member['source_bindings'].get('R')=='R','Canonical Effect Plugin member applied R default')
    require(plugin_effect_members>0,'Canonical Effect Plugin.effect source case not reached')
    require(canonical_records>0 and default_records>0,'Canonical versus default use-site projections were not both represented')
    result={'task':'M0.53.r01','attempt':8,'evidence_kind':'K','outcome':'failed','command':COMMAND,'error_type':type(error).__name__,'error':str(error),'failure_context':context,'completed_checks':checks,'runtime_executed':False}
    RESULT.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'outcome':'failed','artifact':str(RESULT),'error':str(error),'failure_context':context}))
    sys.exit(1)
