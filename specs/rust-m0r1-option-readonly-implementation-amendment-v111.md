# M0.29.b implementation amendment v1.0.11

Root-problem recheck after r8/r9: the failure is a reuse schema-family mismatch, not an invalid runtime outcome. No Source/runtime/fixture rewrite. Scope105/96/9/23/76 unchanged.

Resolve source family by declared artifact/pointer. Aggregate coverage disposition does not require historical leaves to contain modern fields. Four families:

| Family | Observation | Interpretation |
| --- | --- | --- |
| Execute | Selected owner-report capture | Exact mask row/literal slice/lifecycle/actual semantics |
| Planned reuse | Nine mask-selected historical observations | Aggregate accepted_reuse; original leaf schema and exact narrow purpose |
| Modern additional uses | Four additional-accepted-uses-v1.json bindings | Additional proof, no new planned row; own modern schema |
| Legacy owner refusals | Four accepted-refusals.json /bindings leaves | Original refusal schema, no presumed modern fields |

Legacy refusal leaves have id,owner,scope,source,pointer,result_pointer,argv,cwd,environment,result,stream_schema,accepted. They do NOT require disposition,planned_case_id,new_u_execution_claimed. Exact explicit mapping:

```text
session-list-refused: leaf owner session-list -> canonical session/list
models-refused: models -> models
reload-refused: reload -> reload
stats-refused: stats -> stats
```

This is not fuzzy normalization. Resolve exact accepted_use_assertions observation Ref/pointer; enforce original scope/result/argv/cwd/env, accepted eligibility, exit1 and owned-bound-nonlistener purpose. The false new-U claim belongs to aggregate assertion contract, not a fabricated leaf field. No new-U/proxy401/planned-reuse-mask entry is inferred for these four original owner refusals. Auth refusal remains its separate declared legacy-auth/planned-reuse binding.

Preserve strict owner/scope/source Ref/pointer and evaluated assertions. Diagnostic identity/intended OPTB01.REUSE_SCOPE guard unchanged. No cross-owner borrowing,401 credit or scope expansion. Helper-positive PASS does not bypass main binding checks. Root executes after final stable handoff; writers AST-only; affected review remains required.
