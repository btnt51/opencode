# Native compaction adapter — design investigation

2026-11-09. Architecture recommendation only; no writer-ready boundary contract,
production change or acceptance. Complements rust-compaction-next.md.

Extract reusable Core-owned compaction strategy/state construction while retaining
the actual SessionCompaction.Service identity and complete existing interface.
Both ordinary Core and native host use the same editor/state registry. Core supplies
its current execution functions; native-host facade supplies Rust-backed ports.
A transform-only service stub or second independent registry is insufficient.

Preserve State ordered transforms, explicit/Scope disposal, reload and newest
applicable strategy precedence. Returning undefined declines; an accepted strategy's
Effect failure must not silently try an older strategy. Built-in native plugin
keeps trigger-first/endpoint-second behavior; arbitrary editor registrations use
the same lifecycle. The summary hook is not a native strategy substitute.

Host AI execution can use public LLMClient Effect operations/layer and
RequestExecutor.fetchLayer; a new Promise API is unnecessary. Recognized Responses
models and host-owned opaque model/prepared-request handles avoid serializing
functions/model objects/strategy closures. Rust supplies messages/options/real-user
history; host prepares the AI request and returns canonical replacement/usage.
Primary Responses transport must retain route and reuse the actual checkpoint.

Rust retains admission/scheduling/retry/interruption/durable installation/usage/
Instructions epoch/recovery. Host retains plugin callbacks and AI transport. No
TS SessionRunner or dependency from AI to Core. Pinned baseline is immutable.

Candidate paths: reusable packages/core/src/session compaction factory/state,
narrow existing Core/plugin wiring; rust/bridge-host/compaction.ts and dispatch/
lifecycle/Responses generation; new Rust compaction module and narrow history/
Instructions integration. Tests require dedicated disjoint modules/fixtures.

Exact contract still required before paired briefs/writers:

- Canonical request/replacement codec for media/provider metadata, opaque-handle
  ownership/release and cancellation lifetime.
- Stable validated route provenance linking preparation, checkpoint install and
  next primary request.
- Operation envelopes, terminal/cancel ordering, reload during invocation and
  structured sanitized error mapping.
- Full execution-port mapping for current Service methods and reentrant calls.

Manual success/failure/interruption/usage/provenance form the next coherent
qualification. Automatic overflow rebuild, broader transport, fork/move/revert,
remaining strategy compatibility and default activation remain mandatory until
separately implemented and qualified. This design does not close NI07 or M3.
