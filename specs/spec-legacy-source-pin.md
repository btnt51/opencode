# Historical legacy dev source pin

M0.35.r01 / story1-013 selects immutable commit `e51fc3232e41bfaa73e7d324f0d40112337b04a0`, tree `84d6f72829128f6b2f08fbd0578cd53e96acf3ce`, committed `2026-09-23T12:15:45+03:00`. Local dev and origin/dev resolved to this object during discovery. The commit identifies the source; branch names record discovery provenance.

At that snapshot, packages/opencode/package.json declares package opencode, version1.18.31, private true. This is a manifest declaration. No local tag points at the selected commit. No published release identity, observed executable version, runtime behavior or permanent version-to-commit mapping follows from it.

| Source declaration | Role |
| --- | --- |
| Root dev: bun run --cwd packages/opencode src/index.ts | Main CLI |
| Package dev: bun run ./src/index.ts | Main CLI |
| Package dev:temporary: bun run ./src/temporary.ts | Temporary TUI entry |
| Package bin: opencode → ./bin/opencode | Distribution launcher |
| Package exports: ./* → ./src/*.ts | Wildcard source exports |

These historical targets are metadata, not commands run by this task. Main CLI, narrower temporary TUI and launcher roles remain distinct.

The same snapshot also contains V2 CLI package @opencode-ai/cli version1.18.31 with bin lildax→./bin/lildax.cjs. It is excluded from the legacy baseline. SDK legacy-facing subpaths are ., ./client, ./server; V2 subpaths are ./v2, ./v2/client, ./v2/gen/client, ./v2/server and ./v2/types. Plugin root and ./tool are legacy-facing; ./tui, ./v2/effect, ./v2/effect/integration, ./v2/effect/plugin and ./v2/promise are V2-facing. The plugin root also contains V2 type references. These source-facing lanes do not establish whole-package legacy purity or runtime compatibility.

The analysis card contains eight primary Git identities, two supporting plugin type-boundary identities and one limited corroborating M1D document. Each identity records its commit, Git blob, SHA256, source evidence class К and bounded claims. The two supporting files substantiate root V2 type references and TUI's V2-facing imports. The M1D document is pinned separately at documentation commit3b0a75e90c37527de52ecd3221cf9401e8fce4b2 and corroborates selection for its supported plugin subset only. It does not accept M0.35 or full legacy compatibility.

The [independently reviewed expected metadata](evidence/rust-m0r1-legacy-source-pin/expected1.json) freezes before the [candidate source pin](evidence/rust-m0r1-legacy-source-pin/source-pin1.json). Source identity paths inside them are historical comparison data. Source byte copies are hash-only for public QA. [Approved public values](evidence/rust-m0r1-legacy-source-pin/approved-public-values1.json) preserve the finite declarations and lane assignments.

New Original execution is unnecessary: identifying the Git snapshot, manifest version and entrypoint declarations leaves no execution question for r01. Evidence remains К; no observed execution Н, lifecycle/effects, compatibility or behavior inventory is supplied. M0.35.r02–r06 and M0.54 retain their later responsibilities. Scope is r01 only; whole M0.35/M0/Epic1 acceptance remains false. Public QA, source/hash/link checks, canonical/format and independent review determine this source-pin qualification separately.
