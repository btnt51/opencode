# Public tester brief v2 — OR-LIVE

Own ONLY rust/e2e/tests/openrouter-live*.test.ts. Fresh context; no implementation/source inspection, introspection, private state or global mutation. Public imports/callback fixtures only. Submit test plan before edits. No network/keys/spending. Preserve others' work.

- OR-1: CLI `bun openrouter-live-smoke.ts --plan|--run`, exactly one flag. Plan discovers catalog without key/inference. Run requires nonblank OPENROUTER_API_KEY; absent key blocked with zero catalog/inference calls. Invalid/combined flags exit1 with JSON diagnostic before network.
- OR-2: Fresh https://openrouter.ai/api/v1/models shape `{data:[{id,architecture:{input_modalities:["text"],output_modalities:["text"]},pricing:{prompt:"0.000001",completion:"0.000002"},supported_parameters:["tools","tool_choice"]}]}`. Eligible nonempty ID, text input/output, both capabilities, finite positive prices, no :free IDs. Ignore malformed entries. Rank sum(prompt,completion), completion, prompt, lexical ID. A(1e-6,3e-6) loses to B(2e-6,2e-6) on completion tie-break. No eligible/catalog failure blocks with zero inference. Disclose criterion, source, USD/token and USD/million prices.
- OR-3: Requests select only selected model, require_parameters true, sort price, allow_fallbacks false, prompt/completion max prices catalog times1e6, request max0. Integration evidence/reviewer verifies request properties; do not inspect implementation.
- OR-4: Sequential stream/tool/cancel at most once each; stop fail/blocked. Stream passes only with nonempty text, a public SDK finish event whose reason.normalized === "stop", and successful iteration completion. Missing finish, other reasons (including length/content-filter) or iterator failure do not qualify. Public event example {type:"finish",reason:{normalized:"stop"}}. Required openrouter_probe exactly {marker:"OPENROUTER_TOOL_OK"}. Cancel after first text; settle5s; no opportunity blocked. Synthetic prompts/cache:none/max512outputtokens/no retries/no tool execution.
- OR-5: Global180s; per callback timeout≤45000ms and abortsignal. Expired deadline prevents further work. Unconfirmed cleanup blocks. Keys/raw errors never in report, Rust qualification false.

Public API from `../openrouter-live-policy`:
`selectCandidate(catalog:unknown):{id:string,prompt:number,completion:number}|null` (USD/token).
`runProfile({mode,apiKey?,fetchCatalog,performCheck,now?}):Promise<Report>`.
mode=plan|run; fetchCatalog=()=>Promise<unknown>; now=()=>number; performCheck=(candidate,name,{signal,timeoutMs})=>Promise<{status:pass|fail|blocked,reason:string|null,cleanupConfirmed?:boolean}>; names stream|tool|cancel.

Report={schema_version:1,mode,status,selected_model:Candidate|null,selection_criterion:string,catalog_url:string,pricing_per_million:{prompt:number,completion:number}|null,requests_attempted:number,checks:[{name,status,reason}],stop_reason:string|null,rust_model_handle_support_qualified:false}. Successful plan/all3checks exit0; others1. Reason finite sanitized; criterion explains equal-token sum and tie order.

Test callback fixtures and safe CLI invalid-args/missing-key only, documented public API. Run from rust/e2e: `bun test tests/openrouter-live*.test.ts`. No dependency installs or production access. Ask analyst for essential public clarifications.
