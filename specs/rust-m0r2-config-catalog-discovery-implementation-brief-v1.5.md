# Implementation brief v1.5 — actual Config/catalog discovery

Task `M0.32.r02.config-catalog-observation`, CG01–06, common budget14.
Production NONE. Tester owns only `rust/e2e/tests/config-catalog-discovery/`:
test/launcher/config/dependency links/runtime artifacts. Coordinator owns this
specs prefix/evidence/counter/leaf; final QA verdict is returned as a message.

- **CG01.** Observe actual bundled catalog and provider Config ingestion through
  full public ServerProcess boot; no mocks, synthetic catalog, service replacements
  or manual Integration editor. Accepted registered-env/plugin-bootstrap N is narrower.
- **CG02.** Public `@opencode/server/process` ServerProcess and matching `effect`.
  `ServerProcess.start<never,never>(options)` requires only Scope; no extra Layer.
  Execute via `Effect.runPromise(Effect.gen(...).pipe(Effect.scoped))`, HTTP inside
  `Effect.promise`. Result `address.port` builds origin; shutdown waits, not dispose.
  Options: hostname127.0.0.1,port0,password CG_PASSWORD,database.path=:memory:,
  models.fetch=false/snapshot=true,config.directory/file owned/project=false,
  fs.filewatcher=false/fff=false. Do not set models.file/url.
  Before imports safe explicit env, owned XDG_DATA/CACHE/CONFIG/STATE_HOME,TMPDIR,
  OPENCODE_TEST_HOME. Never assign HOME/CODEX_HOME/inherit secrets. Config only providers.
- **CG03.** One scoped real server, seven complete Config-file states. C1/C2={}.
  C3 providers.alibaba={name:CG Alibaba}; C4 same+env[CG_OVERRIDE]; C5 same+env[].
  C6 providers.cg-owned-provider={name:CG Owned}; C7 same+env[CG_MISSING,CG_OVERRIDE].
  C1 synthetic keys absent; C2–C7 DASHSCOPE_API_KEY=CATALOG_A; C4–C7 also
  CG_OVERRIDE=OVERRIDE_A; CG_MISSING always absent. C2 env-only change. C3–C7:
  finish file write→POST /api/location/reload→204→GET. Source confirms reload
  invalidates Location-scoped Config/Integration and rereads explicit file without watcher.
- **CG04.** Before run publish221 exact expected projections plus5builtin search
  integrations; no total-count221 assumption. Presence/env absent versus present[]/
  key presence/OAuth+command ID sets; labels/forms not asserted, full responses kept.
  Catalog seed221 all have nonempty env lists; provider overrides/new methods apply.
  github-copilot loses key. Azure azure-cli only if az exists in allowed PATH, never run az.
  Compare all projections/connections under current synthetic bindings; shared names
  may affect multiple IDs. C3 must name CG Alibaba. C6 removes Alibaba override and
  restores catalog name/env. Siblings compared against baseline/current full Config,
  not previous case. Custom omitted env creates key/no env/empty connections.
- **CG05.** Real private user/mount/PID/net namespaces, lo-only/no external route.
  OS-only prerequisite first; failure1 lo-up/netlink denied, zero Original imports.
  Identical permission-corrected prerequisite2 PASS; actual target needs same permission
  mode and fresh actual preflight before imports. No fidelity-reducing fallback.
  Total240s; first location request60s, others/reload30s, scope close10s. Then only
  owned process/listener/root cleanup. No model/login/token/provider/remote requests.
- **CG06.** All221+extras and seven cases observed/validated; actual scope/process/
  listener/root cleanup, independent public verdict and reviewer CLEAR. First failure
  ends attempt. Preserve failed outputs; do not expose private source traces to tester.
  Availability remains r02 GAP-ACTIVATION; ADC/IAM/refresh/model execution unaccepted.

Primary locators (reviewer only): server process.ts/options.ts/routes.ts/auth.ts;
protocol groups integration/location; Config configured node/config/plugin/provider;
server handlers/location; core location-service-map; models-dev; plugin/internal
registration order; provider registry and websearch registrations. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Public expected data reuse discovery-reconciliation catalog1/plugins1; supplement
actual method IDs/forms disposition from pinned registration sources.

## Operational clarification (same CG01–06)

Actual OS prerequisite2 PASS: require_escalated is needed because default sandbox
blocks netlink. Actual target must recreate isolation before imports, not reuse IDs
from the completed probe. Exact prefix: /usr/bin/unshare --user --map-root-user
--mount --pid --fork --net --mount-proc /usr/bin/python3 <own namespace launcher>.
Inside: absolute /usr/sbin/ip link set dev lo up; record /proc/self/ns/{user,mnt,pid,net},
ip -j link show and ip -j route show table all; then exec absolute Bun command.
PATH is exactly /usr/bin:/bin:/usr/sbin; az absent there (stat/which only, not run),
so expected azure OAuth set is empty. Source expected index published separately.
One command-first Bun test with own --config, --no-env-file/--no-install and
--timeout240000/--bail1, outer240s bound. Use only own process group for cleanup.
Test initiates loopback metadata HTTP only. Genuine full-boot local discovery probes
may fail inside private lo-only namespace; do not replace or disable functional
services to avoid them. No user service, real provider/model/login or external
network destination may be reached. Preserve raw output without printing private
source snippets/tracebacks; report sanitized public phase/status/errors.

## Analyst public wire supplement v1.2 — CG03–04 unchanged

Response {location:{directory:string},data:IntegrationInfo[]}. Info has id/name,
optional metadata, methods[], connections[]. Methods: env{type:"env",names:string[]};
key{type:"key",label?,form?}; oauth{type:"oauth",id:string,label:string,form?};
command{type:"command",id:string,label:string,command:string[]}. Connections:
env{type:"env",name:string}; credential{type:"credential",id:string,label:string,
method:"key"|"oauth"}. New memory DB has no saved connections expected.
Projection presence is whether Info exists; env_method is absent or present+names;
key_present uses type discriminator, not id. OAuth/command IDs compare as sets.
Absent Info, absent env method and present empty names[] are distinct. Connections[]
is separate. C1 compares declared221 defaults/5extras, no synthetic credential values.
C2 declarations unchanged; all entries declaring DASHSCOPE_API_KEY receive its env
connection, not just Alibaba. Expected declarations come from public index, never
actual responses. Labels/forms unasserted, full responses retained.

## Analyst root recheck v1.3 — same CG01–06, attempt3

Failure2: launcher rejected valid loopback routes, so no Bun/appcases ran.
Preserve failed2 code/config/preload/artifacts immutable and use per-attempt3 dirs.
Allow local routes through lo; reject non-lo interfaces and external/default routes.
Save collected namespace/interfaces/routes/sanitizedfailure BEFORE checks, even failure.
Old prerequisite2PASS does not replace newtargetpreflight. No fallback/mocks.
Correct own test operations: use truly returned scoped results (no unboundvariables);
save EACHHTTP status+rawtext beforeJSONparse/assertions; validate reload204/GET200/
schema/allcaseprojections BEFORE nextcase. Firstrequest/parse/assertfail stopslatercases.
Record actualscope completion/timing with close10s bound, listener/root/process cleanup.
PreserveunexpectedIDs; unexplainedextras forbidPASS. Stage accurately distinguishes
preflightfailure/Bunlaunched/casesexecuted, notunconditionalbun-complete.
Use own bunfigroot=".",preload=[]; launcher checks exactcleanenv BEFORE exec Bun.
Keep oldpreload onlyfailed2snapshot, no dependency onrelativepreload resolution.
If publicScope-management API needed ask preciseclarification, do not guess.
Expected-index2/sevenfileconfigs/bindings unchanged. Finalverdict MESSAGE, notreceiptscript.

## Analyst public cleanup pattern v1.3 — CG05 unchanged

Pinned Effect ordering:
```ts
try {
  await Effect.runPromise(program.pipe(
    Effect.ensuring(Effect.sync(recordCloseStart)),
    Effect.scoped,
  ))
} finally {
  recordCloseEnd()
}
```
Start is after body and before outer scope closure. End is only after actual Promise
settlement (success or failure), with outcome recorded separately. Markers/timestamps
are synchronous. This window contains closure, not an internal finalizer stopwatch.
Parent supervisor watches start/end; no end within10s → terminate only owned Bun
processgroup, save actual poll/timing/signals and STOP. No graceful-cleanup claim
after forcedtermination. PASS requires actual end, start→end<=10s, listener closed,
root removed. A Promise.race without cancellation is not proof. Markerwritefailure
ends attempt. No new runtime/scope requirements.

## Analyst implementation supplement v1.4 — CG01–06

Exact failure3 cause unknown: test discarded it. Retained public C1 matches the indexed expectations; this is neither test PASS nor a demonstrated product defect. Preserve unsuccessful3 and its artifacts.
After reservation4, tester corrects only owned test operations: save case/check label and compared public actual/expected before assertions, safe failure label without production traces, explicit empty unindexed-ID assertion, precise public types instead of any, actual scope/listener/root outcomes.
One bounded offline replay of retained C1 against immutable expected-index2 is allowed, using the same comparison assertions as runtime. No production imports/server for replay. Assertions remain tester-owned; no generic capture framework. Offline failure ends attempt4; only offline PASS permits one actual full-server seven-case target. No retry in this attempt. Replay is not runtime coverage; CG01–06 and all actual cleanup gates remain required. Report by message; coordinator owns specs JSON. Scope, budget and ownership unchanged.

## Analyst implementation supplement v1.5 — CG01–06 root recheck

Confirmed failure4: own test declared completedCases twice in same scope. No Original imports/cases ran. Preserve4; reservation5 before edits.
Consolidated corrections: separate accumulated versus returned cases; attempt5 paths and accurate launcher messages; launcher exception must force nonzero even after childexit0; preserve case/operation stage and safe unexpected own-error category without production cause/stack; missing close-start marker cannot become elapsed0; cleanup diagnostic separate from firstfailure.
Before target perform one parse-readiness check of explicitly enumerated OWN TS bytes with new Bun.Transpiler({loader:"ts"}).transformSync(text). No importing own tests, executing transformed output or dependency traversal. Retain paths/hashes/results; parse PASS is not typecheck/runtime PASS.
Reuse offline4 PASS only if assertions/oracle/retainedC1 hashes unchanged. No ritual replay. Parse PASS permits one actual seven-case target5. First failure ends5; cleanup only afterwards. Same CG01–06 and scope; production NONE.
