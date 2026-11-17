import { Effect, Schema } from "effect"
import { serve, file, write } from "bun"
import { ServerProcess } from "@opencode/server/process"
import type { ServerOptions } from "@opencode/server/options"
import { mkdir } from "node:fs/promises"
import { join } from "node:path"

const scenarios = ["LOCAL_SUCCESS", "LOCAL_EMPTY", "LOCAL_HTTP_FAILURE", "LOCAL_DECODE_SHOW_FAILURE"] as const
type Scenario = (typeof scenarios)[number]
type Capture = { at: string; index: number; method: string; path: string; query: string; headers: Record<string, string>; body: string; status: number; responseHeaders: Record<string, string>; response: string }
type ErrorRecord = { stage: string; name: string; message: string; code: string | null }
type Refusal = { listener: "app" | "fixture"; port: number; startedAt: string; observedAt: string; code: string | null; error: ErrorRecord | null }
const password = "LOCAL_PASSWORD"
const models = [
  ["lmstudio", "local-lm-owned"],
  ["ollama", "local-ol-owned"],
  ["vllm", "local-vl-owned"],
] as const
const time = () => new Date().toISOString()
const ModelResponse = Schema.Struct({
  location: Schema.Struct({ directory: Schema.String }),
  data: Schema.Array(Schema.Struct({ id: Schema.String, providerID: Schema.String })),
})
const ProviderResponse = Schema.Struct({
  location: Schema.Struct({ directory: Schema.String }),
  data: Schema.Struct({
    id: Schema.String,
    name: Schema.String,
    activation: Schema.Literal("enabled"),
    package: Schema.Literal("@opencode/ai/providers/openai-compatible"),
    settings: Schema.Struct({ baseURL: Schema.String, provider: Schema.String, apiKey: Schema.String }),
  }),
})

const scenario = scenarios.find((item) => item === process.argv[2])
if (!scenario) throw new Error("one known LOCAL scenario argument is required")
await run(scenario).catch(async (error: unknown) => {
  const root = process.env.OPENCODE_TEST_ROOT
  if (root) {
    const base = join(root, scenario)
    await mkdir(base, { recursive: true })
    await write(join(base, "result.json"), JSON.stringify({
      schemaVersion: 1,
      scenario,
      pid: process.pid,
      appPort: null,
      fixturePort: null,
      fixtureStopStartedAt: null,
      fixtureStoppedAt: null,
      refusals: [],
      operationError: errorRecord("operation", error),
      cleanupError: null,
      cleanupErrors: [],
      completedAt: time(),
    }, null, 2))
  }
  console.error(errorRecord("operation", error).message)
  process.exitCode = 1
})

async function run(scenario: Scenario) {
  const root = process.env.OPENCODE_TEST_ROOT
  if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
  const cwd = join(root, scenario, "cwd")
  const dirs = ["config", "data", "cache", "state", "tmp", "home", "bin", "logs", "repos"]
  await Promise.all([mkdir(cwd, { recursive: true }), ...dirs.map((dir) => mkdir(join(root, scenario, dir), { recursive: true }))])
  const base = join(root, scenario)
  const capturePath = join(base, "capture.json")
  const appPath = join(base, "app.json")
  const logPath = join(base, "lifecycle.jsonl")
  const captures: Capture[] = []
  const appResponses: unknown[] = []
  const lifecycle: unknown[] = []
  const capture = async (value: Capture) => {
    captures.push(value)
    await write(capturePath, JSON.stringify(captures, null, 2))
  }
  const appRecord = async (value: unknown) => {
    appResponses.push(value)
    await write(appPath, JSON.stringify(appResponses, null, 2))
  }
  const append = async (event: string) => {
    const value = { event, at: time(), pid: process.pid }
    lifecycle.push(value)
    await write(logPath, lifecycle.map((line) => JSON.stringify(line)).join("\n") + "\n")
  }
  let receiver: ReturnType<typeof serve> | undefined
  let fixturePort: number | null = null
  let savedAppPort: number | undefined
  let fixtureStopStartedAt: string | null = null
  let fixtureStoppedAt: string | null = null
  const refusals: Refusal[] = []
  const cleanupErrors: ErrorRecord[] = []
  let operationError: ErrorRecord | null = null
  let result: { appPort: number; observations: { at: string; body: string }[] } | undefined
  let scopeMarkerError: unknown
  try {
  const ownedReceiver = serve({ hostname: "127.0.0.1", port: 0, async fetch(request) {
    const url = new URL(request.url)
    const body = await request.text()
    const headers = Object.fromEntries(request.headers)
    let status = 200
    let response = ""
    const requests = {
      LOCAL_SUCCESS: ["/lm/api/v1/models", "/ol/api/tags", "/ol/api/show", "/vl/health", "/vl/v1/models"],
      LOCAL_EMPTY: ["/lm/api/v1/models", "/ol/api/tags", "/vl/health", "/vl/v1/models"],
      LOCAL_HTTP_FAILURE: ["/lm/api/v1/models", "/ol/api/tags", "/vl/health"],
      LOCAL_DECODE_SHOW_FAILURE: ["/lm/api/v1/models", "/ol/api/tags", "/ol/api/show", "/vl/health", "/vl/v1/models"],
    } satisfies Record<Scenario, string[]>
    const expected = requests[scenario]
    const index = captures.length
    const path = url.pathname
    if (!expected.includes(path)) status = 404
    if (scenario === "LOCAL_SUCCESS") {
      if (path === "/lm/api/v1/models") response = JSON.stringify({ models: [{ type: "llm", key: "local-lm-owned", display_name: "Local LM", loaded_instances: [], max_context_length: 4096 }] })
      if (path === "/ol/api/tags") response = JSON.stringify({ models: [{ name: "local-ol-owned", model: "local-ol-owned", modified_at: "2026-01-01T00:00:00Z", size: 1, digest: "owned-digest", details: { format: "gguf", family: "owned", parameter_size: "1B", quantization_level: "Q4" } }] })
      if (path === "/ol/api/show") response = JSON.stringify({ capabilities: ["completion"] })
      if (path === "/vl/health") response = ""
      if (path === "/vl/v1/models") response = JSON.stringify({ data: [{ id: "local-vl-owned", owned_by: "vllm", max_model_len: 4096 }] })
    }
    if (scenario === "LOCAL_EMPTY") {
      if (path === "/lm/api/v1/models") response = JSON.stringify({ models: [] })
      if (path === "/ol/api/tags") response = JSON.stringify({ models: [] })
      if (path === "/vl/health") response = ""
      if (path === "/vl/v1/models") response = JSON.stringify({ data: [] })
    }
    if (scenario === "LOCAL_HTTP_FAILURE") {
      status = path === "/lm/api/v1/models" ? 500 : path === "/ol/api/tags" ? 500 : 503
      response = "owned failure"
    }
    if (scenario === "LOCAL_DECODE_SHOW_FAILURE") {
      if (path === "/lm/api/v1/models") response = JSON.stringify({ models: "invalid" })
      if (path === "/ol/api/tags") response = JSON.stringify({ models: [{ name: "local-ol-owned", model: "local-ol-owned", modified_at: "2026-01-01T00:00:00Z", size: 1, digest: "owned-digest", details: { format: "gguf", family: "owned", parameter_size: "1B", quantization_level: "Q4" } }] })
      if (path === "/ol/api/show") { status = 500; response = "owned show failure" }
      if (path === "/vl/health") response = ""
      if (path === "/vl/v1/models") response = JSON.stringify({ data: "invalid" })
    }
    const responseHeaders: Record<string, string> = path.endsWith("health") ? {} : { "content-type": "application/json" }
    await capture({ at: time(), index, method: request.method, path, query: url.search, headers, body, status, responseHeaders, response })
    return new Response(response, { status, headers: responseHeaders })
  } })
  receiver = ownedReceiver
  if (typeof ownedReceiver.port !== "number") throw new Error("owned receiver did not expose a numeric port")
  const fixturePortValue = ownedReceiver.port
  fixturePort = fixturePortValue
  const origin = `http://127.0.0.1:${fixturePortValue}`
  const configDirectory = join(base, "config")
  const configFile = join(configDirectory, "opencode.json")
  await write(configFile, JSON.stringify({ providers: {
    lmstudio: { settings: { baseURL: `${origin}/lm/v1` } },
    ollama: { settings: { baseURL: `${origin}/ol/v1` } },
    vllm: { settings: { baseURL: `${origin}/vl/v1` } },
  } }))
  const options = {
    hostname: "127.0.0.1", port: 0, password,
    database: { path: ":memory:" },
    models: { fetch: false, snapshot: true },
    config: { directory: configDirectory, file: configFile, project: false },
    fs: { filewatcher: false, fff: false },
  } satisfies ServerOptions
  const configText = await file(configFile).text()
  if (!configText.includes(origin)) throw new Error("configuration was not fully written")
  const operation = Effect.gen(function* () {
    const server = yield* ServerProcess.start<never, never>(options)
    if (server.address._tag !== "TcpAddress") return yield* Effect.die(new Error("server did not bind TCP"))
    const port = server.address.port
    savedAppPort = port
    yield* Effect.promise(() => write(join(base, "app-port.json"), JSON.stringify({ port })))
    const api = `http://127.0.0.1:${port}`
    const query = `location[directory]=${encodeURIComponent(cwd)}`
    const auth = `Basic ${btoa(`opencode:${password}`)}`
    const request = async (path: string) => {
      const response = await fetch(`${api}${path}${path.includes("?") ? "&" : "?"}${query}`, { headers: { authorization: auth } })
      const body = await response.text()
      const value = { at: time(), url: `${api}${path}${path.includes("?") ? "&" : "?"}${query}`, path, status: response.status, headers: Object.fromEntries(response.headers), body }
      await appRecord(value)
      return { response, body }
    }
    const observations = yield* Effect.promise(async () => {
      const ready = await request("/api/integration")
      assert(ready.response.status === 200, "integration readiness must return 200")
      const readyAt = Date.now()
      const first = await request("/api/model")
      assert(first.response.status === 200, "initial model response must return 200")
      decodeModel(first.body, cwd)
      const samples: { at: string; body: string }[] = [{ at: time(), body: first.body }]
      await waitFirstCycle(capturePath, expectedRequests(scenario), readyAt + 15_000)
      validateFirstCycle(captures, scenario)
      const firstCycleCompletedAt = Date.now()
      if (scenario === "LOCAL_SUCCESS") {
        for (const id of ["lmstudio", "ollama", "vllm"]) {
          const result = await request(`/api/provider/${id}`)
          assert(result.response.status === 200, `${id} provider response must return 200`)
          const value = Schema.decodeUnknownSync(ProviderResponse)(JSON.parse(result.body))
          assert(value.data?.id === id, `${id} provider identity must match`)
          assert(value.location.directory === cwd, `${id} provider location must match`)
          assert(value.data.name === (id === "lmstudio" ? "LM Studio" : id === "ollama" ? "Ollama" : "vLLM"), `${id} provider name must match`)
          assert(value.data.settings.provider === id, `${id} provider setting must match`)
          assert(value.data.settings.apiKey === "", `${id} provider key must be empty`)
          assert(value.data.settings.baseURL === `${origin}/${id === "lmstudio" ? "lm" : id === "ollama" ? "ol" : "vl"}/v1`, `${id} provider base URL must match`)
        }
      }
      if (scenario === "LOCAL_SUCCESS") {
        const deadline = firstCycleCompletedAt + 10_000
        while (!ownsAll(decodeModel(samples.at(-1)?.body ?? "{}", cwd)) && Date.now() < deadline) {
          await Bun.sleep(100)
          const result = await request("/api/model")
          assert(result.response.status === 200, "model polling response must return 200")
          decodeModel(result.body, cwd)
          samples.push({ at: time(), body: result.body })
        }
        assert(ownsAll(decodeModel(samples.at(-1)?.body ?? "{}", cwd)), "all configured local models must appear in the bounded window")
      } else {
        const firstCycle = captures.slice(0, expectedRequests(scenario))
        const finishedAt = Math.max(...firstCycle.map((item) => Date.parse(item.at)))
        for (const delay of [1000, 2000, 3000]) {
          const wait = finishedAt + delay - Date.now()
          if (wait > 0) await Bun.sleep(wait)
          const result = await request("/api/model")
          assert(result.response.status === 200, "negative observation response must return 200")
          decodeModel(result.body, cwd)
          samples.push({ at: time(), body: result.body })
        }
        assert(!samples.slice(1).some((sample) => hasOwned(decodeModel(sample.body, cwd))), "owned model pairs must remain absent in the three snapshots")
      }
      validateWire(captures)
      await write(join(base, "observations.json"), JSON.stringify({ scenario, samples }, null, 2))
      return samples
    })
    return { appPort: port, observations }
  }).pipe(
    Effect.ensuring(Effect.promise(async () => {
      try {
        await append("before-app-disposal")
      } catch (error) {
        scopeMarkerError = error
      }
    })),
    Effect.scoped,
  )
  try {
    result = await Effect.runPromise(operation)
  } catch (error) {
    operationError = errorRecord("operation", error)
  }
  try {
    await append("after-app-disposal")
  } catch (error) {
    cleanupErrors.push(errorRecord("scope-marker", error))
  }
  if (scopeMarkerError !== undefined) cleanupErrors.push(errorRecord("scope-marker", scopeMarkerError))
  if (operationError === null) {
    try {
      validateWire(captures)
    } catch (error) {
      operationError = errorRecord("wire-validation", error)
    }
  }
  if (result === undefined && operationError === null) operationError = { stage: "operation", name: "Error", message: "app operation did not settle", code: null }
  } catch (error) {
    if (operationError === null) operationError = errorRecord("operation", error)
  } finally {
    if (receiver !== undefined) {
      fixtureStopStartedAt = time()
      try {
        await receiver.stop(true)
        fixtureStoppedAt = time()
      } catch (error) {
        cleanupErrors.push(errorRecord("fixture-stop", error))
      }
    }
    for (const listener of [
      ...(savedAppPort === undefined ? [] : [{ listener: "app" as const, port: savedAppPort }]),
      ...(fixturePort === null ? [] : [{ listener: "fixture" as const, port: fixturePort }]),
    ]) {
      const refusal = await probeRefusal(listener.listener, listener.port)
      refusals.push(refusal)
      if (refusal.code !== "ECONNREFUSED" || refusal.error !== null) {
        cleanupErrors.push(refusal.error ?? { stage: `${listener.listener}-refusal`, name: "Error", message: `expected ECONNREFUSED, received ${refusal.code ?? "no code"}`, code: refusal.code })
      }
    }
  const cleanupError = cleanupErrors[0] ?? null
  await write(join(base, "result.json"), JSON.stringify({
    schemaVersion: 1,
    scenario,
    pid: process.pid,
    appPort: savedAppPort ?? null,
    fixturePort,
    fixtureStopStartedAt,
    fixtureStoppedAt,
    refusals,
    operationError,
    cleanupError,
    cleanupErrors,
    completedAt: time(),
  }, null, 2))
  }
  if (operationError !== null || cleanupErrors.length > 0) process.exitCode = 1
}

function errorRecord(stage: string, error: unknown): ErrorRecord {
  const name = error instanceof Error ? error.name : "Error"
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "operation failed"
  const code = typeof error === "object" && error !== null && "code" in error && typeof error.code === "string" ? error.code : null
  return { stage, name, message, code }
}

async function probeRefusal(listener: "app" | "fixture", port: number): Promise<Refusal> {
  const startedAt = time()
  try {
    const code = await Bun.connect({ hostname: "127.0.0.1", port, socket: { data() {}, open(socket) { socket.end() }, close() {}, error() {} } }).then(() => "CONNECTED", (error: unknown) => {
      if (typeof error !== "object" || error === null || !("code" in error) || typeof error.code !== "string") throw error
      return error.code
    })
    return { listener, port, startedAt, observedAt: time(), code, error: null }
  } catch (error) {
    return { listener, port, startedAt, observedAt: time(), code: errorRecord(`${listener}-refusal`, error).code, error: errorRecord(`${listener}-refusal`, error) }
  }
}

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message)
}

function decodeModel(body: string, cwd: string) {
  const parsed = Schema.decodeUnknownSync(ModelResponse)(JSON.parse(body))
  assert(parsed.location.directory === cwd, "model response location must match")
  return parsed
}

function hasOwned(value: ReturnType<typeof decodeModel>) {
  return value.data.some((record) => models.some(([providerID, id]) => record.providerID === providerID && record.id === id))
}

function ownsAll(value: ReturnType<typeof decodeModel>) {
  return models.every(([providerID, id]) => value.data.some((record) => record.providerID === providerID && record.id === id))
}

function expectedRequests(scenario: Scenario) {
  return scenario === "LOCAL_SUCCESS" || scenario === "LOCAL_DECODE_SHOW_FAILURE" ? 5 : scenario === "LOCAL_EMPTY" ? 4 : 3
}

async function waitFirstCycle(path: string, count: number, deadline: number) {
  while (Date.now() < deadline) {
    const captures: unknown = await file(path).json().catch(() => [])
    if (Array.isArray(captures) && captures.length >= count) return
    await Bun.sleep(50)
  }
  throw new Error(`owned receiver did not observe ${count} first-cycle requests`)
}

function validateFirstCycle(values: Capture[], scenario: Scenario) {
  const expected = scenario === "LOCAL_SUCCESS" ? 5 : scenario === "LOCAL_EMPTY" ? 4 : scenario === "LOCAL_HTTP_FAILURE" ? 3 : 5
  assert(values.length >= expected, "first-cycle capture count must match the scenario")
  const first = values.slice(0, expected)
  validateWire(first)
  const paths = scenario === "LOCAL_SUCCESS" ? ["/lm/api/v1/models", "/ol/api/tags", "/ol/api/show", "/vl/health", "/vl/v1/models"] : scenario === "LOCAL_EMPTY" ? ["/lm/api/v1/models", "/ol/api/tags", "/vl/health", "/vl/v1/models"] : scenario === "LOCAL_HTTP_FAILURE" ? ["/lm/api/v1/models", "/ol/api/tags", "/vl/health"] : ["/lm/api/v1/models", "/ol/api/tags", "/ol/api/show", "/vl/health", "/vl/v1/models"]
  assert(first.every((item) => paths.includes(item.path)), "first-cycle paths must match the scenario operations")
  assert(paths.every((path) => first.filter((item) => item.path === path).length === 1), "each specified first-cycle operation must be observed once")
  assert(first.every((item) => item.query === "" && !("authorization" in item.headers)), "discovery requests must have no query or Authorization")
  assert(first.every((item) => item.method === (item.path.endsWith("show") ? "POST" : "GET")), "discovery methods must match the public wire operations")
  assert(first.every((item) => !item.path.endsWith("show") || item.body === JSON.stringify({ model: "local-ol-owned" })), "Ollama show body must match the owned model")
  assert(first.every((item) => item.path.endsWith("show") ? item.status === (scenario === "LOCAL_DECODE_SHOW_FAILURE" ? 500 : 200) : scenario === "LOCAL_HTTP_FAILURE" ? item.status === (item.path === "/vl/health" ? 503 : 500) : scenario === "LOCAL_DECODE_SHOW_FAILURE" && item.path === "/lm/api/v1/models" ? item.status === 200 : item.status === 200), "first-cycle responses must match their scenario status")
  assert(!first.some((item) => item.path === "/ol/api/show") || first.findIndex((item) => item.path === "/ol/api/tags") < first.findIndex((item) => item.path === "/ol/api/show"), "Ollama tags must precede show")
  assert(!first.some((item) => item.path === "/vl/v1/models") || first.findIndex((item) => item.path === "/vl/health") < first.findIndex((item) => item.path === "/vl/v1/models"), "vLLM health must precede models")
}

function validateWire(values: Capture[]) {
  const paths = ["/lm/api/v1/models", "/ol/api/tags", "/ol/api/show", "/vl/health", "/vl/v1/models"]
  assert(values.every((item) => paths.includes(item.path)), "owned receiver observed an unexpected discovery path")
  assert(values.every((item) => item.query === "" && !("authorization" in item.headers)), "discovery requests must have no query or Authorization")
  assert(values.every((item) => item.method === (item.path.endsWith("show") ? "POST" : "GET")), "discovery methods must match the public wire operations")
  assert(values.every((item) => item.path !== "/ol/api/show" || item.body === JSON.stringify({ model: "local-ol-owned" })), "Ollama show body must match the owned model")
}

async function refused(port: number) {
  const result = await Bun.connect({ hostname: "127.0.0.1", port, socket: { data() {}, open(socket) { socket.end() }, close() {}, error() {} } }).then(() => "connected", (error: unknown) => {
    if (typeof error !== "object" || error === null || !("code" in error) || typeof error.code !== "string") throw error
    return error.code
  })
  assert(result === "ECONNREFUSED", `expected ECONNREFUSED after teardown, received ${result}`)
}
