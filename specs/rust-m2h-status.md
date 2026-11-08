# M2H opt-in parallel sessions

2026-11-08: experimental M2H accepted after independent testing and final affected review. Contracts: [implementation v1.2](rust-m2h-implementation-brief.md), [public tests v1.2](rust-m2h-tester-brief.md). Full Rust migration remains open.

Agent/serve accept `--max-active-sessions N`, N: 1–8/default 1. Distinct sessions can own executions concurrently; each session remains serial. Capacity includes drain reservations between executions. Enqueue remains admit-only at capacity, same-session steering joins ownership, and released capacity never auto-wakes unowned pending work. Shared JS calls remain serialized. HTTP drain correlation is session-scoped and preserves caller IDs. Interrupt is session-scoped; shutdown/fatal cleanup stops all owned work.

## Validation

- Rust fmt/check/all-target Clippy with warnings denied/release passed. Cargo test passed with zero built-in unit tests; public e2e covers behavior.
- Canonical root Bun check: 35/35 successful cached tasks.
- Retained M2A/M2B/M2E/M2F/M2G regression: 103 tests passed in 1158.362s on this release, exit 0; `logs/m2h-retained.log`.
- New parallel suite: 12 tests passed in 126.510s, exit 0; `logs/m2h-parallel-qualified.log`, copied from unique `/tmp/m2h-parallel-final2-qualified.log`.
- Affected HTTP multi-item drain and owned-drain close/EOF/SIGTERM/SIGKILL checks: 5 tests passed in 68.953s, exit 0; `logs/m2h-parallel-affected.log`.
- New coverage includes capacity/default/maximum, session isolation, independent budgets, real JS echo linkage, shared HTTP caller IDs, interruption, shutdown and restart without automatic execution. Earlier fixture ID/text mismatches were corrected to exact submitted payloads after analyst recheck; requirements were unchanged.
- Final read-only affected review PASS: both earlier coverage findings resolved; no production/test defects or implementation leaks found. Reviewer verified final source hashes and test log, without rerunning tests.
- CI includes the new suite; workflow YAML and registration validated. Remote CI not run. Loopback tests used authorized sandbox escalation; no external/provider/paid calls. Existing retained-suite Python ResourceWarnings are nonfatal.

Full suite command from `rust/`:

```sh
OPENCODE_RUST_BIN=/home/btnt51/ai/opencode/rust/target/release/opencode-rust OPENCODE_BUN=/home/btnt51/.bun/bin/bun OPENCODE_BRIDGE_HOST=/home/btnt51/ai/opencode/rust/bridge-host/main.ts PYTHONPATH=e2e python3 -m unittest test_m2h_parallel
```

## Artifact identity and scope

SHA-256:

- `agent.rs`: `18677727571c05a77038b9e4418da2ec2fa0d842eaaedcc1ed042223b451db0c`
- `serve.rs`: `3a8efcd920a54dc93f107d27669128c37824689af6b41a0123636958b02a60a9`
- Release binary: `812c82fcbf42e01c273c9a4709d89d9d7f5a544964ab6e0865a049d33d32ad6d`
- Final test source: `f1392b17d5d05e0ae6b620b47038c4a513f13a486d9b830f67024872e1864058`

This qualifies opt-in experimental native concurrency. Full V2 wire/Core joining/coalesced wake, full M0/M2 acceptance, broad plugin/tool coverage and migration/release gates remain open. No schema, bridge, TS runtime, Client or Protocol files changed. Fatal storage cleanup is reviewed statically; no new fault-injection interface was added. Shared workspace role separation does not provide strict OS source isolation.
