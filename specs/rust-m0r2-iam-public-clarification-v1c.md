# Public clarification v1c — IAM05

The oracle is unchanged. AbortController/Effect.runPromise signal alone does not
guarantee a hard 10s close deadline because finalization may be uninterruptible.

Supply two persistent per-case marker paths to the child as IAM_SCOPE_START and
IAM_SCOPE_END, outside the root removed by cleanup. Before outer Effect.scoped
closes, await publication of complete JSON `{caseID,startedAtEpochMs:Date.now()}`.
Immediately after actual runPromise settlement, publish
`{caseID,closedAtEpochMs:Date.now()}`, before assertions/receiver cleanup. Named
`write` from `bun` is allowed; never fire-and-forget marker writes.

Public operation shape:
```ts
operation.pipe(
  Effect.ensuring(Effect.promise(async () => {
    await write(startPath, JSON.stringify({caseID,startedAtEpochMs:Date.now()}))
  })),
  Effect.scoped,
)
```
Write the end marker only after awaited runPromise settles, including rejection.
The parent polls these owned files nonblockingly while the child is alive,
validates caseID/timestamps, and enforces missing end at start+10000ms using
bounded owned process-group TERM/KILL/reap. Earlier native180/full210 deadline
wins. Forced termination/missing markers fail; they never count as graceful
scope-close PASS. Preserve first failure and cleanup failure separately.
No extra handshake or SDK call is required; markers survive root cleanup.
