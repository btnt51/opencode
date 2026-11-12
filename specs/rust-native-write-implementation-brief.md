# M4.03.a implementation brief v1.0.1

WRITE01–06 native write/edit without enabled formatter. Parent M4.03 stays PARTIAL; real formatter integration M4.03.b follows IMMEDIATELY, before M4.04. Source already defers LSP/snapshot/undo/watch notifications; do not invent them here. Rust implementation → native20 calls →18 original calls plus2 native-only none guards → checks/review/commit.

WRITE01 logical-only --tool-policy write advertises original write/edit. Preserve policies/defaults. Trusted-host authorization allows relative/absolute/external owned paths, no invented whitelist or permission/sandbox claim. Native filesystem, no shell/TS executor.
WRITE02 write creates parents, creates/overwrites UTF8, accepts empty content. Existing BOM survives, repeated leading input BOMs collapse to one. Directory/parent-file failure preserves declared fixture state.
WRITE03 edit: validate identical/empty oldString before mutation. Replacement newline style adopts CRLF when source contains CRLF. Nonoverlapping exact matches FIRST; only when absent typography-normalized fallback, then whole-line trailing-whitespace fallback. Ambiguity fails unless replaceAlltrue. Preserve untouched text/BOM/final newline. Serialize cooperating same-path read/replace/write operations; no external-writer/optimistic-conflict safety claim.
WRITE04 native generic line diff/source-compatible unified patch,4contextlines, exact headers/no-newline markers and final-content line counts. No cached suitable diff crate; no dependency expected. No fabricated patch summary. Inspect original edit/filesystem implementation/jsdiff as necessary technical context.
WRITE05 correlated recoverable structured errors, durable matching tool content/callID, provider excludes metadata/output/isError. Normal WRITE_DONE continuation; error operations do not mutate fixture.
WRITE06 all20 annex cases, pooled agent/fresh sessions, sameSessionNEXT_DONE aftererrors, separate nonepolicy DB. Actual before/after bytes/types/hash and results before assertions. Root INDEPENDENTLY resets recipe before original; never reuse native-mutated input as original seed.18 registered original calls;2native-onlynoneguards do not claim original permission parity. Resolve diff discrepancies after native works.

Productionownership ONLY rust/cli/src/agent.rs, rust/cli/src/agent/logical.rs, NEW rust/cli/src/agent/write.rs. No Cargo/bridge/helper changes expected; ask before essential extra paths. Others work; preserve edits. Tester ONLY rust/e2e/tests/native-write/test_write.py; neverread/edit it. Publicsupport alias Agent added only by prior search tester, API documented, no behavior change.

Source B=/home/btnt51/ai/opencode/rust/target/v2-baseline commit3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Inspect packages/core/src/tool/plugin/{write,edit}.ts and relevant filesystem edit/replacement/diff helpers. Full replacement fallback semantics, not toy exact-only.
Root apps/original/fixture resets/checks/OS/docs/Git. Required native corpus, original comparison, affected existing policies, fmt/clippy/Cargo/canonicalBun/review. Tester writes runnable runtime tests but validates authored source ASTonly; root runs apps.

## Patch application domain clarification (v1.0.1 unchanged)

Edit patches describe BOM-free decoded text. Strip one leading BOM before applying
patch; restore separately required BOM afterward and UTF8 encode to verify exact
expected bytes. Case14 applies to one\r\ntwo\r\n and yields Я\r\nend\r\n,
then restore one UTF8 BOM. CR characters remain in patch payload; patch structure
uses LF. Preserve CR rather than using splitlines that removes it. The conventional
\ No newline at end of file marker follows the affected old/new payload line
lacking LF and is metadata, not file content. Case18's final old/new lack LF;
application preserves that absence. Headers/hunk separators/markers are not content.
No new cases, filesystem behavior or ownership changes.
