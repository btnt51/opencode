# Public tester clarification v1.5-A2

M0-R1-CLI-AUTH, AUTH06-ANCESTRY. Supplements A1; contract unchanged.

Every auxiliary mapping (command/browser/descendant), including intermediate
nodes, independently declares exactly one valid CLI capture_id or server
operation_id owner reference. Each mapped host generation needs a stopped
cleanup record.

Complete positive example (CLI capture run uses namespace generation 1/cli-ns):

| Role | Namespace generation | Host generation | Parent host generation | capture_id | operation_id |
| --- | --- | --- | --- | --- | --- |
| cli | 1/cli-ns | 101/cli-host | 2/root | run | null |
| descendant | 4/mid-ns | 103/mid-host | 101/cli-host | run | null |
| command | 3/child-ns | 102/child-host | 103/mid-host | run | null |

Provide stopped records for all three host generations. Child → intermediate →
owner is valid; ancestry above the referenced owner is not required here.

For a complete cycle retain all three mappings and owner references; change the
intermediate parent to 102/child-host. Child → intermediate → child must fail.
For a missing link omit the intermediate mapping while the child names it as
parent. Same PID with different start_identity does not establish that link.

Examples isolating a rejection category satisfy unrelated prerequisites. Several
defects must reject evidence, but diagnostic precedence is not prescribed.

Tester owns only rust/e2e/tests/cli-auth/**. Root runs all checks. No production,
capture or frozen expectation changes are required by these example corrections.
