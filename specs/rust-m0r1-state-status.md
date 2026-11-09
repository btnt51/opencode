# M0-R1 CLI state — qualification pending

Task M0-R1-CLI-STATE, contractv1.3, R1S01–07. Scope: the fixed local-channel
service get/set/unset configuration and debug-path profile,78 scenarios/117
children. No application capture for this new profile has started; it is not
accepted. Full M0 and Rust parity remain open.

## Implemented and checked

Closed normal-entrypoint controller, source-selected dependency profile134/55/17,
per-scenario private state, before/after file observations and two registration
absence guards before/after every child. The v1.2 invalid-port fixture preserves
fullF with onlyport0, proving whole-object fallback without losing seeded bytes.

Strict/lint/PythonAST pass; canonical Bun check35/35 (all cached). Static matrix
counts78/117 match the public contract. Current harmless state preflight passes
all12 controls with134 dependencies and no appcases. Independent pre-capture
suite9/9 passes: public synthetics for78scenarios, behavioral mutations, negative
CLI/configuration and actual savedpreflight validation.

Fresh old runtime28 and coverage62 captures have the same observable stdout,
stderr, codes, flags and normalized114dependency records as their accepted
observations. Original28 adjudication passes; current old8/11/13 suites pass.
A subsequent3-line correction affects only newSTATE fixture seeding; its diff and
prior source archive are retained; reviewer confirmed that old captures remain applicable because only
new STATE fixture data changed. Any shared execution change requires fresh old captures again.
All26 previously accepted inputs remain byte-preserved.

## Required before acceptance

Capture-readiness review is CLEAR with a frozen v1.3 oracle and independent
literal selector anchors. Still required: actual117-child capture;
independent full adjudication; observed cleanup audit; durable source/fixture/code/
report/commit bindings; final evidence review. The raw outcomes remain unproven;
qualification is a separate scoped act. Logs/proofs live under
rust/target/qualification/m0r1-state-*.

Service lifecycle/discovery/channel migration, other CLI handlers, remaining
configuration/env/global actions/cardinalities, platforms, Rust counterparts and
all original M0-R2–R8 obligations remain open. Next work stays within M0-R1 CLI.
