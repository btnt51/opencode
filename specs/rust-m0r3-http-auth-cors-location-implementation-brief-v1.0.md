# Implementation brief v1.0 · 1-034

M0.38.r03 on V2 commit `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Keep the accepted operation `server.info`, GET `/api/info`, from M0.38.r01
and M0.38.r02. Only documentary evidence paths under
`specs/evidence/rust-m0r3-http-auth-cors-location/` and the task's
reference, briefs and qualification in `specs/` are in scope.

- HC01 preserves endpoint identity and separates managed HTTP dispatch from embedded middleware.
- HC02 maps conditional Basic configuration, credential selection and the two rejection contexts.
- HC03 records the source CORS predicate and the exact accepted GET/preflight outcomes.
- HC04 establishes absence of Location resolution from group placement and independently records absence of the HTTP response header.
- HC05 projects only the nine accepted M0.14 rows from serve operation 4, retaining archive, member and each source pointer. Capture label r1 carries no inferred workflow attempt.
- HC06 records scope limits and leaves parent milestones open. No new Original process is required.

Source cards bind actual Git bytes for auth configuration, shared authorization,
process dispatch, CORS and the Protocol group/error declarations. An independent
reader checks policy and projection, a fresh tester checks the public contract,
and the coordinator runs the canonical repository checks. No production,
helper, or test files change.
