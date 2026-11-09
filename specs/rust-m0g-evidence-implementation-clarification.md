# Implementation clarification v1.3 — M0G evidence and timing

Task M0G-execution-restart-baseline; supplements original v1.0 and negative
v1.2 addenda. Requirements M0G04/G03.kill, G03.recovery and M0G06.N1.
All existing gates, ownership and fixture restrictions remain unchanged.

## Public crash chronology and termination proof

For G03 select the public lifecycle operation with request.operation="SIGKILL":
request.pid is a positive integer, primary_received:true, headers_sent:false;
response.exit_code:137 and signal_code:"SIGKILL". First primary receipt precedes
this operation; it precedes recovery reopen and second primary receipt. The
abandoned request links through received_operation_id and records
headers_sent:false, body_sent:false. No response escapes before the crash.

Separately require lifecycle request.operation="owner-reaped" for the same PID,
expected_sigkill:true, response.exit_code:137, signal_code:"SIGKILL",
graceful:false. Its report ordinal may follow recovery and terminal operations.
It proves actual termination and must not be used as the crash boundary.
Retain both chronological evidence and exit proof.

## Startup bound and external watchdog

N1 startup75s plus teardown10s means application completion within85s, measured
from external CLI launch through process completion and captured-stream closure.
External watchdog95s is a separate emergency cutoff. Completion between85s and95s
still fails the application bound. Reaching95s fails validation; emergency
termination never qualifies as application cleanup. Use a monotonic elapsed clock.

Retain exit1, empty stdout, sanitized failure, sentinel preservation, no publication
temporaries, complete owned process termination and required reaping. Missing or
inaccessible process identity evidence and matching zombie identities must not
silently become passing cleanup proof. Report unresolved observations for
coordinator review; root independently performs safe emergency cleanup.

Observed negative-focused-r2 terminated after85.691s because its test intervened
at85s; only N1 ran under failfast. The application did not finish by85s. This does
not identify the underlying cause or prove descendant cleanup. Root subsequently
matched ledger identities, signalled only those owned processes and verified all
absent; artifact m0g-negative-r2-owned-cleanup.json preserves this external cleanup
separately. N2/N3 remain unrun in that execution.

The fixed-full-r3 genuine baseline completed3cases/10clausesPASS167.334s, exit0,
errors[], cleanup true and source hashes unchanged. These positives do not waive
negative acceptance. Affected negative checks, full independent suite, required
checks and final review remain mandatory before M0G acceptance. Whole M0/M2/M3
and original M0–M8 obligations remain open.
