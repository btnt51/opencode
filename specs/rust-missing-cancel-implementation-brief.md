# Missing cancellation parity — implementation brief v1.2

Observer-fixture clarification v1.2: no production correction indicated.
Pending queued work plus a new prompt can advance through successors, and
lastExecution is the latest root, not a stable intermediate-root snapshot. Tester
must isolate delivered-update control in fresh Session U with no pending work,
settle ownership, prove committed delivered identity, then check CONFLICT against
unchanged settled history. Keep other controls; no scheduling/deadline changes.

Public update operation reference (v1.1; existing behavior unchanged):
session.inbox.update {id,sessionID,itemID,delivery:"queue"|"steer"} succeeds null.
For valid known Session S and globally never-admitted item, delivery:"queue",
expect correlated NOT_FOUND, with queue/messages/execution state unchanged.
Unknown Session/item NOT_FOUND; wrong owner or delivered/cancelled CONFLICT.
Missing cancellation alone gains no-op semantics; no new protocol requirement.

CANCEL01–03. M2E04 pairedbriefsv1.1 explicitlysupersede priorunknown-itemerror;
wireJSONLm2a/2 unchanged. Own ONLY continuationrust/cli/src/agent/execution.rs.
NoM0tools/SDK/host/schema/otherRust/testwrites. StartafterrootRustfreeze release;
neverchangeimmutablechecktree/a24release. Rootbuildsseparateartifact.
CANCEL01 knownvalidSession + globallyneveradmittedvalidID =>nullsuccess,repeat
same. No IDreservation/tombstone/history/queue/order/payload/delivery/wake/counter
sideeffects; lateradmitID sameorotherSession works.
CANCEL02 unknownSessionNOT_FOUND; malformedIDsINVALID_REQUEST perexistingorder;
otherSessionitemCONFLICT; delivered/activeCONFLICT; realpendingcancel durable,
repeatcancel succeeds; actualcancelledID preservesexistingidempotency. Missing
update stillNOT_FOUND. CANCEL03 HTTPforwarding/admissionexecutionseparation and
otherM2E/M3D unchanged. Nativecancel/update sharemissingitemNOT_FOUNDbranch;
addnarrowmissingcancelreturn AFTERexistingSession/IDvalidation BEFOREmutation,
no storagechange. Tests dedicatedmissingcancel+essentialexistingM2Eexpectation
change only. Focusedcontrols/nosideeffects/retainedM2E andgenuineM0compare20pass/
14blocked,canonicalchecks/review required; nootherexpectationweakening.
