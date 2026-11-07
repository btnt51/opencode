# RUST-M2C public amendment v1.4 — M2C-09

Prior M2C-01..08 remain. Add optional --stream-only, exactly once with --run only, alongside the existing optional fixture URL. It runs the existing stream check with max-steps1 and stops even on success. Default invocation remains the full stream/tool/cancel profile. Invalid combinations fail before network/setup; plan remains catalog-only.

Schema_version1 receives required additive fields:

```
profile: "full" | "stream-only"
checks[].native_error_code: null | "PROVIDER_FAILED" | "PROVIDER_PROTOCOL" |
  "TOOL_FAILED" | "LIMIT_EXCEEDED" | "STORAGE_FAILED"
checks[].tool_calls_completed: number
```

Profile defaults full; valid diagnostic is stream-only. Codes come only from observed public execution.failed events matching the active session/item; missing/unknown/unobserved codes remain null. Passing checks have null code. Count only observed matching tool.completed events, default0; never report tool content or arguments. A one-step diagnostic completing a JS echo before LIMIT_EXCEEDED reports code LIMIT_EXCEEDED and count1. No completion gives count0.

All existing selection/caps/token/deadline/cleanup/accounting/status rules remain. Diagnostic success exits0/statuspass but native_rust_qualified is always false for stream-only. Default full qualification conditions remain unchanged. Diagnostic failure exits nonzero and stops immediately.

After review, coordinator may run one diagnostic profile, at most1 physical request. Inspect its sanitized evidence before proposing any production/tool-policy change. Such a fix needs its own settled scope, tests and review before one fresh full profile at most4 requests. Across the two previous calls, diagnostic and future qualification, cumulative maximum is7 physical requests. No automatic retry/fallback, extra diagnostic request or raw output capture. Preserve previous failed evidence. Full M0/full M2 remain open.
