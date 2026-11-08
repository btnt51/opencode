# Missing cancellation parity — public tester brief v1.2

Observer clarification v1.2 (public): prompt defaults to steer and records
an input wake unless resume:false. Existing queued work may execute at later
idle boundaries; lastExecution is latest root. Root terminal is not Session idle.
For delivered-update use fresh Session U/no pending items; prompt unique
item delivered-update with text complete; await its terminal/Session.awaitIdle;
read history proving committed user item, no pending copy and completed root.
Confirm one provider request for its text (one Step/attempt; only assert optional
counter fields when exposed by chosen profile). Snapshot settled history, update
that delivered item delivery:queue =>CONFLICT and unchanged snapshot. Preserve
missing/wrongowner/cancelled controls. Do not poll for an intermediate latest root
while other eligible work remains. If fresh fixture fails return public evidence,
not changed expectations. No production changes are requested.

Public update operation reference (v1.1; existing behavior unchanged):
session.inbox.update {id,sessionID,itemID,delivery:"queue"|"steer"} succeeds null.
For valid known Session S and globally never-admitted item, delivery:"queue",
expect correlated NOT_FOUND, with queue/messages/execution state unchanged.
Unknown Session/item NOT_FOUND; wrong owner or delivered/cancelled CONFLICT.
Missing cancellation alone gains no-op semantics; no new protocol requirement.

CANCEL01–03; pairedM2E04v1.1 changesonlyknownSessiongloballyunknownitemerror.
Planfirst,no productionreads/introspection. JSONLm2a/2 request{id,op:
session.inbox.cancel,sessionID:S,itemID:D} success{id,ok:true,result:null}; errors
correlatederror.code. Publiccreate/enqueue/list/history/close unchanged.
CANCEL01createS/queueA,B,C textsa,b,c; cancelB leavesorderedA/C samequeue/text.
CancelneveradmittedD twice =>nullsuccess,A/Cunchanged; historymessages/
lastExecution unchanged,no provider/tool/execution/retry/counteractivity. Then
admitD intoS,observeactualtext/queue. Separatefixture: missingcancelE inS then
admitE intoT works. Reopenpreservesgenuineadmissions; missingcancelinert.
CANCEL02unknownSessionvaliditem NOT_FOUND; knownSessionmalformeditem ormalformed
Session INVALID_REQUEST; no newprecedenceformultipledefects. OtherownerCONFLICT
withoutmutation; truependingcancelonlyremovesitem/repeatsuccess; re-admitactual
cancelledsameSessionIDdoesnotreactivate; delivered/activeCONFLICT/nointerrupt;
missinginboxupdateNOT_FOUND. IDs nonemptyASCIIalnum/_/- maximum64bytes.
CANCEL03noJSONL/schema/versionchange; authenticatedHTTPforwarding/retainedM2E/
M3Dchecksrequired. Ownrust/e2e/test_missing_cancel.py/dedicatedfixtures +ONLY
essentialassertionadaptation intest_m2e_inbox.py:knownSessiona+unknownitem now
nullsuccess,retainallotherasserts. No build/install/realprovider/frozenwrites.
Rootsuppliesbinary/Bun/host/loopbacktestoperations. Fromrust/ PYTHONPATH=e2e
python3 -m unittest test_missing_cancel test_m2e_inbox. Reportactualartifacts/
counts/sanitizedpublicfailures; no productionfindingswillbesent.
