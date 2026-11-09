# M0-R1-CLI-SERVICE public companion v1.1

Requirements R1V01–08. Fixed165 scenarios/207 CLI children. Report-schema
amendment below supersedes earlier general schema text. Existing public STATEv1.4 and M0Lv1.6
containment/report conventions are incorporated; no new native qualification.

## Profiles and common values

| Index | Channel | Service filename N | Database filename |
| --- | --- | --- | --- |
| 1 | latest | service.json | opencode.db |
| 2 | dev | service.json | opencode.db |
| 3 | beta | service.json | opencode.db |
| 4 | next | service.json | opencode.db |
| 5 | local | service-local.json | opencode-local.db |
| 6 | prod | service-prod.json | opencode.db |
| 7 | feature/a | service-feature-a.json | opencode-feature-a.db |
| 8 | feature?a | service-feature-a.json | opencode-feature-a.db |

Build inputs: OPENCODE_CLI_NAME="opencode", OPENCODE_VERSION="9.8.7",
OPENCODE_ARTIFACT="cli", OPENCODE_CHANNEL=channel. Ordinary environment variables
cannot substitute for defines. Config root /sandbox/config; state root
/sandbox/xdg/state/opencode; data root /sandbox/xdg/data/opencode. Existing base
environment/roots unchanged, no deltas/DB overrides. Current config C=config/N;
registration R=state/N. Legacy L=service-<lowercase SHA1(UTF8(channel))>.json.
Eligible legacy channels in order: dev,beta,next,prod,feature/a,feature?a.
Latest/local never migrate legacy.

All JSON fixtures use2-space indentation, finalLF, mode0600 and stated key order.
All files absent unless seeded.

F (nested objects/arrays are formatted normally by indent2):
{"hostname":"127.0.0.2","port":4098,"password":"m0r1-fixture-password","cors":["https://one.example.test"],"env":{"A":"alpha","B":"beta"}}

G={"hostname":"current.example.test"}; U=F plus final unknown key
"unknown":"retained-on-disk". BAD is exact bytes `{` thenLF. INVALID=F with
port numeric0. SafeF is indent2 JSON of F without password, finalLF. Unknown keys
are excluded from output. Fixture bytes remain unchanged except specified writes.

Every child exits0, stderr empty, no signal/timeout/outputlimit. Getter/config
outputs endLF; set/stop stdout empty; status stdout exactly stopped followedLF.
No regular DB or config temp file exists at observation boundaries.

Order A,B,C,D,E; profiles/channels outer loop, row inner loop except C subgroups.
Step IDs append :1,:2,etc. Exact scenario IDs below.

## A:32 scenarios/64 children

IDs A01-1 through A08-4, eight profiles × four rows:

1. Config absent; service get => {}+LF, C absent.
2. F at C; service get => SafeF, C unchanged.
3. Absent config; ordered five children: service set hostname written.example.test
   creates hostname-only C; service get hostname prints written.example.test+LF;
   service get password generates fresh43-character [A-Za-z0-9_-] secret+LF,
   appended after hostname in C; repeat password getter prints same secret and
   leaves C; service get prints hostname-only JSON and leaves secret on disk.
4. Absent config; debug paths db => data root/table filename+LF; C absent.

## B:38 scenarios/38 children

IDs B01-1 through B06-6 for six eligible channels, then B07 latest/B08 local.
One service get each; seed config/L. All legacy bytes/modes unchanged.

| Row | Legacy | Current | stdout; current after |
| --- | --- | --- | --- |
| 1 | F | absent | SafeF; exact F copied0600 |
| 2 | F | G | G JSON; unchanged |
| 3 | BAD | absent | {}+LF; absent |
| 4 | INVALID | absent | {}+LF; absent |
| 5 | F | BAD | {}+LF; BAD unchanged |
| 6 | U | absent | SafeF; exact U copied0600 |

B07/B08 seed F only in hashed legacy path; output {}+LF, current absent,
legacy unchanged.

## Registration fixtures

Ordered keys id,version,url,pid,password; omit version only designated category.
URL http://127.0.0.1:9; password service-fixture-secret. PID positive, owned by
controller process in child PID namespace and attested before execution.
H/J/K IDs fixture-h/fixture-j/fixture-k share that attested PID. Default version
9.8.7. Serialize with recorded PID/version/ID only substituted. No HTTP fixture;
network denied. Valid registrations only for status. Never signal fixture PIDs.

## C:74 scenarios/74 children

Every child service status => stopped+LF; config absent. Legacy source bytes/modes
remain unchanged; copies0600; never delete sources.

- C01-1…C08-1: eight profiles; registrations absent/remain absent.
- C09 local current R=BAD, unchanged.
- C10 local H at R with pid0, unchanged.
- C11 local valid H at R, unchanged.
- C12-1…C17-8: six eligible channels; hashed legacy H at state/L, current absent.
  Eight version categories in exact order: 9.8.7; omitted;7.0.0;
  0.0.0-<channel>-123;0.0.0-<channel>-123.4;0.0.0-<channel>-123x;
  0.0.0-<channel>-123.4.5;0.0.0-<channel>-.
  Only categories1/4/5 copy exact legacy bytes to R; others leave R absent.
- C18-1…C20-5: prod,feature/a,feature?a × five rows:
  1. Hashed absent, shared state/service.json=J => current becomes J.
  2. Hashed H, shared J => current H.
  3. Hashed H version7.0.0, shared J => current J.
  4. Current BAD, hashed H/shared J => current BAD unchanged.
  5. Current K version7.0.0, hashed H/shared J => current K unchanged.

## D:17 scenarios/17 children

D01-1…D08-2: every profile, registrations absent (row1) or current R=BAD (row2).
service stop => empty stdout/stderr, exit0, files absent/BAD unchanged.
D09 local uses H with pid0; same result, bytes unchanged. No valid/signalable
registration permitted.

## E:4 scenarios/14 children

E01…E04 initially all config/registration absent; ordered profile/argv pairs:

1. latest service set hostname first.example.test; dev service get hostname=>first;
   beta service set hostname second.example.test; next service get hostname=>second.
   Shared service.json has second hostname only.
2. feature/a service set hostname collision.example.test; feature?a service get
   hostname=>collision; prod service get hostname=>LF. Collision file hostname-only;
   prod config absent.
3. prod service set hostname prod.example.test; local service get hostname=>LF;
   latest service get hostname=>LF. Only prod config exists.
4. beta service get password=>fresh43-character secret; dev service get password
   =>same; next service get=>{}+LF; latest service get password=>same. Shared
   config password-only0600, unchanged after first child.

## Report and operations

Inherit STATEv1.4 public CLI/report and M0Lv1.6 containment. Task
M0-R1-CLI-SERVICE. Eight recorded build profiles and separately frozen selected
dependency identity; each step records profile and actual define argv.
Snapshots replace single config/temp/registrations with path-sorted deduplicated
configs,registrations,temporaries arrays of {path,exists,mode,bytes_base64},
including current/hashed/shared paths required by scenario and absent entries.
database_file_exists=false. Registration scenarios carry namespace PID/generation
ownership attestation; host PID is not a substitute.

Preflight has no application cases. Complete run matches full matrix. Guard
failures/blocked/incomplete attempted prefixes and cleanup inherit conventions.
Raw outcomes unproven until separate adjudication. Freeze dependency/build identity
and independent expectations before capture. Root supplies saved reports; tests
must never initiate capture. Actual HOME retained; private contents mounted.
No healthy discovery, daemon lifecycle/listening ports, broader CLI/platforms,
native Rust/fullCLI/fullM0 acceptance follows.

## Normative v1.1 schema amendment (R1V01/02/07)

Behavior/counts unchanged165/207. Identity ordered keys:
baseline_commit,baseline_root,tree,source_manifest,lockfile_sha256,bun,
resolved_dependencies,build_profiles,verified. Replace singular build_profile.
Eight build_profiles, IDs p01…p08 in table order; each ordered keys:
id,cli_name,version,channel,artifact,conditions,preload,defines,define_argv,
bun_config,tsconfig,node_modules. Name/version/artifact as above;
conditions=bun-default; preload=["@opentui/solid/preload"]. Last3 retain STATEv1.4
structures/effective paths. No define boolean. Defines ordered array {name,value}:
OPENCODE_VERSION/9.8.7,OPENCODE_CLI_NAME/opencode,OPENCODE_CHANNEL/literalchannel,
OPENCODE_ARTIFACT/cli. Exact define_argv:
["--define","OPENCODE_VERSION:\"9.8.7\"","--define","OPENCODE_CLI_NAME:\"opencode\"","--define","OPENCODE_CHANNEL:\"CHANNEL\"","--define","OPENCODE_ARTIFACT:\"cli\""]
Replace CHANNEL literally. These argv strings contain JSON string literals, not
shell quoting. They appear before ordinary entrypoint; official other startup
arguments unchanged. Literal feature/a and feature?a version prefixes are
eligible: no regex interpretation or channel sanitization in versions.

Root supplies frozen public identity manifest via
OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST. Ordered keys schema_version,task,
baseline_commit,tree,source_manifest,lockfile_sha256,bun,dependency_count,
normalized_dependency_sha256. Version1/taskM0-R1-CLI-SERVICE; inherited field
types, positive count. Normalize dependency records by replacing verified
absolute B root strings with B, retain record/field order, compactUTF8JSON+LF,
SHA256. Compare report count/digest to manifest. Missing manifest fails identity
validation, not standalone argument/config tests. Root freezes manifestSHA with
oracle/tests before capture. Numeric dependency identity must be established
statically, not assumed134.

Scenario ordered keys id,fixture,profile_ids,environment_delta,steps.
Fixture=scenarioID; profile_ids dedup union of actual step profiles sorted p01…p08;
environment_delta={}. E step profile sequences: E01 p01,p02,p03,p04;
E02 p07,p08,p06; E03 p06,p05,p01; E04 p03,p02,p04,p01.
Others single designated profile. Step ordered keys id,profile_id,define_argv,
argv,environment_names,qualification,pid_attestation,before,stdout_base64,
stderr_base64,exit_code,signal,timed_out,output_limited,elapsed_ms,after.
Defineargv equals selected profile; argv application args only; qualification
unproven. Env names exactly inherited16-name allowlist, no profile envvars.

Before/after ordered keys configs,registrations,temporaries,database_file_exists.
Sorted dedup arrays of path,exists,mode,bytes_base64. Absent entries included with
false/null/null; all existing fixtures/writes0600. Determine inventory ONCE from
entire scenario profile union, including laterE profiles; identical array paths
beforefirst and every subsequent boundary.
Config filenames: always service.json; CURRENT(c) for all profiles; HASHED(c)
for all eligible channels; extra HASHED(latest) B07/HASHED(local) B08.
Prefix /sandbox/config/. Registration filenames: always service.json;
CURRENT(c) for all profiles; HASHED(c) for eligible channels. Prefix
/sandbox/xdg/state/opencode/. B07/B08 extras config-only. Temporaries: every
full configpath+.tmp, including legacypaths; all absent. No registrationtemps.
database_file_exists alwaysfalse.

pid_attestation=null unless any valid registration seeded, including ineligible
versions/blocked destinations. Otherwise one owned namespace wrapper per status
child; positive namespacePID substitutes all valid seeds and remains alive
before/after CLI. Helpers do not count toward207children. Attestation ordered
keys role,controller,lineage,fixture,before,after. Role=namespace-wrapper.
Controller keys pid,start_identity (supervisor outer namespace generation).
Lineage nonempty ordered objects pid,start_identity,parent_pid from controller
descendant towardwrapper; firstparent=controller.pid, eachnextparent=previousPID.
Fixture keys host_pid,start_identity,namespace_pid,pid_namespace,nspid.
Before/after keys alive,start_identity,pid_namespace,nspid; bothalivetrue and
match fixturegeneration/namespace/nspid. Every PID positive; start_identity is
decimal-string kernel starttick; pid_namespace measured pid:[DIGITS]. HostPID
is supervisor-visible outerPID, not necessarily initialnamespace. NSPid measured
nonempty positiveintarray, firsthostPID,lastnamespacePID. Final lineagePID and
generation equal fixturehostPID/generation. Every valid seedPID=namespacePID.
Cleanup includes fixturehostPID/generation stoppedtrue. Root independently
checks measured lineage/membership and cleanup. No strict tester OS source
isolation claimed. C10/D09 literalPID0 need noattestation. Never signal valid
fixturePID fromregistration; bounded generation-owned cleanup remains authorized.

Arguments checked beforeconfiguration: invalid args exit2/emptystdout/exact
usageLF stderr, noJSON. Validmode missing/emptyroot exit1 blocked/
configuration_missing; relative/nonexistent/nondirectory exit1 blocked/
configuration_invalid. NoCLI children. Root report order schema_version,task,
mode,status,failure_code,identity,isolation,cases,cleanup,limitations.
Before acquisition identity/isolation=null,cases=[],cleanup={"processes":[],
"owned_paths":[],"complete":true}. Laterfailures retain genuine metadata/cleanup.
Guards stop before nextchild; incompletecases onlyattemptedprefix. Canonical
indent2UTF8JSON+LF, empty controllerstderr, exit0complete/1blocked-incomplete.
Exactlimitations ordered: raw_capture_only;semantic_adjudication_required;
thirdparty_transitive_file_content_not_fully_qualified;
selected_channel_migration_and_nonspawning_service_profile_only;
healthy_discovery_and_service_lifecycle_unqualified;
rust_cli_parity_unqualified;full_m0_remains_open.
