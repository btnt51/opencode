# Route research — implementation brief v2

Task `M0.29.r02.Q-route`, attempt 2/14. Supersedes v1 (incorrect assumption that
false/negated cases omitted the explicit URL). Author: analyst `prompt_resolution_contract`.

- ROUTE01: exactly14cases: login/logout/switch × omitted/standalone/explicit-false/negated,
  plus login method omitted/empty. Bind pinned baseline, frozen source-map/case-plan
  hashes and accepted observation pointers. Actual inputs: case-plan0–3,10–13,20–23,32–33.
- ROUTE02: omitted selects managed V; standalone selects private; false/negated
  **also supply --server U** and select U while client env is V. Method cases select V.
  Trace complete inputs, precedence and auth client. Assess accepted auth-list
  U2/V1/S1 routes, auth-v1.5 S01–S16 account effects, I07 standalone login/list.
  Login adds credential; logout removes selected A; switch activates selected B.
  Assess other profiles independently: U/private for V, U/V for private, V/private
  for U. Read-only selection does not prove mutations; selected-account mutations
  do not prove other-profile preservation. Keep unsupported required facts open.
- ROUTE03: establish loaded owned-form methods from accepted F01/F08 public catalogue
  and fixture correspondence. Account for v3 environment-enabled setting versus
  historical settings; env methods are excluded from connect methods. A sole OAuth
  form is selected automatically for omitted/empty method; multiple methods require
  interaction. Related form/account observations are not exact new captures.
- ROUTE04: resolve only supported assertions. Retain concrete gaps without literal-only
  replay requirements. Preserve frozen inputs, source map, eight exact reuses and
  prior resolutions. No parameter/command/profile/M0 promotion or new execution.

Write paths: route-resolution.md/json in specs. Coordinator owns briefs, index,
status and attempt accounting. No production/test/checker changes or protected
baseline-observations fixture access. Acceptance: exact case/input/profile consistency,
method/environment correspondence, effects/preservation applicability, hash checks
and independent review. This is research with explicit gaps, not full case acceptance.
