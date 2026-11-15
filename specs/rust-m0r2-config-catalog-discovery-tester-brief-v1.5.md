# Public tester brief v1.5 — actual Config/catalog discovery

Task `M0.32.r02.config-catalog-observation`, CG01–06. First return plan; wait READY.
Own only `rust/e2e/tests/config-catalog-discovery/`. No production/source/old helpers
reads, imports for introspection, mocks or manual Integration editor. Final verdict
as message; coordinator records documentation. Tests/runtime artifacts remain yours.

**CG01–02. Public boot.** Imports `ServerProcess` from `@opencode/server/process`,
`Effect` from `effect`, `bun:test`, public Node fs/path. Dependencies resolve to
provided pinned packages/matching Effect, no install. Public pattern:

```ts
await Effect.runPromise(Effect.gen(function* () {
  const server = yield* ServerProcess.start<never, never>(options)
  const origin = `http://127.0.0.1:${server.address.port}`
  // HTTP via yield* Effect.promise(...), all seven cases inside scope.
}).pipe(Effect.scoped))
```

No additional Layer. shutdown is wait, not dispose; scope closes server.
Options: hostname127.0.0.1,port0,password CG_PASSWORD,database:{path:":memory:"},
models:{fetch:false,snapshot:true},config:{directory:ownedConfig,file:configFile,project:false},
fs:{filewatcher:false,fff:false}. No models.file/url.
Before imports safe explicit env with owned XDG_DATA/CACHE/CONFIG/STATE_HOME,
TMPDIR/OPENCODE_TEST_HOME; HOME/CODEX_HOME not assigned, no inherited secrets.
Owned home/config/cwd/data/cache/state/tmp/bin/log/repos.

**CG03. HTTP.** Basic username opencode/password CG_PASSWORD.
GET `/api/integration?location[directory]=<encoded-owned-cwd>` →200,
`{location:{directory:string},data:IntegrationInfo[]}`. Info id/name/methods/connections.
POST `/api/location/reload` without body →204; do not JSON-parse204.

**CG04. Complete file replacements:**

| Case | providers object | Synthetic env |
| --- | --- | --- |
| C1 | absent (file{}) | all keys absent |
| C2 | absent (file{}) | DASHSCOPE_API_KEY=CATALOG_A |
| C3 | alibaba:{name:"CG Alibaba"} | DASHSCOPE present |
| C4 | alibaba:{name:"CG Alibaba",env:["CG_OVERRIDE"]} | DASHSCOPE; CG_OVERRIDE=OVERRIDE_A |
| C5 | alibaba:{name:"CG Alibaba",env:[]} | same |
| C6 | cg-owned-provider:{name:"CG Owned"} | same |
| C7 | cg-owned-provider:{name:"CG Owned",env:["CG_MISSING","CG_OVERRIDE"]} | same; CG_MISSING absent |

C2 changes env only. C3–C7 await file write, reload204, then GET.
Exact public index supplied before run covers221catalog+five search integrations
exa/firecrawl/parallel/tavily/tinyfish. Compare presence, absent env versus present[]/names,
key presence, OAuth/command ID sets (unordered methods, ordered env names).
Labels/forms not compared; preserve full responses before assertions. No count221
assumption; preserve/explain extras. Shared names may create multiple connections.
C3 name must be CG Alibaba; override C4 chooses only CG_OVERRIDE; C5 empty env/no
connection. C6 custom key/no env/no connections, Alibaba baseline name/env restored.
C7 custom names preserved, only CG_OVERRIDE connected. Compare siblings to baseline
under current full Config/current bindings, not previous case.

**CG05. Isolation.** Coordinator prerequisite2 PASS, failure1 preserved. Actual launcher
must use approved permission mode for private user/mount/PID/net namespace, bring up
only lo and record namespaces/interfaces/routes before app imports. No external route,
model/login/provider requests. Unsupported setup→STOP, no fallback. Command-first Bun
test, own bunfig root/preload isolation, no-env-file/no-install. Bound240s overall,
first request60s, others30s, cleanup10s. Close scope, verify listener closure/process
exit/root removal. Raw output saved; do not expose production snippets/private traces.

**CG06.** All projections/cases and actual cleanup required; first failure STOP/report,
then only cleanup. No availability/ADC/IAM/refresh/model claim. Return actual CG01–06
verdicts/artifact identities/limits as message, no receipt-writing script.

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

## Analyst public tester supplement v1.4 — CG01–06

Preserve unsuccessful3 and retained artifacts unchanged. Cause unknown; matching retained wire projections is not case PASS.
After reservation4 add named diagnostics: before each assertion retain case/check and public actual/expected; on failure retain exact label and STOP, no production traces. Explicitly assert unindexed IDs equal empty list. Use precise public types rather than any.
First one bounded offline replay: retained C1 response plus unchanged expected-index2 using the SAME assertions as runtime. Offline entry must not import Original/server modules or start an application. Offline failure ends attempt4, no correction/retry; offline PASS permits one real full-server run with all seven prior cases checked before moving on. Offline result is not runtime coverage. CG01–06 require actual seven-case observations plus scope/listener/process/root gates. Return verdict by message with actual outcomes, hashes and limits; coordinator records own specs report. Same scope/budget/ownership.

## Analyst public tester supplement v1.5 — CG01–06

Preserve unsuccessful4 unchanged. Correct own declaration collisions/current-attempt paths; don't change expected-index2 or Original. Only after reservation5.
First perform parse-only readiness: new Bun.Transpiler({loader:"ts"}).transformSync(ownSourceText), on explicitly enumerated OWN TS files only. Retain their hashes and results. Do not import files, execute transformed code or traverse dependencies. Parse PASS proves neither type correctness nor runtime behavior.
Reuse offline4 PASS if shared assertions, oracle and retained C1 identities unchanged; no needless repeat. Record case/operation stage before actions. Unexpected failure records safe own-error category and stage, no production traces; preserve firstfailure. Cleanup diagnostics separate; missing cleanup markers never count as elapsed0success. Launcher own exception must exit nonzero even after childexit0. All new paths attempt5.
After parse PASS one actualfullserver seven-case target authorized; firstfailedcheck STOP then cleanup. All CG01–06 coverage/cleanup/acceptance unchanged. Return concise verdict message; coordinator records specs JSON.
