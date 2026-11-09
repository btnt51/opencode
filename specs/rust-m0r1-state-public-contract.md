# Public contract v1.4 — M0-R1 CLI state

Task M0-R1-CLI-STATE, R1S01–07. Only the stated reference profile is covered.
Inherit transport/identity/isolation/cleanup requirements from
rust-m0l-public-contract.md v1.6 except explicit changes below. Existing runtime
and coverage policies and historical evidence stay unchanged.

## CLI, report, identity

<BUN> --no-env-file ABS/probe-cli-state.ts --preflight|--run; exactly one mode.
Invalid/missing/duplicate/combined args exit2, emptystdout, exactstderr:
usage: probe-cli-state.ts --preflight|--run plus LF.
Valid modes: canonical JSON, empty controllerstderr; exit0complete/1blocked or
incomplete. Configuration only OPENCODE_M0L_BASELINE_ROOT. No caller-supplied
cases/fixtures/payloads/output destination.

Top fields/order: schema_version,task,mode,status,failure_code,identity,isolation,
cases,cleanup,limitations. schema_version1, task M0-R1-CLI-STATE. Exact limitations:

```
raw_capture_only
semantic_adjudication_required
thirdparty_transitive_file_content_not_fully_qualified
selected_local_configuration_and_paths_profile_only
rust_cli_parity_unqualified
full_m0_remains_open
```

Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a/sourcecount7908. New identity
has134 sorted dependency records. Replace absolute verified baseline root with
literal B in EVERY string field; preserve record/field order; hash UTF8 compact
JSON.stringify(records)+LF. Expected normalized SHA256:

ba25631b1fb938482e8ac9366dc79ebaa44b0fbfb827c0df140eb792b48bb7e3

Build local version/channel, artifactcli, ordinary Bun conditions, official
preload/configs, no defines. Current host profile Linux/aarch64/uid1000/Bun1.4.2.
All12 controls and original containment/resource bounds remain required.

Complete run:78 ordered scenarios,117 ordered child observations. Preflight and
blocked have no scenarios; incomplete retains only attempted ordered prefixes.
Scenario fields/order: id,fixture,environment_delta,steps.
Step fields/order: id,argv,environment_names,qualification,before,stdout_base64,
stderr_base64,exit_code,signal,timed_out,output_limited,elapsed_ms,after.
Step ID SCENARIO-ID:1,:2,etc; rawqualification unproven;15s/1MiB per child.

Before/after fields/order: config,temporary,registrations,database_file_exists.
Config/temporary fields/order: path,exists,mode,bytes_base64. Absent means mode
and bytes null; mode integer permission mask. Temporary selectedconfigpath+.tmp
is absent at every observation boundary. Registrations exactly2 {path,exists}:
/sandbox/xdg/state/opencode/service-local.json then
/sandbox/xdg/state/opencode/service.json. Both absent before/after EACH child.
Database regular-file observation false throughout (precision amendment below).
Fresh owned state per scenario; ordered children share ONLY its state.

## Environment and fixture material

Default16 names/values:

```
HOME=<preserved host HOME string; private mounted contents>
LANG=C.UTF-8
LC_ALL=C.UTF-8
NO_COLOR=1
OPENCODE_CONFIG_DIR=/sandbox/config
OPENCODE_TEST_HOME=/sandbox/test-home
PATH=/usr/bin:/bin
PWD=/sandbox/cwd
TEMP=/tmp
TERM=dumb
TMP=/tmp
TMPDIR=/tmp
XDG_CACHE_HOME=/sandbox/xdg/cache
XDG_CONFIG_HOME=/sandbox/xdg/config
XDG_DATA_HOME=/sandbox/xdg/data
XDG_STATE_HOME=/sandbox/xdg/state
```

Only fixed path cases may alter/remove names or add OPENCODE_DB and
OPENCODE_DISABLE_CHANNEL_DB. Environment delta is exact string map with removed
names represented by null; each step reports sorted effective environment names.
No ambient environment inheritance.

Default config /sandbox/config/service-local.json. Seed files0600. F/full:

```json
{
  "hostname": "127.0.0.2",
  "port": 4098,
  "password": "m0r1-fixture-password",
  "cors": ["https://one.example.test"],
  "env": {"A": "alpha", "B": "beta"}
}
```

Fixture bytes use JSON.stringify(value,null,2)+LF, preserving shown property
order (arrays/objects expanded by that serialization). Allowed fixtures:
absent=no file; full=F; empty-object={}+LF; corrupt=exact not-json+LF;
invalid-port=F with port changed to numeric0 (two-space JSON+LF); empty-password=F with password emptystring;
single-env=F with env {"A":"alpha"}. Password material is synthetic/unregistered.

Getters exit0/empty stderr. Scalars value+LF; objects/arrays two-space JSON+LF.
Whole get omits password. Mutations exit0/zero-byte stdout/stderr; write expected
object0600/two-space JSON+LF with other keys retaining values/order. Handler
errors exit1/emptystdout; stderr contains complete specified message, with no
required private traceback. Rejections preserve exact seed bytes and mode.

## Service matrix:55 scenarios/94 children

Order S01–S07, M01–M12, U01–U08, then E families in listed expansion order.
All suffixes below are prefixed by service. Each step is a normal CLI process.
All environment_delta maps empty. Read-only cases preserve seed bytes/absence
except password-generation cases explicitly below.

| ID | Fixture | Ordered suffixes and stdout |
| --- | --- | --- |
| S01 | absent | get -> {} |
| S02 | absent | get hostname -> empty; get port -> empty; get cors -> []; get env -> {}; get env MISSING -> empty |
| S03 | absent | get password; get password; get |
| S04 | full | get; get hostname; get port; get password; get cors; get env; get env A; get env MISSING |
| S05 | corrupt | get -> {}; get port -> empty; get env -> {} |
| S06 | invalid-port | same3 as S05 |
| S07 | empty-password | get password; get password; get |

S04 returns selected F values; missing named env is empty. Whole get omits
password. S03/S07 first password exactly43 base64url [A-Za-z0-9_-] characters+LF;
second identical. First call writes that password with remaining fixture values;
subsequent reads preserve exact bytes. Final whole get omits password.

Each M starts full, performs setter below then get (whole persisted config without
password). Changes only listed fields:

| ID | Setter suffix | Expected change |
| --- | --- | --- |
| M01 | set hostname 127.0.0.9 | hostname string |
| M02 | ["set","hostname",""] | hostname emptystring |
| M03 | set port 1 | numeric1 |
| M04 | set port 65535 | numeric65535 |
| M05 | set port 1e3 | numeric1000 |
| M06 | set port 0x10 | numeric16 |
| M07 | set password m0r1-replacement | replace password |
| M08 | ["set","password",""] | empty password; whole get does NOT generate it |
| M09 | set cors https://two.example.test | one-element array |
| M10 | ["set","cors"," https://two.example.test , http://127.0.0.1:8080 "] | trimmed2-element array in same order |
| M11 | set env A replaced | overwrite A/preserve B |
| M12 | ["set","env","C",""] | append C emptyvalue |

Each U performs unset below then whole get:

| ID | Fixture | Unset suffix | Change |
| --- | --- | --- | --- |
| U01 | full | unset hostname | remove hostname |
| U02 | full | unset port | remove port |
| U03 | full | unset password | remove password |
| U04 | full | unset cors | remove cors |
| U05 | full | unset env A | retain B |
| U06 | single-env | unset env A | remove env entirely |
| U07 | full | unset env MISSING | values unchanged |
| U08 | absent | unset port | create empty-object config |

Each E uses full, one child, no changes. Expand exact order:

| IDs | Suffix / ordered expansion | Complete required message |
| --- | --- | --- |
| E01-get,E01-set,E01-unset | get m0r1-unknown; set m0r1-unknown x; unset m0r1-unknown | Unknown service config key: m0r1-unknown |
| E02-K | get K extra; K=hostname,port,password,cors | Usage: opencode service get K |
| E03-K | set K x extra; sameK order | Usage: opencode service set K <value> |
| E04-K | unset K extra; sameK order | Usage: opencode service unset K |
| E05 | set env A | Usage: opencode service set env <key> <value> |
| E06 | unset env | Usage: opencode service unset env <key> |
| E07-N | set port V; N/V=zero/0,high/65536,fraction/1.5,text/abc,infinity/Infinity | Port must be between 1 and 65535 |
| E08-N | set cors V; N/V below | CORS message below |

E08 ordered names/values:
scheme=ftp://one.example.test
slash=https://one.example.test/
path=https://one.example.test/path
credentials=https://u:p@one.example.test
comma=https://one.example.test,
relative=one.example.test

Exact E08 message:
CORS must be a comma-separated list of HTTP(S) origins without paths or trailing slashes

## Path matrix:23 scenarios/23 children

All absent fixture/one child/exit0/empty stderr. No config/database file creation.
Default mapping in exact listing order:

```
home       /sandbox/test-home
data       /sandbox/xdg/data/opencode
bin        /sandbox/xdg/cache/opencode/bin
log        /sandbox/xdg/data/opencode/log
repos      /sandbox/xdg/data/opencode/repos
cache      /sandbox/xdg/cache/opencode
config     /sandbox/config
state      /sandbox/xdg/state/opencode
tmp        /tmp/opencode
db         /sandbox/xdg/data/opencode/opencode-local.db
```

P01 argv debug paths: each output line key.padEnd(10)+space+value+LF in this order.
P02–P11 argv debug paths K, exact K order:
db,home,data,config,cache,state,tmp,bin,log,repos. Selectedvalue+LF.
P01–P11 empty environment_delta. P12–P23 argv debug paths K:

| ID | K | Exact environment_delta | Expected value |
| --- | --- | --- | --- |
| P12 | config | OPENCODE_CONFIG_DIR:null | /sandbox/xdg/config/opencode |
| P13 | config | OPENCODE_CONFIG_DIR:/sandbox/override-config,XDG_CONFIG_HOME:/sandbox/other-config | /sandbox/override-config |
| P14 | home | OPENCODE_TEST_HOME:null | preserved HOME string |
| P15 | db | OPENCODE_DB:nested/custom.db | /sandbox/xdg/data/opencode/nested/custom.db |
| P16 | db | OPENCODE_DB:/sandbox/db/custom.db | /sandbox/db/custom.db |
| P17 | db | OPENCODE_DB::memory: | :memory: |
| P18 | db | OPENCODE_DISABLE_CHANNEL_DB:1 | /sandbox/xdg/data/opencode/opencode.db |
| P19 | db | OPENCODE_DISABLE_CHANNEL_DB:true | sameP18 |
| P20 | db | OPENCODE_DISABLE_CHANNEL_DB:0 | default local DB |
| P21 | db | OPENCODE_DISABLE_CHANNEL_DB:false | default local DB |
| P22 | db | OPENCODE_DB:nested/custom.db,OPENCODE_DISABLE_CHANNEL_DB:1 | sameP15 |
| P23 | db | OPENCODE_DB:emptystring | /sandbox/xdg/data/opencode |

All non-null delta values are strings; map order is displayed order. P17 value
is exactly ":memory:". P23 value is exactly "".

## Remaining original obligations

After qualification, only this stated local-channel config/path profile closes.
Still open: service start/restart/status/live stop/discovery/channel migration;
root/TUI/mini/run/ACP/server/stdio/API/reload/pair handlers; auth/models/providers/
credentials/modelselection; sessions/stats/defaults/positive numeric boundaries;
MCP/plugins/package install/update/remove; upgrade/uninstall/platform delivery/
rollback; other environment/config precedence/global actions/cardinalities/
legacy/platform matrix/Rust parity; all M0-R2–R8 and fullM0/M2/M3.

## Precision amendment v1.1

1. Empty scalar getter stdout is exactly LF ("\n"); successful set/unset stdout
and stderr are zero bytes. Handler errors require the specified complete message
as a contiguous substring of decoded stderr. Private traceback text is neither
required nor an expected fixture.
2. database_file_exists means the selected DB path is a REGULAR FILE, not any
existing object. P23 selects an existing directory and reports false. :memory:
reports false without filesystem lookup. Snapshotconfig follows effective config
path: P12 /sandbox/xdg/config/opencode/service-local.json; P13
/sandbox/override-config/service-local.json. Temporary is selectedconfig+.tmp.
3. Unsafe registration before ANY application child: blocked/isolation_failed,
cases[]. After any application child started: incomplete/capture_failed; keep
only actually attempted ordered scenario/step prefixes. Never start a child after
its guard fails. Omit a newly reached scenario with no started children; never
emit empty-step scenarios. If an after-snapshot reveals registration, retain that
observation and stop before nextchild; this also applies to finalchild violations.
Closed controller-owned fixtures only; no fixture-injection interface.

Top-level isolation.environment_names describes the measured base16 control
environment. Each step.environment_names is the sorted effective set after its
fixed scenario delta; no other child environment changes are permitted.

## Fixture clarification v1.2 — R1S03

The invalid-port fixture is full F with ONLY port4098 changed to numeric0, using
F's key order, two-space JSON plus LF and0600 mode. S06 remains3children:
service get -> "{}\n"; service get port -> "\n"; service get env -> "{}\n".
Each exits0/empty stderr and preserves exact invalid seed bytes/mode. All returned
configuration discards valid sibling fields as well as the invalid port. Include
a synthetic negative returning hostname/env siblings. Counts78/117 unchanged;
all other v1.1 requirements remain binding. No STATE capture has run.

## Selector precision v1.3 — R1S05/R1S06

P01 listing order and P02–P11 selector order are distinct. This literal public
mapping supersedes conflicting expectations. No production behavior change is
needed;78 scenarios/117 children and all other requirements stay unchanged.
Every row uses absent fixture/default environment/exit0/empty stderr. Literal
backslash-n denotes one LF byte.

| ID | Exact argv | Exact stdout |
| --- | --- | --- |
| P02 | ["debug","paths","db"] | "/sandbox/xdg/data/opencode/opencode-local.db\n" |
| P03 | ["debug","paths","home"] | "/sandbox/test-home\n" |
| P04 | ["debug","paths","data"] | "/sandbox/xdg/data/opencode\n" |
| P05 | ["debug","paths","config"] | "/sandbox/config\n" |
| P06 | ["debug","paths","cache"] | "/sandbox/xdg/cache/opencode\n" |
| P07 | ["debug","paths","state"] | "/sandbox/xdg/state/opencode\n" |
| P08 | ["debug","paths","tmp"] | "/tmp/opencode\n" |
| P09 | ["debug","paths","bin"] | "/sandbox/xdg/cache/opencode/bin\n" |
| P10 | ["debug","paths","log"] | "/sandbox/xdg/data/opencode/log\n" |
| P11 | ["debug","paths","repos"] | "/sandbox/xdg/data/opencode/repos\n" |

P01 retains home,data,bin,log,repos,cache,config,state,tmp,db listing order.
Require independent literal positive anchors for EACH row. Neither their expected
paths nor synthetic observations may be obtained from the adjudicator's path
expectation helper or a listing-order transformation. Each literal observation
must be accepted; swapping in another row's distinct stdout must fail. Reject
mismatched ID/argv associations. Shared helper-generated positives alone cannot
prove these mappings. Root alone runs affected tests/review before capture.

## Listing precision v1.4 — R1S05/R1S06

Only P01 ordering supersedes prior text. Source verification establishes runtime
object insertion order home,data,cache,config,state,tmp,bin,log,repos,db. The
previous expectation followed a declaration order. Exact stdout is:

```text
home       /sandbox/test-home
data       /sandbox/xdg/data/opencode
cache      /sandbox/xdg/cache/opencode
config     /sandbox/config
state      /sandbox/xdg/state/opencode
tmp        /tmp/opencode
bin        /sandbox/xdg/cache/opencode/bin
log        /sandbox/xdg/data/opencode/log
repos      /sandbox/xdg/data/opencode/repos
db         /sandbox/xdg/data/opencode/opencode-local.db
```

Each line is key.padEnd(10)+space+value+LF, including finalLF. Require an
independent literal positive observation, not generated through the adjudicator's
expectation helper. Independently supplied wrong-order observations must fail:
previous home,data,bin,log,repos,cache,config,state,tmp,db order; and correctorder
with only cache/config swapped. Keep values/spacing identical in negative cases.
P02–P11 v1.3 literal anchors stay unchanged. Counts78/117, production/cases/env
and all other requirements stay unchanged.

Reuse unchanged rawcapture57576cd9988fa2167c3faeba539f52a71c6d20b69ccaa1433df5b6f374125979.
This is a source-confirmed expectation correction, not a validation waiver. Retain
pre-captureoracleCF/Git062, originalcapture and failedadjudication; record corrected
oracle separately. Root reruns fullindependent suite and obtains affectedreview
before acceptance. No repeat applicationcapture is necessary or authorized.
