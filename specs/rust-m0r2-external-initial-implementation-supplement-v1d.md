# Implementation supplement v1d — EX01–06

Root recheck after two failed strict gates. No production or accepted LOCAL writes.
All twelve cases and acceptance criteria remain unchanged.

1. Effect is available; the owned import link has the wrong directory layout. Replace
   only that owned scaffold entry and verify all five actual symlinks before freeze.
2. Public Integration.Attempt exposes url, not authorizationURL. Serialize attempt.url
   into the unchanged child outcome.authorizationURL. Give OAuth inputs the uniform
   public answer type Record<string,string> to avoid optional undefined union values.
3. Effect.promise rejection is a defect and escapes Effect.result. Use Effect.tryPromise
   for fallible probes; acquireUseRelease or ensuring must guarantee cancellation on
   success, typed failure, defects and interruption. Retain identity immediately and
   separate operation/cleanup errors. Cancellation precedes the normal refusal probe.

Public supplement v1d contains exact fields and paths. Reserve attempt3 before edits.
Complete own-file review before freeze; strict first, then required probes/readiness/
isolated operation/canonical/review. No target ran in attempts1–2.
