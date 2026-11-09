import { Effect, Exit, Scope } from "effect"

const artifacts = process.env.OPENCODE_NI_ARTIFACTS!
const project = process.env.OPENCODE_NI_JSON_PROJECT!
const config = process.env.OPENCODE_NI_JSON_CONFIG!
const database = process.env.OPENCODE_NI_JSON_DATABASE!
const sdkProject = process.env.OPENCODE_NI_JSON_SDK_PROJECT!
const sdkConfig = process.env.OPENCODE_NI_JSON_SDK_CONFIG!
const sdkDatabase = process.env.OPENCODE_NI_JSON_SDK_DATABASE!
const operations: unknown[] = []
const state = { serverScopeClosed: false, sdkClosed: false }
const password = "fixture-password"
const sessionID = "ses_native_json_http"

const profile = (databasePath: string, configPath: string) => ({
  database: { path: databasePath },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: configPath,
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: { apiKey: "fixture", baseURL: "http://127.0.0.1:1/v1", transport: "http" },
          models: {
            "fixture-model": {
              capabilities: { tools: true, input: ["text"], output: ["text"] },
              limit: { context: 200000, output: 32000 },
            },
          },
        },
      },
    }),
  },
})

const recordHTTP = async (handler: (request: Request) => Promise<Response>, method: string, path: string, body: string | null) => {
  const headers = {
    authorization: `Basic ${btoa(`opencode:${password}`)}`,
    ...(body === null ? {} : { "content-type": "application/json" }),
  }
  const response = await handler(new Request(`http://baseline.local${path}`, { method, headers, ...(body === null ? {} : { body }) }))
  const rawResponse = await response.text()
  const operation = {
    id: `http-${operations.length + 1}`,
    kind: "http",
    request: { method, url: `http://baseline.local${path}`, headers: { authorization: "[REDACTED]", ...(body === null ? {} : { "content-type": "application/json" }) }, body },
    response: { status: response.status, headers: Object.fromEntries(response.headers), body: rawResponse },
  }
  operations.push(operation)
  return { status: response.status, body: rawResponse }
}

const entryList = (session: string) => `/api/experimental/session/${session}/instructions/entries`
const putRaw = (handler: (request: Request) => Promise<Response>, session: string, key: string, rawBody: string) =>
  recordHTTP(handler, "PUT", `${entryList(session)}/${encodeURIComponent(key)}`, rawBody)

let closeServerScope: (() => Promise<void>) | undefined
let closeSDK: (() => Promise<void>) | undefined
try {
  const { ServerFetch } = await import(process.env.OPENCODE_NI_SERVER_ENTRY!)
  const scope = await Effect.runPromise(Scope.make())
  closeServerScope = async () => Effect.runPromise(Scope.close(scope, Exit.void))
  const handler = await Effect.runPromise(ServerFetch.make({ ...profile(database, config), password }).pipe(Scope.provide(scope)))
  const createBody = JSON.stringify({ id: sessionID, location: { directory: project }, model: { providerID: "fixture", id: "fixture-model" } })
  const created = await recordHTTP(handler, "POST", "/api/session", createBody)
  if (created.status !== 200) throw new Error("SETUP_SESSION_CREATE_FAILED")

  const validCases = [
    ["null", `{"value":null}`],
    ["boolean", `{"value":true}`],
    ["string", `{"value":"text"}`],
    ["array", `{"value":[null,false,"x",{"b":2,"a":1}]}`],
    ["object-order", `{"value":{"z":1,"a":2,"10":"ten","2":"two"}}`],
    ["negative-zero", `{"value":-0}`],
    ["precision-rounding", `{"value":9007199254740993}`],
    ["finite-large", `{"value":1.7976931348623157e308}`],
    ["finite-small", `{"value":5e-324}`],
    ["lone-high-string", String.raw`{"value":"\ud800"}`],
    ["lone-low-string", String.raw`{"value":"\udfff"}`],
    ["paired-surrogate-string", String.raw`{"value":"\ud83d\ude00"}`],
    ["lone-surrogate-key", String.raw`{"value":{"\ud800":"kept"}}`],
    ["emoji-string", `{"value":"😀"}`],
  ] as const
  for (const [key, body] of validCases) await putRaw(handler, sessionID, `json.${key}`, body)

  const invalidCases = [
    ["nonfinite-overflow", `{"value":1e400}`],
    ["infinity-token", `{"value":Infinity}`],
    ["malformed-json", `{"value":`],
  ] as const
  for (const [key, body] of invalidCases) await putRaw(handler, sessionID, `json.${key}`, body)

  await putRaw(handler, sessionID, "json.bytes262144", `{"value":"${"a".repeat(262142)}"}`)
  await putRaw(handler, sessionID, "json.bytes262145", `{"value":"${"a".repeat(262143)}"}`)
  const listed = await recordHTTP(handler, "GET", entryList(sessionID), null)
  if (listed.status !== 200) throw new Error("SETUP_ENTRY_LIST_FAILED")

  const { OpenCode } = await import(process.env.OPENCODE_NI_SDK_ENTRY!)
  const sdk = await OpenCode.create(profile(sdkDatabase, sdkConfig))
  closeSDK = () => sdk.close()
  const sdkSession = await sdk.session.create({
    id: "ses_native_json_sdk",
    location: { directory: sdkProject },
    model: { providerID: "fixture", id: "fixture-model" },
  })
  await sdk.session.instructions.entry.put({ sessionID: sdkSession.id, key: "json.sdk-infinity", value: Infinity })
  await sdk.session.instructions.entry.put({ sessionID: sdkSession.id, key: "json.sdk-nan", value: NaN })
  const sdkEntries = await sdk.session.instructions.entry.list({ sessionID: sdkSession.id })
  operations.push({ id: "sdk-json-special-numbers", kind: "sdk", request: { sessionID: sdkSession.id, values: { infinity: "Infinity", nan: "NaN" } }, response: sdkEntries })

  const parsed = JSON.parse(listed.body) as { data: Array<{ key: string; value: unknown }> }
  const value = (key: string) => parsed.data.find((entry) => entry.key === `json.${key}`)?.value
  const statusAt = (suffix: string) => (operations.find((item) => JSON.stringify(item).includes(suffix)) as { response?: { status?: number } } | undefined)?.response?.status
  const actual = {
    valid_statuses: Object.fromEntries(validCases.map(([key]) => [key, statusAt(`/json.${key}`)])),
    invalid_statuses: Object.fromEntries(invalidCases.map(([key]) => [key, statusAt(`/json.${key}`)])),
    bytes262144_status: statusAt("/json.bytes262144"),
    bytes262145_status: statusAt("/json.bytes262145"),
    negative_zero_value: value("negative-zero"),
    precision_value: value("precision-rounding"),
    lone_high_value: value("lone-high-string"),
    lone_low_value: value("lone-low-string"),
    paired_surrogate_value: value("paired-surrogate-string"),
    lone_surrogate_key_value: value("lone-surrogate-key"),
    emoji_value: value("emoji-string"),
    normalized_byte_lengths: {
      accepted_limit: new TextEncoder().encode(JSON.stringify(value("bytes262144"))).length,
      lone_surrogate: new TextEncoder().encode(JSON.stringify(value("lone-high-string"))).length,
      emoji: new TextEncoder().encode(JSON.stringify(value("emoji-string"))).length,
      rejected_limit: 262145,
    },
    rejected_keys_absent: invalidCases.every(([key]) => !parsed.data.some((entry) => entry.key === `json.${key}`)) && !parsed.data.some((entry) => entry.key === "json.bytes262145"),
    sdk_infinity_value: (sdkEntries as Array<{ key: string; value: unknown }>).find((entry) => entry.key === "json.sdk-infinity")?.value,
    sdk_nan_value: (sdkEntries as Array<{ key: string; value: unknown }>).find((entry) => entry.key === "json.sdk-nan")?.value,
  }
  operations.push({ id: "public-json-summary", kind: "observation", request: null, response: actual })
} catch (cause) {
  operations.push({ id: "fixture-error", kind: "error", request: null, response: { message: cause instanceof Error ? cause.message : String(cause) } })
} finally {
  if (closeSDK) {
    try {
      await closeSDK()
      state.sdkClosed = true
    } catch {
      state.sdkClosed = false
    }
  }
  if (closeServerScope) {
    try {
      await closeServerScope()
      state.serverScopeClosed = true
    } catch {
      state.serverScopeClosed = false
    }
  }
  const report = {
    schema_version: 1,
    task: "native-instructions-json-reference",
    baseline_commit: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
    operations,
    cleanup: { sdk_closed: state.sdkClosed, server_scope_closed: state.serverScopeClosed },
  }
  await Bun.write(`${artifacts}/json-boundary-observations.json`, JSON.stringify(report, null, 2) + "\n")
}

if (!state.sdkClosed || !state.serverScopeClosed) process.exitCode = 1
