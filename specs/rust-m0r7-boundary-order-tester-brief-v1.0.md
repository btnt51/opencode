# Public safe and idle ordering test receipt v1.0

Story 1-135 / M0.44.r07. Plan first, read-only audit. Read only explicitly approved public binding and receipt. Source/probe/log inputs opaque. Coordinator runs Bun from the bound pinned Core directory with exact argv `bun test --timeout 30000 --test-name-pattern FILTER test/session-runner.test.ts test/session-prompt.test.ts`. FILTER is the single regex supplied in the binding. Check no unselected results except skips.

- **SO01** Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, one test batch, exact Core base cwd and listed files. No production/test changes.
- **SO02** SO-COMP-before/between/after three names and SO-TOOLS. Receipt passes summarize prior to two ordered steers and active tools completing first.
- **SO03** SO-MOVE-BARRIER and SO-CONTROLS. The former establishes priority boundary at an earlier move. The latter expects unavailable compaction on empty history before later move without a model request; no successful summary is claimed.
- **SO04** SO-QUEUED-COMPACT, SO-NEXT-QUEUE, SO-QUEUE-PARK, SO-STEER-ORDER, SO-IDLE pass, covering queue parking, mixed steering order and steady idle drain.
- **SO05** Exact case ID/name array in binding, each once, eleven passes and zero fails, process exit0/no timeout/signal and reaped, operation within outer180s. Additional unselected cases may be skipped.
- **SO06** Input hashes stable, test runner cwd is pinned package, private loopback namespace and disposable root absent, logs identity output, providerMode scripted-in-process. Distinguish selected test assertions from an external trace. No apps or tests re-executed by tester.

Receipt includes task/schemaVersion/argv/cwd/inputIdentities/providerMode/cases/counts/process/logs/cleanup. Root absence is supplied by separate launcher receipt and verified by coordinator. Retained compressed logs are opaque to tester.
