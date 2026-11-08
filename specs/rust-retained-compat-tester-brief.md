# RETAINED-COMPAT — public tester brief v1.1

Stable COMPAT01–07; plan before edits. Use public JSONL m2a/2, HTTP m2b/2 and
host operations with synthetic loopback providers and temporary profiles. Existing
M3A/B/C contracts apply with amendments below; M3D public schedule v1.3 and public
corrections v1.5 govern continuation/history. Conflicting M3B terminal-after-output
and unconditional11 Physical Attempt expectations are explicitly superseded.

- COMPAT01: ten ordinary failures, held admitted attempt11, direct crash, await
  death, managed reopen. Original root fails LIMIT_EXCEEDED with logical steps1,
  physicalAttempts11, exactly11 provider requests and no12. Completed exhaustion
  retains underlying failure code. Immediate rebuild allowances and root128 remain;
  eleven is not a universal Physical Attempt ceiling.
- COMPAT02: preset success responses before releasing failures. Partial text then
  incomplete EOF/eligible interrupted provider stream continues in one Step/two
  Attempts. Require retry.scheduled attempt2/retryAttempt2/mode continue with
  underlying code. History has failed partial assistant, exact documented synthetic
  user and distinct successful assistant; next request includes them in order.
  Recognized complete valid echo settles once with linked result and never replays.
  Pre-output incomplete streams retry. Preserve terminal malformed/unsupported
  protocol, caller deadline, forbidden/interrupted tools, veto and exhaustion cases.
  Correct both retained post-output SSE and partial-EOF cases. Each uses one
  interrupted request plus one preset success: completed/settled, steps1,
  physicalAttempts2, one schedule with code PROVIDER_PROTOCOL. A separate pre-output
  EOF/success plus post-output EOF/success totals four requests. Exact synthetic:
  "The previous response was interrupted. Continue from where you left off without repeating completed content."
- COMPAT03: physical mode max-steps4/tool-policy none. Hold request1 until31 steer
  acknowledgements, release/verify ordered promotion, hold2, crash, recover held3.
  Admit user33, release3. Original root fails LIMIT_EXCEEDED, held snapshot steps3,
  no original-root request4/user33 promotion. Distinct successor promotes user33
  once, itemIDs:["user-33"], afterStep0, fresh steps1, successful request4. Settled
  history root+31 inputs+user33 each once; total4 requests. Do not require logical-
  only attempt fields in physical mode. Explicitly configure the case's caller
  deadline above the complete deliberate hold window; default5s is insufficient.
- COMPAT04: preset responses before interrupt/resume. Result {interrupted:true},
  original settled period interrupted/user, distinct completed steer successor,
  queued input still pending, exactly two requests.
- COMPAT05: preserve direct graceful close/EOF→managed recovery: shutdown retains
  the claim and managed reopening recovers. Separately SIGKILL actual agent with
  stdin open, await death→physical/off: interrupted/restart, no request→managed
  inert. Separately graceful close/EOF→physical/off: interrupted/shutdown→managed
  inert. Intermediate off relinquishes the claim. Never interchange reasons.
- COMPAT06: bound instance.open setup above60s with documented cleanup/transport
  margin. Retain reload replacement behavior and exact stale-handle rejection.
- COMPAT07: preserve argument-fragment and every other retained assertion. Await
  matching terminal, period settlement and settled history before final counts.

Allowed writes: rust/e2e/test_m3a_recovery.py, test_m3b_retry.py,
test_m3c_execution.py, test_m3d_recovery.py only. No production inspection, SQL,
opaque-fixture modification or external services. Gates release explicitly and
clean up on all outcomes; caller deadlines must cover deliberate holds.

Python stdlib; coordinator supplies OPENCODE_RUST_BIN, OPENCODE_BUN,
OPENCODE_BRIDGE_HOST. From rust/: PYTHONPATH=e2e python3 -m unittest -v
test_m3a_recovery test_m3b_retry test_m3c_execution test_m3d_recovery.
Coordinator owns runtime runs. Report public failures, hashes and actual results.
