# M0F Instructions corpus — implementation brief v1.2

Implement reusable instructions-corpus against [public contract v1.2](rust-m0f-public-contract.md),
requirements M0F01–08. This is baseline evidence, not native Instructions work.

Production ownership: NEW `rust/tools/run-instructions-corpus.ts` and
`rust/tools/instructions-corpus/**` only. Never edit existing tools, application
sources, frozen inputs, tests, dependencies or briefs. Coordinator owns docs.

Implement deterministic runtime-free describe, exact CLI/catalogue, strict pinned
actual-loaded-source verification, raw-evidence report/aggregation, atomic output,
isolation and truthful bounded cleanup. Preserve M0E provenance/negative-fixture
principles without modifying that deliverable. Existing code may be investigated
as technical context; runtime evidence must come from pinned public interfaces.

Run seven cases and three proof lanes: exported Instructions library; real SDK
and authenticated assembled HttpApi; recognized Responses native transport.
Use exact public setup, library signatures, HTTP operations, native frames and
public Effect layers in the contract. No private service/LLM replacement or SQL.
Capture passive context/compaction hooks for semantics, routing-only model.request
fields, cloned http.request and actual wire separately. Never mutate hooks to
manufacture provenance or expand a transmitted body into fictional history.

Preserve entry limits/durability/chronology, unchanged deltas, native successful
and failed compaction epochs/checkpoints, newest-state older-cutoff forks,
movement chronology and committed revert reset. Keep actual IDs and raw evidence;
supplemental mappings do not replace observations. Thirty immutable clauses;
M0F03.runner-gap stays required unproven, not passed by library tests.

A full failure-free run therefore exits3; this does not close full Instructions,
M0 or M3. Future native comparison needs a separate explicit contract.

Do not install/fetch providers/models or read user profiles/.env. Use owned
loopback fixtures and synthetic credentials; child Bun --no-env-file. Await
scope/resource/process closure before removing state; report operational failures
honestly, preserving successful earlier observations and prior output on publication
failure. Root owns runtime; request focused checks through coordinator.

Delivery: new paths, focused type/lint evidence, coordinator-run genuine baseline
and negative cases, independent CLI/artifact tests and read-only review. No writers
begin until coordinator accepts contract and fresh tester plan. Tests belong only
to independent tester; do not inspect/edit them.

## Required runtime corrections v1.2

Enable discovery in isolated profiles; do not weaken absent AGENTS assertions.
Establish owned home/config/project/upward-discovery boundaries before imports.
Keep provider routing stable. M0F07 must distinguish fresh initialization from
legitimate retained pre-cutoff chronology: verify baselineB/noA, fresh hashB delta
without text, no new obsolete update, preserved prefix and removed selected suffix.
Do not modify baseline history or require unexposed metadata. After proved process
reaping, attempt owned-state removal independently of graceful acknowledgements;
keep false flags, original errors and honest state_removed. Do not rewrite passed
clauses when a global cleanup error occurs. Root runs affected02/06/07 and fault
checks, then full corpus/independent suite and affected review. No tests, baseline
or existing frozen inputs may be edited.
