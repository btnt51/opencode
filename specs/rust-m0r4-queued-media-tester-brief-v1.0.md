# M0.34.r04 public tester brief v1.0

MQ01 verifies the exact nine archived queued route IDs against the pinned inventory. MQ02–04 verify one selected submit, token and initial snapshot, status and resume, result and error per route. MQ05 verifies each cancel method or successful no-op. Compare the documentary wire against the supplied public cases, including error reason, URL and byte asset projections. The nine cards derive from source.

MQ06 observes MQ-FAL-RESUME-1 through the Fal Images public API. The managed receiver accepts exactly five requests: POST /fal-ai/flux/schnell with prompt Hi, GET /status/j1 for running resume, GET /status/j1 for completed refresh, GET /result/j1 for a URL image and PUT /cancel/j1. The local completed snapshot does not change. Report actual requests and scope times, and retain the separate worker receipts and token bytes.

The orchestrator takes --mode orchestrate, --result, --lifecycle and --token. Workers take --mode submit or resume, --origin, --token and --phase-result. Use two distinct and sequential processes, each awaited and bounded by 8s. Confirm the token did not exist before submit, was written by submit and matches the fresh read in resume. Report successful local cancel dispatch and remote outcome not observed. Require two real shutdown markers, an awaited listener stop and TCP ECONNREFUSED. Bounds and common public process setup are documented in the [public operation reference](rust-m0r3-openai-stream-public-operation-v1.0.md).

Tester writes only rust/e2e/tests/media-queue-lifecycle. Read approved public documents and manifest decode inputs only. Hash-only refs are opaque bytes. Submit the plan first, then await approval and gate dispatch. Do not contact providers or use credentials.
