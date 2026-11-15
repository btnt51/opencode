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
