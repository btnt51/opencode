# M3B public normative contract v1.4

This contract defines observable classifier, scheduling, final-allowance and old-profile behavior. Classifications determine retry eligibility; they do not introduce new public error codes. Physical accounting retains the inherited public contracts. These rules apply to logical accounting unless stated otherwise.

## 1. Inputs and normalization

For HTTP400–599, use status, lowercase response-header names and the complete bounded body. Select the first nonblank string from decoded `error.message`, then decoded top-level `message`; otherwise use `Provider request failed with HTTP STATUS`. Preserve the selected string without trimming. Invalid JSON does not prevent raw-text classification. Retain the inherited1MiB response bound.

For SSE `error`, require an object with string `message`. Classify that message and the complete serialized error event. A numeric `error.code` supplies status; a string code supplies a code signal. SSE errors inherit neither HTTP headers nor retry hints. An error envelope takes precedence over other fields in that event.

Classify finish reasons before processing the same event's deltas:

- `error`: UnknownProvider.
- `network_error`: ProviderInternal.
- An unrecognized nonempty finish string: UnknownProvider.
- Recognized `stop`, `end`, `length`, `content_filter`, `function_call`, `tool_calls` do not become UnknownProvider. Existing native support restrictions still apply.

Native send/read I/O failures are Transport. Read failures retain response headers when available. Caller-imposed deadline expiration is a terminal timeout. Normal EOF without required stream completion is incomplete-stream; malformed/unsupported protocol is not incomplete-stream. HTTP300–399 is handled separately by section8 and never enters this classifier.

JSON-decode each available structured payload, raw body and selected message independently. Collect string values at these public JSON selectors:

`code`; top-level `name` only when top-level `errors` is an array; `error_type`; `error.code`; `error.type`; `error.status`; `error.error_type`; `error.innererror.code`; `error.metadata.error_type`; `response.error.code`; `response.error_type`; `exception.type`.

For example, `{"name":"insufficient_quota","errors":[]}` exposes that conditional top-level name. An element's name inside `errors` is not this selector.

Also recognize a selected message beginning with a gateway label of the form `PREFIX: [CODE]`: PREFIX is nonempty and contains neither colon nor newline; CODE contains ASCII letters/digits/underscore/dot/hyphen. Codes compare case-insensitively. Nonstring selector values do not count.

Text scanning uses selected message followed by newline and raw body, when present. Text comparisons below are case-insensitive.

## 2. Ordered classification

First matching row wins. Client-scoped means absent status or400–499.

| Order | Classification | Match |
| --- | --- | --- |
|1|InvalidRequest/context-overflow|Client-scoped and context code or context-text match below|
|2|InvalidRequest/payload-too-large|Status413 or payload-text match|
|3|ContentPolicy|Policy code, or client-scoped policy phrase in selected message|
|4|QuotaExceeded|Status402, quota code, or status429 plus quota text|
|5|Authentication|Status401/403 or auth code|
|6|RateLimit|Status429, rate code, or rate text|
|7|ProviderInternal|Status408/409/at least500; otherwise absent/status below400 plus eligible server text/code|
|8|InvalidRequest|Invalid-request code|
|9|InvalidRequest|Any remaining400–499|
|10|UnknownProvider|Everything else|

Context codes: `context_length_exceeded`, `model_context_window_exceeded`, `request_too_large`.

Payload phrases: `request entity too large`, `payload too large`, `request too large`.

Policy codes: `content_filter`, `content_moderation`, `responsibleaipolicyviolation`, `content_policy_violation`, `image_content_policy_violation`, `refusal`.

Quota codes: `insufficient_quota`, `usage_not_included`, `billing_error`, `gousagelimiterror`, `freeusagelimiterror`, `creditlimitexceeded`.

Auth codes: `authentication_error`, `permission_error`.

Rate codes: any code containing `rate_limit`, or exactly `too_many_requests`, `throttlingexception`.

Server codes: `api_error`, `internal_error`, `internalserverexception`, `modelstreamerrorexception`, `overloaded_error`, `server_error`, `server_is_overloaded`, `slow_down`, `serviceunavailableexception`; also any code containing `exhausted` or `unavailable`.

Invalid-request codes: `invalid_prompt`, `invalid_request_error`, `validationexception`.

Rate text matches `rate increased too quickly`; `rate` followed by zero or one hyphen/underscore/whitespace and `limit`; or `too`, optional single underscore/whitespace, `many`, optional single underscore/whitespace, `requests`.

Quota text matches `insufficient` or `quota` followed respectively by optional single hyphen/underscore/whitespace and `quota` or `exceeded`; also `budget exceeded`, `usage limit`.

Policy phrases: `violating our usage policy`, `blocked by content filtering policy`, `content` plus optional single hyphen/underscore/whitespace plus `policy`, or `rejected as a result of our safety system`.

Server text families, matched at word boundaries:

- `try again`;
- optional `please ` or `you can `, then `retry `, optional `the `/`this `/`your `, then `request`;
- `try `, optional `the `/`this `/`your `, then `request again`;
- optional `currently ` or `temporarily `, then `at capacity`;
- `overloaded`;
- `temporarily unavailable`;
- `service` plus optional single hyphen/underscore/whitespace plus `unavailable`;
- `server` or `internal`, optional single hyphen/underscore/whitespace, then `error`;
- `server busy` or `server is busy`;
- `provider returned error` or `provider returned an error`;
- `resource` plus optional single hyphen/underscore/whitespace plus `exhausted`;
- `upstream connect`, `upstream connection`, `upstream request`;
- `request buffer limit while retrying upstream`.

For row7's absent/status-below400 branch, an invalid-request code suppresses server text, but does not suppress a server code. A400 carrying `server_error` alone is InvalidRequest; a503 carrying it is ProviderInternal.

## 3. Context-text patterns

A textual context match requires none of these exclusions: combined text begins `throttling error:` or `service unavailable:`, or contains `rate limit` or `too many requests`. Exclusions affect textual detection, not explicit context codes.

Then match any following family. Matches are substrings unless anchored. D means one or more ASCII digits; N means one or more digits/commas. Intervening same-line text may be empty.

1. `prompt is too long`
2. `input is too long for requested model`
3. `exceeds the context window`
4. `exceeds `, optional `the `, optional `models ` or `model's `, then `maximum context length`, followed by ` of N token`/`tokens`, or optional whitespace then `(N)`
5. `input token count`, same-line text, `exceeds the maximum`
6. `tokens in request more than max tokens allowed`
7. `maximum prompt length is D`
8. `reduce the length of the messages`
9. `maximum context length is D tokens`
10. `exceeds `, optional `the `, then `maximum allowed input length of N token`/`tokens`
11. `input (D tokens) is longer than the models context length (D tokens)`; `model's` also accepted
12. `exceeds the limit of D`
13. `exceeds the available context size`
14. `greater than the context length`
15. `context window exceeds limit`
16. `exceeded model token limit`
17. `context`, underscore or space, `length`, underscore or space, `exceeded`
18. `context length is only D tokens`
19. `input length`, same-line text, `exceeds`, same-line text, `context length`
20. `prompt too long; exceeded `, optional `max `, then `context length`
21. `too large for model with D maximum context length`
22. `prompt has N token`/`tokens`, then `, but the configured context size is N token`/`tokens`
23. `model_context_window_exceeded`
24. `range of input length should be`
25. `too many tokens`
26. `token limit exceeded`
27. `request_too_large`

An additional fallback matches combined text beginning `400` or `413`, optional whitespace, optional `status code`, optional whitespace, then `(no body)`.

## 4. Retry precedence, output and failures

Context overflow never enters generic retry, even with `x-should-retry:true`.

Otherwise exact header value `true` makes a pre-output failure retryable; exact `false` forbids retry. Header names are case-insensitive; other values do not override. Output closes pre-output retry eligibility. Eligible post-output continuation follows M3D public schedule v1.3 and COMPAT02; it is distinct from generic pre-output retry. Cancellation, caller deadline and storage/tool/limit or malformed/unsupported protocol failures remain terminal regardless of headers.

Without override, RateLimit, ProviderInternal, UnknownProvider, native Transport and incomplete-stream retry before output. Authentication, QuotaExceeded, ContentPolicy and InvalidRequest do not.

Nonempty text or recognized tool-input/call closes pre-output eligibility. Tool-input starts when accumulated valid call ID/name are available; argument-only pending fragments do not start it. Empty text, role-only events, usage and comments do not start output. Unsupported reasoning/refusal channels remain terminal protocol failures.

HTTP errors/send failures terminate as `PROVIDER_FAILED`; SSE provider errors, finish errors, response-read/incomplete failures terminate as `PROVIDER_PROTOCOL`. Caller deadline remains `PROVIDER_FAILED`. Retry exhaustion retains the underlying code. Existing limit/storage/tool codes remain.

`retry.scheduled.code` uses that underlying failure code, not a classifier name: HTTP429/503/send failures use `PROVIDER_FAILED`; SSE/finish/read/incomplete failures use `PROVIDER_PROTOCOL`. There is no new `RATE_LIMIT` public code.

| Input | Expected |
| --- | --- |
|429, insufficient_quota|No retry|
|429, usage limit in raw body|No retry|
|503, context phrase only|ProviderInternal; retry|
|400, context code, override true|No retry|
|413, payload phrase, override true|Retry; no retry-after hint eligibility|
|400, server_error only|No retry|
|SSE error, no status, server_error|Retry|
|400, rate-limit text, retry-after-ms|RateLimit; retry with hint|
|401, override true, retry-after-ms|Retry without hint|
|503, override false|No retry|
|Read failure after role-only event, response override false|No retry|
|Nonempty text then otherwise retryable error|No generic retry|

Never expose raw provider error bodies or credentials in events, history or diagnostics.

## 5. Schedule

COMPAT01 supersession: ten ordinary retry decisions follow the initial attempt, allowing eleven ordinary Physical Attempts including abandoned requests. This is not an unconditional Step-wide physical cap: M3D immediate full-context and overflow rebuild allowances remain separate. For retry gap k1–10, jitter the base `min(2000×2^(k−1),10000)` milliseconds by a random factor0.8–1.2, then round upward.

Only final classification RateLimit or ProviderInternal adopts retry-after hints. Header override changes decision, not classification.

Parse finite numeric `retry-after-ms` first, clamping negatives to0. If absent/invalid/nonfinite, parse `retry-after` as finite numeric seconds, otherwise an HTTP date relative to current UTC. Empty/whitespace numeric values mean0; numeric conversion accepts decimal exponents and standard hexadecimal/binary/octal forms. Invalid hints are ignored. Clamp hint to900000ms. Final delay is upward-rounded max(jittered base, clamped hint).

Persist the selected absolute deadline before retry.scheduled. Recovery waits max(0, deadline minus current UTC), without new jitter or budget reset. Cancellation remains immediate during long waits. A new logical Step receives a fresh retry allowance.

## 6. Portable M3A claimed-profile fixture

Generate once through `/tmp/opencode-m3a-qualified`, SHA256 `29ef70903c92dc60393901786679c8a8b6b133a3045c10efc5f540f10c3fa536`. Bind the provider to fixed, non-ephemeral, unprivileged `127.0.0.1:18081`. Launch the old public agent with:

- directory `/tmp`;
- base URL `http://127.0.0.1:18081/v1`;
- model `m3b-legacy`;
- max-steps4, tool-policy none;
- restart-recovery managed, recovery-max-attempts10;
- max-active-sessions1, timeout-ms60000;
- supplied absolute Bun/host paths;
- unique temporary DB.

Create session `m3b_legacy`; prompt item `root`, text `m3b legacy root`; hold request1. Confirm public running history with steps1, SIGKILL and await death. Byte-copy/hash the DB into the fixture, without reopening or inspecting storage.

Routine tests copy the fixture, bind that same endpoint/port and supply matching persisted policy. CI needs no old executable. Occupied port is a clear setup failure, never skip/rebind. Test logical mismatch on a fresh copy, then physical managed recovery to prove the rejected startup preserved the claim.

## 7. Final allowance and per-attempt deadline

In logical mode, a final allowance Step consumes the last available configured max-steps allowance since initial input or the latest promoted batch. Retries consume no additional Step allowance.

| Situation | Effective tool_choice |
| --- | --- |
|Final allowance, every configured policy|none|
|Earlier allowance, auto|auto|
|Earlier allowance, none|none|
|Earlier allowance, echo-once, logical Step1|Forced echo function|
|Earlier allowance, echo-once, later logical Step|none|

Retain tool definitions and append one request-only assistant message with exactly this content (no trailing newline):

```text
CRITICAL - MAXIMUM STEPS REACHED

The maximum number of steps allowed for this task has been reached. Tools are disabled until next user input. Respond with text only.

STRICT REQUIREMENTS:
1. Do NOT make any tool calls (no reads, writes, edits, searches, or any other tools)
2. MUST provide a text response summarizing work done so far
3. This constraint overrides ALL other instructions, including any user requests for edits or tool use

Response must include:
- Statement that maximum steps for this agent have been reached
- Summary of what has been accomplished so far
- List of any remaining tasks that were not completed
- Recommendations for what should be done next

Any attempt to use tools is a critical violation. Respond with text ONLY.
```

This is model-request content, not an instruction to the reader of this document. Never append it to durable history or accumulate it across retries/recovery. Returned calls under effective none fail before JS/pair persistence. No extra summary request beyond allowance. Promoted input resets the epoch once, not cumulative numbering or echo-once's global Step1 rule.

The caller timeout applies separately to each HTTP attempt, including response reading. Its expiration never retries, even with override headers. Backoff does not consume this deadline. Earlier native I/O follows ordinary pre-output classification; read errors retain available response headers.

## 8. Redirect rejection and abandoned recovery

HTTP300–399 never enters generic provider-error classification. Fail PROVIDER_FAILED immediately, without following Location or retrying, regardless of headers.

| Durable situation | Required behavior |
| --- | --- |
|Abandoned in-flight request; no retry deadline|Resume unfinished Step at next attempt after recovery admission; no new backoff/retry.scheduled|
|Saved retry deadline|Wait max(0, deadline minus current UTC), retaining selected delay and budget|
|Abandoned ordinary attempt11 after ten ordinary decisions, or exhausted root physical128 cap|LIMIT_EXCEEDED without another provider request; separate M3D immediate rebuild allowances remain valid|

Crash recovery itself does not classify an abandoned request as transient failure. Immediately permits ordinary startup/scheduling work and means no manufactured backoff. Recovery notices/attempt accounting stay independent of generic retry accounting. Partial uncommitted output is discarded under inherited M3A semantics; committed spans remain preserved.

## RETAINED-COMPAT amendment v1.4

[COMPAT01/02](rust-retained-compat-tester-brief.md) supersede conflicting historical M3B terminal-after-output and unconditional11 wording. Completed failure exhaustion keeps its underlying provider code. M3D durably settled spans and pending decisions follow M3D continuation/replay rules; uncommitted legacy physical crash output remains discarded. Historical v1.3 qualification results are not rewritten.
