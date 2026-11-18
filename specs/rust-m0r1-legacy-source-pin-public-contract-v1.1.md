# Public legacy source pin contract v1.1

Task_id M0.35.r01, story_id story1-013, schema_version1, brief_version1.1. Source-only document metadata, no runtime API.

Artifacts: specs/spec-legacy-source-pin.md, specs/evidence/rust-m0r1-legacy-source-pin/expected1.json (independently source-reviewed/frozen first), source-pin1.json (candidate), and coordinator-owned public/check/review/acceptance receipts. Metadata fields:

- pin `{commit:e51fc3232e41bfaa73e7d324f0d40112337b04a0,tree:84d6f72829128f6b2f08fbd0578cd53e96acf3ce,committed_at:2026-09-23T12:15:45+03:00}`.
- discovery_refs `[dev,origin/dev]`, discovery only; package `{name:opencode,version:1.18.31,private:true}`.
- entrypoints `{id,declaration,role}` records exactly as below. Mapping declarations use the displayed arrow text; commands remain verbatim.
- lanes: SDK legacy-facing `.`, `./client`, `./server`; SDK V2 `./v2`, `./v2/client`, `./v2/gen/client`, `./v2/server`, `./v2/types`. Plugin legacy-facing `.`, `./tool`; V2-facing `./tui`, `./v2/effect`, `./v2/effect/integration`, `./v2/effect/plugin`, `./v2/promise`. Excluded V2 CLI package @opencode-ai/cli/version1.18.31/bin lildax→./bin/lildax.cjs. Named objects/arrays may represent lanes; frozen expectation and candidate agree. Mixed exports never imply package purity.
- sources: exactly8 primary identity records; supporting_sources: exactly2 identities for plugin root/TUI bounded type claims; corroboration: one limited M1D documentation identity. Records have path, git_blob(40 lowercase hex), sha256(64 lowercase hex), evidence_class К and explicit claim_ids. Historical source records belong to pin.commit; an explicit commit field may repeat it. Source strings are metadata only.
- limits: manifest version only; no matching local tag established; no Original execution; no runtime/lifecycle/compatibility qualification; M1D subset only; mixed package boundaries; M035r02–r06/M054 owners remain open. No whole M035/M0/Epic acceptance. Extra plainly named scope flags may make these limits explicit.

| ID | declaration | role |
| --- | --- | --- |
| root-dev | bun run --cwd packages/opencode src/index.ts | main-cli |
| package-dev | bun run ./src/index.ts | main-cli |
| package-temporary | bun run ./src/temporary.ts | temporary-tui |
| package-bin | opencode → ./bin/opencode | distribution-launcher |
| package-exports | ./* → ./src/*.ts | wildcard-source-export |

Primary paths: package.json; packages/opencode/package.json; packages/opencode/src/index.ts; packages/opencode/src/temporary.ts; packages/opencode/bin/opencode; packages/cli/package.json; packages/plugin/package.json; packages/sdk/js/package.json. Compare their identities to independently approved expectations, without opening targets.

Supporting records: packages/plugin/src/index.ts (root includes V2 type references), packages/plugin/src/tui.ts (./tui is V2-facing). They establish source declarations only. Corroboration: specs/rust-m1d-implementation-brief.md at documentation commit3b0a75e90c37527de52ecd3221cf9401e8fce4b2, blob b0ccb41f22bab17b5fa70a74e1507a995c5aace8, SHA cd7d36b3f38ca70f7ad265a3b48f81cc07ea70e35b6fba043447d9a10a76d799, role limited-plugin-subset-pin-corroboration. Documentation commit differs from historical source pin. Limits: no whole-M035 acceptance or full legacy compatibility.

All collections unordered, identities unique. Claim associations must retain their bounded meanings and match frozen expectations. Missing/duplicate identities, incorrect hashes/claims, incompatible lanes or unsupported promotion fail corresponding LP requirements. Source evidence class К differs from execution Н; no execution is claimed.

Access manifest: decode[{path,sha256,role}], hashOnly[{path,sha256}], formats{path:json|markdown-utf8}, candidate/expected Ref `{path,sha256,pointer}`. Empty pointer means whole document. Use actual exact path entries; role is descriptive, not enum. Hash-only files may contain source bytes and must never be decoded/executed/imported. Resolve public references only within supplied public set; historical/corroboration identity paths are metadata/hash-only targets, not decode permissions. No own qualification read unless supplied. No helper/test writes or app commands; read-only standard-library checks from authorized non-root directory. First failure stops without retry.
