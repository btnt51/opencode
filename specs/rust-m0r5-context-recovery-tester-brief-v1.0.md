# Public continuation-rejection receipts v1.0

Story 1-149/M0.45.r05. Read-only approved binding and selected-test receipt. Raw pinned inputs opaque. No runtime execution by auditor.

- **CR01–02** CR-RECOVER `immediately rebuilds once after explicit continuation rejection`. Two calls, no scheduled retry, final assistant stop/Recovered.
- **CR03** CR-CAP `bounds repeated continuation rejection to one immediate recovery`. Two calls then terminal failure, no scheduled retry or third call.
- **CR04** CR-CHECKPOINT `clears a rejected checkpoint before the runner retries full`. Controlled transport observes absent/candidate/absent, two connections, first closed once. This is transport, not storage checkpoint scope.
- **CR05** One bound `bun test --timeout 30000 --test-name-pattern FILTER test/session-runner.test.ts test/session-model-transport.test.ts`, joining exact case names by |, from pinned Core. 3 pass, 0 fail, natural exit0 and reap, no signal/timeout, outer180, private loopback and owned root absent.
- **CR06** Verify exact case selection, immutable input identities, compressed log binding, process and canonical35/35. No broader payload/restart/overflow claim.
