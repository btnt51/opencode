# RETAINED-COMPAT — implementation brief v1.0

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
  terminal protections.
- COMPAT03: hold request1 through all31 steer acknowledgements; release and observe
  exact ordered batch. Hold2, crash, recover held3, admit user33, release3. Original
  root fails LIMIT_EXCEEDED with physical-mode steps3; user33 cannot join it. Its
  retained wake starts one distinct successor with initial promotion afterStep0,
  fresh steps1 and successful request4. Total4; root+31 inputs each once.
- COMPAT04: preset responses before interrupt/resume wake. Original period settles
  interrupted/user, distinct successor completes retained steer, queue stays parked;
  exactly two requests.
- COMPAT05: direct-agent SIGKILL while stdin open produces interrupted/restart on
  physical/off reopen. Separate acknowledged graceful close/EOF produces
  interrupted/shutdown. Subsequent managed reopen resurrects neither claim.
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

Coordinator builds/freezes artifact and supplies absolute paths. Require fmt,
offline Clippy/workspace tests, canonical bun run check, affected cases, full
retained runtime and independent review. Record hashes/exits/counts/durations.
