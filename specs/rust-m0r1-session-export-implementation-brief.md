# IMPLEMENTATION BRIEF v1.0.2 — M0.09: session export reference

SESSEXPORT01 empty export; SESSEXPORT02 nonempty export; SESSEXPORT03 sanitization; SESSEXPORT04 absent ID; SESSEXPORT05 preservation/evidence/cleanup.

One ordered unittest, four piped CLI calls against one owned service: empty raw, imported history raw, same history sanitized, missing ID. No production edits, models/tools or private DB insertion.

Explicit-ID CLI prints UNWRAPPED {info,messages}, pretty2+LF. HTTP export wraps {data:...}. Sanitization replaces controlled sensitive fields while preserving IDs/order/other content. Public import of two settled user messages/file attachment provides genuine model-free history.

Tester owns only C/rust/e2e/tests/cli-session/test_session_export.py. Reuse frozen TestMcpList composition/process/env/service/cleanup API and normative public M0.08 tester brief v1.0.3; no newrunner/lifecycle/framework. Coordinator binds helper/runtime SHA and owns captures/docs/qualification/matrix/OS/Git.

Fixture: create empty session publicly, export templateinfo, clone complete info with fresh ses_sessexport_nonempty/title NONEMPTY_EXPORT/metadata marker, import literal two-user fixture from testerbrief. Discriminator type:user, no sessionID wrapper. Canonical post-import snapshots account for server-assigned metadata but explicit seeded values must remain exact.

Capture gate: verify imported IDs/order/text/file via public export; run four CLI calls and settle exact success/missing streams before final assertions. Missing logical source message Session not found: ses_sessexport_missing. Capture is not final acceptance.

Acceptance: raw empty/nonempty transfers match verified public canonical snapshots/fixture, no hidden normalization. Sanitized markers explicit in tester brief, does not mutate stored data. Unknown fails withoutcreating session. Session/config snapshots preserved; active map empty; serviceidentity stable.

Checks: planfirst, exactlyone new stdlibunittest/four appCLI, AST/diff, canonicalBuncheck, OScleanup audit, finalreview. CLI30s, HTTP10s, service90s, poststop10s. All fallback waits bounded, preserve partial/error/actualfallback/reaped facts. No helper implementation inspection/edits.

Retain original standalone/server/session/sanitize parameter operations/variants missingpartial M0.29; bind exact uses separately. Omitted-ID interactive selection/parsing/negation/othermodes/platform/broadimport/fullCLI/nativeparity remain open. No inherited MCP test discovery.

## v1.0.2 — capture passed; final writing authorized

Four CLI cases unchanged. Initial capture is not acceptance. Raw empty/history require exit0/stderrempty/stdout exactly verified canonical HTTP transfer data serialized indent2, ensure_ascii=False, plus LF; unwrapped {info,messages}. Preserve canonical property order, not import input key order. Before using canonical bytes, independently verify declared two user IDs/types/order/timestamps/text/metadata/full first-file payload against v1.0.1 fixture.

Sanitized requires exit0/stderrempty and all declared replacements applied to verified canonical raw data; other fields/order/MIME retained, filedataempty/sourceinline. Missing requires exit1/stdoutempty/stderr EXACT Session not found: ses_sessexport_missing+LF, then GET missing ID404.

For explicit no-creation evidence, before/after GET /api/session?project=ENCODED_PROJECT_ID&parentID=null&order=desc&limit=20 returns {data:[SessionInfo],cursor:{...}}; require exactly both seeded IDs, no newCLIcase. Canonical exports/config unchanged, active empty, identity stable, cleanup/check gates unchanged.
