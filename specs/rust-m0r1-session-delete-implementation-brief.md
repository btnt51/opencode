# IMPLEMENTATION BRIEF v1.0.2 — M0.11: session delete reference

SESSDELETE01 existing session/history removal; SESSDELETE02 child removal; SESSDELETE03 repeat/absent behavior; SESSDELETE04 unrelated preservation/evidence/cleanup. One ordered unittest, TWO CLI delete invocations existing target then same absent ID. Public description promises child deletion: include one child, no deeper hierarchy or additional unknown-ID branch.

CLI resolves server, DELETE /api/session/:sessionID, confirmation; core removes children recursively. Missing error logical message/exit1. Public transfer import supplies model-free history/parent relationships. Four owned sessions: empty preserved template, nonempty ses_sessdelete_target, empty ses_sessdelete_child with parentID target, unrelated nonempty ses_sessdelete_keep. Target/sentinel use accepted M0.09 two-user/file fixture with unique messageIDs. Clone full info from public empty export; public HTTP import, canonical readbacks.

Tester owns ONLY C/rust/e2e/tests/cli-session/test_session_delete.py. Frozen TestMcpList/runtime/fixtures unchanged; coordinator owns capture/docs/matrix/publication/OS/Git. No production edits/newrunner/framework. Reuse M0.08v103 helper API composition, M0.09v102 typedfixture, M0.10v103 privacy rule.

Capture first: verify four sessions, typed histories/child relationship, P session delete ses_sessdelete_target then same again. Source expected success stdout Session ses_sessdelete_target deleted+LF; repeat logicalmessage Session not found: ses_sessdelete_target. Exact stdout/stderr/exit addendum to BOTH briefs before dependent test assertions.

Acceptance: target and child detail/export404 after first and repeat; repeat fails without recreation. Template/sentinel complete canonical exports unchanged aftereach; topinventory template/target/sentinel becomes template/sentinel. Childparent independently verified. Configuration unchanged, activeempty, healthidentity stable; originalfailure facts retained and boundedcleanup.

Checks: planfirst, onefocusedunittest/twoCLI, AST/globalnames/diff, canonicalBun, externalOSwitness, finalreview. CLI30s HTTP10s service90s poststop10s; boundedfallbacks. All complete originalJSON/privateCLI results PRIVATE/hash-bound regardless filenames; root publishes separate recursively stderr-sanitized projections covering service/preflight/cleanup/fallback and binds exact originals. Originalhelper/test/runtimeSHA verified.

Finite handleronly: preserve three standalone/server/sessionID operations/input_variants missing/partialM0.29. Expected796/173→797/172 afteracceptance;969 IDs,wholecommands0. No full deletion/platform/nativeparity claim.

## v1.0.1 — captured oracle; final writing authorized

Initial capture is not final acceptance. TWO calls unchanged: existing target exit0/stdout EXACT "Session ses_sessdelete_target deleted\n"/stderr empty; repeat sameID exit1/stdout empty/stderr EXACT "Session not found: ses_sessdelete_target\n". LF is newline. Target ANDchild detail/export each404 after EACHcall. Beforedeletion verify childparentID and targetchildlist exactlychild. Typedhistories/order/file checked independently; template/sentinelexports unchanged aftereach; declaredinventorytransition/configpreserved/activeempty/identitystable. OriginalevidenceJSONPRIVATE/hashbound, coordinator publishes recursively sanitizedprojection; NO test sanitizer/newframework/additionalcases/parameter-scopechange. GO forfinaltestwriting.

## v1.0.2 — public helper record clarification

Analyst confirms _run, _service_command and _service_status return code key EXACT 'exit' (not exit_code), with stdout/stderr/timed_out/reaped and lifecycle/timing facts. No scope/oracle change. Setup order remains cleanup registration THEN inner.setUp() BEFORE root access. Preserve original HTTP body/partial bytes and status/errors; exact M0.09 file URI remains file:///sessexport-owned.

### Public helper record contract (v1.0.2)

_run/_service_command/_service_status return dict keys: process_started (bool launchsucceeded), exit (actualreturncode orNone), stdout/stderr (text), timed_out/reaped (bool), signal (positive terminatingsignal orNone), elapsed_seconds (duration), completed_monotonic (completiontimestamp), completed_at_utc (UTCstring). Launchflag process_started, NOT started. Negative exit denotes signaltermination. Preserve supplemental timeout/fallback fields. No scopechange.
