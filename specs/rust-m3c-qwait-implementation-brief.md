# M3C waiter quota — implementation brief v1.0

QWAIT01–05 preserve M3C04/06. Frozen4ff failure remains unclassified;5000ms
provider deadline is a concrete precondition risk, not proven cause. Unchanged
focused reproduction passed in8.064s; failed full r5 remains failed evidence.

Own ONLY rust/e2e/test_m3c_execution.py (retained tester). No production/imported
M3B helper/NI/dependency/other-test edits.

QWAIT01: affected-case-only existing Client(timeout_ms=60000), all shared defaults
preserved. Provider gates wait65s; keep bounded control sequence below caller
window, explicitly release. Verify both held roots running before experiments.
QWAIT02: exact7 connected waiters+detachable8th, initialBUSY witness, disconnect→
released-slot witness, replacement→fullquota witness, ninthBUSY and rejected intent
before registration. AwaitIdle Session-scoped, quota process-wide.
QWAIT03: each witness/failure captures public histories/activeSessions, provider
arrivals/count, held release state, stage elapsed times, waiter pending/completed
status. Capture early HTTP errors/results, repeated/numeric/string IDs separately
via unique labels and exact correlation; no dictionary keyed solely by requestID.
QWAIT04: four A replies, B stillpending, then four B replies; admission-only parked,
rejected-intent history unchanged, no hidden wake. Onlyacceptedlaterintentresume
creates request3; final total3.
QWAIT05: early root terminal/detached/failed waiter invalidates fullquota precondition
and is reported directly. Healthy roots/eight admitted waiters with noBUSY require
product investigation. Never infercause fromtiming alone. Preserve originalfailure
ifdiagnosticsfail. Releasegates/closeconnection/joinworkers onEVERYoutcome.

Planfirst; syntax/affectedreview/rootfocusedruntime thenfreshrequiredfullqualification.
Bindallruntime to4ff SHA in qualification artifacts. No productionfix authorized.
