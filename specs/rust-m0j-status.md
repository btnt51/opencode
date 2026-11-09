# M0J provider/media declarations — status

Accepted2026-11-09 for M0J01–06 declaration boundary.
Final evidence review CLEAR; all findings resolved.

Independent suite8/8PASS36.983s with the committed default oracle, no skips.
The earlier override-based8/8PASS36.683s result is retained. Focused strict types/lint, new
--check, existing inventory/behavior/HTTP byte checks and canonical Bun check
35/35 pass. Frozen producer/artifact/test/control hashes remain unchanged.
Root evidence: rust/target/qualification/m0j-independent-portable-r3.log/.exit.json (and priorr2),
m0j-static-final-r1.log/.exit.json; projectionr2/provenance and opaque CLI fixture
metadata are retained separately. Final bindings: m0j-qualification-final-r2.json.
Paired [implementation](rust-m0j-implementation-brief.md) and
[public tester](rust-m0j-tester-brief.md) briefs incorporate the
[public contract](rust-m0j-public-contract.md), currentv1.2.

The new standalone rust/tools/generate-provider-media.ts writes
rust/baseline.provider-media.json exclusively from immutable Git baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. It imports no application modules,
loads no application credentials/config and makes no provider/model requests.

The facade boundary has43 provider namespace records and23 media declarations
in22 modules:6inline,8stream,9queued. It records direct exported runtime names,
declared IDs, default endpoint values, lifecycle/unsupported fields and67 consulted
blob bindings.38 dynamic fields remain explicit unresolved values. Missing optional
values are separately absent. Fal helper lineage and Stability upscale are retained.

Independent public expectations were derived before producer output existed.
A later independent pinned-Git recheck corrected two transcription errors only:
OpenAI namespace source30,Stability37. Original projection/r1 failure retained;
replacementprojectionr2 preserves every other checked value. The initial suite
passed6/8; its other failure was a test-only HOME override causing Bun cache in
the temporary directory. The test now preserves HOME; exact assertions remain.

Root fixtures exercise an isolated missing-baseline Git root and a separate root
with pinned objects available but substituted local provider/media files. Tester
invokes only opaque CLI paths; no source copies/inspection. Shared workspace
testing does not establish strict OS source isolation.

The artifact declares enumeration only, not runtime behavior qualification. All
seven accepted artifacts/generators,954 registry IDs and4773 unresolved entries
are preserved. Shared owner AI/Core/Plugin -> Rust AI+Bun SDK adapter,M5;
per-capability scenario/status/ownership qualification stays open. Wildcard
subpaths/config/auth/models, LLM/media semantics and all original obligations
remain. Next M0-R1 deliverable: CLI hierarchy/flags/aliases/defaults/choices/errors.
Full M0/M2/M3 and plugin compatibility remain open.
