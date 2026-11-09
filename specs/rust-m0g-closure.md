# M0G execution/restart baseline — acceptance

Accepted2026-11-09 for the declared reference profile under paired v1.0 briefs,
negative-operation addenda v1.2 and evidence/timing clarifications v1.3.
Source snapshot:86d620b2f1. Baseline:
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, actual Bun1.4.2.

Final independent suite passed11/11 in716.928s, exit0. The separate final genuine
corpus passed3cases/10clauses in180.652s, exit0, errors[], cleanup true, and output
file exactly matched stdout. Strict TypeScript, three-entry Bun build and canonical
bun run check passed (35/35 canonical tasks). All nine production source hashes
match across these runs and the committed source; test/fixture hashes are bound
by rust/target/qualification/m0g-qualification-final-r4.json.

The three scenarios establish normal completion/graceful reopen, pre-output503
retry with Step/attempt identity and event ordering, and actual active SDK-owner
SIGKILL followed by automatic recovery and terminal reopen. Actual provider bytes,
public context/history, durable IDs, startup options and loaded-source provenance
are retained; auxiliary requests are classified separately. Baseline HEAD matches
the pin and tracked files remain clean.

Independent negatives cover supplied-executable startup timeout, genuine bootstrap
interruption, unusable inputs, dirty/extra/escaped/substituted workspace inputs,
publication failure and real permission-induced cleanup failure. Final direct
startup-timeout probe completed expected exit1 in75.172s without the95s watchdog;
all three identities were absent without coordinator signals. The full suite's
13 fixture identities were also absent without coordinator signals. Root restored
two N3 directory modes and removed only the owned leftover tree after termination;
application cleanup-failure reports remained unchanged. Actual ordinary-UID1000
Bun EACCES capability control is retained.

Final independent evidence review accepted this declared M0G profile with no
unresolved findings. Earlier failed or deliberately aborted runs remain historical
unqualified evidence. Runtime used synthetic loopback providers and isolated state,
without external model requests or user profiles. Shared role workspaces are not
claimed to provide strict OS source isolation.

This closes only M0G. Full M0, broader execution/crash/control/job scenarios,
native Instructions and whole M3 remain open. The original M0–M8 scope is unchanged.
