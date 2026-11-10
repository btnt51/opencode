# M0-R1-CLI-LIFECYCLE public contract v1.4

Requirements R1L01–08. Fixed32scenarios/130CLIchildren. Builds,HTTP,controls and
polling are separatelyrecorded. This settled v1.4 replaces earlierdraftschemas.

## Profiles and fixtures


| ID | Form | Channel | Version | Artifact |
| --- | --- | --- | --- | --- |
| s | source, no defines | local | local | cli |
| a | compiled | dev | 9.8.7 | cli |
| b | compiled | dev | 9.8.8 | cli |

Compiled builds bind CLI name opencode, Linux libc glibc, FFF libc gnu and
OpenTUI libc glibc, with official empty-assets API-only development profile.
Private config=/sandbox/config, state=/sandbox/xdg/state/opencode,
data=/sandbox/xdg/data/opencode,cwd=/sandbox/cwd. Source config/registration
service-local.json; compiled service.json. Default source port49375, compiled49374.
Private-loopback addresses only. F canonical indent2JSON+LF,mode0600:
{"hostname":"127.0.0.1","port":41001,"password":"lifecycle-old-password","cors":["https://old.example.test"],"env":{"OPENCODE_LIFECYCLE_MARKER":"old"}}
P=41001,Q=41002,OLD=lifecycle-old-password,NEW=lifecycle-new-password,
MARKER=OPENCODE_LIFECYCLE_MARKER. Only controlled marker env may be configured;
never override safety controls. Fresh scenario state/namespace; ordered children
share it only within scenario. Unspecified files absent. Ordinary cases use s/F.
Existing credential files0600; generated secret43base64url chars. Preserve actual
registration bytes (no pretty-print assumption). UUID registration +PID/generation identify daemon; health matches version/PID/URL.

Successful CLI exit0/stderrempty/no signal/timeout/outputlimit. Start/status/restart
URL+LF; stopped status stopped+LF; stop/set/unset empty. Public error substring
normative; private traceback not normative.

## Fixed matrix (family then numeric order)

| ID | Operations and expected observations |
| --- | --- |
| L01 | Config absent: start;status;start;stop;status;stop;restart;stop. First3 sameURL/generation. Stop removes registration/endsgeneration; statusstopped; repeatedstop succeeds; restart newgeneration; generated password persists. |
| L02 | start;missing/wrong/correct Basic health;stop. HTTP401/401/200, passwordOLD in config/registration. |
| L03 | Concurrent2starts; direct serve --service;stop. Starts sameURL/survivinggeneration; one daemon; direct incumbent no-op exit0,empty stdout/stderr. |
| L04 | start;restart;stop. SameconfiguredURL, newUUID/generation, unchangedpassword/config. |
| L05 | Seed registration bytes `{`+LF;start;stop. Replace malformed with real healthy registration. |
| L06 | start;ownedSIGKILL/reap;start;stop. Newgeneration,samecredential/DBpath. |
| L07 | start;ownedSIGSTOP;status;start;stop. Statusstopped; start recovershealthynewgeneration; old ended/reaped. |
| L08 | OwnedTCPfixture holdsP;start exit1 containing Managed service port 41001 and already in use. No manageddaemon; fixture listener staysalive untilcleanup. |
| L09 | Malformed /sandbox/config/opencode.json bytes `{`+LF;start;authenticatedhealth;status;start;stop. Starts exit1 Background service failed to start; health500; statusstopped; faileddaemon owned/stoppable; stop removesregistration/endsit. |
| L10 | start;change ONLY ownedregistrationID to replaced-fixture;wait originaldaemonends;start;stop. Selfeviction, newhealthy generation,samecredential. |
| M01–M05 | Each start;set;status;start;stop. Sets respectively hostname127.0.0.2,port41002,passwordNEW,corshttps://changed.example.test,envMARKER new. Validmutation stopsold beforewrite, noautoreplacement,statusstopped. Onlyselectedfield changes; nextstart appliesaddress/auth/CORS/marker. |
| M06–M10 | Each start;unset;status;start;stop. Unsets respectively hostname,port,password,cors,envMARKER. Same stopping/noautostart behavior. Defaults hostname127.0.0.1,port49375; nextstart regeneratespassword; corsabsent; lastenvkeyremoval removesenvfield. |
| N01–N06 | Each start;invalidmutation;status;stop. Invalid: setport0,setport65536,setcorshttps://bad.example.test/,setenvMARKER(no value),unsetenv(no name),setunknown x. Exit1 exactport/CORS/usage/unknown diagnostics fixed below; configbytes andhealthygeneration unchanged. |
| P01 | start;publicsession+realterminalcreate;stop;status. /bin/sleep args[300] privatecwd; stop endsterminal/helper/daemon;statusstopped. |
| P02 | start;session+terminalcreate;restart;listoldsessionterminals;stop. Originalterminal/helper/daemon end; newdaemon samecredential/newgeneration; terminallistempty. |
| C01 | a start;a status;a stop. Compiled service.json/version9.8.7; source registrationabsent. |
| C02 | a start;b start;b status;b restart;b stop. First3 reuse9.8.7/generation; restart9.8.8/newgeneration; credentialunchanged. |
| C03 | Concurrent a/b starts;b stop. SameURL, one survivinggeneration, either versionwins; registration/healthidentityagree. |
| C04 | Bothconfigsabsent:s start;a start;a stop;s status;s stop. Separatedefaultports49375/49374+files; compiledstop preserves sourcegeneration. |

## Stages and configuration

Exactly one of --preflight,--build,--run. Invalid/duplicate/combined/positional
arguments take precedence: exit2,empty stdout, exact stderr
`usage: probe-cli-lifecycle.ts --preflight|--build|--run` plus finalLF.

Preflight/build require OPENCODE_M0L_BASELINE_ROOT,
OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST,
OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT. Run requires baseline+identity plus
OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST and
OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST_SHA256; it does not require OUTPUT_ROOT.
All paths absolute. OUTPUT is an existing empty0700 directory owned by executing
UID, without symlink components, outside baseline. Preflight leaves OUTPUT empty.

BUILD exports OUTPUT/a/opencode,OUTPUT/b/opencode,OUTPUT/manifest.json ONLY after
both artifacts succeed/verify. Binaries0755,manifest0600. Publication failure
removes newly published outputs, never overwrites independently preexisting data.
Run checks frozen manifestSHA/config/identity/binary hashes before apps, mounts
artifacts RO, verifies hashes afterward, copies exact build records, NEVER builds.

Preflight: helpers/guards only, no build/preload/apps; builds=[],cases=[],
artifact_manifest=null. Build: exactly2 successfulbuilds, cases=[]. Run: same2
records+32cases. BUILD and artifactverification NEVER execute generated CLI:
no --help/--version/selfinspection/serve commands. Verify bytes/modes/hashes,
consumed inputs/simulation graph membership, official prohibited-payload markers
and manifest bindings nonexecutingly. No release selection/download/install.

Validate all required config in order: baseline; identity path; OUTPUT for
preflight/build or artifactmanifest path forrun; frozen manifestSHA forrun.
First invalid field wins; finish configuration before Git/JSON identity checks.
Unset/empty => configuration_missing. Relative/nonexistent/file/nondirectory or
unreadable/unsearchable baseline => configuration_invalid. Directory available
but pinnedGit commit/tree unavailable => baseline_unavailable; availableGit but
source/mode/identity unverifiable/different => identity_unverified.
Manifest unset/empty => configuration_missing; relative/nonexistent/directory/
nonregular/unreadable => configuration_invalid. Readable malformedJSON/bad schema/
identitybinding => identity_unverified. OUTPUT every path/owner/mode/emptiness/
symlink violation => configuration_invalid. FrozenSHA absent/empty=>missing;
not lowercase64hex=>configuration_invalid; validhex but mismatchesbytes=>
artifact_unverified. After validconfig verify Git/source, identitybindings,
then artifactmanifest/binaries; missing/changed/incorrectbinary=>artifact_unverified.
Example relativebaseline+missingidentity => configuration_invalid; valid readable
baseline+missingidentity=>configuration_missing even ifGitbad. Readable malformed
identity+missingOUTPUT=>configuration_missing before JSON adjudication.

Failurecategory order: configuration_missing,configuration_invalid,
baseline_unavailable,identity_unverified,isolation_unavailable,isolation_failed,
build_failed,build_timeout,build_output_limit,artifact_unverified,capture_failed,
capture_timeout,capture_output_limit,cleanup_failed,internal_error.
Cleanup failure overrides earlier failures. Before any appattempt: blocked/no
cases. After appattempt: incomplete with genuine attemptedprefix. Expected CLI
nonzero is raw evidence, not automatically operationalfailure. No success invented.

## Exact schema notation

Object declarations specify exact key order, no extra keys; nullable keys present.
S string;NS nonemptystring;A absolutepath;H lowercase64hexSHA256;OID lowercase40hex
Git objectID;N nonnegative safeint;P positive safeint;B bool;Bytes canonical
reversiblebase64. Headers lexically sorted [lowercase_name:S,value:S][]; duplicates
retain valueorder. Gen={pid:P,start_identity:NS}, decimal kernelstartticks.
File={path:A,exists:B,mode:N|null,bytes_base64:Bytes|null}; absent=>null/null.

```text
Top={schema_version:1,task:"M0-R1-CLI-LIFECYCLE",mode:"preflight"|"build"|"run",
 status:"complete"|"blocked"|"incomplete",failure_code:S|null,
 identity:Identity|null,isolation:Isolation|null,
 artifact_manifest:{path:A,sha256:H}|null,builds:Build[],cases:Case[],
 cleanup:Cleanup,limitations:S[]}
```

Canonical indent2UTF8JSON+LF,empty controllerstderr; exit0 complete,otherwise1.
Before acquisition identity/isolation/artifact_manifest=null,builds/cases=[],empty
completecleanup. Laterfailures retain all genuine acquired metadata.

## Identity and build

```text
Dependency={specifier:NS,from:A,resolved:A,realpath:A,package:NS,
 version:NS|null,sha256:H}
NativeInput={path:A,sha256:H,size:P,mode:N}
SourceRecord={path:S,mode:"100644"|"100755"|"120000",git_blob:OID,sha256:H}
FrozenIdentity={schema_version:1,task:"M0-R1-CLI-LIFECYCLE",baseline_commit:OID,
 tree:OID,source_manifest:{count:P,sha256:H},lockfile_sha256:H,
 bun:{path:A,sha256:H,version:NS},dependency_count:P,
 normalized_dependency_sha256:H,native_inputs:NativeInput[],
 build_configuration_sha256:H}
Identity={baseline_commit:OID,baseline_root:A,tree:OID,
 source_manifest:{count:P,sha256:H},lockfile_sha256:H,
 bun:{path:A,sha256:H,version:NS},resolved_dependencies:Dependency[],
 native_inputs:NativeInput[],identity_manifest:{path:A,sha256:H},
 build_configuration_sha256:H,profiles:Profile[],verified:B}
Profile={id:"s"|"a"|"b",execution:"source"|"compiled",cli_name:"opencode",
 version:NS,channel:"local"|"dev",artifact:"cli",conditions:"bun-default",
 preload:S[],defines:{name:NS,value:S}[],executable:A,
 executable_sha256:H|null,entrypoint:A|null}
```

Dependencies sorted/dedup by(from,specifier). Nullversion ONLY verifiedversionless
workspacepackage. Source7908 pathsorted records pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Nativeinputs sortedpath, actual required executables/libraries/assets. Root freezes
actual expanded source/locked/native/config identity, no oldcount assumption.
Dependency digest: verified B-root strings replacedB,orderedfields retained,
compactUTF8JSON+LF SHA256. Actual consumedgraph attested during BUILD, not required
as a precompilation generateddigest.

Profiles s,a,b order. Source executable/hash=Bun, entrypoint ordinaryCLI;
source preload=["@opentui/solid/preload"],defines=[]. Compiled preload=[],entrypoint
null. Preflight compiled paths OUTPUT/{a,b}/opencode, hashesnull; build replaces
null only after publication; run uses frozenmanifestpaths/hashes. Compileddefines
ordered: OPENCODE_VERSION selectedversion;OPENCODE_CLI_NAME opencode;
OPENCODE_CHANNEL dev;OPENCODE_ARTIFACT cli;OPENCODE_LIBC glibc;FFF_LIBC gnu;
process.env.OPENTUI_LIBC glibc. Last is builddefine,not inheritedenv.

```text
BuildConfiguration={entrypoints:A[],tsconfig:A,target:"bun",
 format:"esm",minify:true,bytecode:true,sourcemap:"inline",splitting:true,
 external:["node-gyp"],compile:{autoloadBunfig:false,autoloadDotenv:false,
 autoloadTsconfig:true,autoloadPackageJson:true,target:"bun-linux-arm64",
 executablePath:null,outfile:A,execArgv:["--smol",
 "--user-agent=opencode/dev/VERSION/cli","--use-system-ca","--no-warnings","--"],
 windows:{}},define:{name:NS,literal:S}[],web_assets:"official-empty-archive",
 plugins:S[]}
Plugin={role:S,name:NS,entrypoint:A,sha256:H}
BuildInput={path:NS,kind:"workspace"|"dependency"|"native"|"virtual",sha256:H,
 size:N,git_blob:OID|null}
Build={id:"BUILD:a"|"BUILD:b",profile_id:"a"|"b",status:"complete"|"failed",
 configuration:BuildConfiguration,plugins:Plugin[],inputs:BuildInput[],
 input_manifest_sha256:H,stdout_base64:Bytes,stderr_base64:Bytes,
 exit_code:N|null,signal:S|null,timed_out:B,output_limited:B,elapsed_ms:N,
 artifact:{path:A,sha256:H,size:P,mode:493}|null}
ArtifactManifest={schema_version:1,task:"M0-R1-CLI-LIFECYCLE",baseline_commit:OID,
 identity_manifest_sha256:H,build_configuration_sha256:H,builds:Build[]}
```

Pluginrole order app-assets,solid-transform,parcel-binding,pty-embedding,
simulation-graph. Configuration.plugins EXACTorderedactual names:
opencode-app-assets,bun-plugin-solid,parcel-watcher-binding,opencode-pty-binary,
opencode-simulation-graph. They equal Build.plugins[].name in role order.
Define.literal is JSstringliteral ofvaluesabove. Configuration
hash=compactUTF8JSON+LF of[configA,configB], normalized B-root=>B,outputroot=>OUTPUT;
observedresults excluded. Buildinputs sorted/dedup(path,kind),workspaceGit-bound,
dep/nativeactualbytes; virtual officialemptyassets allowed, no alternativeappsource.
Record actual consumedinput evidence, not a scan falsely called executedgraph.
Inputdigest compactJSON+LF. Bothcompletebuilds athenb in artifactmanifest.
Compilerdiagnostics may be nonemptystderr. Successfulartifacts regularnonempty0755.
Root independently adjudicates/freezes manifestSHA before any app.

## Isolation and cleanup

```text
Isolation={backend:"unshare+bwrap",
 tools:{name:NS,path:A,sha256:H,version:NS}[],
 controls:{name:S,status:"pass"|"fail"|"unavailable",evidence:S[]}[],
 environment_names:S[],mounts:{readonly:A[],writable:A[]},
 limits:{process_timeout_ms:180000,http_timeout_ms:5000,
 scenario_timeout_ms:600000,scenario_teardown_ms:30000,
 build_timeout_ms:600000,build_total_timeout_ms:1200000,
 build_address_space_bytes:8589934592,run_timeout_ms:3600000,
 stdout_bytes:1048576,stderr_bytes:1048576},home_preserved:B,uid_preserved:B}
Cleanup={processes:{pid:P,start_identity:NS,stopped:B}[],
 owned_paths:{path:A,removed:B}[],retained_artifacts:{path:A,sha256:H}[],complete:B}
```

Tools order unshare,bwrap; mounts sorted. New13controls EXACTorder:
uid_preserved,home_preserved,private_cwd,private_write,host_canary_hidden,
readonly_input,ipv4_external_denied,ipv6_external_denied,private_loopback_only,
pathname_unix_denied,abstract_unix_denied,child_environment_allowlisted,
descendant_cleanup. All pass beforebuild/apps; never change oldacceptedcontrols.
Useownedoutercanaries+privateinterface/route evidence, NEVER Internet/userprobes.
Onlyprivate lo up; host sockets/files hidden. Scenario namespace persists across
CLI children; controller reaps detached descendants. Source dotenv discovery
encounters no accessible.env files.

Baseenv exact sorted20 names:
HOME,LANG,LC_ALL,NO_COLOR,OPENCODE_CONFIG_DIR,OPENCODE_DISABLE_FFF,
OPENCODE_DISABLE_FILEWATCHER,OPENCODE_DISABLE_MODELS_FETCH,
OPENCODE_DISABLE_PROJECT_CONFIG,OPENCODE_TEST_HOME,PATH,PWD,TEMP,TERM,TMP,TMPDIR,
XDG_CACHE_HOME,XDG_CONFIG_HOME,XDG_DATA_HOME,XDG_STATE_HOME.
LANG/LC_ALL=C.UTF-8,NO_COLOR=1,TERM=dumb,PATH=/usr/bin:/bin,
PWD=/sandbox/cwd,TEMP/TMP/TMPDIR=/tmp,OPENCODE_CONFIG_DIR=/sandbox/config,
OPENCODE_TEST_HOME=/sandbox/test-home,XDG_CACHE_HOME=/sandbox/xdg/cache,
XDG_CONFIG_HOME=/sandbox/xdg/config,XDG_DATA_HOME=/sandbox/xdg/data,
XDG_STATE_HOME=/sandbox/xdg/state. Added switches EXACTLY
OPENCODE_DISABLE_MODELS_FETCH=1,OPENCODE_DISABLE_PROJECT_CONFIG=1,
OPENCODE_DISABLE_FILEWATCHER=1,OPENCODE_DISABLE_FFF=1. Names sorted; onlyHOMEstring
inherited; HOMEcontentsprivate. Otherroots/normalvalues inheritedpublicprofile.
Daemon may additionally receive only controlled MARKER fromservicefixture; parent
CLI neverinheritsMARKER. Never emit unrelated processenvironmentvalues.

Cleanup processes sorted(pid,start_identity),paths sorted. All owneddetached
generations dead/reaped; externalROinputs notcleanup targets. Successfulbuild
retains2binaries+manifest as authorizedexports; run retained_artifacts=[]. Failed
build leaves no newlyexportedartifacts. Disposableprojection/state removed;
complete implies cleanup.complete=true and allstopped/removed flags true.
Build each600s,total1200s,8GiBaddressspace,1MiBperstream. CLI180s,HTTP5s,
scenario600s,teardown30s,run3600s+teardown. Never shorten originalapp retrytimings.

## Snapshots, cases and operations

```text
Process={pid:P,start_identity:NS,parent_pid:P,namespace_pid:P,pid_namespace:NS,
 nspid:P[],role:"controller"|"cli"|"daemon"|"pty-helper"|"terminal"|
 "port-fixture"|"other",alive:B,state:S|null,executable:A|null,argv:S[],marker:S|null}
Snapshot={configs:File[],registrations:File[],temporaries:File[],
 registration_temporaries:File[],databases:{path:A,exists:B}[],processes:Process[],
 listeners:{address:S,port:P,owner:Gen}[]}
Case={id:S,fixture:S,profile_ids:S[],
 isolation:{controller:Gen,pid_namespace:NS,network_namespace:NS},
 initial:Snapshot,operations:Operation[],final:Snapshot}
Operation={id:S,kind:"cli"|"http"|"control"|"observe",profile_id:"s"|"a"|"b"|null,
 request:Request,result:Result,before:Snapshot,after:Snapshot}
CLIRequest={argv:S[],executable:A,executable_sha256:H,environment_names:S[],
 concurrent_group:S|null}
CLIResult={stdout_base64:Bytes,stderr_base64:Bytes,exit_code:N|null,signal:S|null,
 timed_out:B,output_limited:B,started_ms:N,ended_ms:N,elapsed_ms:N}
HTTPRequest={method:"GET"|"POST",url:S,headers:Headers,body_base64:Bytes}
HTTPResult={status:N|null,headers:Headers,body_base64:Bytes,
 error:null|"transport"|"timeout"|"output_limit",elapsed_ms:N}
ControlRequest={action:"signal"|"replace-registration-id"|"start-port-fixture"|
 "wait-exit",target:Gen|null,value:S|null,deadline_ms:N}
ControlResult={applied:B,error:S|null,elapsed_ms:N}
ObserveRequest={subject:"processes"|"marker"|"listeners",target:Gen|null}
ObserveResult={observed:Snapshot,error:S|null,elapsed_ms:N}
```

PIDnamespace measured pid:[DIGITS]; firstNSPid=report-visiblepid,last=namespace_pid.
Parent/generation establishes ownedcontroller descent. Retain everydiscovered
ownedgeneration, includingendedones. Onlymeasure MARKER for livedaemon; otherwise
null. No otherenv dump. Listeners onlymeasuredownedTCP; privatePTYUnixsockets
coveredby ownership/cleanup. Observepreservesactualstate,never invented success.
Times monotonicrelativecase; CLIelapsed=ended-started.

Snapshot inventories sorted/stable acrossscenario:
configs /sandbox/config/{opencode.json,service-local.json,service.json};
temporaries same3paths+.tmp, absent atnormalboundaries;
registrations /sandbox/xdg/state/opencode/{service-local.json,service.json};
registration_temporaries actualUUID-suffixedtemps found,bynormally[];
databases /sandbox/xdg/data/opencode/{opencode-local.db,opencode.db},eachwith
-shm/-wal,all6paths sorted. All DBsinitiallyabsent; selectedmainDBexistsafterhealthy
startup; WAL/SHMobservednotfixed. FailedbootDBexistence notprescribed. NeverreadDB
contents. Config/registrationcredentials0600; absentobservations nullmode/bytes.

Caseorder L01–L10,M01–M10,N01–N06,P01–P02,C01–C04;fixture=ID,
profile_ids dedupsorted s,a,b. CLI IDs SCENARIO:cli:01,:02,... inlistedinvocation
order, exactly130. Controls fixed:
L06:control:kill/reap betweenstarts;
L07:control:stop beforestatus;
L08:control:occupy beforestart;
L10:control:replace/evict betweenstarts.
P01/P02:observe:terminal aftercreate,beforestop/restart. Signals ONLY SIGSTOP/KILL
onattestedownGen. ReplaceID onlyowneddaemon; fixturevalue127.0.0.1:41001,targetnull.
Waitexit deadline15000ms; no arbitraryuserinputs/targets accepted.

L03/C03 first2CLI form SCENARIO:group:01: startbothbeforeawait,equal groupbefore/
after snapshots,afterbothfinished+converged(deadline15000ms). Intervals overlap
max(starts)<min(ends); outputssameURL,exactlyonelivedaemon. Group snapshots are not
individualexit snapshots. Serializedoperations preserve declaredlaunch/reservation
order, concurrentmembers adjacent; completion order never reordersrecords.

After eachsuccessfulstart/restart authenticated readinessHTTPanchor, exceptpaired
starts onegroupanchor. IDs SCENARIO:http:cliNN-ready:0001 or
SCENARIO:http:group01-ready:0001; retries increment4digit suffix, allattempts
retained, deadline15000ms. Healthy=HTTP200+matchingidentity+measuredlivegeneration.
Polling is auxiliary, notextraCLI/scenarios.

## HTTP and observable semantics

GET /api/info, Basic usernameopencode. Exact UNWRAPPEDhealthJSON:
{version:string,pid:nonnegativeint,urls:string[],paths:{tmp:string}}.
PID=positive registrationnamespacePID,urls=[registration.url],tmp=/tmp/opencode.
Healthy200; failedboot500 withsameidentityshape. Missing/wrongcredentials401,
emptybody, www-authenticate: Basic realm="Secure Area".
Registration exactfields{id,version,url,pid,password}; daemonID UUIDv4; deliberate
L10 replacement notUUID. L03 directserve exit0/emptybothstreams/no newdaemon.

L02 afterstartHTTPorder L02:http:no-auth:0001,L02:http:wrong-auth:0001,
thenordinaryreadyanchor usingOLD; suppress genericreadybeforethetwo401s.
Wrongpassword lifecycle-wrong-password. L09 failed-info ID
L09:http:failed-info:0001, authenticatedOLD.

Mcase set/unset argv are literal: M01 service set hostname 127.0.0.2;
M02 set port 41002;M03 set password lifecycle-new-password;
M04 set cors https://changed.example.test;M05 set env OPENCODE_LIFECYCLE_MARKER new;
M06 unset hostname;M07 unset port;M08 unset password;M09 unset cors;
M10 unset env OPENCODE_LIFECYCLE_MARKER (allafterliteral service).
N01/N02 service set port 0/65536 => stderr substring
Port must be between 1 and 65535;
N03 service set cors https://bad.example.test/ =>
CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes;
N04 service set env OPENCODE_LIFECYCLE_MARKER =>
Usage: opencode service set env <key> <value>;
N05 service unset env => Usage: opencode service unset env <key>;
N06 service set unknown x => Unknown service config key: unknown.
AllN exit1/emptystdout, unchangedconfigbytes andhealthygeneration.

EveryMcase GET/api/info auth+Origin probes afterfirstready andsecondready:
SCENARIO:http:before-old-origin:0001,before-new-origin:0001,
after-old-origin:0001,after-new-origin:0001 (fullsameprefix).
Origins https://old.example.test / https://changed.example.test. Responses200.
Before old access-control-allow-origin=old,newheaderabsent.
AfterM04 oldabsent/new=new;afterM09bothabsent;allothersoldallowed/newabsent.
Markerbeforeold;afternextstart M05new,M10null,othersold.

F seeded selectedprofileconfig everycaseexceptL01/C04; C01–C03 compiledF/source
configabsent. L01 generatedsecret43+oneLF persists. M03nextusesNEW; M08nextpersists
fresh43secret; afterreadiness GET/api/info OLD =>401 IDs
M03:http:old-password:0001 / M08:http:old-password:0001.
OtherM/P/L04/L06/L07/L10/C02 preserveOLD. C04 credentials independentlygenerated,
no crossserviceequalityassertion. ValidM endsold beforecommandends,registration
absent,no autoreplacement; unchangedtypedfieldsretainF; lastenvremovalremovesfield.

PTY afterinitialready: Pxx:http:session-create:0001,terminal-create:0001,
Pxx:observe:terminal. POST/api/session JSON{} authOLD =>200{data:object},
nonemptydata.id prefixses, otherfields preservednotlifecyclecriteria.
POST/api/experimental/session/SESSION_ID/terminal EXACTJSON:
{"command":"/bin/sleep","args":["300"],"cwd":"/sandbox/cwd","title":"lifecycle-fixture","env":{},"size":{"cols":80,"rows":24}}
=>200{data:TerminalInfo}; TerminalInfo fields:
{id:string,title:string,command:string,args:string[],cwd:string,
status:"running"|"exited",pid:nonnegativeint,exitCode?:nonnegativeint,
sessionID:string,foregroundProcess:string|null,size:{cols:positiveint,rows:positiveint},
output:{head:nonnegativeint,tail:nonnegativeint}}.
Runningrequirespid>0,id ^pty_persistent_[1-9][0-9]*$,matchingrequestfields/session,
exitCodeabsent. Outputcounters/foregroundProcess observednotfixed. BindterminalPID
torealownedgeneration executing /bin/sleep300; recordhelper separately. Explicit
stop/restart ends/reaps botholdterminal/helper anddaemon. P02 afterrestart GETsame
collection ID P02:http:terminal-list:0001 =>200exactJSON{data:[]}; oldsessionpersists.
No prompts/modelrequests.

## Test inputs, limits and scope

Root alone executesall tests/controllers/builds/apps. Requiredsavedtestenv:
OPENCODE_M0R1_LIFECYCLE_PREFLIGHT_REPORT,
OPENCODE_M0R1_LIFECYCLE_BUILD_REPORT,
OPENCODE_M0R1_LIFECYCLE_REPORT,
OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST,
OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST.
Optional BUILD_FAILURE_REPORT (sameprefix) is additionalevidence,neverreplacement.
RootsuppliesabsoluteOPENCODE_REPO/OPENCODE_BUN forpublicnegativeoperationchecks;
never launchpositivecontroller/build/capturefromtests. Missingrequiredsavedstage
fails, no skips. A blockedbuild retainsattempteda/bprefix,no cases/artifactmanifest;
attemptfailedartifactnull. Allcompletebuild/run requirebothcompletefrozenbuilds.

Exactlimitations ordered: raw_capture_only;semantic_adjudication_required;
thirdparty_transitive_file_content_not_fully_qualified;
linux_source_local_and_dev_compiled_api_only_lifecycle_profile;
other_channels_platforms_and_legacy_protocol_replacement_unqualified;
web_ui_distribution_and_arbitrary_terminal_workloads_unqualified;
rust_cli_parity_unqualified;full_m0_remains_open.

PrivateLO/PID/mount scenario isolation,actualHOMEstring/privatecontents,original
Rust+JSplugin scope and everyremainingCLI/M0 obligation retained. Newprofile does
notqualifywebUI/install/update/otherplatforms/channels/nativeRust orfullCLI/M0.

## Source-confirmed build-input values (v1.4)

For verified absolute B, both configs entrypoints=[B+"/packages/cli/src/index.ts"],
tsconfig=B+"/packages/cli/tsconfig.json". These are canonicalabsoluteequivalents
of officialpackage-relativebuildarguments. Both consumedgraphs contain EXACT
virtual row: path="virtual:opencode-app-assets",kind="virtual",size=17,git_blob=null,
sha256=SHA256(UTF8("export default {}")),NOtrailingnewline. This is the public
module request, not internalnamespace; official-empty-archive is ONLYconfigvalue.
Both graphs also require these workspace records (one full path per line):

```text
B + "/packages/simulation/src/frontend/simulation.ts"
B + "/packages/simulation/src/frontend/server.ts"
B + "/packages/simulation/src/control-server.ts"
```

Their bytes/size/SHA/Gitblob bind to pinnedsource. Afterseparatornormalization /,
no input path contains the literal `/packages/simulation/src/frontend/png.`. These areexisting
officialverificationcriteria; scansremainnonexecuting. No cases/limits changed.
