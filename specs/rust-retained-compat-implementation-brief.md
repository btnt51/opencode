# RETAINED-COMPAT — implementation brief v1.2

COMPAT05 is superseded by the [v1.3 addendum](rust-retained-compat-cross-accounting-implementation-brief.md).

Stable COMPAT01–07; replaces v1.1. This round corrects public test coverage only:
**no production writes indicated**. JSONL m2a/2, HTTP m2b/2 and host operations
remain unchanged. M3D continuation supersedes obsolete M3B terminal/discard rules.

- COMPAT01: preserve corrected abandoned ordinary attempt11 recovery: ten ordinary
  decisions, steps1/physicalAttempts11, LIMIT_EXCEEDED before request12. Completed
  exhaustion keeps underlying code; separate immediate rebuild allowances/root128
  remain. Existing guard candidate is frozen.
- COMPAT02: preserve distinct chains, without replacing them with simpler cases:
  M3B pre-output EOF→success is one Step/two Attempts, retry; M3B partial EOF→success
  is one Step/two Attempts, continue. Combined independent sessions total4 requests.
  M3D HTTP503→partial EOF→success is one Step/three Attempts with schedules
  attempts/retryAttempts[2,3], modes[retry,continue]. M3D completed echo Step1→partial
  EOF Step2→successful continuation Step2 is two Steps/three Attempts, committed
  echo call/result once. Same-attempt echo+partial is optional and cannot substitute
  for prior-Step coverage. Require failed spans, exact synthetic user, distinct
  assistant IDs and ordered next-request history, with applicable tool results.
  Preserve corrected SSE cases, terminal protections, veto/exhaustion.
- COMPAT03: preserve explicit gates, case-specific300000ms caller deadline,
  original-root steps3/LIMIT_EXCEEDED, distinct user33 successor, one initial
  afterStep0 promotion/fresh steps1, total4 requests.
- COMPAT04: preserve responses preset before wake, interrupted/user original,
  distinct successful steer period, parked queue and two requests.
- COMPAT05: shutdown/death preserve managed claims. Direct close/EOF→managed remains
  recoverable. Separate SIGKILL→physical/off gives restart, graceful→physical/off
  gives shutdown; later managed inertness follows off consuming the claim. Explicit
  close must send public close and observe acknowledgement before exit; EOF closes
  stdin without close. An EOF-only helper cannot exercise both.
- COMPAT06: preserve bounded instance.open construction above inherited60s plus
  cleanup/transport margin, exact reload replacement/stale-handle rejection.
- COMPAT07: preserve fixed fragments, opaque fixtures, all retained assertions and
  unrelated active work. No unrelated M3D rewrite.

Tester owns only four dedicated M3A/B/C/D Python modules. Implementer retains
production ownership, with no correction indicated this round. No SQL manipulation,
API/dependency/generated-artifact changes. Coordinator saves both v1.2 briefs first.
Review actual scenario chains, counts/accounting, synthetic/history and distinct
close/EOF stimuli. Require affected checks, full retained suite, independent review
and actual hashes/exit/count/duration. Existing Rust/Bun checks remain evidence
for unchanged production; preserve active M0 jobs/artifacts.
