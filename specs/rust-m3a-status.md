# M3A durable claims and managed restart recovery

2026-11-08: experimental M3A qualified by independent public tests and read-only review. Contracts: [implementation v1.3](rust-m3a-implementation-brief.md), [public tests v1.3](rust-m3a-tester-brief.md). Full M0/M2/M3 and the Rust migration remain open.

Agent and serve accept `--restart-recovery off|managed` (default off) and `--recovery-max-attempts N` (1–10/default10). Managed startup restores claimed busy periods after public readiness, including active roots and bounded drain reservations. Exclusive SQLite ownership prevents another live opener from recovering the profile. Waiting recovery respects the execution cap and remains owned for BUSY checks.

Physical request counts, allowance epochs, promotions, output and drain budgets survive restart. Committed assistant/tool spans are retained without replay; uncommitted effects can repeat. Completion, ordinary failure and user interruption release claims; shutdown preserves them. Off relinquishes recovery without provider calls, including with changed policy. Legacy profiles without checkpoints remain inert.

## Actual validation

| Check | Result | Local evidence |
| --- | --- | --- |
| New public recovery suite | 24 tests passed, 601.354s, exit0 | `logs/m3a-recovery-qualified.log` |
| Retained M2A/M2B/M2E/M2F/M2G/M2H | 115 tests passed, 1372.347s, exit0 | `logs/m3a-retained-qualified.log` |
| Independent-limit/drain-exhaustion and lost-response checks | 4 tests passed, 105.100s, exit0 | `logs/m3a-targeted-qualified.log` |
| Rust fmt/check/all-target Clippy with warnings denied/test/release | Passed, locked/offline; cargo test has0 built-in tests | Implementer check results; public e2e proves behavior |
| Canonical root Bun check | 35/35 successful cached tasks, exit0 | `logs/m3a-bun-qualified.log` |
| Review | Initial production review and affected coverage re-review passed; no remaining findings | Both v1.3 briefs and frozen diff reviewed |
| CI configuration | YAML and recovery-suite registration validated | `.github/workflows/rust.yml`; remote CI not run |

The new suite verifies default/off compatibility, legacy data, exclusive ownership, all graceful shutdown paths and SIGKILL, ten durable recovery attempts, exhaustion/reset, policy mismatch, waiting/active controls, committed tool linkage, partial-output exclusion, independent epoch/promotion limits, cumulative output/drain bounds, numeric drain exhaustion, HTTP correlation and exact history notice boundary. The retained HTTP response-loss fixture proves upstream admission before discarding the downstream response and asserting malformed same-item retry.

Both complete suites ran from `rust/` with:

```sh
OPENCODE_RUST_BIN=/home/btnt51/ai/opencode/rust/target/release/opencode-rust
OPENCODE_BUN=/home/btnt51/.bun/bin/bun
OPENCODE_BRIDGE_HOST=/home/btnt51/ai/opencode/rust/bridge-host/main.ts
PYTHONPATH=e2e
```

Those variables were supplied to each command. Commands: `python3 -m unittest -v -f test_m3a_recovery` and `python3 -m unittest -v -f test_m2a_agent test_m2b_http test_m2e_inbox test_m2f_drain test_m2g_steering test_m2h_parallel`. Unique completed logs: `/tmp/m3a-recovery-root-qualified.log`, `/tmp/m3a-retained-final-qualified.log`. Local socket tests used authorized sandbox escalation. No external/provider/paid calls or real user data. Existing retained-suite Python ResourceWarnings were nonfatal; the completed recovery run has no reader traceback.

## Reviewed static frontiers

`commit_span` atomically commits an assistant stop with phase done, or the complete assistant/tool pair with continuation/promotion checkpoint. A done checkpoint returns without another model request. Terminal persistence atomically retains a completed drain with root=null; successor admission, delivered increment and checkpoint commit together. Original public IDs remain independent of private correlation, and flushed public HTTP READY precedes the private recovery-release barrier.

Exact crashes inside these narrow commit/settlement boundaries are statically reviewed, not deterministically paused by runtime tests. No hidden fault/pause API was added. Fatal storage cleanup remains statically reviewed. Shared workspace role separation does not provide strict OS source isolation.

## Artifact identity

SHA-256:

- `agent.rs`: `c0e9b32506d706006c5d202f5cc3bacba1335e449b6c114b5834130a129ba173`
- `serve.rs`: `ce8faa0b4d7fdd85d3b9b9e79b022b353f8a0ec667b8fee135e59bd8a76734ec`
- `main.rs`: `9cb52f3552018e65b73b7c47a7960fc87d2701e9e7f2e2dab964bd03ea422a0a`
- Release binary: `29ef70903c92dc60393901786679c8a8b6b133a3045c10efc5f540f10c3fa536`
- New M3A test: `630bccba1a54d45d45d2a4f6879c4d2b289d9e9db71b2ffd605cc69bba815e7b`
- HTTP test module: `dd8d7d7c7fd2bd8383a8b9d39423cfdcce8a1c516dcd0616220b1dcc2f7c0b92`
- Opaque legacy fixture: `27e2cf3e56fe49ae1320393e26ab561a93391a679c59825bdb576072cf9d285d`

The legacy fixture was generated solely by the prior public CLI built from `348ab08701` (binary SHA `812c82fcbf42e01c273c9a4709d89d9d7f5a544964ab6e0865a049d33d32ad6d`). Public history confirmed running work and pending input under Session `legacy`, directory `/tmp`; after SIGKILL and process death, bytes were copied without reopening or inspecting storage. Routine tests use a fresh fixture copy; CI needs no old binary.

Only the completed runs above qualify the final artifacts. Earlier failed/interrupted runs were excluded; fixture corrections preserved the public contract. Contract v1.1 was separately committed as `df4b217c46`; subsequent v1.2/v1.3 amendments clarify public test operations without new runtime scope.

## Remaining migration scope

Full V2 wire/Core parity, same-session joining/coalesced wake, logical Steps/Attempts and retry parity, instructions/compaction, jobs/children, broad plugins/tools, full M0/M2/M3 acceptance, user-data migration and release gates remain open. This milestone uses isolated experimental profiles and does not switch the installed backend. No TS Core, Schema, Protocol or generated Client files changed.
