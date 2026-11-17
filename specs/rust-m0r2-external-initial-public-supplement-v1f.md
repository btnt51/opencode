# Public tester supplement v1f — EX01–06

Clarifies v1–v1e; twelve-case oracle unchanged. Fresh unit-probe roots use
/tmp/opencode-local-external- prefix, separately from controller workspaces.
Persist each controller stdout/stderr, exit and structured result in immutable current
attempt evidence before assertions and workspace cleanup. Coordinator supplies
OWN_TEST_ATTEMPT=4 to the regression command; derive positive attempt identity from
that value and store evidence under specs/evidence/rust-m0r2-external-initial/attempt4-probes/.
Target child environment remains unchanged.

Parent child has exit/reap fields, no completedAt. For valid copied result require:
```text
copiedResult.completedAt ≤ parent.child.observedExitAt ≤ parent.child.reapedAt
≤ parent.evidenceCopiedAt ≤ parent.rootCleanup.startedAt
≤ parent.rootCleanup.completedAt ≤ parent.completedAt
```
For malformed probe, first validate normal base exit/reap/copy/root cleanup, then
independently require rejection of malformed copied result. Missing-end probe still
requires live timeout, recorded signals, bounded reap and root removal.

Negative SDK outcome is {_tag:"Failure",error:{_tag:"AISDK.InitError",providerID:"external-owned"}}.
External authorization URL may use HTTPS. Only decoded redirect_uri must be HTTP with
specified loopback host and validated numeric port. Never request authorization URL.
All three discovered tests must execute and pass their positive/negative oracles.
Unchanged TS can reuse strict3 through hash-bound strict4.json that explicitly records
the original successful compiler run. No repeated compiler execution is claimed.
