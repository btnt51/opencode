# Public incomplete continuation receipt v1.0

Story 1-148/M0.45.r04. Read-only approved receipt and binding audit. Source/logs opaque. No test execution by auditor.

- **IS01** IS-PARTIAL `continues an incomplete stream after observable text`: two requests, original partial error record, synthetic request, separate completed assistant; replay keeps projection.
- **IS02** IS-ACCOUNTING `shares retry accounting and assistant identity across transparent retries and partial continuations`: 11 requests/10 scheduled retries/6 failed assistants/5 synthetic continuations; transparencies retain, post-output continuation changes the assistant identity.
- **IS03** Exact synthetic text The previous response was interrupted. Continue from where you left off without repeating completed content. No description.
- **IS04** Source selected tests supply no usage receipts, no observed claim for partial cost or counters outside Step and Physical Attempt.
- **IS05** One `bun test --timeout 30000 --test-name-pattern FILTER test/session-runner.test.ts` from pinned Core. Exact two titles joined |. 2 pass,0 fail, private loopback, exit0/reap/no timeout or signal, no owned root after launcher.
- **IS06** Input identities, terminal/log result and canonical35/35. No actual external timing, continuation-rejection, restarts or all variants claim.
