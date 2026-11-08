# M0E termination evidence — public tester brief v1.11

Stable M0E01–07 and public tester v1.10 remain in force. Public contract v1.2,
fixture contract v1.7, CLI, environment inputs and schemas remain unchanged.
Plan first; no production inspection/introspection/edits or external calls.

M0E06: full corpus includes intentional C09 SIGKILL. A forcibly killed process may
leave a start without exit. Verify actual termination for every recorded wrapper/
child identity, including entries whose latest phase is exit. Do not require all
latest phases to be exit. Missing exit alone neither passes nor fails cleanup;
surviving owned identities fail, confirmed absent identities are terminated.
Resolve possible PID reuse through identity evidence; never kill historical PIDs.
Keep normal-exit ledger consistency where applicable. Never synthesize exit rows.

Cleanup fixture still requires genuine close acknowledgement, deliberate nonzero
shutdown, overall fail/exit1/CLEANUP_FAILED, unchanged completed passing outcomes/
counts and truthful resource flags. Preserve operational/null-observation and all
other v1.10 assertions.

Coordinator supplies retained public ledger/audit for offline checking before live
validation. Own only test_m0e_corpus.py and dedicated fixtures/m0e. Existing unittest
command from rust/ remains; run affected checks before full suite. Report actual
results and sanitized failures. No public behavior, schema or deadline changes.
