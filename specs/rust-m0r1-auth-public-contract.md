# Public annex v1.2 — M0-R1-CLI-AUTH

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
| E01 | auth list --server URL --format json,owned password service,no client password; requires password |
| E02 | same,incorrect owned OPENCODE_PASSWORD; rejected password |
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

## Minimal manifest/report

Reuse accepted evidence envelope, no parallel framework. Manifest schema_version1,
task M0-R1-CLI-AUTH,contract_version1.2,baseline_commit full pinnedSHA;
fixtures exactly88 IDs in order above. Each fixture: case_id,provenance
owned_synthetic,files[{source_path,sandbox_path,mode,sha256}],environment_overlay,
initial_accounts,steps,expected. Steps expanded ordered IDs,public HTTP
method/path/body or CLI argv,pipe/PTY mode,ordered prompt/inputactions,alias
producer. expected freezes exit/signal,logical/exact output,answer marker,
membership/order/preservation; no captured output. Root freezes before capture.

Report required schema_version,task,contract_version,mode,status,failure_code,
identity,isolation,fixture_manifest,cases,cleanup. mode preflight|run; status
blocked|captured (collection only). fixture_manifest path/SHA of exact frozenbytes.
Run cases exactly88 with ordered steps,operations,aliases. CLI step ID,argv,
process_identity,stream_mode,before/after,result. Result raw stdout/stderr_base64,
exit_code or signal,elapsed_ms,timed_out,output_limited; PTY dimensions/tty/echo/
TERM,input bytes/timing/all_inputs_sent. HTTP ID,method,URL/query/body,status,
bounded rawresponse,error,elapsed. Authorization uses owned credential alias,
never password. Alias value,creating operation,confirming public response; cred_
unique/integration-bound/stable references; expectations never from aliases.
Provenance/cleanup retain accepted physical process-generation/path evidence and
immutable inputs; cover browser/command descendants. No skip/timeout/truncation
or missing cases. Failed attempts retained,never overwritten. No fake responses.

Tool from C/rust:
bun --no-env-file tools/probe-cli-auth.ts --preflight
bun --no-env-file tools/probe-cli-auth.ts --run
Inputs OPENCODE_M0L_BASELINE_ROOT,
OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256;
optional OPENCODE_M0R1_AUTH_AUDIT_OUTPUT. Usage2,blocked/failure1,success0.
Tests from C/rust/e2e receive OPENCODE_M0R1_AUTH_REPORT,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256. Root runs all commands.

Completion requires all88 actual cases,independent adjudication,no skips,
provenance/preservation/cleanup,affected regressions,canonical bun run check,
and final review CLEAR. Missing any gate leaves AUTH open.
