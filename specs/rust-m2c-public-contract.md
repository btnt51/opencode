# RUST-M2C public contract v1.1

M2A v1.2 and M2B v1.1 remain normative except these optional additions. Full M0/V2/full M2 acceptance remains open.

## M2C-01 Selection/CLI

`bun rust/tools/m2c-live.ts (--plan|--run) [--fixture-base-url http://127.0.0.1:PORT/PREFIX]`

Exactly one mode and at most one fixture flag. Override permits only HTTP, literal127.0.0.1, explicit port1–65535, no credentials/query/fragment. Default BASE https://openrouter.ai/api/v1. Catalog BASE/models; completion BASE/chat/completions. Run requires nonblank OPENROUTER_API_KEY before any catalog/setup; missing key blocked. Invalid arguments fail before network. Plan discovers catalog only. Harness never discovers/reads dotenv; operator may use authorized Bun env-file loading separately.

Fresh unauthenticated catalog; unchanged existing selectCandidate public policy: nonempty model ID, no :free ID, text input/output, tools/tool_choice advertised, finite positive prompt/completion USD/token prices. Ignore malformed entries. Rank sum(prompt,completion), then completion, prompt, lexical ID. A(1e-6,3e-6) loses to B(2e-6,2e-6). Catalog failure/no eligible candidate blocks without inference. Report source, criterion, ID and token/million prices, never hardcode a live winner.

## M2C-02 Native options

Optional agent/serve flags:

- `--max-steps N`: decimal1–4, default4.
- `--openrouter-price-cap PROMPT,COMPLETION`: exactly two finite positive USD/million numbers.

Invalid/missing/duplicate values exit2 before readiness/provider access. Cap adds exactly `provider:{sort:"price",require_parameters:true,allow_fallbacks:false,max_price:{prompt:P,completion:C,request:0}}` to every native provider request. Without cap behavior unchanged. No retries/fallbacks, max_tokens256. Configured step exhaustion LIMIT_EXCEEDED. Source for routing fields/units: [official OpenRouter provider routing](https://openrouter.ai/docs/guides/routing/provider-selection).

## M2C-03 Native path/budget

Run compiled serve through authenticated HTTP/SSE and fresh temporary data, real fixed JS echo, no TS AI SDK inference. Sequential stream/tool/cancel, fresh sessions/servers as needed with limits1/2/1. One admission/check, no retry/resume/replacement attempt; at most4 physical provider calls independently of accounting. Stop after first unsuccessful check. Child paths supplied as absolute OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, required only for run. Synthetic fixture credentials only in tests.

## M2C-04 Evidence

Stream: nonempty text.delta, execution.completed, matching persisted assistant text, steps1.

Tool: prompt requests echo({text:"M2C_TOOL_OK"}), then acknowledgment. Require real tool.completed content JS:M2C_TOOL_OK, matching persisted assistant-call/tool-result linkage, then persisted nonempty assistant continuation, completed steps2. Model merely claiming success never qualifies. Wrong marker/no tool/no continuation =>tool evidence missing; malformed provider protocol remains failure.

Cancel: interrupt immediately after first nonempty text.delta; interrupted/user within5s, durable interrupted status, no partial assistant span. Completion winning race =>blocked/cancellation opportunity unavailable.

## M2C-05 Deadline/cleanup

Whole invocation <=180s including catalog/setup/cleanup; reserve final10s cleanup. Each check <=45s and remaining work budget. Timeout cancels/interrupts work and prevents further requests. Close server, reap owned processes, remove temporary artifacts. Unconfirmed cleanup blocks and prevents next check.

## M2C-06 Reporting/privacy

One stdout JSON, no progress; exit0 successful plan/all checks, otherwise1:

```
{schema_version:1,mode:"plan"|"run",status:"pass"|"fail"|"blocked",
 selected_model:null|{id:string,prompt:number,completion:number},
 catalog_url:string,selection_criterion:string,
 pricing_per_million:null|{prompt:number,completion:number},
 requests_attempted:number|null,
 checks:[{name:"stream"|"tool"|"cancel",status:"pass"|"fail"|"blocked",
          reason:null|string,steps:number|null}],
 stop_reason:null|string,native_rust_qualified:boolean,
 full_m2_qualified:false,sdk_used:false}
```

Sum final public lastExecution.steps across started checks. If any started check's final accounting is unavailable after process/transport loss, report null for its steps and total requests_attempted, never guessed counts/zero. Accounting uncertainty blocks further checks and qualification, reason request accounting unconfirmed unless another established failure already explains termination. Native qualification true only after all three checks pass against default OpenRouter endpoints; fixture and plan always false. Actual provider failure cannot distinguish auth/quota: report provider unavailable, never invent cause.

Finite reasons: invalid arguments; OPENROUTER_API_KEY required; catalog unavailable; no eligible candidates; runner setup failed; provider unavailable; provider protocol incompatibility; stream evidence missing; tool evidence missing; cancellation opportunity unavailable; cancellation did not settle; request deadline exceeded; global deadline exceeded; request budget exceeded; native execution failed; cleanup unconfirmed; request accounting unconfirmed. Passing reasons null.

`sdk_used:false` refers to model execution through the TS AI SDK; the real SDK-backed JS compatibility host still executes the fixed tool. Key only in explicitly allowed child environment/Bearer provider request; never argv/report/catalog. No raw captured output/errors/bodies, user databases/config edits, parser relaxation or secret logging.

## M2C-07 Tests/qualification

Tester owns only rust/e2e/test_m2c_live.py and rust/e2e/fixtures/m2c/**. Python stdlib, public CLI/HTTP/SSE, temporary cwd/data, synthetic credentials, local fixture override. No external calls/real key/dotenv/production source/private helpers. Test catalog: `{data:[{id,architecture:{input_modalities:["text"],output_modalities:["text"]},pricing:{prompt:"0.000001",completion:"0.000002"},supported_parameters:["tools","tool_choice"]}]}`.

Run from rust: `PYTHONPATH=e2e python3 -m unittest test_m2c_live`. Deterministic fixture success never establishes live qualification. Include valid empty-choice usage after finish before DONE and failure/no-later-request/cleanup/secret cases. Main alone runs bounded credentialed profile after review. Required retained checks: M1 bridge/bootstrap, M2A and M2B suites; Rust fmt/check/Clippy/test/release and root Bun check.
