# Implementation brief v1.4 — M0-R1 CLI state

Task M0-R1-CLI-STATE, R1S01–07. Normative companion:
rust-m0r1-state-public-contract.md. Analyst source-confirmed matrix; root alone
executes every test, controller and application. Authors use static checks only.

R1S01 Authentic execution/provenance: add closed probe-cli-state.ts
--preflight|--run using the unchanged pinned CLI normal entrypoint/parser.
Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; Linux/aarch64/uid1000/Bun1.4.2.
Add explicit identity seeds packages/cli/src/commands/handlers/service/{get,set,
unset}.ts and handlers/debug/paths.ts. Source metadata:134dependencyrecords,
55visited workspace modules,17package names; default old policies remain114.
Companion specifies normalized digest. Dependency-derived RO mounting adds
packages/client/node_modules. No new third-party name/version or Core/Server
closure/HTTP fixture. Preserve all accepted artifacts and old policy behavior.

R1S02 Containment: retain12 controls, official startup configs/preload, HOME
string/private contents, denied network, closedstdin/nonTTY,15s/1MiB per child,
and generation cleanup. Fresh owned state per scenario; only its ordered steps
share state. Both registration paths must be absent before/after EVERY child.
Never seed registrations/PIDs/realcredentials/.env or access live services/models,
external networks or unowned Git/state. Companion defines registration failures.

R1S03–05 Implement fixed78scenarios/117children: complete stated local-channel
service get/set/unset profile across five keys, fallbacks/redaction/password
persistence, port/CORS boundaries, env persistence/removal, all10 debug selectors
and specified config/XDG/home/database precedence. Observe files externally;
never substitute handlers/parser. Every invocation is its own bounded CLI process.

R1S06 Freeze independent oracle before capture; raw outcomes unproven. Root
adjudicates separately and binds source/code/fixture/oracle/controller/report
hashes. Missing required evidence fails/no skips.

R1S07 Scoped status/ledger only; no registry/fullCLI/Rust/fullM0 promotion.
Remaining original worklist is normative in companion.

Production ownership: rust/tools/probe-cli-state.ts and necessary changes ONLY
under rust/tools/cli-runtime/{controller.ts,identity.ts,supervisor.py}. You are not
alone; preserve others' work. Do not edit tests, baseline application, accepted
artifacts or agent settings. Coordinator owns briefs/companion/status/ledger/
qualification artifact; tester owns dedicated new tests/fixtures.

Root required checks: harmless preflight before actual capture, independent tests,
cleanup audit, focused strict/lint/AST, canonical bun run check. Shared changes
require FRESH BOTH original28 and coverage62 captures/adjudication, original8/11
and coverage13 suites. Keep historical observations unchanged. Read-only final
review receives both briefs and final diff. Full M0/Rust/lifecycle remains open.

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

Current original8/11/13 suites run after this fixture correction. Prior fresh28/62
captures need no repeat ONLY if reviewer confirms this changes exclusively new
STATE fixture data, with old policies/shared execution unchanged. Any additional
identity/isolation/environment/capture/cleanup/execution change requires fresh28/62
captures again. This is a fixture-only classification, not a weaker shared gate.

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
