# RUST-M2C public amendment v1.5 — M2C-10

Prior requirements remain except the explicit full-profile policy and missing-call override below. Evidence: the single diagnostic reported LIMIT_EXCEEDED, steps1, one completed JS tool. Three previous paid requests remain recorded; no further diagnostic calls.

Native agent/serve accepts optional `--tool-policy auto|none|echo-once`, default auto. Missing, duplicate or unknown values exit2 before readiness/provider access.

| Policy | Request tool_choice | Enforcement |
|---|---|---|
| auto/default | auto every step | Existing behavior unchanged |
| none | none every step | Any emitted tool call =>PROVIDER_PROTOCOL before JS |
| echo-once | Step1 forced `{"type":"function","function":{"name":"echo"}}`; later none | First step requires exactly one structured echo call; later calls =>PROVIDER_PROTOCOL before JS |

Keep existing echo definition, call identity/schema validation, bounds and atomic persistence. Enforce policy before JS and before persisting a violating assistant span. Invalid echo arguments remain TOOL_FAILED.

Full harness profile uses none for stream/cancel (limits1/1) and echo-once for tool (limit2). Exact four choices: none, forced echo, none, none. Stream-only diagnostic intentionally retains auto/max1 and never qualifies. Other report fields, routing caps, deadlines and budgets remain.

Classification override: missing first call/plain assistant claim under forced echo is fail/provider protocol incompatibility. Wrong marker or empty assistant continuation after a valid call still gives tool evidence missing.

Only after checks/review, coordinator may make one fresh full profile<=4 requests. Three earlier paid requests plus this profile total<=7. Stop on failure; no new diagnostics, automatic retry or fallback. Full M0/full M2 remain open.
