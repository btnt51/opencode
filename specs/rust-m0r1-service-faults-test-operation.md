# M0.23.c public operations v1.0.0

For distinctcaseQ: OPENCODE_CONFIG_DIR=Q/config, XDG_STATE_HOME=Q/state, XDG_DATA_HOME=Q/data, XDG_CACHE_HOME=Q/cache, XDG_CONFIG_HOME=Q/xdg-config, OPENCODE_TEST_HOME=Q/home, TMPDIR/TMP/TEMP=Q/tmp. Reserve nonzero127.0.0.1portP; U=http://127.0.0.1:P. Seedmode0600 indent2+LF orderedJSON hostname:"127.0.0.1",port:P,password:"service-faults-test-password". Compiledlatestfilename service.json; source-local service-local.json. Config Q/config/FILENAME; registration Q/state/opencode/FILENAME. Otherdeclarednamespaces service.json/service-local.json/service-prod.json/service-feature-a.json absent exceptselected. DBnodespresence/kindonly.

Preflight source-status and bothversions from installedbootstrap: status0 stopped+LF; sourceversion0 opencode vlocal+LF; compiledversion0 opencode v9.8.9+LF; allstderr empty. Verify latestmanifestc1. ROOT_SERVICE_FAULTS_LEGACY_COMMAND_JSON prefix plus --host127.0.0.1 --portP --ready-fileABS_READY_JSON --transcriptABS_JSONL --password-envM023_LEGACY_PASSWORD (eachflag/value separateargv). Password provided onlysynthetic via env. Readiness {pid,host,port} afterbind; peerstdout/stderr files; registercleanupimmediatelyafterPopen; readiness<=10s matchesactualPID. Peertranscript method/path/status/authenticated bool plusmonotonic time, NEVERrawAuthorization. Correct Basic opencode:service-faults-test-password => /api/info404 empty; missing/wrong=>401 empty; otherauthenticatedpaths404, NOpositiveV2health.

## C01 authenticated legacy replacement

Releaseportreservation immediatelybeforepeerstart. Confirmwrongauth401/correctauth404. Seedregistration indent2+LF with id:"legacy-owned",version:"9.8.9",url:U,pid:ACTUAL_PEER_PID,password:syntheticpassword. Start concurrentownedwaiter/reaper BEFOREreplacement; saveactualtermination, don'twaituntilCLIreturns toreap. CLIsequence latest service status; start; status; stop; status. Initialstatusstopped whilepeerstillalive. Start successU+LF, requireauthenticated/api/info404 in transcript WITHINstartoperationwindow (fixturepreflight/status alone insufficient). Peerterminated/reapedwithouttest-forcedsignal. Replacementregistration newnonemptyid/newpositivepid,version9.8.9,urlU/configuredpassword; genuineauthenticatedGET U/api/info200 flat {version:"9.8.9",pid,urls:string[]containsU,paths:{tmp:string},...}, matchingregistration. LiveU+LF/stopempty/finalstopped+LF, allsuccess0 stderr empty. Configbyteidentical. RootOSmatchesactualcompiledc1/newgeneration; peerownPIDnotcontrollerPID.

## C02 denied configuration write and recovery

Require runtimeUIDnonroot. Startreal latestservice fromseed, verifyrealhealth/registration. Recordactualconfigparentmode/bytes; setONLYconfigparent0555 (state/data/tmp remainwritable). CLI LATEST service set hostname 127.0.0.2 =>naturalcapturedwritefailure; thenservice status=>stopped. Oldprocess/listenerend<=10s,no replacement,configbytesexact/notmpwritefile. Restoreoriginaldirmode independentlyBEFORErecovery/finalcleanup. RecoveryCLI LATEST service set hostname 127.0.0.1; start; status; stop; status. Successfulmutation/realhealthynewgenerationatU/liveU+LF/cleanstop/stopped. Finalconfigbytescanonicalseed, preserveunrelatedsentinel. Exactfailurediagnostic/exitpendingRootcapture; no forcedtimeout.

## C03 actual detached sourcechild dependency failure

Q/clean-child-cwd startswithoutbunfig.toml,tsconfig.json,node_modules,dotenvfiles. No runtimeprojectioncopiedthere, no baselinedependencydeletion. Rootchecks global/ancestorprerequisitePRESENCEONLY (neverreadreal.env/configcontents); no silentlyinheritedprojection. Seedsource-local config/releaseownedport. ExactnormalP service start, onlycwdclean-child-cwd. Parentlaunchmustsucceed, externallyobserved genuine detachedchildfailsnaturally. Exactexit/diagnosticRootcapturepending. Start/failure150s retaining product120s policy. ThenPfrominstalledbootstrap service status; stop; status =>stopped/empty/stopped,0/emptystderr. Selectedregistrationabsent/no liveownedservice/listener, configbytespreserved. Don'tclaim DBabsence beyondactualnodes.

Start/failure150s; otherCLI30s; stop90s; HTTPtotal10s; shutdownlistener/process10s. RecordactualCLI/HTTP/partial/errors beforeassertion/nextaction. Mode restoration, selectedpublicstop, listenerrefusal, peerterminateonlyifneeded/reap, helpercleanup/finalsave independent evenpartialsetupfail. Test-forcedpeertermination cannotproveC01naturalreplacement. Allartifacts/hash/modes/sentinels unchanged. Exacterrors viaRootcapture+publicoracle finalGO, then all3independenttests/review. Accepted a/b+c+conservative16cell reconciliation closesparentM0.23,7originalparameterresiduals stayM0.29.


## Exact public argv spelling

```text
FIXTURE_PREFIX --host 127.0.0.1 --port P --ready-file ABS_READY_JSON --transcript ABS_JSONL --password-env M023_LEGACY_PASSWORD
LATEST service set hostname 127.0.0.2
LATEST service set hostname 127.0.0.1
```

Every displayed flag and value is a separate argv element. The fixture only binds the declared owned loopback port and writes the declared ready/transcript paths. It implements no positive V2 response. Root supplies its complete Python-prefix argv; testers may invoke that documented interface without inspecting the fixture source.


## Public peer transcript schema

Each JSONL row has exactly method:string, path:string, status:integer, authenticated:boolean, monotonic:number. `monotonic` is time.monotonic() seconds on the same host. Require an authenticated GET /api/info status404 between the explicit before-start monotonic boundary and the actual CLI result completed_monotonic. Earlier fixture-control or initial-status requests do not prove the replacement command observed the compatibility boundary. Root separately witnesses child exec/exit; the public unittest does not read private OS traces.


## Analyst amendment v1.0.2 — C02 registration after denial

After the denied setter, the selected registration may be absent or a parseable stale registration retaining the pre-mutation id, version, url, pid and password. Record actual presence/contents; reject any replacement identity. Do not require registration bytes to remain on disk. Configuration bytes still must remain exactly unchanged. Stopped status and TCP connection refusal are independently required; Root separately confirms the old process is nonrunning. Neither missing nor stale registration alone proves shutdown. No scenario, production or bound change.


## Analyst amendment v1.0.3 — legacy peer methods

Correct only the owned protocol fixture. Explicitly authenticate/record/respond to GET /api/info, POST /api/experimental/persistent-pty/handoff, and POST /api/experimental/persistent-pty/shutdown. Correct synthetic credentials ->404, empty body; missing/wrong ->401, empty body. Content-Length:0, close response. Transcript actual method/path/status/authenticated/monotonic. Default501 is not this fixture. Version9.8.9, seeded registration and successful replacement expectation unchanged; no pinned-source change. Retain failedR1 natural timeout as unaccepted. Before repeat, preflight all3 endpoints with correct auth404/empty and wrongauth401. During actual start require authenticated404 handoff/shutdown (and /api/info) within start interval, then unforced peer termination/reap and real healthy replacement. No fake positivehealth/versionmismatch/timeout-as-success. Full3independent validation, bounds and cleanup unchanged.


## Public runner optional fallback fields

Natural shared-runner records may omit fallback_termination and fallback_cleanup_exhausted entirely. Preserve absence; reject a nonempty actual fallback_termination or true fallback_cleanup_exhausted. Do not require these supplemental keys and do not use an invented actualfallback_termination alias. CLI launch/reap/exit/signal/timed_out facts remain mandatory as documented.
