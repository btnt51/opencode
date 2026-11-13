# TESTER BRIEF — M0.29.b clarification v1.0.20

Historical inventory and CLI JSON use different public fields:
| Observation | Project field |
| --- | --- |
| Decoded historical GET /api/session body data rows | projectID |
| CLI session-list JSON projection | projectId |

For v119proof validate membership with data[i].projectID. Inventory keeps nested time/location; do not require CLI projection top-level updated/created/directory.

Existing proof interfaces remain:
- Inventory strictBase64decode→JSONdata array.
- Explicit101 stdout explicit_101.stdout_text.
- Omittedstdout designated existingbinding result.stdout.
- CLI IDsequences first tab-separated field perrow.
- Sourcearchive/member/qualification descriptors opaque; neveropen.

Missing/wrong inventory fields produce appropriate safevalidationfailure. Do not silentlyaccept either spelling, rewritebytes or bypassmembership.

All64methods/150predicates/existingscope mandatory. No newevidence/artifactversion/runtimecapture needed. Main-only ownership/helperAPI unchanged. Return bounded correctionplan before writes; afterapprovedfixAST/stablehandoff waitRootnew24GO. Old22windowHOLD.
