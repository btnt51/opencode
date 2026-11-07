import { fileURLToPath } from "node:url"
import type { Effect, Scope, Exit, Schema, Option } from "effect"

type Runtime = {
  Effect: typeof Effect
  Scope: typeof Scope
  Exit: typeof Exit
  Schema: typeof Schema
  Option: typeof Option
}

console.log = console.error

const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
type Route = { method: string; path: string; operation_id: string }
const key = (route: Route) => JSON.stringify([route.method, route.path, route.operation_id])
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
function routes(document: unknown): Route[] {
  if (
    typeof document !== "object" ||
    document === null ||
    !("paths" in document) ||
    typeof document.paths !== "object" ||
    document.paths === null
  )
    throw new Error("invalid OpenAPI document")
  return Object.entries(document.paths)
    .flatMap(([path, item]) => {
      if (typeof item !== "object" || item === null) throw new Error("invalid OpenAPI path")
      return Object.entries(item)
        .filter(([method]) => ["get", "post", "put", "patch", "delete", "head", "options", "trace"].includes(method))
        .map(([method, operation]) => {
          if (
            typeof operation !== "object" ||
            operation === null ||
            !("operationId" in operation) ||
            typeof operation.operationId !== "string"
          )
            throw new Error("invalid OpenAPI operation")
          return { method: method.toUpperCase(), path, operation_id: operation.operationId }
        })
    })
    .sort((a, b) => compare(a.method, b.method) || compare(a.path, b.path) || compare(a.operation_id, b.operation_id))
}

async function main() {
  const effect = new URL("../../packages/server/node_modules/effect/dist/index.js", import.meta.url).href
  const { Effect, Scope, Exit, Schema, Option } = (await import(effect)) as Runtime
  const { ServerFetch } = await import("../../packages/server/src/fetch")
  const directory = process.env.OPENCODE_TEST_HOME!
  const baseline = Bun.spawnSync(["git", "show", `${commit}:packages/protocol/openapi.json`], {
    cwd: fileURLToPath(new URL("../../", import.meta.url)),
  })
  if (baseline.exitCode !== 0) throw new Error("baseline unavailable")
  const expected = routes(JSON.parse(baseline.stdout.toString()))
  const scope = await Effect.runPromise(Scope.make())
  try {
    const password = crypto.randomUUID()
    const handler = await Effect.runPromise(
      ServerFetch.make({
        password,
        app: { version: "m0d-probe" },
        database: { path: ":memory:" },
        config: { directory, project: false, content: "{}" },
        models: { fetch: false },
        fs: { filewatcher: false, fff: false },
      }).pipe(Scope.provide(scope)),
    )
    const authorization = `Basic ${btoa(`opencode:${password}`)}`
    const request = (path: string, authenticated = false, method = "GET") =>
      handler(
        new Request(`http://localhost${path}`, {
          method,
          headers: authenticated ? { authorization } : {},
        }),
      )
    const schema = await request("/openapi.json", true)
    const runtime = routes(await schema.json())
    const expectedKeys = new Set(expected.map(key))
    const runtimeKeys = new Set(runtime.map(key))
    const differences = {
      baseline_only: expected.filter((route) => !runtimeKeys.has(key(route))),
      runtime_only: runtime.filter((route) => !expectedKeys.has(key(route))),
    }
    const statuses = await Promise.all(
      runtime.map(async (route) => {
        const response = await request(route.path.replace(/\{[^}]+\}/g, "m0d-probe"), false, route.method)
        await response.body?.cancel()
        return response.status
      }),
    )
    const unknown = await request("/__m0d_missing__")
    await unknown.body?.cancel()
    const info = await request("/api/info", true)
    const infoBody: unknown = await info.json().catch(() => null)
    const authenticated = await request("/__m0d_missing__", true)
    await authenticated.body?.cancel()
    const event = await request("/api/event", true)
    const reader = event.body?.getReader()
    let frame = ""
    try {
      if (reader) {
        const decoder = new TextDecoder()
        while (!/\r?\n\r?\n/.test(frame)) {
          const chunk = await reader.read()
          if (chunk.done) break
          frame += decoder.decode(chunk.value, { stream: true })
        }
      }
    } finally {
      await reader?.cancel()
      reader?.releaseLock()
    }
    const first = frame.split(/\r?\n\r?\n/)[0] ?? ""
    const data = first
      .split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trimStart())
      .join("\n")
    const connected = Schema.decodeUnknownOption(Schema.fromJsonString(Schema.Unknown))(data).pipe(Option.getOrNull)
    const checks = [
      {
        name: "info",
        status:
          info.status === 200 &&
          typeof infoBody === "object" &&
          infoBody !== null &&
          "version" in infoBody &&
          infoBody.version === "m0d-probe"
            ? "pass"
            : "fail",
        http_status: info.status,
      },
      {
        name: "unknown_authenticated",
        status: authenticated.status === 404 ? "pass" : "fail",
        http_status: authenticated.status,
      },
      {
        name: "event",
        status:
          event.status === 200 &&
          /\r?\n\r?\n/.test(frame) &&
          event.headers.get("content-type")?.startsWith("text/event-stream") &&
          typeof connected === "object" &&
          connected !== null &&
          "type" in connected &&
          connected.type === "server.connected"
            ? "pass"
            : "fail",
        http_status: event.status,
      },
    ]
    const paths = new Set(runtime.map((route) => route.path)).size
    const unauthorized = statuses.filter((status) => status === 401).length
    const qualified =
      runtime.length === 136 &&
      paths === 113 &&
      runtimeKeys.size === 136 &&
      unauthorized === 136 &&
      unknown.status === 404
    await Effect.runPromise(Scope.close(scope, Exit.void))
    return {
      schema_version: 1,
      baseline: { commit },
      status:
        qualified &&
        !differences.baseline_only.length &&
        !differences.runtime_only.length &&
        checks.every((check) => check.status === "pass")
          ? "pass"
          : "fail",
      runtime: { operations: runtime.length, paths, routes: runtime },
      differences,
      route_auth: { checked: runtime.length, unauthorized, unknown_status: unknown.status, qualified },
      checks,
      cleanup: { scope_closed: true, temp_removed: false },
      limitations: [
        "Auth boundary qualifies only with the unknown-route 404 control.",
        "Domain semantics, websocket upgrades, consumers, Rust parity, and full M0 remain unqualified.",
      ],
    }
  } finally {
    await Effect.runPromise(Scope.close(scope, Exit.void))
  }
}
try {
  process.stdout.write(JSON.stringify(await main()) + "\n")
} catch {
  console.error("runtime probe boot or request failed")
  process.exitCode = 1
}
