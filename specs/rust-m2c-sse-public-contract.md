# RUST-M2C public amendment v1.3 — M2C-08

All prior M2C v1.2 requirements remain. This amendment adds the documented OpenRouter Chat Completions accounting-frame shape. [Official streaming contract](https://openrouter.ai/docs/api_reference/streaming).

After accepting finish_reason stop or tool_calls, allow at most one subsequent choice-bearing accounting frame before DONE:

```json
{"choices":[{"index":0,"delta":{"role":"assistant","content":""},"finish_reason":"stop","native_finish_reason":"stop"}],"usage":{"prompt_tokens":8,"completion_tokens":4,"total_tokens":12}}
```

Every condition is required:

- Exactly one choice with index0 and finish_reason equal to the already accepted finish.
- Delta is an object with only optional role/content. Role absent or assistant; content absent/null/empty string. No tool-call field or other output field.
- Usage is a nonempty JSON object. Counters remain uninterpreted; this does not add usage accounting.
- Optional native_finish_reason is null/string metadata; it cannot substitute for matching finish_reason.
- No error payload, further model output, duplicate choice-bearing accounting frame or post-DONE data.

For a tool completion, both finishes are tool_calls. The accounting frame must emit no additional text delta, assistant message, tool call or provider request. Existing empty-choice usage support remains. DONE, EOF, bounds, body deadline and atomic persistence remain mandatory.

Validation: deterministic stop/tool/full-profile success using this shape and negative new text/tools/changed finish/missing, empty or nonobject usage/duplicate/error/malformed/post-DONE cases. Valid accounting plus DONE with body held open still expires at the existing body deadline without premature completion.

The earlier credentialed failure remains failed evidence: one request. After code checks/tests/review, the coordinator may make one fresh bounded qualification attempt under the existing authorization: fresh cheapest selection, capped prices, at most4 physical requests. No automatic retry/fallback or extra diagnostic request. Cumulative allowance across the failed and fresh attempts is earlier1 plus fresh<=4. Full M0/V2/full M2 remain open.
