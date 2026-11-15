# Public test operation v1.1 — provider activation

Only the public tester brief and expected1.json define acceptance; no old test helpers/source reads.
Workspace /home/btnt51/ai/opencode. Bun /home/btnt51/.bun/bin/bun version1.4.2.
Pinned packages: /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/{core,server,schema,util}.
Own root-level node_modules/@opencode links may point to these packages; matching effect root link may
point to pinned packages/core/node_modules/effect (4.0.0-rc.112). Do not write below package symlinks,
install dependencies, alter pinned package links or read production files to inspect behavior.

Own bunfig: [test] root="." and preload=[]. Tests command-first:
/home/btnt51/.bun/bin/bun test --no-env-file --no-install --config <ownbunfig> --timeout <boundms> --bail=1 <owntestfile>.
Owner prepares parse-only readiness using Bun.Transpiler on explicit ownTSbytes, no imports/execution.
Return plan first, then READY authorization. Return parse outcome and ready target command before
actual target: coordinator will launch exactly once with approved namespace permission.

Actual target prefix:
/usr/bin/unshare --user --map-root-user --mount --pid --fork --net --mount-proc /usr/bin/python3 <ownlauncher>.
Inside namespace run /usr/sbin/ip link set dev lo up; collect /proc/self/ns/{user,mnt,pid,net},
ip -j link show, ip -j route show table all BEFORE app imports/checks, including on failure.
Allow lo and local routes on lo, forbid other interfaces/external/default routes. Exact child PATH
/usr/bin:/bin:/usr/sbin; az must be absent (which/stat only, never execute). Namespace setup failure STOP,
no fallback. Require_escalated is necessary for netlink; coordinator controls actual launch.

Create separate component/server runtime roots via mkdtemp under /tmp outside repository. Child
cwd and home/data/cache/config/state/tmp/bin/log/repos all owned; artifacts remain in owned suite.
Before imports pass explicit env PATH,LANG/LC plus owned XDG_DATA/CACHE/CONFIG/STATE_HOME,TMPDIR,
OPENCODE_TEST_HOME and only needed own fixture variables. Do not assign HOME/CODEX_HOME or inherit
secrets/real credentials. Component uses only AV_A/AV_B synthetic mutations. Server clears these and
uses only DASHSCOPE_API_KEY/GOOGLE_CLOUD_PROJECT/AWS_PROFILE per matrix. Config only owned providers.

Two child tests sequential: component120s, server240s ONLY after componentPASS. Overall parent390s;
each actual scope-close window <=10s within child bound, retain sync start/end markers and actual
Promise settlement (including failure), no Promise.race cancellation claim. Effect pattern:
runPromise(program.pipe(Effect.ensuring(Effect.sync(recordCloseStart)),Effect.scoped)); finally recordCloseEnd.
Parent watcher bounds missing end to10s and signals only its owned child process group. Preserve first
failure separately from cleanup; forced termination cannot be graceful PASS. Record observed listener
closure for server, process exits and root removal for both. No user services/processes touched.

Save each public result/status/raw response before checks; check case immediately before next case.
Safe labels/actual/expected and own operation category only, no production stacks. Raw Bun logs retained
for coordinator/reviewer; tester must not inspect them. Tester's final verdict is message; coordinator
saves own specs JSON. No generic evidence/capture framework; concise existing structures suffice.

## Analyst public ServerProcess/Config clarification v1.1

Imports ServerProcess from @opencode/server/process, Effect from effect,
mkdir/writeFile from node:fs/promises and path from node:path. Controller creates
/tmp/av-server-* root via mkdtemp before child imports/clean env. Paths absolute/owned.

```ts
await mkdir(ownedConfigDir, {recursive:true})
await writeFile(configFile, "{}")
await Effect.runPromise(Effect.gen(function* () {
  const server = yield* ServerProcess.start<never,never>({
    hostname:"127.0.0.1",port:0,password:"AV_PASSWORD",
    database:{path:":memory:"},models:{fetch:false,snapshot:true},
    config:{directory:ownedConfigDir,file:configFile,project:false},
    fs:{filewatcher:false,fff:false},
  })
  const origin = `http://127.0.0.1:${server.address.port}`
  const headers = {Authorization:`Basic ${Buffer.from("opencode:AV_PASSWORD").toString("base64")}`}
  yield* Effect.promise(async () => {
    // For each F3-F6 only: replacement is its full Config object.
    await writeFile(configFile, JSON.stringify(replacement))
    const reload = await fetch(`${origin}/api/location/reload`, {
      method:"POST",headers,signal:AbortSignal.timeout(30000),
    })
    // Retain status/raw body, assert204, then list+3definitionGETs.
  })
}).pipe(Effect.scoped))
```

F0–F2 file stays{}, no reload. F3 replacement {providers:{alibaba:{name:"AV Alibaba"}}};
F4–F6 replacement{}. Actualtest must wrap same scoped pattern in close-start/end
markers/watchdog from original operation instructions. start needs only Scope, no
extraLayer; shutdown iswait, neverteardown. Every HTTP operation completes within
scope. After actual scoped Promise settles verify listener closure; controllerremovesroot.

## Analyst public operational supplement v1.2 — AV01–06

Attempt1 unsuccessful: launcher had Python indentation defect; no namespaces or
Original imports executed. Preserve all own1files/artifacts/hashes before correction;
only attempt2 paths/outputs may be written after reservation2. Matrices unchanged.

Before application/namespace execution use standard ast.parse on own Python launcher
and Bun.Transpiler on explicit ownTS bytes, no imports/evaluation/dependency traversal.
Retain paths/hashes/results. Reuse unchanged positive parse only by matching hash.
First failed gate ends attempt; no correction/rerun in same attempt.

Parent redirects stdout/stderr directly into raw file, no blocking readline or final
pipe drain. Poll child and persisted markers. Enforce actual overall390s, component120s,
server240s and each scope-close10s; any reached bound is failure. Stop/reap only owned
child process group, then remove owned root in per-child finally even on failure.
Record signals/forced termination/process exit/root removal; forced close isn't graceful PASS.

Each child synchronously writes own start/end marker files with timestamps. Start
via inner ensuring before outer scoped closure; end only after actual scoped Promise
settles, including failure. Separate program success/failure from scope settlement;
missing markers never mean zero-time success. Parent watches missing end <=10s;
actual end-start must also <=10s. Cleanup diagnostics never overwrite firstfailure.

Server child after scoped Promise settlement and BEFORE its process exits performs
bounded TCP probe of its own listener. Only ECONNREFUSED proves closed; timeout/other
error means unverified/failure. Parent post-process probe alone isn't scope evidence.
No auth/model/ADC/IAM calls are added by this probe.

Each component phase freshly calls all(), get(av-d), available(); compare exact six IDs,
disabled definition and expected eligible IDs after saving actual. Never copy earlier
read values into later phase observations. Each HTTP response status/raw body saved
before parsing; immediately verify required envelope/Info schema id/name/activation/package,
then target activation/list membership and F3name. Invalid required data must fail at
that phase, not become optional empty data for later cases.

Before each check retain phase/check plus public actual/expected. Unexpected own
operation error retains stage and safe category, no production causes/stacks. Freeze
firstfailure and perform only cleanup afterwards. Component failure forbids server.
Return final actual verdict message; coordinator records specs JSON. Same ownerpaths,
source/runtime boundary and bounded GAP-ACTIVATION acceptance, no whole r02/M0.32.

## Analyst public operation v1.3 — AV01–06 root recheck

Failure2: own preflight predicate rejected valid lo broadcast127.255.255.255. No
Original children executed. Preserve2 and use only attempt3 output paths after reservation3.

Lo-only networking allows ordinary local AND broadcast routes through lo, including
127.0.0.0/8,127.0.0.1,127.255.255.255,::1. Do not require route.type=local or empty routes.
Forbid non-lo interfaces, gateways, default or external routes. Save actual facts
before checks; any invalid predicate has a specific safe prerequisite/category/type.

Narrow corrections only:
- Preserve one shared firstfailure; no accidental local shadowing inside run_case.
- Per-child try/finally must cover whole acquired root lifetime, including dirs/config setup.
- After childexit validate numeric start/end timestamps and actualelapsed0…10000ms,
  even if no polling iteration observed both. Missing markers unverified/failure.
- Bound every subprocess wait, including after SIGKILL, within overall390s operation;
  record unresolved cleanup accurately, never silently PASS.
- Preserve safe stage, category/error type and exact failed prerequisite, no protected causes.
- Make all own comparison helper calls match their public own signatures.
- New paths/metadata attempt3; existing failed1/2 snapshots immutable.

Keep already-correct per-phase fresh get/all/available, mandatoryHTTPschema and inside-child
TCP ECONNREFUSED listener proof. Do not add newcases or rebuildworkingparts. Re-run only
affected ownPythonAST/ownTSparse; unchanged successful parses reusablebyhash. No imports/
execution for parse. Then component/server sequentialasbefore, firstfailureSTOPandcleanup.
Actual source matrices/AV01–06scope/ownership remainunchanged; no Original source changes.

## Analyst public component Layer closure clarification v1.3 — AV05

Component provided Layer owns a scope. Start marker must include program registrations
AND Layer release. Use this exact public ordering:

```ts
try {
  await Effect.runPromise(program.pipe(
    Effect.ensuring(Effect.sync(recordCloseStart)),
    Effect.scoped,
    Effect.provide(layer),
  ))
} finally {
  recordCloseEnd()
}
```

End records actual Promise settlement; observed start→end covers both scope releases.
Do not put ensuring(start) after provide(layer). Missing start (e.g. acquisition never
reached program) is setupfailure, never elapsed0success. No extra outer scoped needed.
Server without additional Layer retains previous ensuring(start),scoped pattern.
This clarifies existing10s/settlement gate; no matrices/source expectations change.

## Analyst public operation v1.4 — AV01–06

Attempt3 remains unsuccessful: component3 PASS; serverF3 firstmismatchauto vsenabled.
Cause of unapplied Config is not proven. Do not claim config.json is unsupported:
public server/Core explicitfile accepts other names by source. Do not alter expectations.

After reservation4 restore the already specified canonical recipe:
configFile=path.join(ownedConfigDir,"opencode.json"). It also provides the real global
directory-discovery route. This test qualifies the canonical Config route only,
not arbitrary explicitfilename behavior. Record exact publicserveroptions/configpath
BEFORE start. Record each full synthetic JSON string/bytes/hash, awaitwrite, then
read own file back and verify exact bytes before reload204 and metadata checks.
All F0–F6 activation/list/name/schema/cleanup expectations remain unchanged.

Reuse successful component3 from owned artifacts/attempt3/run by exact currentcomponent
code hash and decisive public output hashes. Fourphases/29checks and scope29.92ms passed.
Do NOT rerun it: no crossprocess state is shared with separate serverroot. Full AV
acceptance still includes every component requirement. Next actualtarget executes ONLY
server F0–F6 after a fresh lo-only preflight, with previous240s/390s/close10s bounds.
Retain a clear reuse record; no fake executedcomponent record. Source/oracle unchanged.

Preserve failed3 code/output before edits, current paths attempt4. Repeat only affected
ownPythonAST/ownTSparse; positive unchangedcomponent/serverparse reusable byhash.
First newfailedcheck STOP then onlycleanup. Reporting message, coordinator records own
specsJSON. Arbitrary filename behavior and oldF3 cause stay unqualified, not productbug.
