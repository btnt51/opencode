# Private implementation/coordinator addendum v1.5-A3

M0-R1-CLI-AUTH, AUTH06-AGGREGATION. Analyst read-only recheck confirms existing
recovery boundaries are incomplete; contract unchanged.

CLI structure/elapsed-time and observed-file decoding are outside action recovery
boundaries. Missing elapsed_ms or malformed base64 can abort later assessment.
HTTP/server and state checks have only case-wide recovery: malformed early JSON
suppresses subsequent independent operations/state checks and completeness.
Identity/isolation and cleanup need independent assessment too. Earlier synthetic
coverage has empty operations and proves only malformed CLI-output recovery;
17/17 passing does not establish full aggregation.

Test owner must recover per independently assessable capture, operation and state
check; retain contexts, completeness and final provenance/cleanup. Invalid
prerequisites remain failures and cannot yield passing dependent checks. Add
paired public A3 synthetic examples. No production/manifest/capture changes or
new capture are indicated. Root runs checks; reviewer rechecks AUTH06 afterward.
