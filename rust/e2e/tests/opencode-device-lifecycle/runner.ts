import { connect } from "node:net"
import { join } from "node:path"
import { appendFile, mkdir } from "node:fs/promises"
import { serve, write } from "bun"
import type { ServerOptions } from "@opencode/server/options"
import type { Effect } from "effect"

type CaseID = "OC01" | "OC02" | "OC03" | "OC04" | "OC05" | "OC06"
type ErrorRecord = { stage: string; name: string; message: string; code: string | null }
type WireRecord = {
  sequence: number
  receivedAt: string
  method: string
  url: string
  headers: [string, string][]
  bodyText: string
  response: { status: number; headers: [string, string][]; bodyText: string; completedAt: string }
}

const cases: CaseID[] = ["OC01", "OC02", "OC03", "OC04", "OC05", "OC06"]
const required = (value: string | undefined, name: string) => {
  if (!value) throw new Error(`missing ${name}`)
  return value
}

const main = async () => {
  const caseID = cases.find((item) => item === process.argv[2])
  if (!caseID) throw new Error("expected OC01 through OC06")
  const root = required(process.env.OPENCODE_TEST_ROOT, "owned root")
  const caseRoot = join(root, caseID)
  const cwd = join(caseRoot, "cwd")
  const configDir = join(caseRoot, "config")
  const configFile = join(configDir, "config.json")
  await Promise.all([caseRoot, ...["cwd", "home", "config", "data", "cache", "state", "tmp", "bin", "logs", "repos"].map((name) => join(caseRoot, name))].map((directory) => mkdir(directory, { recursive: true })))
  await write(configFile, "{}\n")
  process.chdir(cwd)
  const lifecycle = async (event: string) => appendFile(join(caseRoot, "lifecycle.jsonl"), `${JSON.stringify({ event, at: new Date().toISOString(), pid: process.pid })}\n`)
  const { Effect } = await import("effect")
  const { Layer } = await import("effect")
  const { HttpServer } = await import("effect/unstable/http")
  const { AbsolutePath } = await import("@opencode/schema/schema")
  const { createEmbeddedRoutes } = await import("@opencode/server/routes")
  const { Credential } = await import("@opencode/core/credential")
  const { Integration } = await import("@opencode/core/integration")
  const { Location } = await import("@opencode/core/location")
  const { LocationServiceMap } = await import("@opencode/core/location-service-map")
  const { Plugin } = await import("@opencode/core/plugin")

  const wire: WireRecord[] = []
  let deviceGrantCount = 0
  const statuses: { observedAt: string; status: unknown }[] = []
  const errors: ErrorRecord[] = []
  const result = {
    schemaVersion: 1,
    kind: "OPENCODE_DEVICE",
    case: caseID,
    pid: process.pid,
    statuses,
    wire,
    credentials: { afterLogin: [] as unknown[], afterExpiry: [] as unknown[], afterResolve: [] as unknown[] },
    active: null as unknown,
    resolution: { valid: null as unknown, afterExpiry: null as unknown },
    phaseBounds: { login: null as { startedAtEpochMs: number; completedAtEpochMs: number } | null, refresh: null as { startedAtEpochMs: number; completedAtEpochMs: number } | null },
    attempt: null as unknown,
    attemptCleanup: { attemptID: null as string | null, startedAt: null as string | null, completedAt: null as string | null, result: null as unknown },
    receiver: { port: 0, stopStartedAt: null as string | null, stoppedAt: null as string | null, refusal: { startedAt: null as string | null, observedAt: null as string | null, code: null as string | null } },
    operationError: null as ErrorRecord | null,
    cleanupError: null as ErrorRecord | null,
    cleanupErrors: errors,
    completedAt: "",
  }
  let receiver: ReturnType<typeof serve> | undefined
  let cancel: (() => Effect.Effect<void>) | undefined
  let applicationSettled = false
  let endMarkerWritten = false

  const respond = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } })
  const handler = async (request: Request) => {
    const receivedAt = new Date().toISOString()
    const url = new URL(request.url)
    const bodyText = request.method === "POST" ? await request.text() : ""
    const decoded: unknown = bodyText ? JSON.parse(bodyText) : {}
    const grantType = typeof decoded === "object" && decoded !== null && "grant_type" in decoded ? decoded.grant_type : undefined
    let response: Response
    if (request.method === "POST" && url.pathname === "/auth/device/code") {
      response = caseID === "OC02" ? respond(500, { error: "owned-device-failure" }) : respond(200, {
        device_code: "OC_DEVICE",
        user_code: "OC_USER",
        verification_uri_complete: caseID === "OC06" ? "javascript:owned" : `${url.origin}/verify?user_code=OC_USER`,
        expires_in: 60,
        interval: 0,
      })
    } else if (request.method === "POST" && url.pathname === "/auth/device/token" && grantType === "urn:ietf:params:oauth:grant-type:device_code") {
      deviceGrantCount += 1
      if (caseID === "OC01" && deviceGrantCount === 1) response = respond(200, { error: "authorization_pending" })
      else if (caseID === "OC03") response = respond(200, { error: "access_denied" })
      else if (caseID === "OC04") response = respond(200, { access_token: "OC_ACCESS_1", refresh_token: "OC_REFRESH_1", expires_in: 3600, org_id: "org-missing" })
      else response = respond(200, { access_token: "OC_ACCESS_1", refresh_token: "OC_REFRESH_1", expires_in: 3600 })
    } else if (request.method === "POST" && url.pathname === "/auth/device/token" && grantType === "refresh_token") {
      response = caseID === "OC05" ? respond(500, { error: "owned-refresh-failure" }) : respond(200, { access_token: "OC_ACCESS_2", refresh_token: "OC_REFRESH_2", expires_in: 3600, org_id: "org-r" })
    } else if (request.method === "GET" && url.pathname === "/api/user") {
      response = respond(200, { id: "user-owned", email: "owned@example.invalid" })
    } else if (request.method === "GET" && url.pathname === "/api/orgs") {
      response = respond(200, [{ id: "org-z", name: "Zulu" }, { id: "org-a", name: "Alpha" }])
    } else if (request.method === "GET" && url.pathname === "/api/v2/config") {
      response = respond(200, { providers: {} })
    } else response = respond(404, { error: "unexpected-owned-route" })
    const responseBody = await response.clone().text()
    const record = { sequence: wire.length + 1, receivedAt, method: request.method, url: request.url, headers: [...request.headers.entries()], bodyText, response: { status: response.status, headers: [...response.headers.entries()], bodyText: responseBody, completedAt: new Date().toISOString() } }
    wire.push(record)
    await appendFile(join(caseRoot, "wire.jsonl"), `${JSON.stringify(record)}\n`)
    return response
  }

  try {
    receiver = serve({ hostname: "127.0.0.1", port: 0, fetch: handler })
    const port = receiver.port
    if (typeof port !== "number" || !Number.isInteger(port) || port < 1 || port > 65535) throw new Error("Invalid owned receiver port")
    result.receiver.port = port
    const origin = `http://127.0.0.1:${port}`
    const options = {
      database: { path: ":memory:" },
      models: { fetch: false, snapshot: true },
      config: { directory: configDir, file: configFile, project: false },
      fs: { filewatcher: false, fff: false },
    } satisfies ServerOptions
    const application = createEmbeddedRoutes(options).pipe(Layer.provide(HttpServer.layerServices))
    const ref = Location.Ref.make({ directory: AbsolutePath.make(cwd) })

    const inLocation = Effect.gen(function* () {
      yield* Plugin.awaitActivation
      const integration = yield* Integration.Service
      const credentials = yield* Credential.Service
      const integrationID = Integration.ID.make("opencode")
      const methodID = Integration.MethodID.make("device")
      const loginStart = Date.now()
      const connected = yield* integration.oauth.connect({ integrationID, methodID, answer: { server: origin }, label: "OC owned" }).pipe(Effect.result)
      if (connected._tag === "Failure") {
        result.attempt = { _tag: "Failure", error: { _tag: connected.failure._tag, message: connected.failure.message } }
        result.credentials.afterLogin = yield* credentials.list(integrationID)
        const active = yield* integration.connection.active(integrationID)
        result.active = projectActive(active)
        return
      }
      const attempt = connected.success
      result.attempt = { _tag: "Success", value: attempt }
      result.attemptCleanup.attemptID = attempt.attemptID
      cancel = () => integration.oauth.cancel({ integrationID, attemptID: attempt.attemptID })
      const deadline = Date.now() + 10_000
      let state: { status: string } | undefined
      while (Date.now() < deadline) {
        const polled = yield* integration.oauth.status({ integrationID, attemptID: attempt.attemptID }).pipe(Effect.result)
        if (polled._tag === "Failure") {
          result.operationError = errorRecord("status", polled.failure)
          result.credentials.afterLogin = yield* credentials.list(integrationID)
          result.active = projectActive(yield* integration.connection.active(integrationID))
          return
        }
        state = polled.success
        statuses.push({ observedAt: new Date().toISOString(), status: state })
        if (state.status !== "pending") break
        yield* Effect.sleep("25 millis")
      }
      if (!state || state.status === "pending") throw new Error("device authorization did not reach a terminal status within 10 seconds")
      if (state.status !== "complete") {
        result.credentials.afterLogin = yield* credentials.list(integrationID)
        result.active = projectActive(yield* integration.connection.active(integrationID))
        return
      }
      const configDeadline = Date.now() + 10_000
      while (!wire.some((entry) => new URL(entry.url).pathname === "/api/v2/config") && Date.now() < configDeadline) yield* Effect.sleep("25 millis")
      if (!wire.some((entry) => new URL(entry.url).pathname === "/api/v2/config")) throw new Error("configuration response did not complete within 10 seconds")
      const info = yield* credentials.list(integrationID)
      result.credentials.afterLogin = info
      result.active = projectActive(yield* integration.connection.active(integrationID))
      result.phaseBounds.login = { startedAtEpochMs: loginStart, completedAtEpochMs: Date.now() }
      const saved = info[0]
      if (!saved || saved.value.type !== "oauth") throw new Error("successful device authorization did not save an OAuth credential")
      const connection = { type: "credential" as const, id: saved.id, label: saved.label, method: "oauth" as const }
      const valid = yield* integration.connection.resolve(connection)
      result.resolution.valid = { _tag: "Success", value: valid ?? null }
      result.credentials.afterResolve = yield* credentials.list(integrationID)
      if (caseID !== "OC01" && caseID !== "OC05") return
      const expired = Credential.OAuth.make({ ...saved.value, expires: 0 })
      yield* credentials.update(saved.id, { value: expired })
      result.credentials.afterExpiry = yield* credentials.list(integrationID)
      const refreshStart = Date.now()
      result.phaseBounds.refresh = { startedAtEpochMs: refreshStart, completedAtEpochMs: refreshStart }
      const refreshed = yield* integration.connection.resolve(connection).pipe(Effect.result)
      result.resolution.afterExpiry = refreshed._tag === "Success" ? { _tag: "Success", value: refreshed.success ?? null } : { _tag: "Failure", error: { _tag: refreshed.failure._tag, message: refreshed.failure.message } }
      result.credentials.afterResolve = yield* credentials.list(integrationID)
      result.phaseBounds.refresh.completedAtEpochMs = Date.now()
      result.active = projectActive(yield* integration.connection.active(integrationID))
    }).pipe(Effect.ensuring(Effect.gen(function* () {
      if (cancel) {
        result.attemptCleanup.startedAt = new Date().toISOString()
        const cancelled = yield* Effect.exit(cancel())
        result.attemptCleanup.completedAt = new Date().toISOString()
        result.attemptCleanup.result = cancelled._tag === "Success" ? { _tag: "Success" } : { _tag: "Failure", error: { stage: "attempt-cancel", name: "Error", message: "attempt cancellation failed", code: null } }
        if (cancelled._tag === "Failure") recordCleanup({ stage: "attempt-cancel", name: "Error", message: "attempt cancellation failed", code: null })
      }
      const marker = yield* Effect.tryPromise({ try: () => lifecycle("before-app-disposal"), catch: (error) => errorRecord("scope-start-marker", error) }).pipe(Effect.result)
      if (marker._tag === "Failure") recordCleanup(marker.failure)
    })))
    const graph = Effect.gen(function* () {
      const locations = yield* LocationServiceMap.Service
      return yield* inLocation.pipe(Effect.provide(locations.get(ref)))
    }).pipe(Effect.provide(application), Effect.scoped, Effect.ensuring(Effect.sync(() => { applicationSettled = true })))

    const outcome = await Effect.runPromise(Effect.exit(graph))
    await lifecycle("after-app-disposal")
    endMarkerWritten = true
    if (outcome._tag === "Failure" && !result.operationError) result.operationError = { stage: "application", name: "Error", message: "application execution failed", code: null }
  } catch (error) {
    if (!result.operationError) result.operationError = errorRecord("runner", error)
  } finally {
    if (!applicationSettled) recordCleanup({ stage: "scope-settlement", name: "Error", message: "application scope did not settle", code: null })
    if (applicationSettled && !endMarkerWritten) {
      try {
        await lifecycle("after-app-disposal")
      } catch (error) {
        recordCleanup(errorRecord("scope-end-marker", error))
      }
    }
    result.receiver.stopStartedAt = new Date().toISOString()
    try {
      if (receiver) await receiver.stop(true)
    } catch (error) {
      recordCleanup(errorRecord("receiver-stop", error))
    } finally {
      result.receiver.stoppedAt = new Date().toISOString()
    }
    if (receiver) {
      result.receiver.refusal.startedAt = new Date().toISOString()
      try {
        result.receiver.refusal.code = await refusal(result.receiver.port)
      } catch (error) {
        result.receiver.refusal.code = "ERROR"
        recordCleanup(errorRecord("receiver-refusal", error))
      }
      result.receiver.refusal.observedAt = new Date().toISOString()
    }
    result.completedAt = new Date().toISOString()
    await write(join(caseRoot, "result.json"), JSON.stringify(result, null, 2))
  }

  function recordCleanup(error: ErrorRecord) {
    result.cleanupError ??= error
    errors.push(error)
  }
}

function errorRecord(stage: string, error: unknown): ErrorRecord {
  if (error instanceof Error) return { stage, name: error.name, message: error.message, code: "code" in error && typeof error.code === "string" ? error.code : null }
  if (typeof error === "object" && error !== null && "_tag" in error && typeof error._tag === "string" && "message" in error && typeof error.message === "string") return { stage, name: error._tag, message: error.message, code: null }
  return { stage, name: "Error", message: "operation failed", code: null }
}

function projectActive(active: unknown) {
  if (typeof active !== "object" || active === null || !("type" in active) || active.type !== "credential" || !("id" in active) || !("label" in active) || !("method" in active)) return null
  return { type: "credential", id: active.id, label: active.label, method: active.method }
}

function refusal(port: number) {
  return new Promise<string>((resolve) => {
    const socket = connect({ host: "127.0.0.1", port })
    const timer = setTimeout(() => { socket.destroy(); resolve("TIMEOUT") }, 3000)
    socket.once("error", (error) => { clearTimeout(timer); resolve("code" in error && typeof error.code === "string" ? error.code : "UNKNOWN") })
    socket.once("connect", () => { clearTimeout(timer); socket.destroy(); resolve("CONNECTED") })
  })
}

await main()
