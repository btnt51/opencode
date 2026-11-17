import type { ServerOptions } from "@opencode/server/options"
import { appendFile, mkdir } from "node:fs/promises"
import { get } from "node:http"
import { connect, isIP } from "node:net"
import { join } from "node:path"
import { pathToFileURL } from "node:url"

const names = [
  "COHERE", "FACTORY_OK", "FACTORY_NO_EXPORT", "FACTORY_NONCALLABLE", "FACTORY_MISSING_MODULE",
  "FACTORY_THROWS", "DISPATCH_UNSUPPORTED", "AUTH_DIGITALOCEAN", "AUTH_GITLAB", "AUTH_OPENAI",
  "AUTH_POE", "AUTH_SNOWFLAKE",
]
const testCase = Bun.argv[2]
if (typeof testCase !== "string" || !names.includes(testCase)) throw new Error("Unknown public case")

const root = process.env.OPENCODE_TEST_ROOT
if (!root || !root.startsWith("/tmp/")) throw new Error("Owned test root is required")
const own = join(root, testCase)
const cwd = join(own, "cwd")
const configDir = join(own, "config")
const dataDir = join(own, "data")
const countersPath = join(own, "factory-counters.json")
const lifecyclePath = join(own, "lifecycle.jsonl")
const resultPath = join(own, "result.json")
const resources: Resource[] = []
let outcome: Record<string, unknown> | null = null
let operationError: ErrorRecord | null = null
let cleanupError: ErrorRecord | null = null
const cleanupErrors: ErrorRecord[] = []

type ErrorRecord = { stage: string; name: string; message: string; code: string | null }
type Endpoint = { address: string; family: 4 | 6; port: number }
type Resource = {
  name: "oauth-callback"; port: number | null; redirectURI: string | null
  probe404: { startedAt: string; observedAt: string; status: 404; endpoint: Endpoint } | null
  cancelStartedAt: string | null; cancelledAt: string | null
  refusal: { startedAt: string; observedAt: string; endpoint: Endpoint; code: string | null; error: ErrorRecord | null } | null
}

function record(error: unknown, stage: string): ErrorRecord {
  const value = error instanceof Error ? error : new Error("Operation failed")
  const code = typeof error === "object" && error !== null && "code" in error && typeof error.code === "string" ? error.code : null
  return { stage, name: value.name, message: value.message, code }
}

function timestamp() {
  return new Date().toISOString()
}

function callbackEndpoint(address: string | undefined, socketFamily: string | undefined, port: number | undefined, expectedPort: number): Endpoint {
  const family = address ? isIP(address) : 0
  if (!address || (family !== 4 && family !== 6) || port !== expectedPort) throw new Error("Callback response socket endpoint is invalid")
  if ((family === 4 && (!address.startsWith("127.") || socketFamily !== "IPv4")) || (family === 6 && (address !== "::1" || socketFamily !== "IPv6"))) throw new Error("Callback response socket is outside numeric loopback")
  return { address, family, port }
}

async function append(event: string) {
  await appendFile(lifecyclePath, `${JSON.stringify({ event, at: timestamp(), pid: process.pid })}\n`)
}

function oauthSpec(name: string): { integrationID: string; methodID: string; answer: Record<string, string> } {
  switch (name) {
    case "AUTH_DIGITALOCEAN": return { integrationID: "digitalocean", methodID: "browser", answer: {} }
    case "AUTH_GITLAB": return { integrationID: "gitlab", methodID: "pkce", answer: { instanceUrl: "https://gitlab.com" } }
    case "AUTH_OPENAI": return { integrationID: "openai", methodID: "chatgpt-browser", answer: {} }
    case "AUTH_POE": return { integrationID: "poe", methodID: "browser", answer: {} }
    case "AUTH_SNOWFLAKE": return { integrationID: "snowflake-cortex", methodID: "browser", answer: { account: "owned-account" } }
  }
  throw new Error("Unknown authorization case")
}

async function main() {
  await Promise.all([cwd, join(own, "home"), configDir, dataDir, join(own, "cache"), join(own, "state"), join(own, "tmp"), join(own, "bin"), join(own, "log"), join(own, "repos")].map((dir) => mkdir(dir, { recursive: true })))
  await Bun.write(join(configDir, "opencode.json"), "{}")
  if (testCase.startsWith("FACTORY_") || testCase === "DISPATCH_UNSUPPORTED") {
    await Bun.write(countersPath, JSON.stringify({ schemaVersion: 1, moduleEvaluations: 0, factoryCalls: 0, languageCalls: 0, modelCalls: 0, receivedOptions: [], modelIDs: [] }))
    const fixture = testCase === "FACTORY_NO_EXPORT" ? "no-export-counted.mjs" : testCase === "FACTORY_NONCALLABLE" ? "noncallable-counted.mjs" : testCase === "FACTORY_THROWS" ? "throws.mjs" : "provider.mjs"
    await Bun.write(join(own, "provider.mjs"), await Bun.file(join(import.meta.dir, "fixtures", fixture)).text())
  }

  const [routes, aisdkModule, integrationModule, locationModule, locationServices, modelModule, pluginModule, providerModule, schemaModule, effectModule, httpModule] = await Promise.all([
    import("@opencode/server/routes"),
    import("@opencode/core/aisdk"),
    import("@opencode/core/integration"),
    import("@opencode/core/location"),
    import("@opencode/core/location-service-map"),
    import("@opencode/core/model"),
    import("@opencode/core/plugin"),
    import("@opencode/core/provider"),
    import("@opencode/schema/schema"),
    import("effect"),
    import("effect/unstable/http"),
  ])
  const { createEmbeddedRoutes } = routes
  const { AISDK } = aisdkModule
  const { Integration } = integrationModule
  const { Location } = locationModule
  const { LocationServiceMap } = locationServices
  const { Model } = modelModule
  const { Plugin } = pluginModule
  const { Provider } = providerModule
  const { AbsolutePath } = schemaModule
  const { Effect, Layer } = effectModule
  const { HttpServer } = httpModule

  const options = {
    database: { path: ":memory:" },
    models: { fetch: false, snapshot: true },
    config: { directory: configDir, file: join(configDir, "opencode.json"), project: false },
    fs: { filewatcher: false, fff: false },
  } satisfies ServerOptions
  const application = createEmbeddedRoutes(options).pipe(Layer.provide(HttpServer.layerServices))
  const ref = Location.Ref.make({ directory: AbsolutePath.make(cwd) })
  const inLocation = Effect.gen(function* () {
    yield* Plugin.awaitActivation
    if (testCase.startsWith("AUTH_")) {
      const integration = yield* Integration.Service
      const auth = oauthSpec(testCase)
      let activeResource: Resource | null = null
      const acquired = yield* Effect.exit(Effect.acquireUseRelease(
        integration.oauth.connect({ integrationID: Integration.ID.make(auth.integrationID), methodID: Integration.MethodID.make(auth.methodID), answer: auth.answer }),
        (attempt) => Effect.gen(function* () {
          const attemptID = attempt.attemptID
          const resource: Resource = { name: "oauth-callback", port: null, redirectURI: null, probe404: null, cancelStartedAt: null, cancelledAt: null, refusal: null }
          activeResource = resource
          resources.push(resource)
          const probe = yield* Effect.tryPromise({
            try: async () => {
              const parsedURL = new URL(attempt.url)
              const redirectURI = parsedURL.searchParams.get("redirect_uri")
              if (!redirectURI) throw new Error("Authorization redirect URI is missing")
              const redirect = new URL(redirectURI)
              const port = Number(redirect.port)
              if (!Number.isInteger(port) || port <= 0 || port > 65535 || !["localhost", "127.0.0.1"].includes(redirect.hostname) || redirect.protocol !== "http:" || redirect.username || redirect.password) throw new Error("Invalid owned callback address")
              resource.port = port
              resource.redirectURI = redirectURI
              const startedAt = timestamp()
              const result = await new Promise<{ status: number; endpoint: Endpoint }>((resolve, reject) => {
                let timer: ReturnType<typeof setTimeout> | undefined
                let settled = false
                const finish = (error?: Error, value?: { status: number; endpoint: Endpoint }) => {
                  if (settled) return
                  settled = true
                  if (timer) clearTimeout(timer)
                  if (error) reject(error)
                  else if (value) resolve(value)
                }
                const request = get(new URL("/external-unmatched", redirect), { headers: { Connection: "close" }, timeout: 3000 }, (response) => {
                  let endpoint: Endpoint
                  try {
                    endpoint = callbackEndpoint(response.socket.remoteAddress, response.socket.remoteFamily, response.socket.remotePort, port)
                  } catch (error) {
                    response.resume()
                    finish(error instanceof Error ? error : new Error("Callback response endpoint is invalid"))
                    return
                  }
                  const statusCode = response.statusCode
                  response.resume()
                  response.once("end", () => statusCode === undefined ? finish(new Error("Callback response status is missing")) : finish(undefined, { status: statusCode, endpoint }))
                  response.once("error", finish)
                })
                request.once("error", finish)
                timer = setTimeout(() => request.destroy(new Error("Callback probe timed out")), 3000)
              })
              const observedAt = timestamp()
              if (result.status !== 404) throw new Error("Unmatched callback probe did not return 404")
              resource.probe404 = { startedAt, observedAt, status: 404, endpoint: result.endpoint }
              return { authorizationURL: attempt.url, endpoint: result.endpoint }
            },
            catch: (error) => record(error, "oauth-probe"),
          }).pipe(Effect.result)
          if (probe._tag === "Failure") {
            operationError = probe.failure
            return { attemptID, mode: attempt.mode, authorizationURL: null, resource, callbackReady: false }
          }
          return { attemptID, mode: attempt.mode, authorizationURL: probe.success.authorizationURL, resource, callbackReady: true }
        }),
        (attempt) => Effect.gen(function* () {
          if (activeResource) activeResource.cancelStartedAt = timestamp()
          const released = yield* Effect.exit(integration.oauth.cancel({ integrationID: Integration.ID.make(auth.integrationID), attemptID: attempt.attemptID }))
          if (released._tag === "Success") {
            if (activeResource) activeResource.cancelledAt = timestamp()
            return
          }
          const error: ErrorRecord = { stage: "oauth-cancel", name: "Error", message: "Authorization cancellation failed", code: null }
          cleanupError ??= error
          cleanupErrors.push(error)
        }),
      ))
      if (acquired._tag === "Failure" && operationError === null) operationError = { stage: "oauth-attempt", name: "Error", message: "Authorization attempt failed", code: null }
      if (acquired._tag !== "Success") return
      const attemptResult = acquired.value
      if (attemptResult.callbackReady && cleanupError === null && attemptResult.resource.probe404 !== null && attemptResult.resource.redirectURI !== null) {
        const endpoint = attemptResult.resource.probe404.endpoint
        const refusalStartedAt = timestamp()
        const refusal = yield* Effect.tryPromise({ try: () => new Promise<{ code: string | null; error: ErrorRecord | null }>((resolve) => {
          let timer: ReturnType<typeof setTimeout> | undefined
          let settled = false
          const finish = (value: { code: string | null; error: ErrorRecord | null }) => {
            if (settled) return
            settled = true
            if (timer) clearTimeout(timer)
            resolve(value)
          }
          const socket = connect({ host: endpoint.address, family: endpoint.family, port: endpoint.port })
          socket.once("connect", () => {
            socket.destroy()
            finish({ code: null, error: { stage: "callback-refusal", name: "Error", message: "Callback accepted a connection after cancellation", code: null } })
          })
          socket.once("error", (error) => {
            const code = typeof error === "object" && error !== null && "code" in error && typeof error.code === "string" ? error.code : null
            finish({ code, error: code === "ECONNREFUSED" ? null : record(error, "callback-refusal") })
          })
          timer = setTimeout(() => {
            socket.destroy()
            finish({ code: null, error: { stage: "callback-refusal", name: "Error", message: "Callback refusal probe timed out", code: null } })
          }, 3000)
        }), catch: (error) => record(error, "callback-refusal") }).pipe(Effect.result)
        const refusalObservedAt = timestamp()
        if (refusal._tag === "Failure") {
          operationError ??= refusal.failure
          attemptResult.resource.refusal = { startedAt: refusalStartedAt, observedAt: refusalObservedAt, endpoint, code: null, error: refusal.failure }
        } else {
          attemptResult.resource.refusal = { startedAt: refusalStartedAt, observedAt: refusalObservedAt, endpoint, code: refusal.success.code, error: refusal.success.error }
          if (refusal.success.code !== "ECONNREFUSED" || refusal.success.error !== null) operationError ??= refusal.success.error ?? { stage: "callback-refusal", name: "Error", message: "Callback did not refuse the TCP connection", code: refusal.success.code }
        }
      }
      if (attemptResult.callbackReady && cleanupError === null && attemptResult.resource.refusal?.code === "ECONNREFUSED" && attemptResult.resource.refusal.error === null && attemptResult.authorizationURL !== null && attemptResult.resource.redirectURI !== null) {
        outcome = { _tag: "Success", attemptID: attemptResult.attemptID, mode: attemptResult.mode, authorizationURL: attemptResult.authorizationURL, redirectURI: attemptResult.resource.redirectURI }
      }
      return
    }

    const aisdk = yield* AISDK.Service
    const providerID = testCase === "COHERE" ? "external-cohere" : "external-owned"
    const modelID = testCase === "COHERE" ? "command-r-plus" : "external-model"
    const packageSpecifier = testCase === "COHERE"
      ? "aisdk:@ai-sdk/cohere"
      : testCase === "DISPATCH_UNSUPPORTED"
        ? pathToFileURL(join(own, "provider.mjs")).href
        : `aisdk:${pathToFileURL(join(own, testCase === "FACTORY_MISSING_MODULE" ? "missing-provider.mjs" : "provider.mjs")).href}`
    const model = Model.Info.make({
      ...Model.Info.default(Provider.ID.make(providerID), Model.ID.make(modelID)),
      package: packageSpecifier,
      settings: testCase === "COHERE" ? { apiKey: "OWNED_COHERE", baseURL: "http://127.0.0.1:9/v1" } : { marker: "EXTERNAL_MARKER" },
    })
    const loaded = yield* aisdk.language(model).pipe(Effect.result)
    if (loaded._tag === "Failure") {
      const error = loaded.failure
      outcome = { _tag: "Failure", error: { _tag: error._tag, providerID: error.providerID } }
      return
    }
    const instance = loaded.success
    outcome = { _tag: "Success", provider: instance.provider, modelId: instance.modelId, specificationVersion: instance.specificationVersion }
}).pipe(Effect.ensuring(Effect.promise(async () => {
    try {
      await append("before-app-disposal")
    } catch (error) {
      cleanupError ??= record(error, "lifecycle-start")
      cleanupErrors.push(record(error, "lifecycle-start"))
      throw error
    }
  })))

  const operation = Effect.gen(function* () {
    const locations = yield* LocationServiceMap.Service
    return yield* inLocation.pipe(Effect.provide(locations.get(ref)))
  }).pipe(Effect.provide(application), Effect.scoped)
  const settled = await Effect.runPromise(operation.pipe(Effect.exit))
  if (settled._tag === "Failure") operationError ??= record(new Error("Scoped application failed"), "application")
  try {
    await append("after-app-disposal")
  } catch (error) {
    cleanupError ??= record(error, "lifecycle-end")
    cleanupErrors.push(record(error, "lifecycle-end"))
  }
}

try {
  await main()
} catch (error) {
  operationError ??= record(error, "case")
}

const result = {
  schemaVersion: 1, kind: "EXTERNAL", case: testCase, pid: process.pid, outcome,
  countersFile: testCase.startsWith("FACTORY_") || testCase === "DISPATCH_UNSUPPORTED" ? "factory-counters.json" : null,
  resources, operationError, cleanupError, cleanupErrors, completedAt: timestamp(),
}
await Bun.write(resultPath, JSON.stringify(result))
if (operationError || cleanupError) process.exitCode = 1
