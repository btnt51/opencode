# M0.31.r03 — AI subpath exports

Pinned @opencode/ai source/workspace manifest, declaration K only.
[Finite target inventory](evidence/rust-m0r1-ai-subpath-reconciliation/catalog1.json),
[Git source-tree metadata](evidence/rust-m0r1-ai-subpath-reconciliation/tree1.txt),
[versioned pattern rule](evidence/rust-m0r1-ai-subpath-reconciliation/documentation1.md).

| Declaration | Target | Disposition |
| --- | --- | --- |
| `.` | `./src/index.ts` | existing explicit source target |
| `./promise` | `./src/promise.ts` | existing explicit source target |
| `./testing` | `./src/testing.ts` | existing explicit source target |
| `./*` | `./src/*.ts` | 196finite existing-file candidates |

4manifest entries=3literal+1pattern;196regular .ts files/no symlinks.
196pattern candidates plus3explicit mappings with2overlaps yield197concretekeys
and196unique target paths. Promise/testing exact keys override identicalpattern
matches; root. and./index retain two keys for one file. No deduplication by bytes.

| Example key | Target | Scope |
| --- | --- | --- |
| `.` | `./src/index.ts` | source target only |
| `./index` | `./src/index.ts` | source target only |
| `./promise` | `./src/promise.ts` | source target only |
| `./testing` | `./src/testing.ts` | source target only |
| `./providers` | `./src/providers.ts` | source target only |
| `./providers/index` | `./src/providers/index.ts` | source target only |
| `./providers/alibaba` | `./src/providers/alibaba.ts` | source target only |
| `./protocols/stability-images` | `./src/protocols/stability-images.ts` | source target only |
| `./protocols/utils/fal-queue` | `./src/protocols/utils/fal-queue.ts` | source target only |
| `./route/media-protocol` | `./src/route/media-protocol.ts` | source target only |

./providers, ./providers/index and./providers/alibaba are different entry paths.
Barrel/namespace symbol sets and runtime importability do not follow from this table.
Pattern replacement keeps nestedsegments; a requested.js/.ts suffix is retained
before the target adds.ts. The separate missing-target examples are static
derivations only; no import errors were observed and no directoryindex search run.
Manifest files:[dist] and compileroutDir:dist coexist with src export targets.
No build/tarball/publish transformation or runtime support is established.
Dynamic loading remains r04; operation IDs/parentclosure remain later.
M0.31partial,next r04. Matrix968/1/969,M029/65,parents42/58/93 unchanged.
