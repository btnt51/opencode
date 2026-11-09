# M3C waiter quota — public tester brief v1.0

QWAIT01–05. Planfirst. Own ONLY rust/e2e/test_m3c_execution.py; preserve imported
harness defaults and allothercases. No productioninspection/assertionweakening.

QWAIT01: case-only Client(timeout_ms=60000). Hold bothproviderresponses; verify
wait-a/root-a andwait-b/root-b runningbeforequota. Keepbounded witness/control
sequence andwaiter sockets withinheldperiod, no blindsleeps.
QWAIT02 exactsequence:4awaitIdle forA,3joinedresumes forB,+1detachableawaitIdle;
knownidleSessionprobe409/BUSY; close detachedconnection, probe200/null; replacement
joinedresume, probe409/BUSY whilebothroots running; ninthvalidwait409/BUSY and
rejectedintentresume leaves Session/history unchanged. Threadsubmitted/connected
is notacceptanceevidence; retainallwitnesses.
QWAIT03: eachstage records publicactive/history/providercount. Onmissingwitness
include independentlylabelled request Session/op/requestedID,pending/result/error,
returnedID. Numeric0 differsfromstring"0"; duplicateIDs remainseparaterequests.
HTTPError status/body arepublicresults, nothiddenFutureexceptions. Originalfailure
survivesdiagnosticfailure. Recordcontrolled gate-release decisions truthfully.
QWAIT04: releaseA→4correlatedsuccessfulawaitIdle andBjoiners stillpending;
releaseB→4correlatedsuccessfulresume. Parked/rejectedinputs unchanged, no unintended
starts. Laterexplicitintentresume completesrequest3; finalproviderrequests exactly3.
QWAIT05: terminal/settledroots orfailedwaiters invalidatequota preconditions; record
without acceptingfailedassertion. Healthyroots+8admittedwaiters+missingBUSY require
productdiagnosis. No cause inferredfrom concurrentbuild/old5000mssetting.

Rootowns runtime/artifacts. Releasegates/closeallconnections/joinallworkers+processes
onfailure BEFOREblockingexecutorcleanup. Coordinator provides optionalartifactroot.
Returnplanbeforeedits, thenhashes/syntax/results. No source/privatehelpers/SQL.
