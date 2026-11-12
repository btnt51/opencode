# M0.22 public test operation v1.0.3

For owned profile Q: HOME=OPENCODE_TEST_HOME=Q/home; XDG_DATA_HOME=Q/xdg-data;
XDG_CACHE_HOME=Q/xdg-cache; XDG_CONFIG_HOME=Q/xdg-config;
XDG_STATE_HOME=Q/xdg-state; OPENCODE_CONFIG_DIR=Q/xdg-config/opencode;
TMPDIR=Q/tmp; binary=Q/home/.opencode/bin/opencode.
LANG/LC_ALL=C.UTF-8,TZ=UTC,OPENCODE_DISABLE_AUTOUPDATE=1,
OPENCODE_DISABLE_MODELS_FETCH=1. All application paths inside Q; no alternative
service/config/password overrides inherited. Ownedbin first PATH, SHELL=/bin/bash.

Seed markers under each XDG …/opencode appdir, config opencode.json={}+LF,
unrelated sentinel outside appdirs. Record original bytes privately. Binary A
regular/executable/hash unchanged throughout; printed manual rm is evidence only.
Owned .bashrc exact bytes (LF after last line):
```
# KEEP_HEAD
# opencode
export PATH="$HOME/.opencode/bin:$PATH"
export KEEP_UNINSTALL_SENTINEL=1
# KEEP_TAIL
```
After shell cleanup with no sibling, exact remaining bytes:
```
# KEEP_HEAD
export KEEP_UNINSTALL_SENTINEL=1
# KEEP_TAIL
```

Main profile calls01–06 ordered. Before01 real service via copied A +profileenv:
service set hostname 127.0.0.1; service set port RESERVED_NONZERO_PORT;
service set password uninstall-owned-password; service start; service status.
Each is a separate argv invocation. Hold reserved socket through setters, release
immediately before start. Setters exit0/empty streams; start/status owned URL+LF.
No installed discovery. Basic auth opencode:uninstall-owned-password.
GET U/api/info ->flat version9.8.7,positive PID,URLs containingU.
POST U/api/session {title:"UNINSTALL_KEEP_SESSION",location:{directory:OWNED_PROJECT}}
->{data:SessionInfo}. GET U/api/experimental/session/S/export
->{data:{info,messages:[]}}. GET U/api/session/active ->{data:{}}.
Retain canonical public export and actual service identity.

01 dryrun: preserve declared markers/config/shell and service identity.
02 non-TTY refusal: logical diagnostic Use --force to uninstall without an
interactive terminal, or --dry-run to preview. No uninstall effects.
03 PTY: wait Are you sure you want to uninstall?, Enter defaultNo; Cancelled,
preserve markers/config/shell/service.
04 force+keepdata+keepconfig: stops service, retain data/config markers, remove
cache/state, clean PATH, retain binary. Capture removals BEFORE any next CLI.
Then public setters/start recreate state/cache intentionally, new owned identity;
verify SAME Session's COMPLETE canonical export matches before. No private DB read.
05 force: stop restarted service, remove all4appdirs, retain binary. Capture
removal BEFORE further status probes (they can recreate dirs).
06 repeatforce: success/no retained fixturedata/service, binary/shell preserved.
Record owned PID/listener shutdown and unrelated sentinel preservation.

07 fresh sibling profile: copied A/opencode +genuine B/opencode2 in SAMEbin,
markers/shell seeded. Force removes appdirs but preserves BOTH executable hashes
and complete original .bashrc since sibling installation needs sharedPATH.
08 fresh error profile, no service: normal appdirs, writable runtime logs/repos/
bin; xdg-data/opencode/locked/keep.txt=LOCKED_SENTINEL+LF; ONLY locked mode0555.
Unprivileged runtime prerequisite. Force natural failure/Data-removal diagnostic;
locked sentinel retained, later cache/config/state/shell cleanup attempted.
Capture actual partial effects, not wholedataunchanged. Independently restoremode.

Exact Clack stdout/stderr, spinner normalization, natural exits and stable error
predicate CAPTURE-PENDING. Root runs8rawcalls then publishes oracle addendum
BEFORE final assertion authoring. No invented stderr equality/stream placement.
Register cleanup beforewaiting. Publicstop targets onlycopiedbinary/profileenv;
continue listener/PTY/process cleanup, permission restoration, helper cleanup and
wholeevidence-save independently despite priorerrors. Never execute printedrm.


## Amendment v1.0.1 — PTY dimensions/input and actual fallback

Call03 sets80 columns×24 rows with TIOCSWINSZ BEFORE childlaunch and
TERM=xterm-256color. Save actual configured dimensions. Await the real
Are you sure you want to uninstall? prompt, then send physicalEnter b"\r".
Retain raw combined terminal bytes and trailing output; EIO after childcompletion
is EOF. Natural default-No cancellation within30s: no timeout/signal/fallback.
Any terminate/kill fallback must record its actualaction and fallback-used=true;
such a result cannot pass03. Preserve initialfailedcapture, repeat unchanged
eight-call corpus on freshownedfixtures. No production/scope change.


## Amendment v1.0.2 — captured exact oracles / final writing

Normative public oracle: rust-m0r1-uninstall-public-oracles.json v1.0.2.
Eight natural exits [0,1,0,0,0,0,0,1], allstderr empty. Compare ENTIRE stdout
using ONLY specifiedrawspinnerremoval→CSIstrip→exactownedprofileroot substitution.
Retainraw originals. Recordactualbefore/aftersnapshots beforeassertions,
retained/removedpaths, bothC07binaryhashes and COMPLETE Sessionexportequality
afterkeepdatarestart. C03actual80×24,prompt,CR,EOF,naturallifecycle required.
Everyexpectedprocessactuallystarts/reaps withinbound, no timeout/signal/fallback.
Roottimestamped PIDdeadlineaudit is separatefromtestlistenerwitness.
Independentlyfinishservice/PTY/permissionrestore/helpercleanup, preservefailure
evidence. Same8cases/nosourcechange; capabilitycapture is NOT independentacceptance.
Final assertion authoring is now authorized by this public contract.


## Amendment v1.0.3 — shared runner ABI / existing checks

Shared _run naturalrecords need NO fallback_used key. Require actualstart/reap,
expectedexit, timed_out:false,signal:null,elapsedwithinbound; reject nonempty
fallback_termination attempts or fallback_cleanup_exhausted:true. Preserve
missingfields asmissing. C03localPTY explicitlyrequires fallback_used:false.
AfterEVERYcase verify applicable binaries regular,nonsymlink,executable,
preservedmode/hash and unrelatedsentinelbytes. Cleanupstop mustexit0 AND
independentlyattempt listenerclosed<=10s evenifstopfails. BoundeachCOMPLETEHTTP
operation connection→bodyread to10s; saveknownstatus/body/partials/errors/elapsed
beforeassertions. Same8calls/exactoracles, noSource/sharedhelperchanges.
PreserveindependentR1 asfailedvalidation, notaccepted.
