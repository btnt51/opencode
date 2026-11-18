# Implementation operational supplement v1f — XM01–06 unchanged

Analyst rootrecheck found2ownexit masks: entrypoint catches SystemExit(main()) and
dispatch BaseExceptioncollector swallows143/130. Use ordinaryExceptionboundary or
explicitSystemExitrethrow; do not maskanyexit. Guaranteedwatchjoin/persistence and
knownrootcleanup remain; diagnosticsneverreplacependingsignalexit. Others inspected
collectors don'twrapdispatch; proofhandlerrethrows. Auditcompletepathbeforefreeze.
Preserve strict3actualPASS withtypedinputhashes; readiness3historical, CLI1notaccepted.
Currentreadiness/launcherparse/hash/exit0 required4. Existingaccepteddispatch3tests
reused, no newgenericprobes/Original. XM01–06/oracle/deadlinesunchanged.
