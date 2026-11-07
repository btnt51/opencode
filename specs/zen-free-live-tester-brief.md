# Public tester brief v4 Zen free rotation

Own rust/e2e/zen-live-smoke.ts, rust/e2e/zen-live-policy.ts, rust/e2e/tests/zen-live-* only. First test plan then await authorization. No production reads/introspection. Public SDK API reference in zen-free-live-public-addendum.md remains applicable except old quota-stop policy. No live calls without coordinator allocation; sharedworkspace preserve others.

ZFL-1: Exactly --model ID or --rotate. Fresh https://opencode.ai/zen/v1/models. Eligible chat has numeric zero input/output, absent cache prices or object only numeric zero values, native endpoint https://opencode.ai/zen/v1 or https://opencode.ai/inference/openai/v1 (one trailing slash allowed). Rotate six unique eligible IDs sorted lexically; explicit mode never falls back. Unsafe entries excluded; no paid/historical/endpoint override.

ZFL-2: Anonymous public SDK, synthetic prompts, cache none; no tool execution/credentials/config/DB/project reads, identity/account/key/IP changes or CLI workaround.

ZFL-3: Six models/eight sequential SDK calls/360s including catalog/setup/cleanup. Each at most45s/remainingtime/512tokens. No retries/revisits, never ninthcall.

ZFL-4: Each model ordered stream/tool/cancel. Stream text+normalfinish; tool zen_probe exact {marker:ZEN_TOOL_OK}; abort on firsttext and settle5s. Early completion blocked, deadlineabort notsuccess; closeiterators/alwaysdispose.

ZFL-5 classifier: combine public message/body, lowercase, replace hyphens/underscores with spaces, collapse whitespace; match word-boundary phrases, in precedence:

1. Authentication tag or401/403: global/authentication.
2. freetiererror or free tier: global/free-tier.
3. Any phrase: account quota, account limit, account usage limit, quota for account, quota for this account, workspace quota, quota for workspace, organization quota, quota for organization, project quota, quota for project, shared quota, global quota, quota across all models, quota for all models, insufficient credits, insufficient balance, out of credits: global/quota.
4. QuotaExceeded tag, HTTP402, or quota exceeded/quota exhausted/quota depleted: quota; scope model if model quota/model specific quota/quota for this model/quota exceeded for model SELECTED_ID appears, else unknown.
5. RateLimit tag/HTTP429: rate-limit; same model phrases give model scope, else unknown.
6. Unrelated error: null.

Normalize selectedID identically, match literally and word/end-boundary. Global precedence even if model mentioned.

ZFL-6: Model/unknown quota advances next distinct candidate; model rate-limit advances. Global/unknown rate-limit stops. Remaining departed-model checks block; next starts all checks. No cross-model partial pass.

Pure public harness exports (import no I/O): selectCandidates(catalog:unknown,model:string|null):Array<{id:string,endpoint:string}>; classifyRestriction({tag?:string,message:string,body?:string,http_status?:number},model:string):null|{scope:model|global|unknown,category:string}. Null model selects rotation; unsafe entries [].

Output schema_version2 with mode/candidate_order/fixed budget/count/results/status/stop_reason/qualified_model/rust_model_handle_support_qualified:false. Each result model/endpoint/requests_attempted/status/three ordered{name,status,reason,error}; errors sanitized tag/status/scope/category only. Exit0 complete same-modelpass; invalid/preflight/ordinary failures fail; restrictions/budget block unless later model passes.

Offline cases: plain QuotaExceeded and402 allow next unknown-quota; account quota mentioning model stops; bare429 stops; free-tier beatsquota; unsafe costs excluded; unique six-model cap; no ninth call; partial cross-model results never pass. Run from rust/: bun test e2e/tests/zen-live-policy.test.ts. No dependency installs/mock gateway/livecalls. Ask public clarification if orchestration needs additional exported test-harness API; do not inspect production.
