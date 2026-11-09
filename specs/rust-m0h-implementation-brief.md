# Implementation brief v1.0 — M0H registry evidence

Task M0H-registry-evidence; requirements M0H01–06, serving M0-R1/R8.

M0H01 Preserve baseline: add rust/baseline.evidence.json. Do not change existing
registry/generator/schema, accepted contracts, historical reports or qualification
outcomes. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Registry retains954
features,4779 unresolved and enumeration_complete:false.

M0H02 Inventory exactly348 scoped claims:136 M0C OpenAPI declarations,
136 M0D route authentication boundaries, M0D authenticated info and initial SSE,
34 M0E admission clauses,30 current M0F v1.3 clauses,10 M0G execution clauses.
C/D route IDs M0C.declaration:<operation_id> / M0D.auth:<operation_id>;
extras M0D.info / M0D.event. E/F/G use exact public clause IDs.

M0H03 Each claim links exact existing feature IDs or explicit unmapped reason.
Relationships observed_interface vs related_surface. SDK observations do not
qualify Promise/Effect/TUI plugin execution. Match route method/path/operation,
normalizing only :parameter versus {parameter}; document this convention. No
name-only guesses, blanket links or automatic status promotion.

M0H04 Each claim targets baseline_ts with scope/profile and remaining-gap text;
cite public contract, acceptance and retained report with exact locators.
Preserve historical M0F v1.2 29pass/1unproven separately from v1.3 30pass.
Do not import native M0E20/14 into baseline or Rust registry qualification.

M0H05 Required public schema:
```text
{schema_version:1,task:"M0H",baseline_commit,registry:{path,features_total,
unresolved_total,enumeration_complete},claims:[{id,target:"baseline_ts",
outcome:"accepted",scope,route:null|{method,path,operation_id},
contract:{path,locator},acceptance:{path,locator},
report:{path,locator,availability:"external_retained"|"repository"},
mappings:[{feature_id,relationship:"observed_interface"|"related_surface"}],
unmapped_reason:null|string,remaining_gap}],
historical:[{id,contract,acceptance,report,outcome,scope}],
summary:{claims_total,mapped_claims,unmapped_claims,linked_features,
unlinked_features,registry_unresolved_total},
next_gaps:[{requirement,scope,reason}]}
```
Historical refs use same shapes. Paths repository-relative, never host absolute.
External retained reports need not exist in checkout; do not fabricate them.
IDs unique; claims/historical sorted by ID; mapping arrays sorted/unique.
Mapped/unmapped partition claims; linked features distinct; unlinked954-linked.
Empty mappings require reason. Two-space JSON+LF, no timestamps.

M0H06 Update ledger with actual overlay counts and next baseline gaps:
unresolved transport/inventory boundaries, broader session profiles, remaining
original M0 requirements. Full M0 remains open. This index is not new runtime
qualification or a substitute for missing corpus.

Technical context: registry generator hardcodes placeholders/status/counts and
has no annotation input. Direct generated-registry edits drift on --check.
Unresolved split4770 generic placeholders,3 parameterized-return,6 HTTP extraction.
Use separate overlay; no new CLI/framework. Existing accepted closures reference
raw artifacts retained under main workspace rust/target/qualification.

Own ONLY new rust/baseline.evidence.json and specs/rust-m0-closure-ledger.md
in continuation worktree. Tests belong to tester; briefs to coordinator. You are
not alone; preserve all other work. No runtime/M3 changes or artifact rewriting.
Checks: independent static artifact suite; existing inventory/behavior/HTTP checks;
canonical root bun run check; final review. No app corpus reruns required.

## Ratified public clarification — v1.0

M0H02/05: M0D.info and M0D.event may have route:null or exact observed route
tuples for authenticated info and initial event SSE. The schema does not require
null; supplied tuples must accurately identify those operations.
M0H04/05: historical need only preserve superseded v1.2 (29pass/1required
unproven). No duplicate v1.3 historical entry is required when all30 current F
claims explicitly bind to accepted v1.3 and its evidence. Preserve this distinction.
