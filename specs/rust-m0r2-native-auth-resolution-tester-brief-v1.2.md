# PUBLIC TESTER BRIEF v1.2 — M0.32.r02.direct-auth-resolution

Author: analyst `original_plan_contract`. Requirements **DR01–DR06** apply together
with the complete
[public v1.1 API/operation and 78-case appendix](rust-m0r2-native-auth-resolution-public-operation-v1.1.md),
which accompanies this brief unchanged. Return a test plan before writing.

**DR01–02. Required cases.** All 78 published case IDs remain required: 49 direct
public auth-boundary cases and 29 public media/evaluation request-boundary cases.
Do not add one run per provider namespace. Each case uses its prescribed fresh
configuration, hypothetical bindings and initial-resolution conditions; do not
reuse a previously loaded credential.

**DR03. Expected observations.** Use the appendix's exact credential/header/error
and request-count expectations. Explicit no-auth differs from missing required
credentials. Cloud cases use only the specified bearer/token modes; do not invoke
default cloud credential discovery.

**DR04. Local request boundary.** Use the prescribed real public execution interface
and owned loopback receiver. Successful credential resolution reaches the receiver
once and terminates with the specified fixture response. Missing credentials
produce the prescribed public failure before any receiver request. These
observations qualify first authentication resolution only.

**DR05. Safe operation.** Preserve public v1.1 setup, imports, dependency identities,
namespace restrictions, deadlines, parse checks and cleanup measurements. Stop at
the first failed setup or required check, retain evidence and perform cleanup.
Do not retry within the attempt.

**DR06. Reporting.** Return a concise message listing actual cases completed, exact
failed case if any, observations, cleanup and evidence identities. Distinguish
observed cases from documentary applicability. FULLDIRECT requires all78cases
passing and independent acceptance of the applicability record; not whole r02.

Allowed test writes: `rust/e2e/tests/native-auth-resolution/` only, including its
launcher. You are not alone in the workspace; preserve others' changes. No
production/source inspection, introspection, private briefs, other fixture/helper
inspection, user credentials, external requests or additional application runs.
Only use documented public interfaces. Route insufficient contracts to analyst.
