# Public tester brief v1.0 — M0H registry evidence

Task M0H-registry-evidence; requirements M0H01–06. Plan first.
Deliverable rust/baseline.evidence.json and updated public M0 closure ledger:
scoped evidence index, not new behavioral qualification or M0 closure.

M0H01 Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Public registry retains
954 features,4779 unresolved and enumeration_complete:false.

M0H02 Exactly348 unique claims:136 M0C.declaration:<operation_id>,
136 M0D.auth:<operation_id>, M0D.info, M0D.event, exact34 M0E clauses,
exact30 current M0F clauses and exact10 M0G clauses. Route sets equal136 OpenAPI
operations in public HTTP reconciliation artifact. E/F/G identities come from
public contracts. Normalize only :parameter versus {parameter} for route paths;
match method/path/operation identity, not names alone.

M0H03 Mappings reference existing exact registry IDs with observed_interface or
related_surface. No mapping implies registry qualification. Empty mappings need
explicit reason. Route declaration/auth does not prove all domain outcomes;
instructions library evidence without a matching surface stays explicitly unmapped.
SDK evidence does not establish Promise/Effect/TUI plugin execution.

M0H04 Every claim baseline_ts/accepted with nonempty scope/remaining gap and
contract/acceptance/report refs with exact locators. Historical M0F v1.2 retains
29pass/1unproven; currentv1.3 establishes30pass for declared profile. No Rust
qualification. External retained report refs need not exist in checkout.

M0H05 Required schema:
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
Historical refs use same shapes. Paths repository-relative, no host absolute
paths; locators nonempty. Summary matches arrays: mapped/unmapped partition,
linked distinct existing IDs, unlinked954-linked. Claims/historical sorted unique;
mappings sorted unique; next gaps retain intentional priority order.
JSON two-space+LF, no timestamps. No decrease in registry unresolved via linkage.

M0H06 Ledger keeps full M0 open and actionable baseline inventory/transport,
session and original remaining gaps. An index does not substitute missing corpus.

Allowed reads ONLY this brief, overlay, public registry/HTTP reconciliation
artifacts, closure ledger, M0C/D public tester contracts, M0E/F/runner public
contracts, M0G public tester contract and accepted closure documents under specs.
No production sources, other tests or introspection. Public fixture artifacts
are permitted inputs. Root artifacts may be absent, never reconstruct them.

Own ONLY rust/e2e/test_m0h_evidence.py in continuation worktree. You are not alone;
preserve others. Use Python stdlib artifact tests, no app execution/providers or
new runtime fixtures. Submit plan first. Run from rust/:
PYTHONPATH=e2e python3 -m unittest -v test_m0h_evidence
Coordinator runs repository checks. Return observable failures and concise
actual results. Shared workspace does not establish strict OS source isolation.

## Ratified public clarification — v1.0

M0H02/05: M0D.info and M0D.event may have route:null or exact observed route
tuples for authenticated info and initial event SSE. The schema does not require
null; supplied tuples must accurately identify those operations.
M0H04/05: historical need only preserve superseded v1.2 (29pass/1required
unproven). No duplicate v1.3 historical entry is required when all30 current F
claims explicitly bind to accepted v1.3 and its evidence. Preserve this distinction.
