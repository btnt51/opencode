# RETAINED-COMPAT — implementation brief v1.1

Repair retained M3A–D qualification; stable COMPAT01–07. JSONL m2a/2, HTTP
m2b/2, schemas, errors, identities and accounting modes stay unchanged. M3D
public schedule v1.3/corrections v1.5 govern continuation and decision replay.
This explicitly supersedes conflicting M3B terminal-output/unconditional11 wording.

- COMPAT01: ten ordinary retry decisions followed by admitted ordinary attempt11,
  then crash: recovery fails LIMIT_EXCEEDED before request12, steps1 and
  physicalAttempts11. Completed failure exhaustion retains its underlying provider
  code. Immediate full-context/overflow rebuild allowances remain separate; no
  unconditional11 Physical Attempt cap. Preserve root128, admission-before-request,
  persisted deadlines and decision replay.
- COMPAT02: text/recognized calls end pre-output retry semantics, but eligible
  M3D post-output continuation remains. Partial EOF/interrupted provider streams
  settle failed output/tools once, schedule continue in the same Step, append the
  documented synthetic user, then use a distinct assistant identity. Completed
  tools never replay. Denial/exhaustion has no synthetic continuation. Preserve
  malformed/unsupported protocol, deadline, tool denial/interruption and other
  terminal protections. Correct both retained SSE-output and incomplete-EOF cases:
  one interrupted request plus one success means two Attempts, one Step and one
  schedule. Separate pre-output EOF/success plus post-output EOF/success totals four
  requests. Require exact synthetic text and next-request history order.
- COMPAT03: hold request1 through all31 steer acknowledgements; release and observe
  exact ordered batch. Hold2, crash, recover held3, admit user33, release3. Original
  root fails LIMIT_EXCEEDED with physical-mode steps3; user33 cannot join it. Its
  retained wake starts one distinct successor with initial promotion afterStep0,
  fresh steps1 and successful request4. Total4; root+31 inputs each once. Configure
  the case's caller deadline above its deliberate hold window; default5s is
  insufficient even with an explicitly held provider gate.
- COMPAT04: preset responses before interrupt/resume wake. Original period settles
  interrupted/user, distinct successor completes retained steer, queue stays parked;
  exactly two requests.
- COMPAT05: shutdown/death preserve managed recovery claims. Preserve existing
  direct graceful close/EOF→managed recovery tests and M3A02. Separately test
  SIGKILL with stdin open→physical/off (interrupted/restart)→managed inert, and
  graceful close/EOF→physical/off (interrupted/shutdown)→managed inert. Inertness
  follows intermediate off reopening relinquishing the claim, never shutdown alone.
- COMPAT06: instance.open setup accommodates inherited60s construction plus bounded
  transport/cleanup margin. Preserve exact reload replacement/stale-handle rejection.
- COMPAT07: preserve fragment fix6f7144842f, other parity obligations and unrelated
  M0 work. Acceptance requires affected/full retained checks and review.

Technical context: run_step checks root physical limit before admission but lacks
the exhausted abandoned-ordinary recovery guard. Restoration carries attempts,
retry decisions and rebuild flags; inspect compatibility restoration only if needed.

Production ownership: rust/cli/src/session_step.rs; narrowly agent/logical.rs only
if restoration requires correction. No broad refactors, API/generated-client/
dependency changes or SQL fixture manipulation. Tester owns four dedicated M3A–D
Python modules. Coordinator amends conflicting paired/public docs before writers.
No additional production correction is indicated by the v1.1 fixture/assertion
recheck; preserve the existing guard candidate while correcting tests.

Coordinator builds/freezes artifact and supplies absolute paths. Require fmt,
offline Clippy/workspace tests, canonical bun run check, affected cases, full
retained runtime and independent review. Record hashes/exits/counts/durations.
