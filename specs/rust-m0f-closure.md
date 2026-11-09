# M0F reference corpus — acceptance

Accepted2026-11-09 for the exact declared profile in
[public contract v1.2](rust-m0f-public-contract.md), supported by paired
[implementation](rust-m0f-implementation-brief.md) and
[public tester](rust-m0f-tester-brief.md) briefs.

The deliverable is the CLI rust/tools/run-instructions-corpus.ts, its
instructions-corpus modules and independent rust/e2e/test_m0f_instructions.py.
It establishes reference evidence for entries/discovery, library unavailable
sources, native compaction checkpoints, forks, moves and revert chronology.
It does not implement or qualify native Rust Instructions.

The actual pinned baseline is3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a;
actual Bun1.4.2 SHA256616f267a34278ff5ac282df37ffdfba1d7141f4f6926bca99af2cd6ef3ad32b1.
Ten production files aggregate to
c4905fc9045de6870124b9e468d7645373f45692e21c1d92291ed7c2703fcdfa
(path/NUL/bytes/NUL in sorted order). Full-run before/after and current hashes
match. Final test SHA256 is
7ab4a7a3c08b9255bccd4ebfea22d0c1dbe793c2660195d068c789ade0d0ec3f.

Full execution:29PASS/0FAIL/1requiredUNPROVEN, exit3, errors[], successful
cleanup and file/stdout equality. Independent suite:8/8PASS331.787s, exit0,
including real fault/provenance/publication negatives. Final affected independent
review CLEAR; root Bun check35/35PASS3.521s. Detailed artifacts and their hashes
are bound by rust/target/qualification/m0f-qualification-final.json.

M0F03.runner-gap retains its required unproven reason for the declared profile;
no fake native target or library-only runner proof is accepted. Whole M0,
native Instructions integration, broader M2/M3 parity and every original M0–M8
obligation remain open. See [current status](rust-m0f-status.md).
