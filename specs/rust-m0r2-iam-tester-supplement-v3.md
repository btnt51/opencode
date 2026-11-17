# Public tester supplement v3 — IAM01–06

All 16 cases and 13 expected requests are unchanged. For a TCP error received as
unknown, public TypeScript narrowing without casts is:

```ts
function tcpErrorCode(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null || !("code" in error)) {
    return undefined
  }
  return typeof error.code === "string" ? error.code : undefined
}
```

Record the projected code; require exact `code === "ECONNREFUSED"` for listener
refusal. Undefined, nonstring and other codes fail. Retain the validated numeric
port, real TCP connection, timestamps, bounded cleanup and first-failed-gate STOP.
Update attempt-specific evidence identifiers to the coordinator's reserved
attempt3. Strict typecheck must pass before readiness or target operations.
