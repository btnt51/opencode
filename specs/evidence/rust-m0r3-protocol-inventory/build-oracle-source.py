import json, hashlib, re, runpy
from pathlib import Path

ROOT=Path('/home/btnt51/ai/opencode')
OUT=ROOT/'specs/evidence/rust-m0r3-protocol-inventory'
BASE=ROOT/'rust/target/v2-baseline'
PIN='3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
def read(p): return json.loads((ROOT/p).read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,value): (OUT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
catalog_path='specs/evidence/rust-m0r1-ai-subpath-reconciliation/catalog1.json'
mapping_path='specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json'
exposure_path='specs/evidence/rust-m0r1-provider-media-capabilities/exposures5.json'
catalog=read(catalog_path); mapping=read(mapping_path); exposures=read(exposure_path)
keys=[x for x in catalog['effective_keys'] if x['key']=='./protocols' or x['key'].startswith('./protocols/')]
evidence={}; proofs={}
def ref(module):
    key='K:'+module
    if key not in evidence:
        p=BASE/module
        evidence[key]={'id':key,'classification':'K','authority_id':PIN+':'+module,'authority_sha256':sha(p),'scope':'Pinned source declaration and conversion/parser wiring only; no execution or wire qualification.'}
        proofs[key]={'path':str(p.relative_to(ROOT)),'sha256':sha(p),'lines':len(p.read_text().splitlines()),'baseline':PIN}
    return key
def pref(name): return ref('packages/ai/src/protocols/'+name+'.ts')
def providerref(name): return ref('packages/ai/src/providers/'+name+'.ts')
scope=lambda key:'ai-key:'+key
native='alibaba-chat alibaba-messages alibaba-responses anthropic-messages bedrock-converse gemini groq-chat meta-messages meta-responses minimax-chat mistral-chat moonshot-chat open-responses openai-chat openai-responses openrouter-chat xai-responses zai-chat zai-messages'.split()
locals={'groq-chat':'groq','minimax-chat':'minimax','moonshot-chat':'moonshot','openrouter-chat':'openrouter'}
index=(BASE/'packages/ai/src/protocols/index.ts').read_text()
ns={module:name for name,module in re.findall(r'export \* as (\w+) from "\./([\w-]+)\.js"',index)}
protocols=[]
for name in ['ai-sdk']+native:
    local=name in locals or name=='ai-sdk'
    refs=[ref('packages/core/src/aisdk.ts')] if name=='ai-sdk' else [providerref(locals[name])] if name in locals else [pref(name)]
    exports=[{'import':'@opencode/ai/providers/'+locals[name],'entry':'protocol'}] if name in {'groq-chat','openrouter-chat'} else [] if local else [{'import':'@opencode/ai/protocols/'+name,'entry':'protocol'}]
    if name in ns: exports.append({'import':'@opencode/ai/protocols','entry':ns[name]+'.protocol'})
    protocols.append({'id':'protocol:'+name,'wire_id':name,'kind':'delegated-bridge' if name=='ai-sdk' else 'native','public_exposures':exports,'source_refs':refs,'scope_ids':[] if local else [scope('./protocols/'+name)]})
aliases=[]
for name,parent in [('openai-compatible-chat','openai-chat'),('openai-compatible-responses','open-responses')]:
    aliases.append({'id':'route:'+name,'protocol_id':'protocol:'+parent,'public_exposures':[{'import':'@opencode/ai/protocols/'+name,'entry':'route'},{'import':'@opencode/ai/protocols','entry':ns[name]+'.route'}],'source_refs':[pref(name),pref(parent)],'scope_ids':[scope('./protocols/'+name)]})
variants=[
 {'id':'variant:gemini:google-vertex-body','protocol_id':'protocol:gemini','purpose':'Vertex body removes serviceTier and adds string labels; request tier is placed in deployment headers.','identity_rule':'Protocol spread retains Gemini id and stream; body conversion is replaced.','source_refs':[providerref('google-vertex'),pref('gemini')],'scope_ids':[]},
 {'id':'variant:anthropic-messages:google-vertex-body','protocol_id':'protocol:anthropic-messages','purpose':'Vertex Messages omits model and adds anthropic_version in the body.','identity_rule':'Wrapper explicitly retains parent protocol ID and stream through Protocol.make.','source_refs':[providerref('google-vertex-messages'),pref('anthropic-messages')],'scope_ids':[]},
 {'id':'variant:openai-responses:checkpoint-trigger','protocol_id':'protocol:openai-responses','purpose':'Compact trigger requires a complete canonical history and exactly one encrypted checkpoint in a successful response.','identity_rule':'Compaction route operation retains the OpenAI Responses identity; it is not another generation protocol.','source_refs':[pref('openai-responses'),pref('utils/responses-checkpoint')],'scope_ids':[scope('./protocols/utils/responses-checkpoint')]}]
media=[{'id':x['id'],'owner':'M0.34','source_refs':[ref(x['module'])],'scope_ids':[scope('./protocols/'+Path(x['module']).stem)]} for x in mapping['media']]
auxdata={
 './protocols':('aggregate','M0.31','Public namespace aggregator reexports protocol modules.'),
 './protocols/index':('aggregate','M0.31','Explicit index subpath reexports protocol namespaces; not a separate semantic protocol.'),
 './protocols/bedrock-event-stream':('framing','M0.33.r06','AWS event-stream framing decodes frames for Bedrock; separate from Converse semantics.'),
 './protocols/open-responses-channel':('transport','M0.33.r06','Responses channel connection/exchange machinery; protocol semantics remain in the selected Responses protocol.'),
 './protocols/open-responses-continuation':('continuation-helper','M0.33.r05','Responses continuation state and request reconciliation helper.'),
 './protocols/shared':('shared-helper','M0.33.r02','Shared schema and request/response conversion utilities.')}
utils={
 'bedrock-auth':('shared-helper','M0.32','Bedrock authentication/signing utility.'),
 'bedrock-cache':('shared-helper','M0.33.r04','Bedrock cache-point selection and limits.'),
 'bedrock-media':('media-helper','M0.34','Bedrock media conversion support.'),
 'cache':('shared-helper','M0.33.r04','Shared cache-control placement helper.'),
 'fal-queue':('media-helper','M0.34','Fal queued media generation lifecycle helper.'),
 'gemini-generate-content':('shared-helper','M0.33.r02','Gemini generate-content request options and lowering support.'),
 'gemini-json-schema':('shared-helper','M0.33.r03','Gemini tool/output JSON schema conversion.'),
 'lifecycle':('shared-helper','M0.33.r06','Shared parser lifecycle event construction.'),
 'media-input':('media-helper','M0.34','Media input normalization and materialization.'),
 'meta-image':('media-helper','M0.34','Meta image handles and representation helpers.'),
 'mistral-tool-id':('shared-helper','M0.33.r03','Mistral tool-call ID conversion.'),
 'open-responses-options':('shared-helper','M0.33.r02','Open Responses provider-option definitions.'),
 'openai-image':('media-helper','M0.34','OpenAI image conversion support.'),
 'openai-options':('shared-helper','M0.33.r02','OpenAI provider-option definitions.'),
 'partial-json':('shared-helper','M0.33.r03','Incremental tool-input JSON parsing.'),
 'partial-json-options':('shared-helper','M0.33.r03','Incremental JSON parser options.'),
 'responses-checkpoint':('continuation-helper','M0.33.r05','Encrypted checkpoint trigger request/response conversion.'),
 'responses-compaction':('continuation-helper','M0.33.r05','Responses compaction option validation and lowering.'),
 'responses-hosted-tools':('shared-helper','M0.33.r03','Responses provider-executed hosted-tool conversion.'),
 'speech-stream':('media-helper','M0.34','Speech output framing and stream conversion.'),
 'tool-schema':('shared-helper','M0.33.r03','Tool schema normalization.'),
 'tool-stream':('shared-helper','M0.33.r03','Incremental tool-call lifecycle state and flushing.')}
auxdata.update({'./protocols/utils/'+k:v for k,v in utils.items()})
aux=[]
for key in keys:
    if key['key'] not in auxdata: continue
    disposition,owner,reason=auxdata[key['key']]
    module='packages/ai/'+key['target'].removeprefix('./')
    aux.append({'id':'aux:'+key['key'].removeprefix('./protocols').strip('/').replace('/' ,':') if key['key']!='./protocols' else 'aux:namespace','scope_ids':[scope(key['key'])],'disposition':disposition,'reason':reason,'owner':owner,'source_refs':[ref(module)]})
for module in ['route/protocol','route/client','route/executor','route/executor-service','route/transport/http','route/transport/websocket','route/transport/websocket-channel','protocols/utils/tool-stream','protocols/utils/cache','protocols/utils/responses-compaction']:
    ref('packages/ai/src/'+module+'.ts')
for row in mapping['providers']: ref(row['module'])
route_table={
 'Alibaba':'alibaba-chat=alibaba-chat alibaba-messages=alibaba-messages alibaba-responses=alibaba-responses',
 'AmazonBedrock':'bedrock-converse=bedrock-converse',
 'AmazonBedrockMantle':'bedrock-mantle-responses=open-responses bedrock-mantle-chat=openai-chat',
 'Anthropic':'anthropic-messages=anthropic-messages',
 'AnthropicCompatible':'anthropic-messages=anthropic-messages',
 'Azure':'azure-openai-responses=openai-responses azure-openai-chat=openai-chat',
 'Baseten':'baseten-chat=openai-chat','Cerebras':'cerebras-chat=openai-chat',
 'CloudflareAIGateway':'cloudflare-ai-gateway-responses=openai-responses cloudflare-ai-gateway-messages=anthropic-messages cloudflare-ai-gateway-chat=openai-chat',
 'CloudflareWorkersAI':'cloudflare-workers-ai=openai-chat','DeepInfra':'deepinfra-chat=openai-chat','DeepSeek':'deepseek-chat=openai-chat',
 'Fireworks':'fireworks-chat=openai-chat','Google':'gemini=gemini','GoogleVertex':'google-vertex-gemini=gemini','GoogleVertexChat':'google-vertex-chat=openai-chat',
 'GoogleVertexMessages':'google-vertex-messages=anthropic-messages','GoogleVertexResponses':'google-vertex-responses=open-responses','Groq':'groq-chat=groq-chat',
 'Meta':'meta-responses=meta-responses meta-chat=openai-chat meta-messages=meta-messages',
 'MiniMax':'minimax-messages=anthropic-messages minimax-chat=minimax-chat minimax-responses=open-responses','Mistral':'mistral-chat=mistral-chat',
 'Moonshot':'moonshot-chat=moonshot-chat moonshot-messages=anthropic-messages moonshot-responses=open-responses',
 'OpenAI':'openai-responses=openai-responses openai-chat=openai-chat','OpenAICompatible':'openai-compatible-chat=openai-chat','OpenAICompatibleResponses':'openai-compatible-responses=open-responses',
 'OpenRouter':'openrouter-chat=openrouter-chat','TogetherAI':'togetherai-chat=openai-chat','XAI':'openai-responses=xai-responses openai-compatible-chat=openai-chat',
 'ZAI':'zai-chat=zai-chat','ZAICodingPlan':'zai-coding-chat=zai-chat zai-coding-messages=zai-messages zai-coding-responses=open-responses'}
media_only={'AssemblyAI','BlackForestLabs','Cartesia','Deepgram','ElevenLabs','Fal','Replicate','Runway','Stability'}
mixed={'Google','Meta','OpenAI','XAI','ZAI'}
no_llm={'OpenCodeZen','TypeSafeAI','VercelAIGateway'}
defaults={'Alibaba':'model selects chat; messages and responses are explicit methods.', 'AmazonBedrockMantle':'model aliases responses; chat is explicit.', 'CloudflareAIGateway':'model selects responses for openai/ prefixes, messages for anthropic/ prefixes, otherwise chat; explicit methods remain available.', 'Meta':'model aliases responses; chat and messages are explicit.', 'MiniMax':'model aliases messages; chat and responses are explicit.', 'Moonshot':'model aliases chat; messages and responses are explicit.', 'OpenAI':'model aliases responses; chat is explicit.', 'ZAICodingPlan':'model aliases chat; messages and responses are explicit.'}
defaults['CloudflareAIGateway']='Configured facade exposes model; openai/ prefix selects Responses, anthropic/ selects Messages, otherwise Chat. Exported route definitions do not imply additional configured facade methods.'
bindings=[]
for row in mapping['providers']:
    name=row['id'].removeprefix('provider:'); refs=[ref(row['module'])]
    disposition='media-only' if name in media_only else 'mixed' if name in mixed else 'no-llm' if name in no_llm else 'llm'
    routes=[]
    for pair in route_table.get(name,'').split():
        route,protocol=pair.split('=')
        variant='variant:gemini:google-vertex-body' if name=='GoogleVertex' else 'variant:anthropic-messages:google-vertex-body' if name=='GoogleVertexMessages' else None
        conditions=['Selected provider constructor/method and configured deployment determine this route; route identity is distinct from protocol identity.']
        if name in defaults: conditions.append(defaults[name])
        if name in {'AnthropicCompatible','OpenAICompatible','OpenAICompatibleResponses'}: conditions.append('Caller-configured compatible deployment; provider naming does not establish remote feature parity.')
        routes.append({'route_id':route,'protocol_id':'protocol:'+protocol,'variant_id':variant,'conditions':conditions,'source_refs':refs})
    reason='Public media constructors; no native LLM route in this namespace.' if name in media_only else 'Evaluation-only facade; SystemOne evaluator delegation, not an LLM inference protocol.' if name in {'OpenCodeZen','TypeSafeAI'} else 'EvaluationModel endpoint and evaluator implementation; no inference protocol binding.' if name=='VercelAIGateway' else 'Exports native LLM route constructors plus separately inventoried media constructors.' if name in mixed else 'Exports native LLM route constructors; per-route protocol binding follows the actual source reference.'
    bindings.append({'provider_id':row['id'],'routes':routes,'disposition':disposition,'reason':reason,'source_refs':refs})
origin=lambda p:{'path':p,'sha256':sha(ROOT/p),'pointer':''}
save('approved-scope-ids1.json',{'schema_version':1,'origin':origin(catalog_path),'required_scope_ids':[scope(x['key']) for x in keys]})
save('approved-provider-media-ids1.json',{'schema_version':1,'origin':origin(mapping_path),'provider_ids':[x['id'] for x in mapping['providers']],'media_ids':[x['id'] for x in mapping['media']]})
# Draft is source-owned input; no candidate publication or validator invocation here.
cells=runpy.run_path(str(Path(__file__).with_name('pi-cells.py')))['build_cells'](pref,ref,providerref)
draft={'schema_version':1,'task':'M0.33.r01','baseline':PIN,'expected_counts':{'protocols':20,'native':19,'delegated_bridges':1,'required_wrapper_bindings':2,'required_variants':3,'provider_bindings':43,'media_handoffs':23,'source_facet_cells':220},'expected_protocols':protocols,'expected_aliases':aliases,'expected_variants':variants,'expected_media_handoffs':media,'expected_auxiliary_dispositions':aux,'required_scope_ids':[scope(x['key']) for x in keys],'expected_provider_bindings':bindings,'expected_cells':cells,'expected_unresolved':[],'evidence_index':list(evidence.values())}
save('oracle-draft1.json',draft)
save('source-proof1.json',{'schema_version':1,'task':'M0.33.r01','baseline':PIN,'source_only':True,'sources':proofs,'accepted_inputs':[origin(x) for x in [catalog_path,mapping_path,exposure_path,'specs/rust-m0r1-provider-media-closeout-qualification.json']]})
print(json.dumps({'draft_written':True,'protocols':len(protocols),'media':len(media),'aux':len(aux),'scope':len(keys),'source_files':len(proofs)}))
