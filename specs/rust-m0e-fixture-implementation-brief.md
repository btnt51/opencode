# M0E failure fixture implementation addendum v1.7

M0E01–07 unchanged, M0E06 fixtureoperations only; no maincorpusflags/schema/
deadlines/acceptance changes. Own generator ONLYunder tools/session-corpus/**;
noSDK/native/application/tests/deps changes. Immutablechecktree untouched.
Interface: bun GENERATOR --real-rust ABS --output-dir ABS. Rootsuppliesgenuine
frozenRust. Generate2executablewrappers+manifest in persistentdir.
Manifest schema: {schema_version:1,real_rust:{path,sha256},fixtures:{operational:
{path,sha256,reset_marker,pid_ledger},cleanup:{path,sha256,reset_marker,pid_ledger}}}.
Paths canonical absolute. Ledger NDJSON {token,role:wrapper|child,pid,
phase:start|exit,exit_code:number|null}; launch token unique per wrapper invocation.

Bothwrapperslaunchrealexecutable unchangedargs/env andforwardauthenticstdin/
stdout/stderr. Parseframes onlyforlifecycletrigger, nevermanufacture/editresponses
or emulateadmission/provider. Operationalwrapper: correlatefirstsuccessful
session.enqueue ack, persistoneshotmarker, forwardack thenkill/reaprealchild.
Triggeronce acrossinvocationsuntilreset; no ID/requestcountassumptions. Fullcompare
C01 precedesfailure,C02encountersit,latercasesfreshgenuineprocessescontinue.
Cleanupwrapper: admissionfreeprobe exitsnormally. After successfulsession.create,
forwardcloseack,wait/reaprealchild,thenexit1. SelectedC01 preserves2completed
clauses/case whileoverallfails CLEANUP_FAILED.
Publicreset onlywhilefixtureprocessesabsent: removechosenmarker/truncateledger.
Recordwrapper/childstarts+exits. Do notkillreusedhistoricalPIDs. Provenanceidentifies
selectedwrappertruthfully; realbinaryseparatemanifest. Positivequalifyrealbinary.
Cleanupflags factual: allworkersgone/streamsclosed/tempremoved =>true despite
nonzeroexits/error. Do notsetworkers_stoppedfalse solelybecause nonzeroexit.
Root generates/runsartifacts; testerconsumesopaqueprotocol only. Acceptance:
operationfailure preservesack/completedevidence/othertargetobservation/explicit
failureandunexecutedreasons/latercaseattempts; cleanupfailure preservescounts.
