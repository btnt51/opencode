# Public operational supplement v1b — XM01–06 unchanged

This completes public service/Layer wiring. Parent both modes accept --evidence
<absolute-directory>. Run parent receives coordinator-created XM_OWNED_ROOT and
pre-isolation absolute XM_OVERALL_DEADLINE; passes owned_root unchanged to run_case.
Driver child env unchanged: child reads OPENCODE_TEST_ROOT, writes under
<root>/XAI_MIGRATION_PERSIST/. Parent enforcesmonotonic deadlines, childUTCmarkers.
Never compare JSperformance.now() to parentPython absolute monotonic deadline.

Use the five exact seed inputs from v1; no directplugininvocation/rawDB. Publicbinding
imports fromv1 plus appendFile from node:fs/promises. Following typed skeleton may be
adapted to ownedrunner afterownedsetup. No source inspection needed.

```ts
type SeedInput = {
  name: string
  input: Parameters<Credential.Interface["create"]>[0]
}
type ErrorRecord = {stage: string; name: string; message: string; code: string | null}

async function observeMigration(options: ServerOptions, ownedCwd: string,
  caseRoot: string, seedInputs: readonly SeedInput[]) {
  const ref = Location.Ref.make({directory: AbsolutePath.make(ownedCwd)})
  const seeds: {name: string; record: Credential.Info}[] = []
  let beforeActivation: Credential.Info[] = []
  let afterActivation: Credential.Info[] = []
  let afterReopen: Credential.Info[] = []
  let beforeOrder: string[] = []
  let afterOrder: string[] = []
  let reopenedOrder: string[] = []
  let activeAfterActivation: {type:"credential"; id:Credential.ID; label:string;
    method:"key"|"oauth"} | null = null
  let oauthMethodIDs: string[] = []
  let operationError: ErrorRecord | null = null
  const cleanupErrors: ErrorRecord[] = []
  const xaiID = Integration.ID.make("xai")
  const marker = (phase:"migration"|"readback", event:string) => appendFile(
    `${caseRoot}/${phase}.lifecycle.jsonl`,
    `${JSON.stringify({event, at:new Date().toISOString(), pid:process.pid})}\n`,
  )
  const startMarker = (phase:"migration"|"readback"): Effect.Effect<void> =>
    Effect.gen(function* () {
      const written = yield* Effect.tryPromise({
        try:()=>marker(phase,"before-app-disposal"),
        catch:()=>({stage:`${phase}-scope-start`, name:"Error",
          message:"Scope marker write failed", code:null}),
      }).pipe(Effect.result)
      if (written._tag === "Failure") cleanupErrors.push(written.failure)
    })
  const endMarker = async (phase:"migration"|"readback") => {
    const written = await Effect.runPromise(Effect.tryPromise({
      try:()=>marker(phase,"after-app-disposal"),
      catch:()=>({stage:`${phase}-scope-end`, name:"Error",
        message:"Scope marker write failed", code:null}),
    }).pipe(Effect.result))
    if (written._tag === "Failure") cleanupErrors.push(written.failure)
  }
  const freshApplication = () => Layer.fresh(createEmbeddedRoutes(options).pipe(
    Layer.provide(HttpServer.layerServices),
  ))
  const locationProgram = Effect.gen(function* () {
    yield* Plugin.awaitActivation
    const credentials = yield* Credential.Service
    const integration = yield* Integration.Service
    afterActivation = yield* credentials.all()
    afterOrder = (yield* credentials.list(xaiID)).map(row=>row.id)
    const active = yield* integration.connection.active(xaiID)
    if (active?.type === "credential") activeAfterActivation = {
      type:"credential", id:active.id, label:active.label, method:active.method,
    }
    const info = yield* integration.get(xaiID)
    oauthMethodIDs = info?.methods.flatMap(method=>
      method.type === "oauth" ? [method.id] : [],
    ) ?? []
  }).pipe(Effect.ensuring(startMarker("migration")))
  const graphA: Effect.Effect<void, unknown> = Effect.gen(function* () {
    const credentials = yield* Credential.Service
    for (const seed of seedInputs) {
      const record = yield* credentials.create(seed.input)
      seeds.push({name:seed.name, record})
    }
    beforeActivation = yield* credentials.all()
    beforeOrder = (yield* credentials.list(xaiID)).map(row=>row.id)
    const locations = yield* LocationServiceMap.Service
    yield* locationProgram.pipe(Effect.provide(locations.get(ref)))
  }).pipe(Effect.provide(freshApplication()), Effect.scoped)
  const exitA = await Effect.runPromise(Effect.exit(graphA))
  await endMarker("migration")
  let readbackExit: "Success"|"Failure"|null = null
  if (exitA._tag === "Success") {
    const globalReadback = Effect.gen(function* () {
      const credentials = yield* Credential.Service
      afterReopen = yield* credentials.all()
      reopenedOrder = (yield* credentials.list(xaiID)).map(row=>row.id)
    }).pipe(Effect.ensuring(startMarker("readback")))
    const graphB: Effect.Effect<void, unknown> = globalReadback.pipe(
      Effect.provide(freshApplication()), Effect.scoped,
    )
    const exitB = await Effect.runPromise(Effect.exit(graphB))
    readbackExit = exitB._tag
    await endMarker("readback")
    if (exitB._tag === "Failure") operationError = {stage:"readback", name:"Error",
      message:"Application graph failed", code:null}
  } else operationError = {stage:"migration", name:"Error",
    message:"Application graph failed", code:null}
  return {seeds, snapshots:{beforeActivation,afterActivation,afterReopen},
    xaiOrder:{before:beforeOrder,after:afterOrder,reopened:reopenedOrder},
    activeAfterActivation,oauthMethodIDs,
    graphOutcomes:{migration:exitA._tag,readback:readbackExit},operationError,cleanupErrors}
}
```

Surroundingrunner records graph start/completiontimestamps and finalschema, persists
observations BEFOREassertions, retains setup/finalsave errors. Never serializeExitcause.
GraphA startmarker precedes Location/applicationdisposal, GraphB precedesglobalappdisposal;
endmarkers follow actualscopedsettlement. FailedA never fabricates successfulreadback.
Scopewatchers/rootcleanup/deadlines remainmandatory. Heavyimports afterownedsetup.
