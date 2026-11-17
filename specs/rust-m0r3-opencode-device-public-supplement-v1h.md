# Public supplement v1h — owned dispatch API and three subprocess tests

Export launcher.dispatch_parent_receipt(parent_path:Path,watch_path:Path,receipt_path:Path)
->None. Actual --run calls AFTERwatcherstop/join+savedwatch, BEFOREnormalvalidation/nextcase.
Requires existingreadableparent/watchJSON. parent.receivedSignal SIGTERM→persistthenexit143;
SIGINT→persistthenexit130; null→persistcontinue+return; othervaluesfixturefailure.
Receipt:
```
{schemaVersion:1,kind:"console-parent-dispatch",receivedSignal:"SIGTERM"|"SIGINT"|null,
 action:"exit"|"continue",exitCode:143|130|null,
 parent:{path,sha256},watch:{path,sha256},completedAt:<UTC ISO>}
```
Threefocusedsubprocesstestsinowneddir write realpublicparent/watchJSONfiles, import/call
thisexactfunction, thenattemptcontinuationmarker. Signal143/130withretainedcorrectreceipt
andabsentmarker; null0withmarker. Eachsubprocess≤5s, persiststdout/stderr/exitBEFOREassert.
No monkeypatches/application/SDKcalls. These establishreceiptdispatch, NOTfreshsignal-delivery
observations; acceptedprocesschecksown delivery/reap. Reuseexistingsixnativecases,noOriginal.
Allcleanup/error/deadlineexpectationsunchanged; freshreadinessbindstestfiletoo.
