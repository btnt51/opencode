# Public media-route inventory contract v1

Task M0.34.r01 / story1-012, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Dependency M0.31.r06 accepted2 source closeout; no media execution follows from source acceptance.

All IDs have prefix `media:`:

| Declared kind | IDs |
| --- | --- |
| inline | deepgram-transcription, google-images, meta-images, stability-images, xai-images, zai-images |
| stream | cartesia-speech, deepgram-speech, elevenlabs-speech, google-speech, google-transcription, openai-images, openai-speech, openai-transcription |
| queued | assemblyai-transcription, bfl-images, fal-images, fal-video, google-video, replicate-images, runway-video, stability-upscale, xai-video |

Publication: schema_version1, task M0.34.r01, story_id1-012, baseline, dependency `{task,path,sha256,accepted:true}`, source_only true, routes23, counts `{routes:23,implementation_modules:22,kinds:{inline:6,stream:8,queued:9},modalities:{image:10,speech:5,transcription:4,video:4}}`, unresolved_identity_ids[], runtime_handoffs[], new_Original_runs0, new_runtime_tests0, Original_modules_imported false, whole_M034_accepted false, whole_M0_accepted false, whole_epic_accepted false.

RouteRow: `{id,adapter_id,provider_id,modality:image|speech|transcription|video,kind:inline|stream|queued,public_protocol:{import,entry},implementation_module_id,paths:{base_url,start_path,status_path,result_path,cancel_path},model_mode_branches:Array<{condition,rule,source_refs}>,declared_actions:string[],unsupported_fields:string[],cancel_method:string|null,derivation:direct|shared-helper,source_refs:string[],runtime_refs:[],limits:string[]}`.

PathSlot: `{resolution:literal|dynamic|absent,value:string|null,rule:string|null,conditions:string[],source_refs:string[]}`. Literal requires value; dynamic requires a specific approved rule; absent has null value/rule. start_path means initial request slot for every kind. Model-dependent rules and caller overrides do not become observations. Scope prose is manually reviewed, without case/substring constraints.

Allowed actions: body.from,response.decode,frames,initial,step,finish,token,start.prepare,start.body.from,start.decode,status.path,status.decode,result.path,result.decode,cancel.method,cancel.path. Do not require all on every kind. Media stream uses finish, not an invented LLM stream.onHalt. Optional missing cancel is not a claim of remote impossibility.

Stability generation is inline; upscale is queued and public upscale fixes creative. No additional fast/conservative IDs or kind switch follow from comments. Fal queued adapters may share lifecycle helpers without losing distinct IDs.

Every row derives from approved K evidence; runtime_refs empty. Runtime handoffs: inline r02, streaming r03, queued r04. Public import strings are metadata, never imported. Expected projection mirrors relevant publication records and freezes after independent source review, before candidate creation. Opaque source IDs resolve through a separate approved public evidence projection supplied in the manifest.

Access manifest: `{decode:Array<{path,sha256,role}>,hashOnly:Array<{path,sha256}>,formats:Record<path,json|markdown-utf8>,candidate:Ref,expected:Ref}`. Ref `{path,sha256,pointer}`; empty pointer means whole document. Decode only listed public paths; hashOnly paths bytes only. role is descriptive metadata; use actual entry paths, no assumed role enums/filenames. Collections unordered; IDs unique; join by ID, not positions.

No helper/CLI implementation or test files are requested. Public QA may run short standard-library read-only comparisons from an authorized non-root working directory. No Original/application/source execution, imports or service operations. First failure stops the attempt. Report MI01–06, actual hashes/counts and source-only limits.
