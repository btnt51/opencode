# IMPLEMENTATION BRIEF v1.0.3 — M0.10: session import reference

SESSIMPORT01 local file; SESSIMPORT02 duplicate preservation; SESSIMPORT03 URL/destination; SESSIMPORT04 syntax/schema errors; SESSIMPORT05 evidence/cleanup.

One ordered unittest, five CLI calls: valid local transfer, modified same-ID repeat, valid owned HTTP URL with explicit destination, malformed JSON '{', schema-invalid '{}'. No production changes/models/tools. URL branch is part of declared file input behavior.

Source reads file or URL and decodes raw {info,messages}, then resolves destination/imports. Omitteddirectory=cwd; imported ID/history retained, project/location/import-time metadata assigned. HTTP409 prints Session already exists and returns normally, without merge. Decode diagnostics require initial capture.

Use public empty-session export for complete Info, M0.09's typed two-user/file fixture, distinct session/message IDs for local andURL. Repeat keepslocalIDs butchanges title/firsttext to REPEAT_MUST_NOT_REPLACE. Do not insert DB or treat emptySession as nonemptyhistory.

Tester owns only C/rust/e2e/tests/cli-session/test_session_import.py. Reuse frozen TestMcpList APIs from M0.08v103 and typedfixture M0.09v102, modulecomposition, no newrunner/lifecycle/framework. Tiny in-module stdlibloopbackHTTPfixture authorized; rootowns capture/docs/OS/matrix/Git. Allotherfilesfrozen.

Capture: writelocal/repeat/'{'/'{}' files, serve secondvalidtransfer /transfer.json HTTP200, invokeexact5calls. Verify actualcanonical histories/file/destination/inventory aftereach. Capture success/repeat/parserstreams into BOTH briefs beforedependentassertions; initialcapture notacceptance.

Acceptance: localdestinationcwd, URLdestinationexplicitownabsdir withmatchingpublicProjectID; genuinehistoryexacttypedfixture. Repeat preservescanonicalfirsttransfer; invalidinputcreatesnothing. Template/configunchanged, activeempty, identitystable, ownedURLtranscript and boundedthreadcleanup.

Checks: planfirst; onefocusedunittest/5CLI, AST/diff, canonicalBuncheck, externalOScleanup, finalreview. CLI30s HTTP10s service90s poststop10s, allfallback/threadwaits bounded/actualoutcomes retained, partialerrors saved. Original standalone/server/file/directory operations/variants remainmissingpartial M0.29; HTTPS/read/fetch/relative/standalone/parser variants notbroadlyaccepted. No platform/native/fullimport parity claim.

## v1.0.1 — captured public oracles; final writing authorized

Initial capture is not final acceptance. Exactly five cases: local exit0/stdout "Imported session: ses_sessimport_local\n"/stderr empty; repeat exit0/stdout empty/stderr exactly "Session already exists\n"; URL exit0/stdout "Imported session: ses_sessimport_url\n"/stderr empty. Syntax literal "{" exit1/stdout empty/stderr first line exactly "SchemaError: Expected a valid JSON string". Schema literal "{}" exit1/stdout empty/stderr first two lines exactly "SchemaError: Missing key" and '  at ["info"]'. LF is newline. Preserve remaining error stderr privately with hashes; do not assert complete trace bytes or expose framework tracebacks.

Messages structurally equal the original typed fixture including order, IDs, metadata and file fields. Info retains source fields except projectID, location and time.updated. Require projectID/location to match the public destination location response; updated is numeric >= template original updated; time.created unchanged. Repeat full canonical export structurally identical. Template unchanged; inventory exactly template/local/URL IDs, active empty, identity stable. URL fixture exactly one GET /transfer.json, HTTP200 raw URL-transfer bytes without wrapper. Evidence/cleanup/check/review and M0.29 residual requirements unchanged.

## v1.0.2 — recursive diagnostic privacy

SESSIMPORT05 applies recursively to ALL public CLI results, including nested timeout, partial-output and fallback records. Keep complete original results and diagnostic stderr private/hash-bound. Public records retain only declared logical diagnostic lines, hashes and nondiagnostic lifecycle facts (timing, timeout, termination actions, exit/signal, reap, cleanup). No private stderr in nested fields or alternate summaries. Application behavior and exactly five cases unchanged. Prior passing runtime has no reported leak; its test requires this correction before acceptance.

## v1.0.3 — coordinator publication boundary

Complete original harness/test evidence JSON and CLI results are PRIVATE/hash-bound regardless of existing filenames. Coordinator publishes a separate recursively sanitized projection covering the entire evidence tree: preflights, imports, service commands/status, cleanup, partial output and fallback records. Public projections retain approved logical lines, stderr hashes/lengths and nondiagnostic lifecycle facts. Bind each projection to exact private-original SHA256; preserve originals unchanged and exclude from public archives/tester feedback. Sanitization occurs at coordinator publication, not wholly inside producer. Five cases/oracles unchanged; frozen helpers/test source require no further edit for this resolution. Final review verifies completeness and classification.
