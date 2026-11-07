# Implementation brief RUST-M2C v1.4 — diagnostic visibility

Implement M2C-09 [public amendment](rust-m2c-diagnostic-public-contract.md), preserving M2C-01..08 and defaults. Ownership only rust/tools/m2c-*.ts. No speculative Rust/parser/tool-policy changes, tests/docs/workflows or real calls. Preserve others' edits.

Two credentialed attempts each used one request and failed; second native cause unproven. Add --stream-only run-only bounded diagnostic (one existing stream check, maxsteps1, stop even success). Extend report with profile, nullable allowlisted matching public native error code and matching tool-completed count. No raw events/text/args/bodies/keys. Code observation does not change existing classification. Unknown/unobserved code null; success never native-qualified in diagnostic mode.

Invalid combinations rejected before network/setup; plan catalog-only. Full mode unchanged. Required deterministic tests: exact code capture, missing/unknown null behavior, one-request stopping including success, qualificationfalse, native-limit JS completion count1, unchanged four-request full profile. Focused strict TypeScript, updated M2C suite, canonical rootcheck and final review. Native source unchanged; prior native regression evidence retained explicitly.

Coordinator alone may run one capped diagnostic after review (<=1 request), then inspect evidence before any fix; later fix requires briefs/tests/review before one full<=4 profile. Cumulative two prior+diagnostic+futurefull<=7. No automatic retry/fallback. No keys/dotenv reads by implementer.
