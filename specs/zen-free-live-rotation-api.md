# Public orchestration harness addendum v4.1

Applies to both v4 briefs. Test ownership and live authorization unchanged. Public exports from rust/e2e/zen-live-policy.ts; import performs no I/O:

```ts
type Candidate = { id: string; endpoint: string }
type Evidence = { tag?: string; message: string; body?: string; http_status?: number }
type Outcome = {
  status: "pass" | "fail" | "blocked"
  reason: string | null
  error?: Evidence
}

export async function runRotation(
  candidates: Candidate[],
  performCheck: (
    candidate: Candidate,
    name: "stream" | "tool" | "cancel",
    context: { signal: AbortSignal; timeoutMs: number },
  ) => Promise<Outcome>,
  options?: { now?: () => number; startedAt?: number; mode?: "model" | "rotate" },
): Promise<RotationReport>
```

RotationReport is the v4 schema-version-2 object. Defaults now=Date.now, startedAt=now(), mode=rotate. Deadline startedAt+360000; runner supplies its pre-catalog start.

Deduplicate candidate IDs preserving supplied order; cap six, or first only in model mode. Each callback is one attempt, maximum eight; invoke sequentially once per check/model. timeoutMs=min(45000,deadline-now()), provide actively enforced AbortSignal. Never launch after global deadline. Callback consumes at most one SDK stream without retries and honors cancellation; entrypoint owns final disposal.

Classify supplied public evidence before continuation; restrictions override callback status. Model/unknown quota and model rate-limit advance; global or unknown rate-limit stops. Otherwise fail/blocked stops; pass advances same-model check. Unattempted checks remain blocked. Three same-model passes qualify.

Rejected callbacks become finite sanitized ordinary failures, never include exception text. Request deadline fails; global deadline blocks. Late completion cannot alter a returned report or launch more work. Empty candidates fail preflight with zero calls.

Offline tests use scripted public callbacks and injected now, without a mocked gateway. Cover unknown-quota A then passing B, global stop, maximum eight callbacks/six unique models, duplicate IDs, cross-model partial passes, rejection without text leakage, expired global deadline/no further calls, and import without network or callbacks.
