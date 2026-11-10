# Public annex v1.5 — M0-R1-CLI-AUTH

Frozen finite88-case offline Linux reference profile; native Rust parity/full
CLI/M0 remain open. IDs in exact order: A01–08,S01–16,N01–08,K01–06,F01–20,
O01–10,C01–07,I01–07,E01–04,D01–02. All cases required.

## Fixtures and sequences

Fresh isolated profile per case, except listed multi-command sequences.
G=owned-auth/Owned Auth; U=owned-other/Other Auth. Keys A/B owned-key-a/b;
labels Owned A/B. U sentinel key owned-other-key,label Other Account.
Command writes stderr Owned authentication progress+LF, delayed stdout
owned-command-key+LF, exit0. progress delays enough to observe pending progress.
nonzero writes Owned command failed+LF to stderr, exit7; empty exits0 with no
stdout; missing is nonexistent owned absolute executable. pending-command writes
Owned pending command progress+LF to stderr then waits beyond observation window.
All execution uses owned local argv, no remote authentication.

OAuth loopback URL http://127.0.0.1:49378/authorize, owned access/refresh grants,
future expiration. auto delayed success; failed delayed Owned callback rejected;
expired unresolved/already-expired deadline; pending unresolved/no immediate
expiry; code accepts only owned-code; start-fail rejects authorization creation.
Method ambiguity: distinct dup1/dup2 IDs,label Duplicate. Ordinary registration:
key,command,auto,failed,expired,code; public method chooser puts key last.
Form integration owned-form/Owned Form has sole OAuth-auto method form,
case-specific fields; authorize writes exact answer record to
/sandbox/markers/form-answer.json before returning authorization. Marker initially
absent. Browser is an explicitly declared owned stub recording local URLs.

R=start private service, GET model/default readiness, GET integration inventory.
P(A)=POST key with frozen key/label, GET G and bind sole new credential to A.
Similarly B/U. J=auth list --format json; T=auth list.
L(G,m,args)=auth login owned-auth --method m plus listed args.
SW(G,a)=auth switch owned-auth a; OUT(G,a)=auth logout owned-auth a.
V=GET inventory, compare complete membership/order against frozen inputs.
Every case except A01/I07: R → listed seeds → CLI → V. V follows EACH CLI in
multi-CLI sequences. Account cases seed U sentinel and preserve it.
Unspecified CLI is nonterminal. Success exit0; validation/selection failure1,
seeded accounts unchanged. Teardown records owned processes/paths absent.
PTY: stdin/stdout terminal, stderr separate pipe;24x100,xterm-256color,echo off.
Record ordered prompt-triggered input bytes. Q=Ctrl-C at named prompt/progress.

## Case catalog

| IDs | Exact sequence/outcome |
| --- | --- |
| A01 | bare auth, help stdout,0,empty stderr; no service |
| A02,A03 | empty T,J respectively |
| A04,A05 | P(A),P(B), T/J respectively; G[B,A] |
| A06,A07 | G env method OWNED_AUTH_TOKEN, owned dummy server value, T/J |
| A08 | env fixture+P(A), J; stored A then env |
| S01–03 | P(A),P(B),P(U); SW target owned-auth/oWnEd AuTh/owned-auth/// respectively, account A; G[A,B] |
| S04 | G/U both named Owned Auth; P(A),P(U); SW 'Owned Auth' A; ambiguous integration |
| S05 | P(A),P(U); SW missing-auth A; integration not found |
| S06,S07 | P(A),P(B),P(U); SW G A/oWnEd A respectively; G[A,B] |
| S08 | P(A),P(B),P(U); SW G missing-account; credential not found |
| S09 | P(A),P(B),P(U); PATCH A/B label Duplicate; SW G Duplicate; ambiguous |
| S10 | P(A),P(B),P(U); SW G U; credential not found for G |
| S11 | P(A),P(B),P(U); OUT G A then B; G[B] then empty |
| S12 | P(A),P(B),P(U); OUT G oWnEd B then Owned A; G[A] then empty |
| S13 | P(A),P(U); OUT G missing-account; credential not found |
| S14 | P(A),P(B),P(U); PATCH labels Duplicate; OUT G Duplicate; ambiguous |
| S15 | G env only,P(U); OUT G anything; instruct unset OWNED_AUTH_TOKEN |
| S16 | G empty,P(U); OUT G anything; no stored credentials |
| N01–03 | auth login/logout/switch without target; integration ID/name required |
| N04,N05 | empty accounts; auth logout/switch owned-auth; Pass a credential ID or label when running without an interactive terminal |
| N06 | multi-method G, auth login owned-auth; pass --method |
| N07 | L(G,key); API key requires terminal |
| N08 | form [{key:v,type:string}], L(owned-form,form), no answers; form requires terminal |
| K01 | PTY L(G,key), key A; label Owned Auth |
| K02 | two PTY L(G,key), keys A then B; labels Owned Auth/Owned Auth 2,newest first |
| K03 | key label Owned key; PTY method oWnEd KeY; key A at Owned key prompt |
| K04 | PTY key,Q at input;130,Cancelled,no account |
| K05 | PTY key,empty input,Required,then key A; one account |
| K06 | P(A),P(B),SW G B; order remains[B,A] |
| O01 | L(G,auto); OAuth,label Owned Auth |
| O02 | L(G,failed); Owned callback rejected,no account |
| O03 | L(G,expired); Authorization expired,no account,bounded40seconds |
| O04 | PTY L(G,pending),Q Waiting for authorization;0,Canceled,no account |
| O05 | PTY L(G,code),owned-code at Paste the authorization code; OAuth |
| O06 | nonterminal code; terminal required,no account |
| O07 | PTY code,owned-wrong-code;1,Authentication failed,UnexpectedStatus: 500,no account |
| O08 | L(G,start-fail); authorization fails,no account |
| O09 | L(G,missing-method); not found,available method IDs |
| O10 | duplicate method labels,L(G,Duplicate); ambiguous,not authorized |
| C01 | L(G,command); key account |
| C02 | L(G,progress); observe Owned authentication progress before success |
| C03 | L(G,nonzero); Owned command failed,no account |
| C04 | L(G,empty); Authentication command returned no credential,no account |
| C05 | L(G,missing); authentication failure,no account |
| C06 | PTY pending-command,Q Owned pending command progress;0,Canceled,no account,child terminates |
| C07 | L(G,command),--answer v=x; Unknown form field: v,no command/account |
| I01 | PTY auth login --method key,select unique Owned Auth,provide key A |
| I02 | PTY auth login owned-auth,choose Owned command; success |
| I03 | P(A),P(B),PTY auth logout,choose G then active B;G[A] |
| I04 | P(A),P(B),PTY auth switch owned-auth,choose A;G[A,B] |
| I05 | PTY auth login,Q integration picker;130,no account |
| I06 | P(A),P(B),PTY auth switch owned-auth,Q account picker;130,G[B,A] |
| I07 | no separate service; auth login owned-auth --method command --standalone then auth list --standalone --format json; persisted account,both0 |
| E01 | explicit ownedserver JSON list, both password variables removed; exit1,empty stdout,generic compatible-V2-health stderr; V empty |
| E02 | seed A; explicit JSON list wrong password then correct owned password; each followed by V; failure generic health stderr then exact successful G[A] JSON |
| E03 | same,owned reserved loopback port without listener; unreachable |
| E04 | auth list --server URL --standalone --format json; conflicting flags |
| D01 | auth login http://127.0.0.1:49378 --method login; valid local manifest; integration URL,name/label127.0.0.1,key account |
| D02 | same target /no-auth,manifest{}; discovery fails,no account |

## Exact form cases

Each row is entire fields array, except conditional rows include gate/value.
Use repeated --answer args. Options a/b have value a/b,label A/B.
Success0,exact marker,one OAuth. Failure1,logical stdout diagnostic,empty stderr,
absent marker,no account. Conditions use when:[{key:gate,op:eq,value:on}].

| ID | Fields / answers | Expected |
| --- | --- | --- |
| F01 | required string v;v=a=b | {v:"a=b"} |
| F02 | required number v;v=2.5 | {v:2.5} |
| F03 | required integer v;v=2 | {v:2} |
| F04 | required boolean v;v=false | {v:false} |
| F05 | required multiselect v,options a/b;v=["a","b"] | {v:["a","b"]} |
| F06 | string v,hidden,default base;no answers | {v:"base"} |
| F07 | same;v=override | {v:"override"} |
| F08 | required string v;v=first,v=last | {v:"last"} |
| F09 | string v;broken | Expected --answer key=value |
| F10 | string v;other=x | Unknown form field: other |
| F11 | hidden string gate default off;required string v when gate=on;v=x | Form field is not active: v |
| F12 | number v;v=oops | Expected a JSON value for form field: v |
| F13 | number v;v="2" | v: Expected a number |
| F14 | number v,minimum2;v=1 | v: Must be at least 2 |
| F15 | integer v;v=1.5 | v: Expected an integer |
| F16 | string v,minLength2;v=x | v: Must be at least 2 characters |
| F17 | string v,options [{value:"a",label:"A"},{value:"b",label:"B"}],custom:false;v=c | v: Select an available option |
| F18 | multiselect v,options a/b,maxItems1;v=["a","b"] | v: Select at most 1 |
| F19 | external v,owned loopback URL;v=true | External form field requires interactive confirmation: v |
| F20 | hidden string gate default on;required string v when gate=on;v=ok | {gate:"on",v:"ok"} |

## Public interfaces

CLI: auth; auth list [--format default|json]; auth login [target] [--method METHOD]
[--answer key=value]...; auth logout/switch [target] [credential]. Each subcommand
accepts [--server URL | --standalone]. Explicit connection OPENCODE_PASSWORD;
legacy OPENCODE_SERVER_PASSWORD fallback,primary wins. Correct owned credentials
are used for readiness/state observations even in failed client-credential cases.

HTTP GET /api/model/default,/api/integration,/api/integration/:id.
POST /api/integration/:id/connect/key {key,answer?,label?}.
PATCH /api/credential/:id {label}; POST .../:id/activate; DELETE .../:id.
OAuth POST /api/integration/:id/connect/oauth {methodID,answer?,label?};
GET .../oauth/:attemptID; POST .../oauth/:attemptID/complete {code?};
DELETE .../oauth/:attemptID. Command POST .../connect/command {methodID,label?},
GET/DELETE .../command/:attemptID, no completion endpoint.
POST /api/experimental/integration/wellknown {url}.
Location-bound query location[directory]=/sandbox/cwd; JSON envelope
{location:{directory},data:...}. Empty model/default data null.
Reads/attempt creation200; key/credential mutations,OAuth completion/cancel and
wellknown204 empty. JSON content-type for POST/PATCH bodies.
OAuth attempts contain attemptID,time.created/expires,url,instructions,mode.
Status pending/complete/failed/expired with time; failed adds message; pending
command may have progress. Do not assume fixed generated attempt-ID format.
Credential IDs cred_,bound to creating public operations,unique per integration.

Integration IDs exact after trailing slash removal; names case-insensitive.
Credential IDs precede case-insensitive labels. OAuth/command IDs case-sensitive,
labels case-insensitive; key accepts case-insensitive key or configured label.
Default table W=max displayed integration-name UTF16 lengths+2; each row name
padded to W+source padded to28+stored/environment. No header/truncation,LF lines
and finalLF. Source credential label/env variable; IDs never affect padding.
Empty output No authenticated integrations+LF; JSON two-space indent/finalLF.
Preserve raw ANSI/spinners; assert stable logical messages separately. Secret
key/grant values never appear in CLI streams. Prompt cancel130/Cancelled;
pending polling cancel0/Canceled. Both preserve accounts.

## Normative artifact schema v1.5

All fields below required unless optional explicitly. Nullable keys exist with
null. Additional diagnostics permitted, never replacing required fields. SHA is
lowercase64hex. Generation={pid:positive integer,start_identity:nonempty string}.
JSON means any JSON value. Environment maps names to string|null; null removes
that launch variable. Common fixture overlay includes BROWSER=/sandbox/config/
owned-browser and XDG_CURRENT_DESKTOP=X-Generic. Env cases add OWNED_AUTH_TOKEN.
E01/E02 vary client environment without changing server credentials.

Substitutions ONLY {{credential:NAME}},{{server_url}},{{service_password}}.
Apply to CLI argv tokens, HTTP paths/bodies, expected output values, never shell.
Password substitution is client-environment only. Evidence keeps literal password
token, never serializes actual service password. Other reported argv/paths resolve
IDs/URLs. Identity aliases never supply expected labels or state.

```text
Manifest={schema_version:1,task:"M0-R1-CLI-AUTH",contract_version:"1.5",
 baseline_commit:"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",fixtures:Fixture[88]}
Fixture={case_id:string,provenance:"owned_synthetic",files:FileInput[],
 environment_overlay:Environment,observation_paths:string[],initial_accounts:[],
 aliases:AliasDeclaration[],steps:Action[]}
FileInput={source_path:absolute string,sandbox_path:absolute /sandbox path,
 mode:integer0..511,sha256:SHA}
```

Accounts are seeded by declared public actions only; initial_accounts exactly[].
File inputs unique, hash/mode verified. observation_paths exactly in this order:

```text
/sandbox/config/.opencode/opencode.json
/sandbox/config/.opencode/opencode.jsonc
/sandbox/config/cli.json
/sandbox/config/opencode.json
/sandbox/config/opencode.jsonc
/sandbox/markers/browser.log
/sandbox/markers/form-answer.json
```

### Ordered manifest actions

Action=CLIAction|HTTPAction|ServerAction. IDs unique within case; execution order
is array order. Report sequence_index is zero-based manifest action index.

```text
CLIAction={id:string,kind:"cli",argv:string[],stream_mode:"pipe"|"pty",
 environment_overlay:Environment,pty:PTYPlan|null,expected:CLIExpectation}
PTYPlan={rows:24,columns:100,term:"xterm-256color",echo:false,
 inputs:[{wait:nonempty string,bytes_base64:string}]}
HTTPAction={id:string,kind:"http",method:"GET"|"POST"|"PATCH"|"DELETE",
 path:string,authentication:"owned_service",body:JSON|null,
 expected:HTTPExpectation}
ServerAction={id:string,kind:"server_launch",argv:["serve","--service"],
 expected:{exit_codes:integer[],signals:(string|null)[]}}
```

Pipe pty=null. PTY waits match output after preceding input boundary, preventing
stale prompt matches. HTTP path includes query; equivalent encoding must decode
to declared query. Null body=zero bytes; other bodies UTF8JSON+JSON content-type.
Server launch precedes public requests. I07 has no server_launch/managed-server
state requests; second standalone CLI supplies state evidence.

### Frozen expectations

```text
CLIExpectation={exit_code:integer|null,signal:string|null,
 stdout:OutputExpectation,stderr:OutputExpectation,
 files:FileExpectation[],state_checks:StateCheck[]}
OutputExpectation={mode:"logical"|"exact"|"json"|"table",contains:string[],
 exact_base64:string|null,json:JSON|null,rows:TableRow[]|null}
TableRow={integration:string,source:string,type:"stored"|"environment"}
FileExpectation={path:string,exists:boolean,bytes_base64:string|null,json:JSON|null}
StateCheck={confirmation_id:string,source:"http_body"|"cli_stdout",
 accounts:ExpectedIntegration[]}
ExpectedIntegration={id:string,name:string,connections:ExpectedConnection[]}
ExpectedConnection={type:"credential",id:string,label:string,method:"key"|"oauth"}
 |{type:"env",name:string}
HTTPExpectation={status:integer,body_mode:"empty"|"json"|"readiness"|"accounts",
 json:JSON|null,accounts:ExpectedIntegration[]|null}
```

Output logical uses ordered contains substrings, other fields null. Exact uses
complete exact_base64, contains[], other fields null. JSON uses json,contains[],
other fields null; compare decoded value AND two-space indentation/finalLF after
alias substitution. Table uses rows,contains[], other fields null; exact public
padding. Logical normalization ONLY UTF8 decode,remove ANSI CSI,CRLF→LF; raw
retained. Empty stream exactly {mode:"exact",contains:[],exact_base64:"",
json:null,rows:null}. E01–E03 list connection errors use stderr,stdout empty;
do not require empty stderr there. Other diagnostic channels follow catalog.

Absent file: existsfalse,bothcontentfieldsnull. Present: one contentfield orboth
null for existenceonly. Form success exactjson; isolated invalidform markerabsent.
Accounts are COMPLETE authenticated inventory, filter emptyconnections, preserve
integration+connection order. Single-integrationHTTP treated one-elementinventory
beforefilter. IDs use credential substitutions. Unrelated accounts cannot hide.
HTTP empty requires exactlyemptybytes,remainingfieldsnull. JSON exactdecodedjson,
accountsnull. Readiness200/location/sandbox/cwd,data null or publicmodelobject,
json/accountsnull. Accounts compares completeinventory,accountsfilled,jsonnull.

### Identity aliases

```text
AliasDeclaration={name:string,integration_id:string,label:string,method:"key"|"oauth",
 producer_id:string,confirmation:{id:string,source:"http_body"|"cli_stdout",
 pointer:string}}
AliasRecord=AliasDeclaration plus {value:string}
```

RFC6901 pointer addresses resulting ID STRING, notobject. Ordinary creation
confirmation uses singleintegrationGET /data/connections/0/id. I07 uses standalone
JSONlist /0/connections/0/id. Producer earlier successful keyHTTPcreation orloginCLI;
confirmation afterproducer,beforeanothercreationforthatintegration. Exactlyone
newcredential,frozenintegration/label/method,nonemptycred_ID,caseunique,stable
references. Alias extraction only identity, notexpectedstate. Aliases ONLY
fixture.aliases/reportCase.aliases; no perCLIalias/operations arrays.

### Report

```text
Report={schema_version:1,task:"M0-R1-CLI-AUTH",contract_version:"1.5",
 mode:"preflight"|"run",status:"blocked"|"captured",failure_code:string|null,
 identity:Identity|null,isolation:Isolation|null,
 fixture_manifest:{path:absolute string,sha256:SHA}|null,cases:ReportCase[],
 cleanup:Cleanup}
ReportCase={id:string,fixture:string,namespace_id:nonempty string,
 server_url:string|null,environment_overlay:Environment,steps:CLICapture[],
 operations:OperationCapture[],aliases:AliasRecord[],process_mappings:ProcessMapping[]}
CLICapture={id:string,sequence_index:nonnegative integer,argv:string[],
 stream_mode:"pipe"|"pty",environment_overlay:Environment,
 process_identity:Generation,before:Observation,result:CLIResult,after:Observation}
Observation={files:FileObservation[]}
FileObservation={path:string,mode:integer|null,bytes_base64:string|null,sha256:SHA|null}
CLIResult={stdout_base64:string,stderr_base64:string,exit_code:integer|null,
 signal:string|null,timed_out:boolean,output_limited:boolean,
 elapsed_ms:nonnegative integer,pty:PTYResult|null}
PTYResult={rows:24,columns:100,stdin_is_tty:true,stdout_is_tty:true,
 stderr_is_tty:false,echo:false,term:"xterm-256color",
 inputs:[{wait:string,bytes_base64:string,at_ms:nonnegative integer}],
 all_inputs_sent:boolean}
```

Capturedrun=all88casesinorder; capturedpreflight=cases[]. Blocked maypartialprefix/
nullunavailableprovenance,cannotqualify. Captured=nullfailure,verifiedprovenance,
completecleanup. Case id/fixture=case_id. A01/I07mayserver_urlnull; others ownedHTTP
loopback. Observationfiles exactlyfixtureobservationpathsinorder. Absentfile
mode/bytes/sha allnull; presentregularfile allfilled,modepermissionbits,hashbytes.
PipeCLIresultptynull. PTYinputs exactlyplaninorder,timingsnondecreasing≤elapsed.
Normalexit integerexit/nullsignal; signalexit nullexit/nonnullsignal. No timeout/
outputlimit forqualification. There is NO operations property insideCLIcapture.

```text
OperationCapture=HTTPCapture|ServerCapture
HTTPCapture={id:string,sequence_index:integer|null,purpose:"catalog"|"infrastructure",
 kind:"http",method:string,path:string,url:string,authentication:"owned_service",
 body_base64:string,process_identity:Generation,
 result:{status:integer|null,body_base64:string,error:string|null,
 elapsed_ms:nonnegative integer}}
ServerCapture={id:string,sequence_index:integer,purpose:"catalog",kind:"server_launch",
 profile_id:"s",argv:["serve","--service"],cwd:"/sandbox/cwd",
 process_identity:Generation,result:{stdout_base64:string,stderr_base64:string,
 exit_code:integer|null,signal:string|null,timed_out:boolean,output_limited:boolean,
 elapsed_ms:nonnegative integer}}
```

Catalogcaptures match actionindex/ID/kind, exactlyonecapture/action. Arrays
preserve respectiveactionorder; indices restoreinterleaving. Infrastructure HTTP
uniqueIDs,nullindex,onlyGET /api/info,/api/model/default,/api/plugin,
/api/integration onownedservice,max100percase. They cannot satisfy catalogactions/
statechecks. No unrecordedapplicationHTTP. Nullpasswordaliases only,neveractualauth.

### Reused provenance/physical cleanup

```text
Identity={baseline_commit:string,baseline_root:absolute string,tree:string,
 source_manifest:{count:nonnegative integer,sha256:SHA},lockfile_sha256:SHA,
 bun:{path:absolute string,sha256:SHA,version:string},
 resolved_dependencies:[{specifier:string,from:string,resolved:string,realpath:string,
 package:string,version:string,sha256:SHA}],
 native_inputs:[{path:string,sha256:SHA,size:nonnegative integer,mode:integer}],
 identity_manifest:{path:absolute string,sha256:SHA},build_configuration_sha256:SHA,
 profiles:[{id:"s",execution:"source",cli_name:string,version:string,channel:string,
 artifact:string,conditions:string,preload:string[],defines:[{name:string,value:string}],
 executable:absolute string,executable_sha256:SHA,entrypoint:absolute string}],verified:boolean}
Isolation={backend:"unshare+bwrap",tools:[{name:string,path:string,sha256:SHA,version:string}],
 controls:[{name:string,status:"pass"|"fail",evidence:string[]}],environment_names:string[],
 mounts:{readonly:string[],writable:string[]},limits:{process_timeout_ms:integer,
 http_timeout_ms:integer,scenario_timeout_ms:integer,scenario_teardown_ms:integer,
 build_timeout_ms:integer,build_total_timeout_ms:integer,build_address_space_bytes:integer,
 run_timeout_ms:integer,stdout_bytes:integer,stderr_bytes:integer},
 home_preserved:boolean,uid_preserved:boolean}
ProcessMapping={namespace:Generation,host:Generation,parent_host:Generation,
 role:"control"|"server"|"cli"|"command"|"browser"|"descendant",
 capture_id:string|null,operation_id:string|null}
Cleanup={processes:[{pid:positive integer,start_identity:nonempty string,
 stopped:boolean,namespace_id:string|null}],
 owned_paths:[{path:absolute string,removed:boolean,namespace_id:string|null}],
 retained_artifacts:[{path:absolute string,sha256:SHA,reason:nonempty string}],complete:boolean}
```

CompareIdentityagainstrootfrozeninput; arbitraryverifiedtrueinsufficient.
Requiredcontrolsexactlyonce/pass: uid_preserved,home_preserved,private_cwd,
private_write,host_canary_hidden,readonly_input,ipv4_external_denied,
ipv6_external_denied,private_loopback_only,pathname_unix_denied,
abstract_unix_denied,child_environment_allowlisted,descendant_cleanup.
CLImappingcapture_id/servermappingoperation_id identifiescapture; namespacegen
matchescaptureidentity;hostgenhasmatchingstoppedcleanup. Observedbrowser/command
descendantsincluded. NullnamespaceIDs outercontrolresources. Paths/gensunique,
allstopped/allremoved/completetrue. Retainedartifactsexplicitoutside removedstate
roots,digestsverified. Independentrootphysicalauditactualabsence,mappingownership
andimmutableinputpreservation remainsrequired; producerflagsnotsufficient.

Rawmanifestbinding: reportfixture_manifest.sha256 and env
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256 hash EXACT filebytes including
whitespace/finalnewline, nevercanonicalJSON.

Tool interface remains bun --no-env-file tools/probe-cli-auth.ts --preflight|--run
from C/rust. Required OPENCODE_M0L_BASELINE_ROOT,
OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST,OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256; optional
OPENCODE_M0R1_AUTH_AUDIT_OUTPUT. Usage2,blocked/failure1,success0.
Independenttestenv OPENCODE_M0R1_AUTH_REPORT plus manifestpath/hash above;
rootruns from C/rust/e2e. Whole88qualification/cleanup/preservation/regressions/
canonicalbuncheck/finalreviewCLEAR required. NativeRust/fullCLI/M0remainopen.

## Shared v1.3 clarification before input attempt r2

Authenticated integrations use locale-aware display-name order. With the frozen
ASCII names, Other Auth precedes Owned Auth: inventories containing both are U,G.
S04 equal display names retain fixture registration order G,U. Connection ordering
within each integration is unchanged.

A01 logical stdout contains these exact fragments in order (exit0,empty stderr):

```json
[
  "manage AI providers and credentials",
  "opencode auth <subcommand> [flags]",
  "SUBCOMMANDS",
  "list providers and credentials",
  "log in to a provider",
  "log out of a saved account",
  "switch the active account for an integration"
]
```

Logical contains:[] is structurally valid. Case-specific positive diagnostics
remain mandatory, in addition to state assertions:

- Successful switch: ["Switched account for NAME", "Done"].
- Successful logout: ["Removed account from NAME", "Done"].
- Successful login: ["Connected to NAME", "Done"].

NAME is the integration's frozen display name. Failures and cancellations retain
their case-specific diagnostics. All88cases and completion gates remain unchanged.

## Shared v1.3 clarification after consolidated contract recheck

Apply case-specific input exceptions, complete-response alias pointers,
authenticated-inventory projection, declared substitutions and infrastructure
allowance. Validate each frozen expectation against the public catalog before
adjudicating captures. All88cases and completion gates remain unchanged.

- F06 is exactly `auth login owned-form --method form`, with no `--answer`.
  Hidden default yields `{v:"base"}`, exit0 and one OAuth account. F07 overrides;
  F08 has two ordered answers; F09 intentionally has malformed `--answer broken`.
  F11/F20 use hidden gate defaults, without explicit gate answers. N08 has no
  answers but a visible field, so requires a terminal and fails.
- O07's `owned-wrong-code` is in decoded PTY input bytes, never argv. K05 submits
  empty then valid key in one invocation. Prompt cancellations K04/I05/I06 exit130;
  pending O04/C06 exit0. All have null signal and unchanged/no-account state.
- A01 is bare auth. A02–A08 use their declared default/JSON variants. I07 has two
  standalone commands; its second JSON list confirms persistence, without a
  managed-server HTTP read.
- Apply RFC6901 alias pointers to COMPLETE decoded confirmation JSON. HTTP
  `/data/connections/0/id` includes the envelope data member; CLI pointers start
  at complete decoded stdout. Aliases are case-local; names may repeat in cases.
- Resolve server_url to reportCase.server_url and credential tokens to validated
  case aliases, consistently in argv, HTTP paths/bodies and expected values.
  Serialized environment evidence preserves service-password substitution tokens.
- State projection unwraps envelope data, treats a single integration as a
  one-element array, projects exactly id/name/connections, removes empty
  connections, and preserves integration/connection order. Compare the COMPLETE
  authenticated inventory: extra authenticated integrations fail; methods and
  metadata are not account fields.
- Adjudicate EVERY HTTP response mode, including readiness and accounts. Every
  successful observation requires null transport error. Nonnull request bodies
  decode to declared substituted JSON; compact serialization is not required.
  Null body requires zero bytes.
- Match all catalog actions exactly. Permitted bounded infrastructure records
  do not count as catalog actions, cannot confirm aliases/state, and retain the
  100-per-case limit. Check allowed endpoint pathname independently of query
  encoding.
- Independently verify each manifest case, including exact successful form
  records and failed-form marker absence. Logical fragments match in order.
  Every captured CLI/server generation requires its host mapping and stopped
  cleanup record; empty mappings cannot satisfy captured processes. Declared
  owned credential variables are allowed; inherited host credentials prohibited.

# Public PTY clarification v1.3-r5 — M0-R1-CLI-AUTH

PTY input is binary evidence. CR is the frozen Enter key; LF formatting
requirements apply to specified output, not keyboard input. Validate captured
input bytes against the declared plan, including prompt boundaries and ordering.
All AUTH01–AUTH06 requirements, all88 cases, outcomes and gates remain unchanged.
Frozen r2 manifest bytes and SHA remain unchanged.

CR means byte0D; Ctrl-C means byte03. Search text without CR is not submitted.

| Case | Ordered input |
| --- | --- |
| K01 | owned-key-a + CR |
| K02 | firstCLI owned-key-a + CR; secondCLI owned-key-b + CR |
| K03 | owned-key-a + CR |
| K04 | Ctrl-C at key prompt |
| K05 | CR at key prompt; owned-key-a + CR after Required |
| O04 | Ctrl-C after Waiting for authorization |
| O05 | owned-code + CR |
| O07 | owned-wrong-code + CR |
| C06 | Ctrl-C after Owned pending command progress |
| I01 | search Owned Auth; CR; owned-key-a + CR |
| I02 | CR at method picker, accepting Owned command |
| I03 | search Owned Auth; CR; CR at account picker, accepting active B |
| I04 | search Owned A; CR |
| I05 | Ctrl-C at integration picker |
| I06 | Ctrl-C at account picker |

All other catalog CLI actions use pipes. I02 need not type the method label:
selecting the declared default option is valid; successful command login and key
account remain mandatory. F06 has no answers and succeeds through hidden default;
N08 has no answers and fails for its visible field. Cancellation exit/state rules
remain. Alias pointers start at complete decoded JSON; aliases are case-local.
Account projection/order remains exact. I07 second standalone JSON list confirms
persistence without managed-server HTTP reads.

## Public v1.4 controlled-shutdown and validation revision

All AUTH01–AUTH06 requirements,88cases,ownership and completion gates remain.
The v1.4 policy below is inherited by current v1.5. For each of the86 separately launched
servers, the selected profile uses controlled SIGTERM. Frozen ServerAction.expected:

```json
{"exit_codes":[130],"signals":[null]}
```

Require actual exit_code130,signalnull,no timeout or output limit,complete cleanup.
Normal completion0/null, unhandled OS termination null/SIGTERM, and forced kill
are different outcomes and do not qualify this controlled-shutdown profile.
A01/I07 still have no separately launched server. All CLI-case exits remain as
specified. Preserve the failedv1.3/r2 inputs/report/checks unchanged; generate and
freeze newv1.4 inputs BEFORE a complete88-case rerun. Never rebind/reinterpret the
old report under revised expectations.

CLI mappings reference their CLI capture; server mappings reference their launch
operation. These actor namespace generations equal their referenced captured
generations. For command/browser/other descendants, preserve the CHILD'S actual
generation. Under v1.4 establish its owning CLI-capture or server-operation
reference through verified generation-aware parentage. Child and owner generations
normally differ; never require equality. Reconcile child host generation with
cleanup. This stronger auxiliary ownership rule applies prospectively to v1.4;
nullable auxiliary references are not retroactively declared a v1.3 failure.

Aggregate independent case/action failures after report/manifest identity and
necessary structural checks. Report public case/action IDs and check category;
continue independent checks whose prerequisites are valid. A prerequisite failure
remains a failure and cannot manufacture a successful dependent check. Any
mandatory failure rejects qualification; no failed check becomes a warning.
Diagnostic adjudication of failed v1.3/r2 may collect all remaining discrepancies,
but its server-outcome mismatch MUST continue to reject it.

Auxiliary ownership uses ancestry, not necessarily immediate parenthood. Follow
parent_host links keyed by complete host generation (pid,start_identity) through
reported mappings until the referenced CLI/server actor. Child/owner generations
need not match, nor must the immediate parent be the owner. Intermediate links
require explicit generation-aware evidence; cycles, conflicts and invented or
missing links reject the association.

Child streams and CLI streams are distinct. Authentication-command progress and
nonzero-exit diagnostics are rendered on CLI stdout. C02 requires Owned
authentication progress before success messages on CLI stdout, with empty CLI
stderr. A child's stderr is not the CLI's stderr. Validate CLI channels against
frozen OutputExpectation and catalog; declared auth-list connection errors and
server/standalone conflict use CLI stderr. Keys/grants never appear in either.

Collect ALL independently assessable case/action failures, not only server
outcomes. Continue independent cases/checks while retaining every failure.
Prerequisite failures remain failures and cannot produce passing dependent
checks. Any mandatory failure keeps the overall result failing. All88cases,
frozen inputs and expected outcomes remain unchanged.

## Public v1.5 explicit-server revision

The exact contract_version is "1.5". Retain AUTH01–AUTH06, all88cases, ownership,
containment/schema, exact controlled-server shutdown130/null, generation-aware
auxiliary ancestry, frozen PTY bytes, formatting/cleanup and aggregate rejection.
Expanded corpus:88cases,93CLI captures,86server launches,397HTTP operations,
77credential aliases,880fixture files.

E01: R; auth list --server {{server_url}} --format json, with both client password
variables removed; V. Exit1, stdout exactly empty; stderr contains in order:
Server at {{server_url}} did not provide a compatible V2 health response.
Authenticated inventory remains[].

E02: R; P(A); same explicit JSON-list command with incorrect owned
OPENCODE_PASSWORD; V; same command with OPENCODE_PASSWORD={{service_password}}; V.
Remove OPENCODE_SERVER_PASSWORD in both launches. Wrong-password action exits1,
stdoutempty,genericstderrdiagnostic above. Correct-password action exits0,
empty stderr,exact two-space-indented JSON below plus finalLF. Both V observations
preserve G[A]; neither list creates another credential. Alias A originates at
seedPOST and is confirmed by immediately following single-integrationGET.

```json
[
  {
    "id": "owned-auth",
    "name": "Owned Auth",
    "connections": [
      {
        "type": "credential",
        "id": "{{credential:A}}",
        "label": "Owned A",
        "method": "key"
      }
    ]
  }
]
```

Explicit authentication MUST prove successful CLI account reading against the
SAME real owned service that denies missing/wrong credentials. HTTP-only success
does not substitute for E02's successful CLI action. All other86case definitions
remain unchanged. Preserve every prior manifest/report; newfrozenv1.5 inputs and
complete88case rerun required. Prior captures remain bound to their own inputs
and cannot qualify underv1.5.
