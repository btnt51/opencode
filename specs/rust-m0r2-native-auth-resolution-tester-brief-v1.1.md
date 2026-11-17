# DIRECT first resolution — public tester brief v1.1

Task: `M0.32.r02.direct-auth-resolution`; requirements **DR01–DR06**.
Operation and complete fixed oracle:
[public appendix v1.1](rust-m0r2-native-auth-resolution-public-operation-v1.1.md).
Return a test plan before writing. Own only
`rust/e2e/tests/native-auth-resolution/`, including its launcher. You are not alone
in the workspace; preserve others' changes. Do not read/search production code,
other fixtures/helpers, private briefs, diffs or implementation internals.

- **DR01:** Report all 78 stable cases with inputs and actual public outcomes.
  Qualify only initial auth result/absence. Do not claim every provider facade was
  executed, cloud default credential acquisition, full model wire or inference.
- **DR02:** Run the 49 LLM cases through genuine public `route.auth.apply`.
  Assert exact selected headers, retained/removed seed headers and typed failures.
- **DR03:** Run the 29 opaque cases through genuine public routes and real fetch
  transport to an owned loopback receiver returning the fixed 401 fixture.
  Assert exact auth header, request count and typed error. Missing auth must fail
  before HTTP; any unrelated InvalidRequest is a failure.
- **DR04:** Use fresh configure/selector/ConfigProvider for each case. Separate
  construction-time and first-load bindings. Test the specified lazy/eager cases.
- **DR05:** Before imports use a clean synthetic environment and owned temporary
  roots. No external network, user keys, default ADC/IAM or model inference.
  Prove bounded scope release, receiver closure before child exit, process/reap
  and root cleanup. Setup/cleanup failures remain visible separately.
- **DR06:** Persist public outcomes before assertions; stop on first mismatch.
  Python AST and own TS parse precede one target run. Expected typed failures do
  not stop the corpus. Return verdict, observed public failing IDs and evidence
  paths by message. Never inspect private causes/stacks or reinterpret failures
  as success. Ask analyst if the public contract is insufficient.

Baseline runtime: Bun `/home/btnt51/.bun/bin/bun` 1.4.2, Effect 4.0.0-rc.112.
Owned test-directory dependency links may target
`/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai` for `@opencode/ai`,
and its `node_modules/effect` for `effect`. These are import targets only, not
permission to read production. Do not install or write into the dependency store.
Coordinator runs a reviewed launcher with private loopback network isolation.
