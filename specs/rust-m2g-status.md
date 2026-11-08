# M2G native user steering

2026-11-08: experimental native steering qualification passed; full M0/M2 and V2 parity remain open. Contracts: [implementation v1.2](rust-m2g-implementation-brief.md), [public tests v1.2](rust-m2g-tester-brief.md).

Rust supports `session.steer`, pending delivery updates and `session.inbox.list`. An idle steer wakes its target; active same-session steers promote as an atomic admission-ordered batch only after a complete assistant/tool-result span. Queues remain parked mid-execution. Each batch resets one step-allowance epoch, while physical request counters stay monotonic. The 32-user-promotion execution budget includes initial delivery; echo-once applies only to physical request 1. Drain budgets still count execution starts.

## Final-build evidence

- Qualified steering suite: **20 tests passed in 262.965s, exit 0**, `logs/m2g-steering-qualified.log`. Includes whole initial-batch rejection via resume/update, singleton fit, HTTP delivery validation, raw wire ordering, actual JS tool/continuation, promotion/history bounds, interruption and real process death.
- Repeated M2A/M2B/M2E/M2F regression suite: **83 tests passed in 869.716s, exit 0 on the final binary**, `logs/m2g-retained-qualified.log`. The earlier 83-case pass in 851.486s predates the transaction correction and is retained only as historical evidence.
- Rust fmt/check/all-target Clippy with warnings denied/test/release passed on the corrected source. Cargo test contains zero built-in unit tests; behavior is tested by public e2e.
- Canonical root Bun check passed 35/35 cached tasks. CI YAML parsed and includes steering tests; remote CI was not run.
- Final affected review passed with no remaining findings. Initial user delivery, inbox consumption and running marker commit in one transaction; boundary promotion retains the current marker. Transaction-interior crash injection was not performed.

Hashes:

| Artifact | SHA256 |
|---|---|
| agent.rs | `9d45f9365b7f7e490339c8dd899cbd6a739e73a23a518850b1df5d1176da1cd3` |
| serve.rs | `0ba3b9d082448d4849f54c7db49032673a2ef6dcdccc9c04d0063c24c7a38d2b` |
| release binary | `281552fb816b417ba7e10669310dc3b96e8dc6d1811ae5c28fce9e7617244398` |
| steering tests | `9da9a906a1f8e3c3f19aad9031836606f9355d49e4511aede4eb9dde69c165d1` |

## Scope and corrections

Analyst v1.2 corrected test observation selection: root-scoped wire ordering, durable user-interrupt versus active-process-death provenance, and empty versus physical-step-2 deltas. Production behavior was not weakened to satisfy those tests. Review then found and corrected an initial-delivery transaction regression; all final-build results above distinguish that correction from earlier runs.

Legacy history shape is preserved; the separate inbox listing exposes queue/steer modes. Persistent modes reuse the isolated v1 schema, but full user-data migration/downgrade qualification is not established. Failure/interruption/restart never auto-wake retained steers. No bridge/client/Core/Protocol files changed. Full V2 control/compaction/move semantics, parallel sessions and V2 wire parity remain open. Loopback tests required authorized sandbox escalation; no external/provider/paid calls. Existing retained-suite Python ResourceWarnings are nonfatal.

Machine-readable final evidence: `logs/m2g-report.json`. Full M0/M2 and the overall Rust migration remain unfinished.
