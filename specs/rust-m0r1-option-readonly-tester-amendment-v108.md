# M0.29.b public tester amendment v1.0.8

The separately bound amendment overrides outcome policy for exactly its enumerated 115 operations. All belong to failed `models-r1`, GET `/api/health`, zero target executions. Policy schema:

```text
{kind:"retained_failed_readiness", attempt_id:"models-r1", attempt_ref:Ref,
 attempt_pointer:string, target_executions:0,
 readiness_credit:false, parameter_credit:false}
```

Check actual partition: 28 status-null/error-transport observations and 87 status404/error-null observations, each bound to the retained failed attempt and exact original operation. They are retained failures and need not satisfy successful setup `[200,204]`. This is not a blanket404 allowance: other operations retain their strict policies. Failed-attempt controller ownership/cleanup and later successful readiness remain mandatory. No failed operation supplies readiness/target/parameter credit.

Coherent negatives: relabel one as successful readiness, add target or parameter credit, transfer its override to another operation or attempt. Reject through the corresponding lifecycle/selection/proof-binding guard. Continue independent checks; final positive validation requires the bound amendment/operation-v3. Frozen inputs and scope105/96/9/23/76 are unchanged. Tester remains AST-only; Root runs applications/checks. Do not open opaque sources or implementation brief.
