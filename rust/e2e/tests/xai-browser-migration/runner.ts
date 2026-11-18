import type { ServerOptions } from "@opencode/server/options"
import { Credential } from "@opencode/core/credential"
import { Effect, Layer } from "effect"
import { appendFile, mkdir, writeFile } from "node:fs/promises"

const caseName = "XAI_MIGRATION_PERSIST"
const root = process.env.OPENCODE_TEST_ROOT
if (!root) throw new Error("missing coordinator owned-root input")

const caseRoot = `${root}/${caseName}`
const databasePath = `${caseRoot}/migration.db`
const configDir = `${caseRoot}/config`
const configFile = `${configDir}/config.json`
const cwd = `${caseRoot}/cwd`
await Promise.all([
  mkdir(configDir, { recursive: true }),
  mkdir(cwd, { recursive: true }),
])
await writeFile(configFile, "{}\n")

const [{ AbsolutePath }, { Integration }, { Location }, { LocationServiceMap }, { Plugin }, { createEmbeddedRoutes }, { HttpServer }] =
  await Promise.all([
    import("@opencode/schema/schema"),
    import("@opencode/core/integration"),
    import("@opencode/core/location"),
    import("@opencode/core/location-service-map"),
    import("@opencode/core/plugin"),
    import("@opencode/server/routes"),
    import("effect/unstable/http"),
  ])

const options = {
  database: { path: databasePath },
  models: { fetch: false, snapshot: true },
  config: { directory: configDir, file: configFile, project: false },
  fs: { filewatcher: false, fff: false },
} satisfies ServerOptions
const ref = Location.Ref.make({ directory: AbsolutePath.make(cwd) })
type SeedInput = { name: string; input: Parameters<Credential.Interface["create"]>[0] }
const seedInputs: SeedInput[] = [
  { name: "legacyA", input: { integrationID: Integration.ID.make("xai"), label: "A legacy", value: Credential.OAuth.make({ type: "oauth", methodID: Integration.MethodID.make("browser"), access: "LEGACY_A_ACCESS", refresh: "LEGACY_A_REFRESH", expires: 1234567890000, metadata: { marker: "A", nested: { keep: true }, items: ["x", "y"] } }) } },
  { name: "legacyB", input: { integrationID: Integration.ID.make("xai"), label: "B legacy", value: Credential.OAuth.make({ type: "oauth", methodID: Integration.MethodID.make("browser"), access: "LEGACY_B_ACCESS", refresh: "LEGACY_B_REFRESH", expires: 0, metadata: { marker: "B" } }) } },
  { name: "deviceControl", input: { integrationID: Integration.ID.make("xai"), label: "Device control", value: Credential.OAuth.make({ type: "oauth", methodID: Integration.MethodID.make("device"), access: "DEVICE_ACCESS", refresh: "DEVICE_REFRESH", expires: 4102444800000, metadata: { marker: "DEVICE" } }) } },
  { name: "keyControl", input: { integrationID: Integration.ID.make("xai"), label: "Key control", value: Credential.Key.make({ type: "key", key: "MIG_KEY", configuration: { account: "OWNED_ACCOUNT" }, metadata: { marker: "KEY" } }) } },
  { name: "otherControl", input: { integrationID: Integration.ID.make("owned-control"), label: "Other control", value: Credential.OAuth.make({ type: "oauth", methodID: Integration.MethodID.make("browser"), access: "OTHER_ACCESS", refresh: "OTHER_REFRESH", expires: 2222222222222, metadata: { marker: "OTHER" } }) } },
]

type ErrorRecord = { stage: string; name: string; message: string; code: string | null }
const cleanupErrors: ErrorRecord[] = []
const marker = (phase: "migration" | "readback", event: string) =>
  appendFile(`${caseRoot}/${phase}.lifecycle.jsonl`, `${JSON.stringify({ event, at: new Date().toISOString(), pid: process.pid })}\n`)
const startMarker = (phase: "migration" | "readback"): Effect.Effect<void> =>
  Effect.gen(function* () {
    const written = yield* Effect.tryPromise({
      try: () => marker(phase, "before-app-disposal"),
      catch: () => ({ stage: `${phase}-scope-start`, name: "Error", message: "Scope marker write failed", code: null }),
    }).pipe(Effect.result)
    if (written._tag === "Failure") cleanupErrors.push(written.failure)
  })
const endMarker = async (phase: "migration" | "readback") => {
  const written = await Effect.runPromise(Effect.tryPromise({
    try: () => marker(phase, "after-app-disposal"),
    catch: () => ({ stage: `${phase}-scope-end`, name: "Error", message: "Scope marker write failed", code: null }),
  }).pipe(Effect.result))
  if (written._tag === "Failure") cleanupErrors.push(written.failure)
}
const freshApplication = () => Layer.fresh(createEmbeddedRoutes(options).pipe(Layer.provide(HttpServer.layerServices)))
const xaiID = Integration.ID.make("xai")
const seeds: { name: string; record: Credential.Info }[] = []
let beforeActivation: Credential.Info[] = []
let afterActivation: Credential.Info[] = []
let afterReopen: Credential.Info[] = []
let beforeOrder: string[] = []
let afterOrder: string[] = []
let reopenedOrder: string[] = []
type ActiveCredential = { type: "credential"; id: Credential.ID; label: string; method: "key" | "oauth" }
const observation: { activeAfterActivation: ActiveCredential | null } = { activeAfterActivation: null }
let oauthMethodIDs: string[] = []
let operationError: ErrorRecord | null = null
let readbackExit: "Success" | "Failure" | null = null
const locationProgram = Effect.gen(function* () {
  yield* Plugin.awaitActivation
  const credentials = yield* Credential.Service
  const integration = yield* Integration.Service
  afterActivation = yield* credentials.all()
  afterOrder = (yield* credentials.list(xaiID)).map((row) => row.id)
  const active = yield* integration.connection.active(xaiID)
  if (active?.type === "credential") observation.activeAfterActivation = { type: "credential", id: active.id, label: active.label, method: active.method }
  const info = yield* integration.get(xaiID)
  oauthMethodIDs = info?.methods.flatMap((method) => method.type === "oauth" ? [method.id] : []) ?? []
}).pipe(Effect.ensuring(startMarker("migration")))
const graphA: Effect.Effect<void, unknown> = Effect.gen(function* () {
  const credentials = yield* Credential.Service
  for (const seed of seedInputs satisfies readonly SeedInput[]) seeds.push({ name: seed.name, record: yield* credentials.create(seed.input) })
  beforeActivation = yield* credentials.all()
  beforeOrder = (yield* credentials.list(xaiID)).map((row) => row.id)
  const locations = yield* LocationServiceMap.Service
  yield* locationProgram.pipe(Effect.provide(locations.get(ref)))
}).pipe(Effect.provide(freshApplication()), Effect.scoped)
const databaseFile = {
  path: databasePath,
  before: { observedAt: new Date().toISOString(), exists: await Bun.file(databasePath).exists() },
  afterMigration: null as { observedAt: string; exists: boolean } | null,
  afterReadback: null as { observedAt: string; exists: boolean } | null,
}
const graphAStartedAt = new Date().toISOString()
const exitA = await Effect.runPromise(Effect.exit(graphA))
const graphACompletedAt = new Date().toISOString()
databaseFile.afterMigration = { observedAt: new Date().toISOString(), exists: await Bun.file(databasePath).exists() }
await endMarker("migration")
let graphBStartedAt: string | null = null
let graphBCompletedAt: string | null = null
if (exitA._tag === "Success") {
  const globalReadback = Effect.gen(function* () {
    const credentials = yield* Credential.Service
    afterReopen = yield* credentials.all()
    reopenedOrder = (yield* credentials.list(xaiID)).map((row) => row.id)
  }).pipe(Effect.ensuring(startMarker("readback")))
  const graphB: Effect.Effect<void, unknown> = globalReadback.pipe(Effect.provide(freshApplication()), Effect.scoped)
  graphBStartedAt = new Date().toISOString()
  const exitB = await Effect.runPromise(Effect.exit(graphB))
  graphBCompletedAt = new Date().toISOString()
  databaseFile.afterReadback = { observedAt: new Date().toISOString(), exists: await Bun.file(databasePath).exists() }
  readbackExit = exitB._tag
  await endMarker("readback")
  if (exitB._tag === "Failure") operationError = { stage: "readback", name: "Error", message: "Application graph failed", code: null }
} else operationError = { stage: "migration", name: "Error", message: "Application graph failed", code: null }

const record = {
  schemaVersion: 1, kind: "XAI_BROWSER_MIGRATION", case: caseName, pid: process.pid, databasePath,
  seeds, snapshots: { beforeActivation, afterActivation, afterReopen }, databaseFile,
  xaiOrder: { before: beforeOrder, after: afterOrder, reopened: reopenedOrder },
  activeAfterActivation: observation.activeAfterActivation, oauthMethodIDs,
  graphs: [
    { name: "migration", startedAt: graphAStartedAt, completedAt: graphACompletedAt, exit: exitA._tag },
    ...(graphBStartedAt && graphBCompletedAt && readbackExit ? [{ name: "readback", startedAt: graphBStartedAt, completedAt: graphBCompletedAt, exit: readbackExit }] : []),
  ],
  operationError, cleanupError: cleanupErrors[0] ?? null, cleanupErrors, completedAt: new Date().toISOString(),
}
await writeFile(`${caseRoot}/result.json`, JSON.stringify(record, null, 2))

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`
  if (typeof value !== "object" || value === null) return JSON.stringify(value)
  return `{${Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`).join(",")}}`
}
const failures: string[] = []
if (seeds.length !== 5 || new Set(seeds.map((seed) => seed.record.id)).size !== 5) failures.push("seed cardinality or IDs")
if (databaseFile.before.exists || !databaseFile.afterMigration?.exists || !databaseFile.afterReadback?.exists) failures.push("database file persistence")
if (beforeActivation.length !== 5 || afterActivation.length !== 5 || afterReopen.length !== 5) failures.push("credential cardinality")
if (canonical(beforeOrder) !== canonical(afterOrder) || canonical(beforeOrder) !== canonical(reopenedOrder)) failures.push("XAI credential order")
const activeAfterActivation = observation.activeAfterActivation
if (activeAfterActivation === null || activeAfterActivation.id !== seeds.find((seed) => seed.name === "keyControl")?.record.id || activeAfterActivation.method !== "key") failures.push("active key credential")
if (canonical(oauthMethodIDs) !== canonical(["device"])) failures.push("XAI OAuth method IDs")
const byID = (rows: typeof beforeActivation) => new Map(rows.map((row) => [row.id, row]))
const beforeByID = byID(beforeActivation)
const afterByID = byID(afterActivation)
const reopenedByID = byID(afterReopen)
if (canonical([...beforeByID.keys()].sort()) !== canonical([...afterByID.keys()].sort()) || canonical([...beforeByID.keys()].sort()) !== canonical([...reopenedByID.keys()].sort())) failures.push("credential ID set")
for (const id of beforeByID.keys()) {
  const before = beforeByID.get(id)
  const after = afterByID.get(id)
  const reopened = reopenedByID.get(id)
  if (!before || !after || !reopened) { failures.push(`missing credential ${id}`); continue }
  const migrated = id === seeds[0]?.record.id || id === seeds[1]?.record.id
  const expected = migrated ? { ...before, value: { ...before.value, methodID: Integration.MethodID.make("device") } } : before
  if (canonical(after) !== canonical(expected)) failures.push(`activation record mismatch ${id}`)
  if (canonical(reopened) !== canonical(after)) failures.push(`readback record mismatch ${id}`)
}
if (exitA._tag !== "Success" || readbackExit !== "Success" || operationError || cleanupErrors.length) failures.push("graph or cleanup failure")
if (failures.length) throw new Error(`public acceptance failures: ${failures.join("; ")}`)
