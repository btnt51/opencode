# Native Instructions — status, 2026-11-09

Implementation is a draft against public contract v1.4, NI01–08. It is not
accepted as native Instructions parity or completion of M3. NI07 dependencies
(compaction, fork, move, revert and additional producers) remain mandatory.

The continuation worktree contains opt-in v2 instruction discovery, entry CRUD,
canonical hashing, revision/delta persistence and preparation-time observation,
plus a UTF-16 JSON codec for ECMAScript-compatible values. Default/off profiles
remain subject to retained regression qualification.

Static/build evidence is `rust/target/qualification/native-instructions-v13-r2.exit.json`:
36 Rust tests and debug build passed, with all14 source hashes unchanged.
Locked/offline all-target Clippy with warnings denied and formatting passed.
Immutable runtime candidate:
`rust/target/native-instructions/candidates/native-instructions-v13-r2/opencode-rust`,
SHA256 `b00c6520884b372bfb65e10922efc35c383554cc4165c1791aff87cbc7cc6367`.

Independent pinned-reference observations passed: genuine unreadable project
instructions and restored admission,1 test in14.405s (`ni05-baseline-r2.log`);
raw HttpApi/SDK JSON boundary matrix,1 test in11.564s (`ni-json-baseline-r1.log`).
These results qualify reference observations, not the native candidate. Native
functional tests, reference retry/restart probes, representation-order probes,
retained checks and final independent review are still pending. The frozen4ff
retained M3D binary is separate from this candidate.

Production draft checkpoint: continuation commit `93ce79d9e5` (not acceptance).
The first reference retry/restart batch ended exit1:2 tests in28.296s. The retry
wire carried U+FFFD for a lone-surrogate context value; JSON CRUD observations
remain distinct from provider encoding. Analyst boundary clarification is pending.
Restart verification was masked by a missing test-control cleanup method. Neither
failure is evidence that the native candidate passed or failed runtime parity.
Artifacts: `rust/target/qualification/ni-reference-boundaries-r1/` and matching
`.log` / `.exit.json`. These failed runs remain preserved.

The v1.4 provider-boundary correction has passed36 Rust tests and debug build
in40.576s with all source hashes unchanged; formatting and strict offline
all-target Clippy also passed. Current immutable candidate:
`rust/target/native-instructions/candidates/native-instructions-v14-r1/opencode-rust`,
SHA256 `19c658dad9a35ce62490ab77d50bf2f367998757a90b92b5a61a637dd3ca4fcd`.
The original build wrapper incorrectly labels contract version1.3; the separate
`native-instructions-v14-r1-descriptor.json` binds actual v1.4 contracts and sources
without overwriting original artifacts. Earlier b00 candidate is historical.
Native functional evidence and final review remain pending.

Reference correction r2 completed2 tests in50.078s, both failing. One assertion
searched for a bare literal rather than the rendered context block; the restart
assertion expected a native-only recovery event from the pinned reference.
The restart artifact records all owners stopped but a close timeout remains a
cleanup error. Positive restart evidence and lifecycle corrections are pending;
no native result is inferred. See `ni-reference-boundaries-r2/` artifacts.
Next compaction planning is recorded in [rust-compaction-next.md](rust-compaction-next.md);
its strategy/transport interfaces are not yet writer-ready.

Reference r3 completed2 tests in40.156s: managed restart passed, retry failed its
hardcoded assistant-ID assertion. Sources were stable. Restart cleanup is now
clean: actual first-ownerSIGKILL/-9, second public-close/0, all stopped, no cleanup
errors. Analyst recheck confirms user inbox ID and generated Step assistant ID
must be correlated separately; retry-only test correction is pending. A passing
restart alone is not native Instructions acceptance.

The first native basics are now independently executed: activation/default profile,
CRUD/off retention and blob representation order all passed on candidate19c658.
`ni-affected-reference-native-r2.log` ran4 tests in85.107s:3 native PASS and1
reference retry FAIL (test expected itemID rather than the actual inboxID).
Source/binary hashes were unchanged and ResourceWarning count was zero. Test file
SHA256 `679c5033fdedca0faeb01c3eb684f4d39db5863cf9a5aa9099061e6089a81dc8`.
This is a qualification draft, not full NI01–08 acceptance. Native retry/restart,
echo continuation, discovery, unavailable sources, raw HTTP matrix, claimed profile
mismatch, legacy off claims, all broader checks and final review remain pending.
Generated old fixture JSON is excluded from the source checkpoint.

Reference retry r7 is now PASS1/1 in22.987s: complete durable Step identity/order,
exact A/B context blocks, original user identity, actual normalized provider wire
and clean SDK/provider shutdown. Native echo r1 is PASS1/1 in19.466s on19c658:
retry→JS echo→continuation gives2 logical Steps and3 Physical Attempts. Reports:
`ni-reference-retry-r7/reference-boundaries-v14-r2.json` and
`ni-native-echo-r1/native-echo-retry-accounting.json`; matching logs/exit markers
bind test SHA256 `60adbe4f9a25d86554565fb63a000274951af07a6785caa08bb38f674d2927f0`
and unchanged sources/binary. Native retry/restart instruction refresh remains the
next independent batch. Full NI qualification and review are still open.

Native retry/restart r1 passed2/2 in31.351s on immutable19c658. Exact epoch A plus
one chronological B update, lossless public/history text versus normalized Chat
wire, original input identity and native Step/Attempt accounting were asserted.
Sources/binary stayed unchanged; test SHA256
`532b5adb176620e71c00e0ace076520b503da6203dcc540e12904a43e6d518c9`.
Reports: `ni-native-retry-restart-r1/native-retry-boundary.json` and
`native-restart-boundary.json`, with matching log/exit marker. Broad NI acceptance
still requires discovery/unavailability, raw HTTP/SSE/size matrix, claimed-profile
compatibility, all regressions and final review. Independent HTTP qualification
has disjoint paired briefs and test ownership; no production correction is inferred.

NI04 date rendering mismatch is corrected: pinned text has no terminal period;
previous native19 appended one. Both initial/changed renderers now follow the
exact v1.4 literals, preserving date values and hashes. Strict offline Clippy/fmt,
36 Rust tests and debug build passed (18.242s, source hashes unchanged). New immutable
candidate: `rust/target/native-instructions/candidates/native-instructions-v14-date-r1/opencode-rust`,
SHA256 `c404111c010f2c9209f8ec49e02db2a1e7367e41b6511888c109a1e93fe83fa2`.
Old19 is preserved as historical evidence. Native discovery r4 passed1/1 in17.264s
on c404: exact date line, source order and ordered hash, frozen epoch plus
chronological addition, fresh three-source Session, replacement/diff/removal,
home stopping and deduplication. Test SHA256
`86bee39e3a9f557599041a6c1e60fb7219ef95a0b5688fc87b21f1a5ecea931f`.
NI05 genuine permission blocking/recovery/retention passed earlier in r2. Claimed
profile compatibility/legacy off claims/JSONL complement, full current-candidate
regressions and final whole-NI review remain required. Optimized build is pending.

## Optimized candidate qualification update — 2026-11-09

Candidate SHA256 c9766f05bbf4eeee704d9d589af70e44e4662f6a97b06875de99b40a517e99a6
completed the combined existing Instructions/HTTP suites:19/19PASS329.332s,
exit0, ni-release-final-suite-r1.log/.exit.json. Every recorded source and
binary hash matches before/after. Current main test SHA256 is
7866a8418d686251e80f8f034aedb1fd6a896db81a9e0db3ab46efb714854997.
Bridge/bootstrap regression also passed129/129985.562s on this candidate.
The full retained regression remains live; final independent review is still
required. NI07, whole Instructions parity and whole M3 remain open.

Per rust-closure-order.md, no new M3 functionality is being added while full M0
and then M2 are closed. Existing qualification evidence is preserved.

## Review correction evidence — 2026-11-09

Read-only final review found a provider-wait race and missing authoritative
property-order/removal-restart assertions in the public tests. The test owner
corrected these without production changes. Affected runtime passed3/3 in74.668s,
exit0, ni-review-affected-r1.log/.exit.json; all source/binary hashes match.
Affected static re-review is CLEAR. New main test SHA256:
8e7653b381ca8ab5cb680c7181387ae78c4e8cb925540f3b5c4733eb48e2ca82;
reference_boundaries.ts SHA256:
ca6c62f7fe6aab3c45a8d0f486df9f0060b3e92c14a136e0cd18689440e0638c.
The complete main+HTTP suite terminated20/20PASS375.485s, exit0,
ni-reviewed-final-suite-r2.log/.exit.json. Final review is CLEAR for implemented
NI01–06/08 declared scope; all seven test/fixture and14 production/build hashes
match reviewed sources and unchanged candidate c9766f05. Whole retained regression later passed222/222 on unchanged c976; declared
experimental M3D/retained qualification is accepted in rust-m3d-closure.md.
Neither whole Instructions/M3 nor NI07 integrations are accepted.

## Current retained regression disposition

Current c976 completed222/222 retained,129/129 bridge,9/9 cancellation,
8/8 retained TUI/Node,36Rust tests,fmt/strictClippy andBun35 checks. Final
M3D/retained review is CLEAR, index m3d-current-qualification-r7.json.
This does not close NI07, whole Instructions, full M0/M2/M3 or V2 API parity.
