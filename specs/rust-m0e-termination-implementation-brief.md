# M0E forced termination — implementation brief v1.11

Stable M0E01–07 and paired v1.10 remain in force; public contract v1.2 and
fixture contract v1.7 unchanged. M0E06 exit entries are diagnostic evidence, not
mandatory proof after intentional forced shutdown. C09 exercises SIGKILL; a
killed wrapper cannot record its own or its child's exit. The v1.7 exit-recording
requirement covers recordable normal/handled exits.

Check actual OS liveness for every recorded wrapper/child identity regardless of
latest phase. Missing exit after forced termination is acceptable only with actual
termination evidence. Never infer termination from missing rows, nor substitute
exit rows for liveness. Preserve identity/PID-reuse checks; never kill historical
PIDs. Preserve cleanup-fixture genuine acknowledgement, deliberate exit1,
CLEANUP_FAILED, unchanged completed clauses/counts and truthful flags. All other
provenance, operational, deadline, atomicity and phase evidence stays mandatory.

Ownership is test-only: test_m0e_corpus.py and dedicated fixtures/m0e. No production,
schema, flags, generator or application changes. First exercise checker against
retained ledger/OS audit, then affected negatives/full suite/review. Native build
resources are unrelated and must remain untouched. No essential ambiguity remains.
