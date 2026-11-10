# Public tester addendum v1.5-A5

M0-R1-CLI-AUTH, AUTH06-AGGREGATION. Supplements A1–A4; contract unchanged.

Every local parsing/schema rejection leaves other identifiable, independently
usable operations/checks assessable, including nested inventory rejection after
valid JSON syntax and response envelope.

Required account-response examples:

```json
{"location":{"directory":"/sandbox/cwd"},"data":[null]}
```

```json
{"location":{"directory":"/sandbox/cwd"},"data":[{"id":"owned-auth","name":"Owned Auth","connections":[null]}]}
```

Both reject account evidence. Exercise each as HTTP account response and state
confirmation in otherwise usable reports. After it include identifiable
subsequent evidence IN THE SAME CASE: independent incorrect HTTP outcome,
incorrect controlled-server outcome, validly encoded but incorrect complete
state inventory, and independently detectable action-completeness violation.
Retain every applicable failure plus independent identity/isolation and cleanup
failures. Continuing only to later cases is insufficient.

Invalid observations stay failures; their dependent checks cannot pass. Exact
diagnostic wording/order is unrestricted. Entirely unparsable report documents
remain outside action-level continuation. Own only rust/e2e/tests/cli-auth/**;
root runs checks. Production, frozen manifests and captured evidence unchanged.
