# Route research — public validation brief v2

Task `M0.29.r02.Q-route`, attempt2/14. Requirements ROUTE01–ROUTE04. Supersedes v1.

- ROUTE01: exactly14cases cover auth login/logout/switch with connection omitted,
  standalone, explicit-false and negated, plus login method omitted/empty.
  Documents agree on actual inputs, versions, hashes and conclusions.
- ROUTE02: omitted selects managed V; standalone selects private; false/negated
  **with --server URL_U** select U while the client environment remains V.
  Method cases select V. Login adds the applicable credential, logout removes
  selected A, switch activates selected B. Preserve other profiles U/private for V,
  U/V for private, V/private for U. Read-only routing cannot independently prove
  mutations; selected-profile readbacks cannot independently prove preservation
  elsewhere. Unsupported required effects remain open.
- ROUTE03: omitted and empty method share selection semantics. Environment methods
  do not count as selectable login methods. One connect method selects automatically;
  multiple require interaction. Connect environment-enabled fixture conditions to
  applicable accepted loaded-catalogue observations, accounting for historical
  differences. Related form/account outcomes do not become exact captures.
- ROUTE04: keep concrete evidence gaps explicit; no new execution or parameter,
  whole-command/profile/M0 promotion. Frozen inputs, eight exact reuses and prior
  resolutions remain unchanged.

Validation: supplied public contracts/observations, JSON parsing, exact case/input/profile
comparison, hashes/references and document review. No application execution, test
writing or new test paths. No production paths/private interface details are needed
by a tester. Both v2 briefs agree on endpoint selection and method semantics.
