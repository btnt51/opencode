# M0.31.r02 — implementation brief v1

Analyst original_plan_contract. Coordinator owns compact docs/data at
`specs/rust-m0r1-media-declaration-reconciliation-*`, matching evidence prefix,
own counter and minimal child checkpoint. Attempt1/14. Preserve priorbudgets,
acceptedr01 and unrelated work. No Original imports/apps, production/tests edits
or newframework. Source syntax analysis uses local parser only.

- MED01: exact23 pinned inventory mediaIDs; preserve adapter/provider/modality/kind/
  export/source identities. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
  Counts9queued/8stream/6inline;10image/5speech/4transcription/4video.22protocol
  modules: Stabilityimage/upscale separate declarations in one module.
- MED02: compare literal/dynamic/absent base/path fields, lifecycle, cancelmethod,
  unsupported and helper-source identity against pinned declarations. Preserve
  resolutiontags; nullalone is notmeaningful. Neverexecute dynamicpaths/inventURLs.
  Declaration metadata proves no observedHTTP/cancellationsuccess.
- MED03: each protocol's public discriminated shape and exactgeneric bindings:
  Inline<Request,Response>,Queued<Request,Response,Token>,Streamed<Request,Event,
  Frame,State>. Sharedsignature-only catalog for these3interfaces and referenced
  publicRequest/options/response/token declarations. Retain membernames/optionality/
  readonly/unions/genericorder/publicaliases. Keep type-only versusvalue andschema
  values versusinferredtypes distinct. Followaliases/helpers to establishshape.
  No functionbodies or exhaustiverecursive expansion of implementationFrame/State/
  schemainternals required; explicitopaque refs retain declaration provenance and
  neverclaim structuralcompleteness. Types imply no defaults/validation/wire/effects.
- MED04: reuse r01inventory/sourcecatalog byhash/ref; addonlyneededprotocol/helper/
  sharedshape identities, not copiedsourcefiles. Short23rowtable+compactmedia_rows
  ARRAY23/sharedpublic_shapes:identity,baseline/source,metadatacomparison,shaperef/
  genericbindings,disposition/limits. Freshtestergets sanitized publicsignature/
  declaration metadata only, never rawproduction/testcode orfunctionbodies.
- MED05: exact23uniqueIDs/counts,22module/exportmappings,metadata andsignature/
  genericjoins, no mandatoryunresolved discrepancy. Exhaustivecoordinator checks,
  targetedpublicsemanticQA and reviewerCLEAR; reportactualcoverage. Mismatchblocks;
  baselineunchanged. PASS/CLEAR accepts onlyr02; matrix968/1/969,M029/65,
  parents42/58/93 unchanged; M031partial,next r03. Wildcard/subpath/dynamicdiscovery,
  operationIDs/runtimeprotocol/parentclosure excluded. Firstactualfailedcheck STOP.

Never read protected native-instructions baseline-observations fixture.
