# Implementation brief v2 — OR-LIVE

Test-only OpenRouter baseline for Rust migration. User will provide OPENROUTER_API_KEY in environment; prepare now, no credentialed calls without it. No production/global config edits.

- OR-1: CLI `bun rust/e2e/openrouter-live-smoke.ts --plan|--run`, exactly one flag. Run requires nonblank OPENROUTER_API_KEY; otherwise blocked before network/setup/inference. Plan discovers catalog only, no key needed. Invalid syntax fails with JSON before network.
- OR-2: Fetch fresh https://openrouter.ai/api/v1/models. Eligible: nonempty ID, text input/output modalities, tools and tool_choice advertised, finite strictly positive prompt/completion USD/token prices, no :free IDs. Ignore malformed entries. Rank sum(prompt,completion), then completion, prompt, lexical ID. No hardcoded winner. Disclose equal-token criterion, catalog source, selected ID and both USD/token and USD/million units.
- OR-3: Native `configure` from @opencode/ai/providers/openrouter. `configure({apiKey,providerOptions:{provider:{sort:"price",require_parameters:true,allow_fallbacks:false,max_price:{prompt:input*1e6,completion:output*1e6,request:0}}}}).model(id)`. No model fallback/application retries.
- OR-4: Sequential stream/tool/cancel, max3 SDK calls, 512 output tokens each, cache:none, synthetic prompts. Stream passes only with nonempty text, a public SDK finish event whose reason.normalized === "stop", and successful iteration completion. Missing finish, other reasons (including length/content-filter) or iterator failure do not qualify. Required tool openrouter_probe exactly {marker:"OPENROUTER_TOOL_OK"}. Cancel first nonempty text, settle within5s. No opportunity blocked. Stop any unsuccessful check; never execute tool.
- OR-5: Whole invocation180s, each call45s/remaining global, confirmed cleanup before further calls, cleanup uncertain blocks. Auth/quota/rate restrictions blocked; unexpected execution/assertion fails. Never expose key/raw error/requestbody; never persist config. Zen unchanged.

Export from openrouter-live-policy.ts:
`selectCandidate(catalog:unknown):Candidate|null` where Candidate={id:string,prompt:number,completion:number} USD/token.
`runProfile(options):Promise<Report>` options={mode:"plan"|"run",apiKey?:string,fetchCatalog:()=>Promise<unknown>,performCheck:(candidate,name,context)=>Promise<Outcome>,now?:()=>number}; name stream|tool|cancel; context={signal:AbortSignal,timeoutMs:number}; Outcome={status:pass|fail|blocked,reason:string|null,cleanupConfirmed?:boolean}.

Report={schema_version:1,mode,status,selected_model:Candidate|null,selection_criterion:string,catalog_url:string,pricing_per_million:{prompt:number,completion:number}|null,requests_attempted:number,checks:Array<{name,status,reason}>,stop_reason:string|null,rust_model_handle_support_qualified:false}. CLI one JSON, exit0 successful plan or all3 checks, else1. Reasons finite/sanitized, no raw callbacks/errors.

Promise SDK `make()` exposes ai.llm.stream and ai.dispose. Tools ToolDefinition.make; required toolChoice={type:"tool",name}; generation={maxTokens:512}. Public events text-delta.text, tool-call.name/input, finish. Local cancellation may settle by throw or completion; restrictions override expected abort.

Implementer owns new rust/e2e/openrouter-live*.ts only. Reuse zen-live-runtime.ts unchanged if useful. Tester owns tests/openrouter-live*.test.ts. Do not edit briefs/tests/production or others' work. Focused+existing Zen tests from rust/e2e, focused lint/format, root bun run check; reviewer checks native request wiring. Run plan now; credentialed live awaits environment.
