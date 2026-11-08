# M0E public failure fixture operation addendum v1.7

M0E01–07/normative unchanged, M0E06 fixtures through existing--rust-bin only.
Rootprovides OPENCODE_M0E_OPERATIONAL_RUST_BIN,OPENCODE_M0E_CLEANUP_RUST_BIN,
OPENCODE_M0E_FAILURE_MANIFEST. Treat executablewrappersasopaque,no sourceread.
Positivecorpususesrealnativebinarydirectly. Fixturemanifest:
Manifest schema: {schema_version:1,real_rust:{path,sha256},fixtures:{operational:
{path,sha256,reset_marker,pid_ledger},cleanup:{path,sha256,reset_marker,pid_ledger}}}.
Paths canonical absolute. Ledger NDJSON {token,role:wrapper|child,pid,
phase:start|exit,exit_code:number|null}; launch token unique per wrapper invocation.

Resetwhen nofixtureprocessruns: removechosenmarkerifpresent/truncateledger;
rootmayreset. Checkledger/PIDliveness forcleanup,no killfromhistoricalPID.
Operationalfixture onceperreset: afterforwardingfirstsuccessfulsession.enqueue
ack,terminatenativechild; otherinvocationspassthrough. Fullcompare usingfixture
=>exit1/reportfail; C01precedestargetedC02failure. Preserveauthenticack,other-target
completedobservations,missingreplynull/prescribedOPERATION_ERROR/CASE_ABORTED,
all10cases/laterfreshcaseattempts,ordinaryunsupportedblockedreasons. Genuine
semanticmismatchesmayalsofail; no fabricatedresponses.
Cleanupfixture: admissionfreeprobe normal. AfteractualSessioncreate,forwardgenuine
closeack,waitnativeexit,thenfixtureexit1. Runcompare+C01. Bothclauses/casecompleted
pass/countsretained; overallfail/exit1/errorsCLEANUP_FAILED. Whenownedprocessesgone,
streamsclosed/tempremoved,cleanupflagsaretrue despiteexiterror. Verifyledger.
Provenancepath/hashmatchesselectedwrappermanifest; publication/preservationrules
unchanged. Planfirst, sameownedtests/commands; no productionreads/sourcechanges/
installs/realproviders/faultCLIflags. Reportpublicresults only.
