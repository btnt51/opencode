# Implementation supplement v1g — EX01–06

Root recheck after failed attempts3–4: missing-end controller calls datetime.fromisoformat
without its own import. Generated child imports do not bind parent names. Correct the
controller binding and retain timestamp assertions. Review owned Python entrypoints,
branch names/imports, attempt identity, root prefixes, receipt paths and reused strict
validation. Origin verification must apply whenever reuse is declared, including
attempt5+, rather than conditional on attempt4. Production/accepted-driver writes NONE.
No oracle change: twelve cases, three regressions, actual10s watchdog and TERM→KILL,
observed exit/reap/root removal remain. Strict3 exact typed hashes reusable; fresh Python
hashes/three regressions/current readiness required. No Original evidence yet.

Coordinator regression receipt exposes executedTests, passedTests, failedTests, errorTests,
and skippedTests from actual unittest summary. Acceptance requires executedTests>=3,
passedTests==executedTests, all failure/error/skip counts0, verdict PASS and exit0.
