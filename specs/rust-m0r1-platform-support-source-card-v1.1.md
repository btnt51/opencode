# Private platform source anchors v1.1

S01–08 at Original3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. S09 at document e2015c50a85436a992c0997bcd9259e6dd344692, describes Original3c50; do not conflate byte authority and declared baseline.

| Anchor | Path | SHA256 |
| --- | --- | --- |
| S01 | packages/cli/script/build.ts | 4c7afead911191d066780b6c33a8a4bfc2b626fda7b73ff98fd1ee4194936c38 |
| S02 | packages/cli/script/build-node.ts | 9a3dbc4c13651e948cb8cad5fcc2f5b66bfef3fbc2dfd82fb084f4572e2557f7 |
| S03 | packages/cli/src/node/target.ts | 592815ecfd29128fca033894bfcf8faec2eedb6baeecc8f62ed041c033d26db8 |
| S04 | packages/desktop/scripts/utils.ts | a38c2b4cfb824fb62da9245cf9dc54e1b68582dfd4c2b7582805fb80e45f046b |
| S05 | packages/desktop/package.json | 2126fd6ef275d4dd427b0b9e6aed1d2a0e8af68f2aa9b8532397032819381550 |
| S06 | packages/sdk/README.md | 046636d4dfb28a6bbe7a4f3263c4a6fdfae7eca000cec70b2eefa2b1586714fc |
| S07 | packages/sdk/package.json | 73f536281d4ba2c535a5885099c0a8a13106ee3a8e516f673fbd1bb1ff29c89e |
| S08 | .github/workflows/publish.yml | a08a9ed4bb5b3eb1955f796048ec658fa286b43bf03be791f6643166bb6c19a0 |
| S09 | rust/baseline.inventory.json | ee0de1d602be5263ae395fc87c9fdc41c7b351ee53fed3813afe86ac2d772334 |

S09 blob f9fdee8e2638ec06ac4872ebb5c8aa1e9637abd2. Capture actual blob OIDs for all anchors. B rows bind S01/S08/S09; N S02/S03/S08; D S04/S05/S08 and bundled B provenance; W S06/S07. Windows libc not-applicable; desktop/NodeFFI msvc is separate ABI fact, no inference about Bun Windows ABI. Bun source raw oswin32 normalizeswindows; Linux omittedabi normalizesglibc, avx2false baseline. No minimum CPU instruction-set guarantee from default label.

Configured publish matrices are not execution receipts. Electron44.4.3 declared package pin; Builder26.15.7 tooling, not runtime. Workerd README managedDurableObject; no production version inferred from Wrangler4.110.0 or transitive Workerd development locks. No observed platform run accepted by this declaration. No Original required; downstreamr02/r03/r04 retain all gaps.

Root/analyst prep finds no M036/platform-support/story1-014 ledger aliases or matching acceptance; all-ref proposed qualification/evidence/spec paths empty. Register distinct budget after reconciliation; M030r04's dependency on wholeM036 not bypassed. Public projection omits production paths/symbols/excerpts; tester gets opaque anchors/attested metadata and byte-hash-only source copies.
