# Public contract v1.6 — M0L phase1 preflight/reference

Bothbriefs incorporate this completecontract. Canonical UTF8 JSON.stringify
(report,null,2)+LF; orderedkeys asbelow; evidenceONLYsyntheticcontrols,no secrets.
Rootkeys: schema_version,task,mode,status,failure_code,identity,isolation,cases,
cleanup,limitations. schema_version1,taskM0L,modepreflight|run,statuscomplete|blocked|
incomplete. Precedenceargv,config,identity,isolation,capture,cleanup;cleanupfailure
overridesearliercode. Unexpectedcontrollerfailure internal_error canonicalreport
whenpossible. Validmodesneveremitprivate traceback/stderr. Cases[] preflight/blocked.
Complete meanscontrols/capturesdone,NOT CLIqualification. Nonzeroappcodealone
notoperationalfailure. Stopafterfirstcaptureoperationalfailure,retainpreceding+failed.

Failurecodes: configuration_missing,configuration_invalid,baseline_unavailable,
identity_unverified,isolation_unavailable,isolation_failed,capture_failed,
capture_timeout,capture_output_limit,cleanup_failed,internal_error.
Missingconfig unset/empty;invalid nonabsolute/nonexistent/nondirectory. PinGitdata
unavailable=>baseline_unavailable;identitymismatch/incomplete=>identity_unverified.
Pre-capturefailureblocked/nocases;capture/cleanupfailureincomplete. Identity/
isolationnullablewhenfieldsunavailable,neverfabricateverifiedevidence.

## Identity

Orderedkeys baseline_commit,baseline_root,tree,source_manifest,lockfile_sha256,bun,
resolved_dependencies,build_profile,verified. Pin
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a;rootabsolute,treeGitOID,
source_manifest:{count:7908,sha256:lowercase64hex};locksha64hex;
bun:{path:absolute,sha256:64hex,version:nonempty};verifiedboolean.
ManifestSHA hashescompactUTF8 JSON+LF ofpath-sorted records
{path,mode,git_blob,sha256},mode100644|100755|120000. Verifyregularbytes+executable
bitvsGit,symlinkTARGETTEXTbytes viareadlinkWITHOUTfollowing. Counts7816/34/58,
zeroGitlinks;exclude.git/untrackeddeps. Rootprototypehelpersneverappimports.
Dependencyorderedkeys specifier,from,resolved,realpath,package,version,sha256:
strings,pathsabsolute,package/versionnonempty,sha256resolvedentryfile. Dedup/sort
(from,specifier),from=importerDIR. StaticruntimeESM imports+runtime reexports eager
closure recursivelybaseline;skiptypeonly/deferreddynamic. Workspacetargetswithin
verifiedbaseline. Thirdpartypackage/entryidentity,NOTalltransitivefilesverified.
build_profileorderedkeys cli_name:opencode,version:local,channel:local,artifact:cli,
conditions:bun-default,preload:false,define:false. No globals/preloads/definesinjection.

## Isolation

Orderedkeys backend,tools,controls,environment_names,mounts,limits,home_preserved,
uid_preserved. backendunshare+bwrap;tools inunshare,bwraporder:
{name,path,sha256,version};absolute/nonempty/64hex. Measuredversions2.41.5/0.12.0.
controls:{name,status,evidence}[] statuspass|fail|unavailable,evidencestrings[].
Exactorder:
```
uid_preserved
home_preserved
private_cwd
private_write
host_canary_hidden
readonly_input
ipv4_denied
ipv6_denied
pathname_unix_denied
abstract_unix_denied
child_environment_allowlisted
descendant_cleanup
```
ALLpass beforeapp/complete. HelpersONLY; IPv4/IPv6network controls,precreatedhost
pathname/abstractlisteners,detachedchildcleanup. No realserviceinspection.
Exactlexicalenvironment_names:
```
HOME
LANG
LC_ALL
NO_COLOR
OPENCODE_CONFIG_DIR
OPENCODE_TEST_HOME
PATH
PWD
TEMP
TERM
TMP
TMPDIR
XDG_CACHE_HOME
XDG_CONFIG_HOME
XDG_DATA_HOME
XDG_STATE_HOME
```
OnlyHOMEcopiedinherited;neverrepurposeHOMEstring,maskcontentswithfreshprivatehome.
LANG/LC_ALL C.UTF-8,NO_COLOR1,TERM dumb,trustedfixedsystemPATH,PWD/sandbox/cwd
DERIVEDnotinherited. Remainingabsoluteprivatepaths,TMPDIR/TMP/TEMP samestorage.
EnvironmentnamesONLYreport,nevervalues. stdinclosed,nonTTYstreams. mounts:
{readonly:absolute[] sorted,writable:absolute[] sorted};writableprivateownedonly.
HostHOMEcontent,/tmp,/run/servicesocketsnotexposed. Approvedouterunshare user/
map-current-user/net;innerbwrap user/ipc/pid/uts,die-with-parent,capdropALL.
DoNOTaddbwrapunshare-net(NETLINKunavailable). FreshrootnecessaryruntimeRObinds,
emptyhosthome/temp/runtimeviews;nohostroot/fullHOMEro-bindshortcut.
limits:{process_timeout_ms:15000,stdout_bytes:1048576,stderr_bytes:1048576}.
Bothhome_preserved/uid_preservedbooleanmeasured,notassertedconstants.

## Capture and cleanup

Caseorderedkeys id,argv,qualification,stdout_base64,stderr_base64,exit_code,signal,
timed_out,output_limited,elapsed_ms. qualificationALWAYSunprovenphase1. Streams
reversiblebase64EXACTcapturedbytes,no normalization. Codesinteger|null,signalsymbolic|
null,flagsboolean,elapsednonnegativeinteger. Max1MiB/stream;exceed=>mark/terminate
immediately,no silentclipping. Everychild15sbound,stop/reapallincludingdetached.
Cleanup:{processes,owned_paths,complete};processes:{pid,start_identity,stopped}[]
positivePID/nonemptygenerationidentity/bool sortedPID;paths:{path,removed}[]
absolutebool sortedpath. Completeallobservedidentitiesgone/reaped+ownedpathsremoved;
emptyarraysvalidifnoresources;externalROinputsNEVERcleanuptargets.

Exactorderedcases:
```
help-root|["--help"]
help-upgrade|["upgrade","--help"]
help-update|["update","--help"]
help-run|["run","--help"]
help-stats|["stats","--help"]
help-session-list|["session","list","--help"]
help-pair|["pair","--help"]
root-unknown-flag|["--m0l-invalid-option"]
root-missing-session|["--session"]
upgrade-invalid-method|["upgrade","--method","m0l-invalid"]
update-invalid-method|["update","--method","m0l-invalid"]
upgrade-missing-method|["upgrade","--method"]
run-invalid-format|["run","--format","m0l-invalid"]
stats-negative-days|["stats","--days","-1"]
stats-zero-limit|["stats","--limit","0"]
stats-low-year|["stats","--year","1969"]
stats-high-year|["stats","--year","10000"]
stats-noninteger-limit|["stats","--limit","abc"]
session-list-zero-max|["session","list","--max-count","0"]
session-list-invalid-format|["session","list","--format","m0l-invalid"]
session-delete-missing-id|["session","delete"]
session-import-missing-file|["session","import"]
pair-missing-url|["pair","--url"]
pair-malformed-url|["pair","--url","m0l-invalid"]
pair-invalid-scheme|["pair","--url","ftp://example.invalid"]
pair-credentials|["pair","--url","https://user:pass@example.invalid"]
pair-query|["pair","--url","https://example.invalid/?x=1"]
pair-fragment|["pair","--url","https://example.invalid/#x"]
```
Noemptyroot/validhandlercalls/install/service/provideraccess. Normalentrypoint
unchanged,notreconstructedparser/emptyhandlers. Buildprovenancemustfrozenbeforerun.
Requiredlimitations exactorder:
```
phase1_raw_capture_only
all_cli_outcomes_unproven_until_phase2_adjudication
thirdparty_transitive_file_content_not_fully_qualified
no_handler_or_runtime_parity_claim
m0l_qualification_remains_open
full_m0_remains_open
```

## Controller operations

<BUN> --no-env-file <absolute-controller> --preflight|--run,EXACTone modeonly.
Missing/duplicate/combined/unknown/--help/--output=>2,emptystdout,exactstderrLF:
usage: probe-cli-runtime.ts --preflight|--run
ValidmodesonecanonicalJSON/emptystderr,0complete,1blocked/incomplete.Nooutputoption.
ControlleronlyOPENCODE_M0L_BASELINE_ROOT absoluteexistingdirectory,neverchildenv.
Bunactualprocess.execPath verifiedabsolute/SHA/version.No installs/reconstruction.
Bothphase2briefsmustadjudicateactualreferencebeforeANY CLIqualification. Rawcapture
completionmaynotcloseM0L/M0. Rootcontrolsprovenprecedeactualappcapture. Future
phase2testerfreshpublicadjudicatedexpectations ONLY,no privateapptracebacksource.

## Fresh-case state — v1.2 operational precision

Every application capture gets fresh controller-owned writable state; do not
share mutable home/XDG/config/tmp/cwd with preflight helpers or other cases.
Startup itself writes logs/directories before parsing, so this preserves case
independence. Verified read-only inputs/identity may be reused. Record and remove
all owned backing paths in cleanup; sandbox mount destinations remain stable.

Root test operations: OPENCODE_M0L_PREFLIGHT_REPORT / OPENCODE_M0L_RUN_REPORT
provide public saved reports. Tests must not invoke --run themselves; only root
runs application captures after reviewed preflight. Positive preflight invocation
requires explicit OPENCODE_M0L_ALLOW_PREFLIGHT=1. Missing reports are reported
unavailable, never counted as a passed capture gate. Allphase1 cases unproven.


## Amendment v1.3 — source exposure and semantic gates

This amendment supersedes conflicting v1.2 wording; public CLI, schema, field
order, failure codes and the 28 cases remain unchanged.

M0L01: Build a private projection of exactly all 7,908 verified tracked entries
(7,816 regular files, 34 executable files, 58 symlinks). Preserve bytes, executable
modes and symlink target text. Mount read-only at the original absolute baseline
path. Exclude .git, ignored/untracked files and unrelated checkout content.
Establish workspace package names from verified workspace manifests. Every
resolved workspace entry must remain within the verified baseline, including
packages under node_modules. Namespace spelling or a node_modules path does not
establish external identity. Genuine external dependencies remain permitted.
Workspace escape yields identity_unverified, blocked status and no captures.

M0L03: Never bind the original checkout wholesale. Explicitly mount only approved
dependency trees at their original virtual paths alongside verified source, Bun
and necessary system inputs. Third-party transitive content qualification remains
bounded. Share only the read-only projection; every case has fresh writable state.

M0L02/M0L06: Completed preflight requires nonnull verified identity, all twelve
controls passing, preserved HOME/UID, no captures and complete cleanup. Completed
run additionally requires exactly all 28 ordered captures. Failed/unavailable
identity or isolation prevents application execution and yields blocked/no cases.
Field shape alone cannot prove success. Cleanup failure yields incomplete and
cleanup_failed.

M0L07: cleanup.owned_paths includes the owned projection and every disposable
case directory; complete requires their removal and descendant termination/reaping.
External baseline and dependencies remain untouched.

M0L08: Root alone executes the controller and application. Production owner may
perform static checks only. Affected fixes require review before controller
execution. Phase-1 captures remain unproven; paired phase-2 adjudication is still
required before M0L qualification. Preserve frozen accepted files.


## Amendment v1.4 — absent workspace versions and mount reporting

Dependency fields retain their existing order. All previous constraints remain,
except version is a nonempty string or JSON null. Null means that a verified,
tracked workspace package manifest has no own version property; its resolved
entry must remain within the verified baseline. Present versions must be nonempty
strings. Missing/malformed manifests, invalid names and invalid present versions
(including explicit null, empty string, numbers or arrays) fail identity
verification. External package versions remain nonempty strings. Never invent a
version or substitute the build profile's local. The pinned @opencode/script
workspace manifest omits version and is faithfully represented by null.

mounts.writable lists only actual writable bind destinations, sorted and absolute.
cleanup.owned_paths lists every owned backing path, including the source projection
and disposable directories. Read-only mounting does not exempt owned backing paths
from cleanup. All other v1.3 requirements and phase-2 obligations remain binding.


## Amendment v1.5 — official source startup

Only the pinned CLI bunfig's declared @opentui/solid/preload is permitted.
Application invocation explicitly selects <baseline_root>/packages/cli/bunfig.toml
with --config and <baseline_root>/packages/cli/tsconfig.json with
--tsconfig-override, preserving private cwd and --no-env-file. No additional preload
flags, defines, source modification or fallback JSX runtime. Config files belong
to the verified pinned projection. Add dependency identities for
@opentui/solid/preload and @tsconfig/bun/tsconfig.json, resolved from the CLI directory,
without executing preload during identity verification. Harmless controls run
WITHOUT application config, tsconfig override or preload before application/preload.

build_profile ordered fields are cli_name,version,channel,artifact,conditions,
preload,define,bun_config,tsconfig. Existing values remain except preload becomes
["@opentui/solid/preload"]. bun_config and tsconfig are the two absolute pinned CLI
paths above. schema_version remains 1. All other v1.3/v1.4 constraints, 28 cases,
cleanup rules and phase-2 adjudication obligations remain unchanged.


## Amendment v1.6 — official configuration mounts

Supersedes v1.5 explicit config/tsconfig invocation. For each application case,
mount exact verified CLI bunfig.toml and tsconfig.json READ-ONLY at
/sandbox/cwd/bunfig.toml and /sandbox/cwd/tsconfig.json. Add exactly one read-only
alias from <baseline_root>/packages/cli/node_modules to /sandbox/cwd/node_modules,
in addition to existing approved dependency trees at original paths. No broad
checkout/host exposure or dependency reclassification. Bun automatically discovers
these official cwd configs. Invoke verified absolute Bun, --no-env-file, unchanged
absolute CLI entrypoint, case argv; NO explicit config/tsconfig override, extra
preload flag, define, alternative JSX settings, source modification or install.

All three application mounts are ABSENT from harmless controls. Every case has
fresh writable state. All twelve controls precede application/preload execution.
Root separately validates these mechanics with a harmless synthetic fixture before
application captures; this is not a thirteenth report control.

Exact build_profile ordered fields: cli_name,version,channel,artifact,conditions,
preload,define,bun_config,tsconfig,node_modules. Scalar values remain
opencode/local/local/cli/bun-default, ["@opentui/solid/preload"], false.
Each config object has ordered source,effective,sha256: source is its absolute
verified <baseline_root>/packages/cli/{bunfig.toml,tsconfig.json}; effective is
/sandbox/cwd/{bunfig.toml,tsconfig.json}; SHA256 hashes its exact verified bytes.
node_modules has ordered source,effective,readonly: absolute
<baseline_root>/packages/cli/node_modules, /sandbox/cwd/node_modules, true.
Required preload and tsconfig-extension dependency records remain unchanged.
schema_version remains 1; all other identity, projection, containment, cleanup,
28-case and unproven qualification rules remain binding.
