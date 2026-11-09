# Public tester brief v1.4 — M0-R1 CLI state

Task M0-R1-CLI-STATE, R1S01–07. Normative public companion:
rust-m0r1-state-public-contract.md and its referenced public containment contract.
Plan first. Fresh context; read only public briefs/contracts and owned tests.
No production reads/searches, implementation introspection or capture-derived
expectations. Root alone executes every test/controller/application.

Own ONLY new rust/e2e/tests/cli-state/ tests/fixtures. You are not alone; preserve
others. Python stdlib; author static/syntax only. Never read application reports
or private tracebacks while authoring. Use realistic public synthetic fixtures.

Public CLI: <BUN> --no-env-file ABS/probe-cli-state.ts --preflight|--run. Exactly
one mode. Invalid/missing/duplicate/combined args: exit2, empty stdout, exact
stderr usage: probe-cli-state.ts --preflight|--run followed by LF. Valid modes:
canonical JSON, empty controller stderr, exit0 complete/1blocked-or-incomplete.
No public imports, arbitrary cases/fixtures/payloads/output destinations.

R1S01 Check pinned public identity,134records/normalized digest/build profile and
fixed78scenario/117ordered-child inventory. Preflight has no application cases.
R1S02 Check12controls, environment names/deltas, HOME/UID preservation, bounds,
registration absence before/after each child and complete cleanup. Scenario state
persists between ordered children; scenarios remain isolated. Reject missing
proof, unsafe registrations, invalid prefixes and empty fabricated cleanup after
resource acquisition.
R1S03 Check exact getters, observed persistent file bytes/modes, fallback defaults,
password omission from whole-config output, generated password shape/stability
and synthetic-secret persistence.
R1S04 Check specified set/unset behavior, numeric/CORS boundaries, usage/error
messages, follow-up reads and byte-preserved state after rejection.
R1S05 Check all debug selectors, exact listing order/spacing and fixed environment
precedence. No database file may be created.
R1S06 Independently adjudicate the public matrix. Add positive and isolated
mutations for identity/inventory/output/state/modes/registrations/environment/
cleanup/diagnostics. Failures identify publiccase IDs/clauses without private
stderr dumps or source traces. Missing evidence fails/no skips; tests never
start application capture.
R1S07 Only this Linux/aarch64 local-channel configuration/path profile is in
scope. Full CLI/lifecycle/platforms/nativeRust/fullM0 remain open.

Root supplies OPENCODE_M0R1_STATE_REPORT and
OPENCODE_M0R1_STATE_PREFLIGHT_REPORT. OPENCODE_REPO and OPENCODE_BUN identify the
public controller under <repo>/rust/tools/probe-cli-state.ts. Positive controller
preflight invocation requires explicit OPENCODE_M0R1_STATE_ALLOW_PREFLIGHT=1;
saved-report validation needs no new application invocation. Negative argument/
configuration tests and pure fixtures must be independently runnable without
capture reports. Preserve actual HOME string in every controller invocation;
use private TMP/XDG/cwd state, no ambient env inheritance into probes.

From rust/e2e: python3 -B -m unittest discover -s tests/cli-state -p 'test_*.py'.
Root also runs original public regressions and canonical checks. Freeze fixture
and test hashes before capture; return static-only evidence and remaining issues.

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
