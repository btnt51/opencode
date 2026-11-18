# Public protocol inventory contract v2

Task M0.33.r01, pinned baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

Canonical protocol IDs all have prefix `protocol:`:
ai-sdk, alibaba-chat, alibaba-messages, alibaba-responses, anthropic-messages, bedrock-converse, gemini, groq-chat, meta-messages, meta-responses, minimax-chat, mistral-chat, moonshot-chat, open-responses, openai-chat, openai-responses, openrouter-chat, xai-responses, zai-chat, zai-messages.

ai-sdk is delegated-bridge; other19 are native. Required aliases: route:openai-compatible-chat → protocol:openai-chat; route:openai-compatible-responses → protocol:open-responses. Required variants: variant:gemini:google-vertex-body → protocol:gemini; variant:anthropic-messages:google-vertex-body → protocol:anthropic-messages; variant:openai-responses:checkpoint-trigger → protocol:openai-responses. Variants retain parent identity.

Facets: text.request, text.response, tools.call, tools.result, usage, cache, reasoning, provider.error, continuation, stream.eof, stream.cancel. Owners respectively: text M0.33.r02; tools M0.33.r03; usage/cache/reasoning M0.33.r04; error/continuation M0.33.r05; EOF/cancel M0.33.r06.

Media handoff IDs have prefix media:, owner M0.34: assemblyai-transcription, bfl-images, cartesia-speech, deepgram-speech, deepgram-transcription, elevenlabs-speech, fal-images, fal-video, google-images, google-speech, google-transcription, google-video, meta-images, openai-images, openai-speech, openai-transcription, replicate-images, runway-video, stability-images, stability-upscale, xai-images, xai-video, zai-images.

## Publication

schema_version1; task M0.33.r01; baseline; source_only true; new_Original_runs0; Original_modules_imported false; inventory_complete:boolean; wire_runtime_qualified false; whole_M033_accepted false; whole_M0_accepted false; whole_epic_accepted false. Arrays: protocols, route_aliases, variants, provider_bindings, media_handoffs, auxiliary_dispositions, capability_matrix, unresolved, evidence.

Protocol `{id,wire_id,kind:native|delegated-bridge,public_exposures:Array<{import:string,entry:string}>,source_refs:string[]}`.
Alias `{id,protocol_id,public_exposures:Array,source_refs:string[]}`.
Variant `{id,protocol_id,purpose,identity_rule,source_refs:string[]}`.
ProviderBinding `{provider_id,routes:Array<{route_id:string|null,protocol_id,variant_id:string|null,conditions:string[],source_refs:string[]}>,disposition:llm|media-only|mixed|no-llm,reason:string,source_refs:string[]}`.
MediaHandoff `{id,owner:M0.34,source_refs:string[]}`.
Cell `{protocol_id,facet,status:known|conditional|explicitly-unsupported|unresolved,derivation:direct|inherited|transport|delegated,facts:string[],conditions:string[],reason:string|null,inherits_from:string|null,question_id:string|null,owner:string,source_refs:string[],runtime_refs:string[]}`.
Question `{id,subject,question,owner,blocks:string[]}`.
Evidence `{id,classification:K|N,authority_id,authority_sha256,scope}`.

inherits_from addresses `<protocol_id>#<facet>`. Reference IDs are opaque approved evidence IDs, not permission to inspect sources. A standalone exposure may be absent where oracle records facade/bridge-only context; do not invent exports. Source-only runtime_refs are empty unless separately accepted runtime authority is explicitly approved. Existing expected tests are not N. Identity uncertainty blocks inventory_complete=true; later named semantic questions may remain owned handoffs.

## Independent oracle

schema_version1/task M0.33.r01/baseline/expected_counts:Object; expected_protocols:Array<Protocol>; expected_aliases:Array<Alias>; expected_variants:Array<Variant>; expected_provider_bindings:Array<ProviderBinding>; expected_media_handoffs:Array<MediaHandoff>; expected_auxiliary_dispositions:Array; expected_cells:Array<Cell>; expected_unresolved:Array<Question>; evidence_index:Array<Evidence>.

Coordinator freezes after independent source review. Tester never derives oracle from candidate. Join unordered arrays by IDs/cell keys; compare facts/conditions in order only where oracle explicitly requires it. No undocumented substring rules.

## Pure validator and CLI

`validate_inventory(document: object, public_oracle: object) -> dict` returns `{schema_version:1,task:M0.33.r01,verdict:PASS|FAIL,errors:Array<{code:string,subject:string}>,counts:{protocols,native,delegated_bridges,required_wrapper_bindings,required_variants,provider_bindings,media_handoffs,source_facet_cells},new_Original_runs:0,wire_runtime_qualified:false,whole_M033_accepted:false}`.

Valid counts20/19/1/2/3/43/23/220. Invalid results report actual input cardinalities, not successful expected counts. Malformed data returns structured FAIL, not exception/traceback.

From /home/btnt51/ai/opencode/rust/e2e: `python3 tests/protocol-inventory/validate.py --input ABSOLUTE_PUBLICATION_JSON --oracle ABSOLUTE_PUBLIC_ORACLE_JSON`. One JSON result plus newline on stdout. Exit0 PASS;1 invalid publication/bindings;2 bad CLI/unreadable/malformed JSON. Exit2 still emits sanitized structured FAIL; counts0 where input cannot be parsed. No traceback/private source output or mutation.

Access manifest decode:Array<{path,sha256,role}>, hashOnly:Array<{path,sha256}>, formats:Record<path,json|markdown-utf8>. Only listed decode paths may be decoded. Hash-only raw sources/archives are bytes only. Empty reference pointer means whole document; exact absolute paths supplied before QA. Public import metadata never executed.
