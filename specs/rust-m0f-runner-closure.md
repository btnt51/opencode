# M0F runner permission integration — qualification

Accepted 2026-11-09 for the exact declared v1.3 reference profile.
Final independent review: CLEAR; no confirmed defects.

This v1.3 companion extends only M0F03.runner-gap in the historical
[public v1.2 profile](rust-m0f-public-contract.md). It preserves all other
29 clauses. The [public companion](rust-m0f-runner-public-contract.md) and
paired [implementation](rust-m0f-runner-implementation-brief.md) /
[tester](rust-m0f-runner-tester-brief.md) briefs define this deliverable.
The original [v1.2 acceptance](rust-m0f-closure.md) remains unchanged.

The pinned baseline is 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Bun 1.4.2 has SHA256
616f267a34278ff5ac282df37ffdfba1d7141f4f6926bca99af2cd6ef3ad32b1.
The declared Linux/euid1000 profile demonstrates real EACCES on an owned project
AGENTS.md, restores its unchanged bytes, and reopens the same SDK database.
The original pending prompt then delivers exactly once with restored instructions.
Raw SDK/event/hook/HTTP/provider observations and loaded-source provenance are
retained; no external model or credentials are used.

Root evidence under rust/target/qualification:

- m0f-runner-focused-r2: six clauses pass, exit0,43.17s.
- m0f-runner-full-r1: seven cases/30 clauses pass, exit0,161.986s.
- m0f-runner-static-r1: focused strict typecheck, build, lint and canonical
  bun run check pass; canonical35/35 tasks.
- m0f-runner-independent-final-r1: both modules,9/9 tests pass without skips,
  exit0,356.026s. Genuine operational/cleanup and provenance negatives retained.
- m0f-runner-qualification-final-r1.json:19 checks true; binds current
  production/tests/fixture and retained evidence hashes.
- m0f-runner-positive-cleanup-proof-r1.json and
  m0f-runner-negative-cleanup-proof-r1.json: runtime-namespace process absence
  and owned positive-state removal independently checked, no root signals.

Production hashes before/after both reference runs match current sources.
The earlier focused-r1 oracle failure remains retained and unaccepted.
Current genuine permission control supports denial; the unsupported-host dynamic
profile is untested. Conditional unsupported aggregation assertions do not count
as an executed unsupported-host qualification.

This is reference baseline evidence. It does not qualify native Rust Instructions,
close full M0, or advance the acceptance of whole M2/M3. The full migration scope
and remaining M0 work are retained in rust-m0-closure-ledger.md.
