# Public tester brief v1a — M0.32.r02.closeout

Plan first. Read only this brief, public-operation-v1a and supplied frozen oracle/candidate
JSON. No application imports, production inspection or other test-fixture source.
Own only rust/e2e/tests/discovery-initial-closeout/validate.py and test_*.py. You are
not alone; preserve coordinator artifacts and others' edits.

CL01: Exactly twelve unique accepted authority cards at the fixed baseline. Candidate
cards match oracle paths, hashes, acceptance attempts and reference metadata.
CL02: Exactly eighteen unique claims. Preserve projected id/status/owner/limits as
specified by oracle. Totals: covered_N2, covered_K4, covered_K_N8, owned_elsewhere4,
open_N0. Only five former open_N statuses change.
CL03: Exact binding sets, kinds, scopes, case IDs and runtime origins. Reject unknown/
missing bindings and composed-to-literal promotion.
CL04: Exactly twenty unchanged broader owners; applicability namespaces43/providerIDs38/
paths76/boundaries27/pluginDeclarations31.
CL05: Whole r02 true, whole M0.32/Epic false; unchanged aggregate counts and downstream
ownership.
CL06: Persist deterministic report before exit. Exit0 PASS, exit1 invalid input FAIL.
Hash raw candidate/oracle bytes. Always six CL01–CL06 check records. Malformed JSON
fails with persisted report; unreadable input hash maynull.

From owned directory:
python3 validate.py --input candidate.json --oracle oracle.json --output report.json
python3 -m unittest discover -s . -p 'test_*.py'

Positive input and independent negative mutations: missing/unaccepted authority;
wrong baseline/hash; duplicate/missing claim; wrong status; omitted/unknown binding;
altered cases/runtime attempt; composed-to-literal; changed owner/limit; missing
broader owner; wrong counts; whole M0.32 true; malformed JSON. Each must fail the
relevant requirement. No network/service/credentials/SDK/Original execution.

All keys required; reject unknown keys. Compare identified record arrays as sets,
reject duplicates. Full schema/binding table in public-operation-v1a. Coordinator
freezes oracle independently before writing; never derive expected oracle from candidate.
Canonical provenance is checked separately by coordinator/reviewer.

Do not run checks/tests yourself. Finish own-file review and freeze; coordinator runs
one required gate at a time. First unexpected failure ends the shared attempt.
