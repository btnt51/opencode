# Native Instructions — implementation brief v1.3

Implement NI01–08 under rust-native-instructions-public-contract.md v1.3;
unchanged activation/discovery/rendering rules remain normative. Staged profile
only; whole Instructions/M3/default parity stays open.

NI01: preserve opt-in/default-off, explicit logical mode, config resolution,
off errors and recovery compatibility; historical missing profile means off.
NI02: authoritative entries, one blob payload per hash, hash-only initial/current
maps/epoch/revision. Original property order belongs in blob payload; canonical
sorting only hashes. Apply first-durable-insert and same-observation last-source
rules. No duplicated dereferenced values in state/claims or redundant tombstones.
NI03: initial before-delivery preparation, then fresh observation/context during
subsequent attempt preparation INCLUDING generic retry and managed recovery.
Initial revision1/no chronology; nonempty deltas increment/freeze atomically.
ObservedA/unobservedB must yield epochA plus updateB at next preparation. Already
committed B never duplicates after restart. Preserve native M3D durable counters;
reference transient preparation is not restored solely because counters persist.
Actual public retry/restart reference evidence required before affected acceptance.
NI04: exact supported source keys/order/built-ins/discovery/hashing/rendering.
NI05: genuine unavailable-source handling; initial pending/no attempt/revision,
later retain previous values. Real unprivileged baseline evidence required;
never manufacture baseline503 evidence.
NI06: object-map delta/literal removed; full accepted JSON including lone UTF-16
surrogates, binary64 normalization, normalized serialized limits. Audit parse→
validation→storage→render→output. No lossy values/sentinel strings or arbitrary
rejection to accommodate native parser; preserve other commands' semantics.
NI07: compaction/fork/move/revert, producers/plugins/physical mode/default
activation remain explicitly pending and mandatory.
NI08: actual public wire probes, storage/restart/retry tests, retained checks
and independent review.

Production ownership: new rust/cli/src/instructions.rs, optional
agent/instructions.rs; narrowly scoped new JSON-codec modules under rust/cli/src;
lib.rs/agent.rs/agent/execution.rs/agent/logical.rs/serve.rs integration plus
necessary existing ingress/egress integration only for NI06. Narrow required pinned
Cargo/lock changes allowed. Return boundary plan with EXACT proposed integration
paths BEFORE resuming ambiguous JSON/storage work; coordinator settles scope.
No M0F/existing tests/frozen artifacts edits. Tester owns dedicated new NI tests.

Root supplies actual pinned wire results before acceptance. Static checks only
until root authorizes runtime/builds; separate native-instructions target, never
overwrite4ff/a24 accepted/historical binaries. Preserve other work. Public SDK
bootstrap/operation details remain in the normative public contract.
