# RETAINED-COMPAT cross-accounting — implementation addendum v1.3

Replaces only COMPAT05 in paired v1.2; all other requirements stay unchanged.
Test-only correction: no production writes indicated.

Preserve original logical/managed claim and counters through two deterministic
public sequences:

1. Direct JSONL logical/managed agent: hold request1, confirm running steps1/
   physicalAttempts1. SIGKILL actual agent with stdin open; await death. Reopen
   physical/off: interrupted/restart, retained1/1 counters, no extra request.
   Reopen physical/managed: identical terminal state/counters, no resurrection.
2. HTTP logical/managed agent: same held request/counters. Send public close,
   observe acknowledgement and await shutdown. Physical/off: interrupted/shutdown,
   retained1/1 counters, no extra request. Physical/managed: identical state/counters,
   no resurrection.

Killing an HTTP supervisor does not prove SIGKILL of its owned agent. Never accept
either reason interchangeably. Initial physical/off execution cannot replace this
logical→physical case. Direct graceful close/EOF→managed remains recoverable when
no intermediate off reopen consumed the claim.

Tester ownership stays four dedicated M3A–D modules; make only necessary changes.
Preserve reviewed v1.2 coverage, source changes and frozen unrelated jobs. Require
exact histories/counters/request counts, affected validation and review.
