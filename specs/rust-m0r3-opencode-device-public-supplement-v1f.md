# Public supplement v1f — targeted cases and immutable aggregate

CLI: python3 launcher.py --run --attempt 5 --cases OC05 OC06.
Omitted --cases selectsOC01–06; explicitselectionnonempty,unique,knownIDs. --check
accepts same selection and readiness binds revisedlauncher/exactselection. Oracles unchanged.
Revalidate immutable OC01–04 runtime4 result,parent,watch with currentpublic validators
before native; reuse requires unchangedrunner/package/tsconfig/oracle, applicableproof
and inputbindings. Keep originalrecords, originalpaths/bytehashes, no reexecutionclaim.
Attempt5 freshproof, executesonly05/06; summary actualCases:[OC05,OC06],cases2,
consoleRequests7. Separatecoordinatoraggregate exactlysixuniquecaserecords:
```
{case,originAttempt,executedInCurrentAttempt,
 result:{path,sha256},parent:{path,sha256},watch:{path,sha256},
 inputBinding:{path,sha256},isolationProof:{path,sha256}}
```
01–04origin4/executedfalse;05–06origin5/executedtrue. Totals6/21, all existing
wire/store/cleanupassertions. Originalinputunchanged; newparentreportchronologyv1e.
Deadlines45child/270native/300overall/10disposal; firstfailedcheckSTOP.
