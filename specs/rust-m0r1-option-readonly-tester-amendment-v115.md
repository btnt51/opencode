# PUBLIC TESTER amendment — M0.29.b v1.0.15

## Identity semantics

- New execution: planned_case_id is the exact executed row ID; accepted_binding_id is null.
- Planned accepted reuse: planned_case_id is the exact reuse row ID and accepted_binding_id is the exact nonnull historical binding ID.
- Accepted proof referenced without planned-row identity: planned_case_id is null; accepted_binding_id is the exact binding ID.

For planned reuse, both IDs may coexist. Require their mapping through mask[planned_case_id].actual_reused_observation. The binding ID, artifact Ref, pointer and original scope must match exactly. An equivalent binding-only reference is permitted only when that same qualified mapping proves the required purpose. Do not require planned_case_id:null for all reused observations.

Example: planned_case_id AU-F-json with accepted_binding_id auth-list-json is valid; it does not claim execution at new U.

## Binding families

- Legacy auth: owner auth/list; original argv may be argv_suffix; qualified namespace with missing per-step cwd remains explicitly unknown.
- Parser reuse: only three approved IDs may omit owner: session-zero-max maps to session/list; stats-zero-limit and stats-inline-negative-days map to stats. Verify original qualified command.
- Value reuse: exact declared owners session/list or stats; retain original fixture/value proof.
- Modern additional uses: four declared bindings retain their own additional-use fields and purposes.
- Legacy refusals: preserve original leaf schema. Only explicit session-list to session/list owner mapping is permitted; other refusal owners already match.

No family requires undeclared modern fields or universal Stream/archive flags. Opaque sources remain unopened; exact public descriptors, qualification, pointers, original results and scope are still verified.

## Required counterexamples

Reject mismatched planned-row/binding IDs, a valid binding from wrong owner/purpose, changed source Ref/pointer, broadened scope or a new-U claim on reuse. Valid dual-ID observations must pass. Malformed observation joins remain OPTB01.VARIANT_MAP; valid-shaped but invalid reuse claims remain OPTB01.REUSE_SCOPE.

All56 existing tests,105/96/9/23/76,127 atoms/23 cross-constraints, all150 predicate evaluations, intended diagnostic precedence and immutable inputs remain unchanged. New unit window requires public correction plan and stable final handoff; no execution until explicit Root GO. No application executions or private/helper/peer-source reads.
