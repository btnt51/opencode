import json,hashlib
from pathlib import Path
from collections import Counter

ROOT=Path('/home/btnt51/ai/opencode');BASE=ROOT/'rust/target/v2-baseline';OUT=ROOT/'specs/evidence/rust-m0r1-media-route-inventory';PIN='3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads((ROOT/p).read_text())
def save(n,v):(OUT/n).write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n')
catpath='specs/evidence/rust-m0r1-media-declaration-reconciliation/catalog1.json';mappath='specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json'
catalog=load(catpath);mappings=load(mappath);maps={r['id']:r for r in mappings['media']}
source_index={};proof={}
def ref(module):
 key='K:'+module
 if key not in source_index:
  p=BASE/module;digest=sha(p);source_index[key]={'id':key,'classification':'K','authority_id':PIN+':'+module,'authority_sha256':digest,'scope':'Pinned declaration, addressing and action composition only; no execution or runtime qualification.'};proof[key]={'path':str(p.relative_to(ROOT)),'sha256':digest,'baseline':PIN}
 return key
def p(n):return ref('packages/ai/src/protocols/'+n+'.ts')
media_protocol=ref('packages/ai/src/route/media-protocol.ts');media_route=ref('packages/ai/src/route/media.ts');media_model=ref('packages/ai/src/media-model.ts');fal=p('utils/fal-queue');gemini=p('utils/gemini-generate-content');speech=p('utils/speech-stream');stability_provider=ref('packages/ai/src/providers/stability.ts')
# Fixed, source-reviewed addressing rules; never execute application modules.
rules={
 'assemblyai-transcription':{'status_path':'/v2/transcript/${token.transcriptID}','result_path':'/v2/transcript/${token.transcriptID}'},
 'bfl-images':{'start_path':'/v1/${request.model.id}','status_path':'Use token.pollingURL verbatim.','result_path':'Use token.pollingURL verbatim.'},
 'cartesia-speech':{'start_path':'/tts/sse when request.mode is stream or request.timestamps is true; otherwise /tts/bytes.'},
 'elevenlabs-speech':{'start_path':'/v1/text-to-speech/${encodeURIComponent(SpeechStream.voiceID(request.voice) ?? "")}, followed by /stream when mode is stream, followed by /with-timestamps when timestamps is true.'},
 'fal-images':{'start_path':'/${request.model.id}','status_path':'Use token.statusURL verbatim.','result_path':'Use token.responseURL verbatim.','cancel_path':'Use token.cancelURL verbatim.'},
 'fal-video':{'start_path':'/${request.model.id}','status_path':'Use token.statusURL verbatim.','result_path':'Use token.responseURL verbatim.','cancel_path':'Use token.cancelURL verbatim.'},
 'google-images':{'start_path':'/models/${request.model.id}:generateContent'},
 'google-speech':{'start_path':'/models/${request.model.id}:streamGenerateContent?alt=sse in stream mode; /models/${request.model.id}:generateContent in generate mode.'},
 'google-transcription':{'start_path':'/models/${request.model.id}:streamGenerateContent?alt=sse in stream mode; /models/${request.model.id}:generateContent in generate mode.'},
 'google-video':{'start_path':'/models/${request.model.id}:predictLongRunning','status_path':'/${token.operation}','result_path':'/${token.operation}'},
 'meta-images':{'start_path':'/images/edits when request.images has entries; otherwise /images/generations.'},
 'openai-images':{'start_path':'/images/edits when request.images has entries; otherwise /images/generations.'},
 'replicate-images':{'start_path':'/v1/models/${request.model.id}/predictions when model ID matches ^[^/:]+/[^/:]+$; otherwise /v1/predictions.','status_path':'Use token.getURL verbatim.','result_path':'Use token.getURL verbatim.','cancel_path':'Use token.cancelURL verbatim.'},
 'runway-video':{'start_path':'/video_to_video when video is defined; otherwise /image_to_video when frames.first or frames.last is set; otherwise /text_to_video.','status_path':'/tasks/${token.taskID}','result_path':'/tasks/${token.taskID}','cancel_path':'/tasks/${token.taskID}'},
 'stability-images':{'start_path':'/v2beta/stable-image/generate/${endpoint(request.model.id)}; endpoint maps IDs starting sd3 to sd3 and otherwise retains the model ID.'},
 'stability-upscale':{'status_path':'/v2beta/results/${token.id}','result_path':'/v2beta/results/${token.id}'},
 'xai-images':{'start_path':'/images/edits when request.images has entries; otherwise /images/generations.'},
 'xai-video':{'start_path':'/videos/generations without source video; with video and providerOptions.mode extend use /videos/extensions; otherwise with video use /videos/edits.','status_path':'/videos/${token.requestID}','result_path':'/videos/${token.requestID}'}
}
rows=[]
for row in catalog['media_rows']:
 m=row['metadata'];name=m['adapter_id'];module=row['module'];s=ref(module);refs=[s,media_protocol,media_route,media_model]
 if name in {'fal-images','fal-video'}:refs.append(fal)
 if name in {'google-speech','google-transcription'}:refs.append(gemini)
 if name=='elevenlabs-speech':refs.append(speech)
 if name=='stability-upscale':refs.append(stability_provider)
 paths={}
 for slot in ['base_url','start_path','status_path','result_path','cancel_path']:
  item=m[slot];resolution=item['resolution'];slotrefs=[ref(item['source']['path'])] if item['source'] else [s,media_protocol];conditions=[]
  if slot=='base_url':
   slotrefs=list(dict.fromkeys(slotrefs+[media_model]));conditions=['Default declaration; ModelInput.baseURL overrides it per deployment.'] if resolution=='literal' else ['No default base URL is declared; Meta image model input requires caller baseURL.']
  elif resolution=='dynamic':conditions=['The request/model/mode or decoded queued token supplies the operands in this source rule.']
  if name in {'google-speech','google-transcription'} and slot=='start_path':slotrefs.append(gemini)
  if name=='elevenlabs-speech' and slot=='start_path':slotrefs.append(speech)
  paths[slot]={'resolution':resolution,'value':item['value'] if resolution=='literal' else None,'rule':rules[name][slot] if resolution=='dynamic' else None,'conditions':conditions,'source_refs':list(dict.fromkeys(slotrefs))}
 actions=[x['path'] for x in maps[row['id']]['action_slots'] if x['declared_in_this_adapter']]
 if m['kind']=='queued':actions.append('token')
 if m['cancel_method'] is not None:actions.append('cancel.method')
 branches=[{'condition':'Initial request addressing uses the supplied model or mode.','rule':paths['start_path']['rule'],'source_refs':paths['start_path']['source_refs']}] if paths['start_path']['resolution']=='dynamic' else []
 if name=='assemblyai-transcription':branches.append({'condition':'request.audio.source.type is bytes or base64.','rule':'Inline audio is uploaded through /v2/upload before submitting /v2/transcript; URL input bypasses this upload preparation.','source_refs':[s]})
 if name=='openai-speech':branches.append({'condition':'Body stream_format selects SSE versus audio bytes.','rule':'The initial path remains /audio/speech; response framing varies without changing the declared stream kind.','source_refs':[s]})
 if name=='stability-upscale':branches.append({'condition':'Public Stability upscale constructor is selected.','rule':'Factory fixes model creative and literal creative-upscale path; no fast/conservative route or kind switch is declared by this factory.','source_refs':[s,stability_provider]})
 limits=['Pinned source declarations only; no media request or job was executed.','Absent optional cancellation is not proof that a remote provider cannot cancel.']
 if m['kind']=='queued':limits+=['Serializable token is a source contract; restart, cleanup and effects are not observed.','Absolute token-issued follow-up URLs are used verbatim; relative paths resolve against deployment baseURL.']
 if m['kind']=='stream':limits+=['A generate operation can collect the same stream; declared kind stays stream.','Physical cancellation and bounded stream cleanup are not qualified.']
 rows.append({'id':row['id'],'adapter_id':name,'provider_id':m['provider_id'],'modality':m['modality'],'kind':m['kind'],'public_protocol':{'import':'@opencode/ai/protocols/'+Path(module).stem,'entry':row['export_name']},'implementation_module_id':'media-module:'+Path(module).stem,'paths':paths,'model_mode_branches':branches,'declared_actions':sorted(set(actions)),'unsupported_fields':m['unsupported'],'cancel_method':m['cancel_method'],'derivation':'shared-helper' if name in {'fal-images','fal-video'} else 'direct','source_refs':refs,'runtime_refs':[],'limits':limits})
dependency={'task':'M0.31.r06','path':'specs/rust-m0r1-provider-media-closeout-qualification.json','sha256':'d2f277e09be03312bc96501164fb92b88801b0dd237c2a48a418879f3cf4548f','accepted':True}
counts={'routes':len(rows),'implementation_modules':len({x['implementation_module_id'] for x in rows}),'kinds':dict(Counter(x['kind'] for x in rows)),'modalities':dict(Counter(x['modality'] for x in rows))}
handoffs=[{'owner':owner,'route_ids':[x['id'] for x in rows if x['kind']==kind],'required_scope':scope,'accepted':False} for kind,owner,scope in [('inline','M0.34.r02','Actual inline request, output and error witnesses.'),('stream','M0.34.r03','Actual stream framing, normal end, interruption and cleanup.'),('queued','M0.34.r04','Actual submit/poll/result/cancel, effects and restart lifecycle.')]]
draft={'schema_version':1,'task':'M0.34.r01','story_id':'1-012','baseline':PIN,'dependency':dependency,'source_only':True,'routes':rows,'counts':counts,'unresolved_identity_ids':[],'runtime_handoffs':handoffs,'new_Original_runs':0,'new_runtime_tests':0,'Original_modules_imported':False,'whole_M034_accepted':False,'whole_M0_accepted':False,'whole_epic_accepted':False}
authorities=[]
for path in [catpath,mappath,'specs/evidence/rust-m0r1-media-declaration-reconciliation/shapes1.json','specs/rust-m0r1-media-declaration-reconciliation-qualification.json',dependency['path']]:authorities.append({'path':path,'sha256':sha(ROOT/path),'pointer':''})
save('expected-draft1.json',draft)
save('source-evidence-public1.json',{'schema_version':1,'task':'M0.34.r01','baseline':PIN,'evidence':list(source_index.values())})
save('source-proof1.json',{'schema_version':1,'task':'M0.34.r01','baseline':PIN,'sources':proof,'accepted_authorities':authorities,'private_catalog_origins':{x['id']:'/media_rows/'+str(i) for i,x in enumerate(catalog['media_rows'])}})
save('approved-ids1.json',{'schema_version':1,'task':'M0.34.r01','baseline':PIN,'origin':{'path':catpath,'sha256':sha(ROOT/catpath),'pointer':'/media_rows'},'routes':[{'id':x['id'],'kind':x['kind'],'modality':x['modality'],'implementation_module_id':x['implementation_module_id']} for x in rows],'counts':counts})
print(json.dumps({'draft_written':True,'counts':counts,'K_sources':len(proof)}))
