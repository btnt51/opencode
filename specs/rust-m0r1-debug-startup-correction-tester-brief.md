# Public startup tester correction brief v1.0.2

Public schema/contract1.0.1 unchanged; DBGSTART05/C1-C3 focusedcorrection.
Read original publictesterbrief+publicannex, frozeninputs/expected,report/audit
and ownedtests only. Never production/source/diffs/reviewerdiagnosis/rawcapture.
Returnupdatedtestplan beforeedits. No apps/tests/builds/Git; root executes.

Integrationactivation completes only with allowed valid503 predecessors and a
terminal200 with complete body_text that parsesJSON and matching body_json.
Unexpected500then200 cannotcomplete. No exactintegrationinventory/bodyshape.
Both existingfocusedconformancevectors mustexercise fullruntimeboundarypredicates;
include rejecting terminal invalidJSON,missingparsedJSON,inconsistentparsedJSON.
Keep terminal-attempt selection/order and activation-before-final checks.
Syntheticcases cannot qualify real runtime/hash/audit evidence.

Historicalcapture remains eligible:20groups/20servers/60CLI/120HTTP allstatus200.
Validate against suppliedhistoricalprovenance/audit, not newlycorrectedsource.
Do notreadraw_capture.path. Preserve allotherDBGSTART01-06 requirements.

Exclusivewritepaths: C/rust/e2e/tests/cli-debug-startup/**. Pythonstdlib.
Otheragentsworking; preserve theirfiles. C=/home/btnt51/ai/opencode/rust/target/continuation-worktree.
Fourabsoluteenvpaths root supplies: DEBUG_STARTUP_REPORT,DEBUG_STARTUP_INPUTS,
DEBUG_STARTUP_EXPECTED,DEBUG_STARTUP_AUDIT. Root from C/rust/e2e executes
python3 -B -m unittest discover -s tests/cli-debug-startup -p 'test_*.py'.
No freshcapture or broaderqualificationrequested.
