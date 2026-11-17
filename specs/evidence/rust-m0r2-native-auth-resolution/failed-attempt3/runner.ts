import {
  Alibaba, Anthropic, AnthropicCompatible, OpenAICompatible, Google, Azure,
  CloudflareAIGateway, AmazonBedrock, AmazonBedrockMantle, GoogleVertex,
  GoogleVertexChat, GoogleVertexMessages, GoogleVertexResponses, Cartesia,
  Stability, AssemblyAI, BlackForestLabs, ElevenLabs, Deepgram, Fal, TypeSafeAI,
  VercelAIGateway,
} from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { RequestExecutor } from "@opencode/ai/route/executor"
import { SpeechRequest } from "@opencode/ai/speech"
import { ImageRequest } from "@opencode/ai/image"
import { TranscriptionRequest } from "@opencode/ai/transcription"
import { EvaluationRequest } from "@opencode/ai/experimental/evaluation"
import { Media } from "@opencode/ai/media"
import { Effect, Config, ConfigProvider, Redacted } from "effect"
import { Headers } from "effect/unstable/http"
import { createConnection } from "node:net"
import { appendFile } from "node:fs/promises"

const origin = process.env.DR_ORIGIN!
const logPath = process.env.DR_CASES!
const seed = { authorization: "OLD", "x-dr-keep": "KEEP" }
const cases: { id: string; run: () => Promise<{ actual: unknown; expected: unknown }> }[] = []

function add(id: string, run: () => Promise<{ actual: unknown; expected: unknown }>) {
  cases.push({ id, run })
}

function projection(result: { _tag: "Success"; success: Record<string, string> } | { _tag: "Failure"; failure: { _tag?: string; name?: string; source?: string; message?: string } }) {
  if (result._tag === "Success") return { tag: "Success", headers: result.success }
  const error = result.failure
  return error._tag === "ConfigError"
    ? { tag: error._tag, name: error.name }
    : { tag: error._tag, ...(error.source ? { source: error.source } : {}), ...(error.message ? { message: error.message } : {}) }
}

const credentialBindings = ["DASHSCOPE_API_KEY", "ALIBABA_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY", "AZURE_OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN", "CF_AIG_TOKEN", "AWS_BEARER_TOKEN_BEDROCK", "GOOGLE_VERTEX_API_KEY", "ANTHROPIC_API_KEY", "CARTESIA_API_KEY", "STABILITY_API_KEY", "ASSEMBLYAI_API_KEY", "BFL_API_KEY", "ELEVENLABS_API_KEY", "DEEPGRAM_API_KEY", "FAL_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN"]
function setBindings(bindings: Record<string, string>) {
  for (const key of credentialBindings) delete process.env[key]
  delete process.env.DR_OPTION
  Object.assign(process.env, bindings)
}

async function apply(id: string, build: (env: Record<string, string>) => any, bindings: Record<string, string>, expected: unknown, beforeBindings = bindings) {
  setBindings(beforeBindings)
  const model = build(bindings)
  setBindings(bindings)
  const cp = ConfigProvider.fromEnv({ env: bindings })
  const result = await Effect.runPromise(model.route.auth.apply({
    request: {}, method: "POST", url: `${origin}/probe`, body: "",
    headers: Headers.fromInput(seed),
  }).pipe(Effect.provideService(ConfigProvider.ConfigProvider, cp), Effect.result))
  return { actual: projection(result), expected }
}

const authExpected = (header: string, value: string, removeAuth = false) => {
  const headers: Record<string, string> = { ...seed, [header]: value }
  if (removeAuth) delete headers.authorization
  return { tag: "Success", headers }
}
const bearer = (value: string) => ({ tag: "Success", headers: { ...seed, authorization: `Bearer ${value}` } })
const missing = (source: string) => ({ tag: "MissingCredentialError", source, message: `Missing auth credential: ${source}` })
const ce = { tag: "ConfigError", name: "ConfigError" }
const env = (key: string, value?: string) => value === undefined ? {} : { [key]: value }

for (const [id, value, e1, e2] of [
  ["AL01", "OPT", "ENV1", "ENV2"], ["AL02", "OPT", "ENV1", "ENV2"], ["AL03", "OPT", "ENV1", "ENV2"],
  ["AL04", undefined, "ENV1", "ENV2"], ["AL05", undefined, "ENV1", "ENV2"], ["AL06", "", "ENV1", "ENV2"],
  ["AL07", undefined, "", "ENV2"], ["AL08", undefined, undefined, undefined],
] as const) {
  const bindings = { ...env("DASHSCOPE_API_KEY", e1), ...env("ALIBABA_API_KEY", e2), ...(id === "AL03" ? { DR_OPTION: "OPT" } : {}) }
  add(id, () => apply(id, () => Alibaba.configure({ baseURL: origin, ...(value !== undefined || id === "AL04" ? { apiKey: id === "AL02" ? Redacted.make(value!) : id === "AL03" || id === "AL04" ? Config.redacted("DR_OPTION") : value } : {}) }).model("qwen3.8-max"), bindings, id === "AL08" ? ce : bearer(value || e1 || e2 || "")))
}
add("AL09", () => apply("AL09", () => Alibaba.configure({ baseURL: origin }).model("qwen3.8-max"), { DASHSCOPE_API_KEY: "ENV1" }, bearer("ENV1"), {}))
add("AL10", () => apply("AL10", () => Alibaba.configure({ baseURL: origin, auth: Auth.none }).model("qwen3.8-max"), { DASHSCOPE_API_KEY: "ENV1", ALIBABA_API_KEY: "ENV2" }, { tag: "Success", headers: seed }))
add("AL11", () => apply("AL11", () => Alibaba.configure({ baseURL: origin, auth: Auth.headers({ "x-dr-auth": "CUSTOM" }) }).model("qwen3.8-max"), { DASHSCOPE_API_KEY: "ENV1", ALIBABA_API_KEY: "ENV2" }, { tag: "Success", headers: { ...seed, "x-dr-auth": "CUSTOM" } }))

for (const [prefix, provider, key, header] of [["GO", Google, "GOOGLE_GENERATIVE_AI_API_KEY", "x-goog-api-key"], ["AZ", Azure, "AZURE_OPENAI_API_KEY", "api-key"]] as const) {
  for (const [n, option, credential] of [["01", "OPT", "ENV1"], ["02", undefined, "ENV1"], ["03", undefined, undefined]] as const) {
    add(`${prefix}${n}`, () => apply(`${prefix}${n}`, () => provider.configure({ baseURL: origin, ...(option ? { apiKey: option } : {}) }).model("dr"), env(key, credential), credential ? authExpected(header, option || credential, prefix === "AZ") : ce))
  }
}
for (const [prefix, provider, header] of [["OC", OpenAICompatible, "authorization"], ["AC", AnthropicCompatible, "x-api-key"]] as const) {
  for (const [n, key] of [["01", "OPT"], ["02", undefined], ["03", ""]] as const) add(`${prefix}${n}`, () => apply(`${prefix}${n}`, () => provider.configure({ baseURL: origin, ...(key === undefined ? {} : { apiKey: key }) }).model("dr"), {}, key ? (header === "authorization" ? bearer(key) : authExpected(header, key)) : missing("apiKey")))
}
for (const [id, gateway, apiKey, bindings] of [
  ["CF01", "G", "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF02", "", "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF03", undefined, "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF04", undefined, undefined, { CF_AIG_TOKEN: "ENV2" }], ["CF05", undefined, undefined, {}],
] as const) add(id, () => apply(id, () => CloudflareAIGateway.configure({ baseURL: origin, ...(gateway === undefined ? {} : { gatewayApiKey: gateway }), ...(apiKey === undefined ? {} : { apiKey }) }).model("openai/dr"), bindings, id === "CF05" ? ce : bearer(gateway || (id === "CF04" ? "ENV2" : id === "CF03" ? "OPT" : "ENV1"))))

for (const [prefix, provider, pc] of [["BR", AmazonBedrock, "Amazon Bedrock bearer auth requires apiKey"], ["BM", AmazonBedrockMantle, "Amazon Bedrock Mantle bearer auth requires apiKey"]] as const) {
  for (const suffix of ["01", "02", "03", "04"] as const) {
    const id = `${prefix}${suffix}`
    add(id, async () => {
      const bindings = suffix === "01" || suffix === "03" ? { AWS_BEARER_TOKEN_BEDROCK: "ENV1" } : suffix === "02" ? { AWS_BEARER_TOKEN_BEDROCK: "AFTER" } : {}
      if (suffix === "04") {
        setBindings(bindings)
        try {
          provider.configure({ baseURL: origin, auth: "bearer", region: "us-east-1" }).model("amazon.nova-pro-v1:0")
          return { actual: { tag: "configured" }, expected: { tag: "ProviderConfiguration", provider: "amazon-bedrock", message: pc } }
        } catch (error) {
          const projected = error as { _tag?: string; provider?: string; message?: string }
          return { actual: { tag: projected._tag, provider: projected.provider, message: projected.message }, expected: { tag: "ProviderConfiguration", provider: "amazon-bedrock", message: pc } }
        }
      }
      return apply(id, () => provider.configure({ baseURL: origin, auth: "bearer", region: "us-east-1", ...(suffix === "01" ? { apiKey: "OPT" } : suffix === "03" ? { apiKey: "" } : {}) }).model("amazon.nova-pro-v1:0"), bindings, suffix === "03" ? missing("value") : bearer(suffix === "02" ? "BEFORE" : "OPT"), suffix === "02" ? { AWS_BEARER_TOKEN_BEDROCK: "BEFORE" } : bindings)
    })
  }
}
for (const [id, key, bindings] of [["VR01", "OPT", { GOOGLE_VERTEX_API_KEY: "ENV1" }], ["VR02", undefined, { GOOGLE_VERTEX_API_KEY: "AFTER" }], ["VR03", "", {}], ["VR04", undefined, {}]] as const) add(id, () => apply(id, () => GoogleVertex.configure({ baseURL: origin, ...(id === "VR04" ? { accessToken: "TOKEN" } : key === undefined ? {} : { apiKey: key }) }).model("gemini-2.5-flash"), bindings, id === "VR03" ? missing("value") : id === "VR04" ? bearer("TOKEN") : authExpected("x-goog-api-key", id === "VR02" ? "BEFORE" : key!), id === "VR02" ? { GOOGLE_VERTEX_API_KEY: "BEFORE" } : bindings))
for (const [prefix, provider] of [["VC", GoogleVertexChat], ["VM", GoogleVertexMessages], ["VS", GoogleVertexResponses]] as const) {
  for (const [suffix, accessToken] of [["01", "TOKEN"], ["02", ""]] as const) add(`${prefix}${suffix}`, () => apply(`${prefix}${suffix}`, () => provider.configure({ baseURL: origin, accessToken }).model("dr"), {}, accessToken ? bearer(accessToken) : missing("value")))
}
add("VC03", () => apply("VC03", () => GoogleVertexChat.configure({ baseURL: origin, auth: Auth.none }).model("dr"), {}, { tag: "Success", headers: seed }))
add("AN01", () => apply("AN01", () => Anthropic.model("dr", { baseURL: origin, authToken: "TOKEN" }), { ANTHROPIC_API_KEY: "ENV1" }, bearer("TOKEN")))
add("AN02", () => apply("AN02", () => Anthropic.model("dr", { baseURL: origin, authToken: "" }), { ANTHROPIC_API_KEY: "ENV1" }, missing("value")))

const opaque = [
  ["CA", Cartesia, "CARTESIA_API_KEY", "authorization", (m: any) => m.speech("sonic-3"), (model: any) => new SpeechRequest({ model, text: "DR", voice: "dr-voice" })],
  ["ST", Stability, "STABILITY_API_KEY", "authorization", (m: any) => m.image("core"), (model: any) => new ImageRequest({ model, prompt: "DR" })],
  ["AS", AssemblyAI, "ASSEMBLYAI_API_KEY", "authorization", (m: any) => m.transcription("universal"), (model: any, baseURL: string) => new TranscriptionRequest({ model, audio: Media.url(`${baseURL}/unused.wav`, { mediaType: "audio/wav" }) })],
  ["BF", BlackForestLabs, "BFL_API_KEY", "x-key", (m: any) => m.image("flux-pro"), (model: any) => new ImageRequest({ model, prompt: "DR" })],
  ["EL", ElevenLabs, "ELEVENLABS_API_KEY", "xi-api-key", (m: any) => m.speech("eleven_multilingual_v2"), (model: any) => new SpeechRequest({ model, text: "DR", voice: "dr-voice" })],
  ["DG", Deepgram, "DEEPGRAM_API_KEY", "authorization", (m: any) => m.speech("aura-2-thalia-en"), (model: any) => new SpeechRequest({ model, text: "DR" })],
  ["FA", Fal, "FAL_KEY", "authorization", (m: any) => m.image("fal-ai/dr"), (model: any) => new ImageRequest({ model, prompt: "DR" })],
  ["TS", TypeSafeAI, "TYPESAFE_API_KEY", "authorization", (m: any) => m.experimental.evaluation("dr"), (model: any) => new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } })],
  ["VE", VercelAIGateway, "AI_GATEWAY_API_KEY", "authorization", (m: any) => m.experimental.evaluation("dr"), (model: any) => new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } })],
] as const

async function executeOpaque(id: string, make: (baseURL: string) => { model: any; request: any }, bindings: Record<string, string>, expectedCredential: string | undefined, expectedHeaderName: string, expectedHeader: string, noAuth = false, evaluation = false) {
  setBindings(bindings)
  const captures: any[] = []
  const server = Bun.serve({ hostname: "127.0.0.1", port: 0, fetch(request) {
    captures.push({ method: request.method, url: new URL(request.url).pathname, authorization: request.headers.get("authorization"), "x-api-key": request.headers.get("x-api-key"), "xi-api-key": request.headers.get("xi-api-key"), "x-key": request.headers.get("x-key"), "x-dr-case": request.headers.get("x-dr-case") })
    return Response.json({ error: { message: "DR_STOP" } }, { status: 401 })
  } })
  const capturePort = server.port
  let scopeCloseStart: number | undefined
  let scopeCloseEnd: number | undefined
  let receiverStoppedAt: number | undefined
  let listenerRefusedAt: number | undefined
  let observation: { actual: unknown; expected: unknown } | undefined
  let operationFailed = false
  let cleanupFailure = false
  try {
    const { model, request } = make(`${server.url.origin}/probe`)
    setBindings(bindings)
    const cp = ConfigProvider.fromEnv({ env: bindings })
    const program = Effect.gen(function* () {
      const executor = yield* RequestExecutor.Service
      const operation = evaluation
        ? model.route.evaluate(request, executor.execute)
        : model.route.kind === "queued" ? model.route.start(request, executor.execute) : model.route.generate(request, executor.execute)
      return yield* operation.pipe(Effect.provideService(ConfigProvider.ConfigProvider, cp), Effect.result)
    })
    const result = await Effect.runPromise(program.pipe(Effect.ensuring(Effect.sync(() => { scopeCloseStart = Date.now() })), Effect.scoped, Effect.provide(RequestExecutor.fetchLayer)))
    scopeCloseEnd = Date.now()
    if (!scopeCloseStart || scopeCloseEnd - scopeCloseStart > 10_000) throw new Error(`public case ${id} scope close timing failed`)
    const received = captures[0]
    const capture = received && {
      "x-dr-case": received["x-dr-case"],
      authorization: received.authorization,
      "x-api-key": received["x-api-key"],
      "xi-api-key": received["xi-api-key"],
      "x-key": received["x-key"],
    }
    const failure = result._tag === "Failure" ? result.failure as { _tag?: string; reason?: { _tag?: string; http?: { status?: number }; message?: string } } : undefined
    const error = failure?._tag === "AI.Error"
      ? failure.reason?._tag === "InvalidRequest"
        ? { tag: failure._tag, reason: failure.reason._tag, reasonMessage: failure.reason.message }
        : { tag: failure._tag, reason: failure.reason?._tag, status: failure.reason?.http?.status }
      : { tag: result._tag }
    const actual = { captures: captures.length, capture, error }
    const expectedCapture = expectedCredential || noAuth ? {
      "x-dr-case": id,
      authorization: expectedHeaderName === "authorization" && !noAuth ? expectedHeader : null,
      "x-api-key": expectedHeaderName === "x-api-key" ? expectedHeader : null,
      "xi-api-key": expectedHeaderName === "xi-api-key" ? expectedHeader : null,
      "x-key": expectedHeaderName === "x-key" ? expectedHeader : null,
    } : undefined
    observation = { actual, expected: { captures: noAuth || expectedCredential ? 1 : 0, capture: expectedCapture, error: noAuth || expectedCredential ? { tag: "AI.Error", reason: "Authentication", status: 401 } : { tag: "AI.Error", reason: "InvalidRequest", reasonMessagePrefix: "Failed to resolve auth config:" } } }
  } catch {
    operationFailed = true
  } finally {
    let stopped = false
    let refused = false
    try {
      await server.stop(true)
      stopped = true
      receiverStoppedAt = Date.now()
      refused = await new Promise<boolean>((resolve, reject) => {
        const socket = createConnection({ host: "127.0.0.1", port: capturePort })
        const timeout = setTimeout(() => { socket.destroy(); reject(new Error("receiver refusal timeout")) }, 1000)
        socket.once("connect", () => { clearTimeout(timeout); socket.destroy(); reject(new Error("receiver still listening after stop")) })
        socket.once("error", (error) => {
          clearTimeout(timeout)
          if (error.code === "ECONNREFUSED") { listenerRefusedAt = Date.now(); resolve(true); return }
          reject(error)
        })
      })
    } catch {
      cleanupFailure = true
    }
    if (!scopeCloseStart || !scopeCloseEnd || scopeCloseEnd - scopeCloseStart > 10_000 || !stopped || !receiverStoppedAt || !listenerRefusedAt || !refused) cleanupFailure = true
    await appendFile(logPath, `${JSON.stringify({ caseID: id, check: "cleanup", capturePort, scopeCloseStart, scopeCloseEnd, scopeCloseElapsedMs: scopeCloseStart && scopeCloseEnd ? scopeCloseEnd - scopeCloseStart : null, receiverStoppedAt, listenerRefusedAt, stopped, refused, cleanupFailure })}\n`)
  }
  if (operationFailed) throw new Error(`public case ${id} operation failed`)
  if (cleanupFailure) throw new Error(`public case ${id} cleanup failed`)
  if (!observation) throw new Error(`public case ${id} observation missing`)
  return observation
}

for (const [prefix, provider, key, authHeader, selector, request] of opaque) {
  for (const suffix of ["01", "02", "03"] as const) {
    const id = `${prefix}${suffix}`
    const value = suffix === "01" ? "OPT" : suffix === "02" ? "ENV1" : undefined
    const headerValue = value === undefined ? "" : authHeader !== "authorization" || prefix === "AS" ? value : `${prefix === "DG" ? "Token" : prefix === "FA" ? "Key" : "Bearer"} ${value}`
    add(id, () => executeOpaque(id, (baseURL: string) => {
      const model = selector(provider.configure({ baseURL, headers: { "x-dr-case": id }, ...(value === "OPT" ? { apiKey: value } : {}) }))
      return { model, request: request(model, baseURL) }
    }, value === "ENV1" ? { [key]: "ENV1" } : {}, value === undefined ? undefined : value, authHeader, headerValue, false, prefix === "TS" || prefix === "VE"))
  }
}
add("VE04", () => executeOpaque("VE04", (baseURL: string) => {
  const model = VercelAIGateway.configure({ baseURL, headers: { "x-dr-case": "VE04" } }).experimental.evaluation("dr")
  return { model, request: new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } })
}, { VERCEL_OIDC_TOKEN: "ENV2" }, "ENV2", "authorization", "Bearer ENV2", false, true))
add("DG04", () => executeOpaque("DG04", (baseURL: string) => {
  const model = Deepgram.configure({ baseURL, headers: { "x-dr-case": "DG04" }, auth: Auth.none }).speech("aura-2-thalia-en")
  return { model, request: new SpeechRequest({ model, text: "DR" }) }
}, { DEEPGRAM_API_KEY: "ENV1" }, undefined, "authorization", "", true))

const ids = cases.map((test) => test.id)
if (ids.length !== 78 || new Set(ids).size !== 78) throw new Error("public case inventory mismatch")
for (const test of cases) {
  const started = Date.now()
  await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "running", started })}\n`)
  try {
    const observed = await test.run()
    const complete = { caseID: test.id, check: "public-observation", actual: observed.actual, expected: observed.expected, elapsedMs: Date.now() - started }
    await appendFile(logPath, `${JSON.stringify(complete)}\n`)
    if (!matches(observed.actual, observed.expected)) throw new Error("public observation mismatch")
  } catch {
    await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "failed", reason: "public operation or assertion failed" })}\n`)
    throw new Error(`public case ${test.id} failed; see public case JSON`)
  }
}
await appendFile(logPath, `${JSON.stringify({ check: "inventory", actual: ids.length, unique: new Set(ids).size, expected: 78 })}\n`)

function matches(actual: unknown, expected: unknown): boolean {
  if (Array.isArray(actual) || Array.isArray(expected)) return Array.isArray(actual) && Array.isArray(expected) && actual.length === expected.length && expected.every((item, index) => matches(actual[index], item))
  if (typeof actual === "object" && actual !== null && typeof expected === "object" && expected !== null) {
    const actualRecord = actual as Record<string, unknown>
    const expectedRecord = expected as Record<string, unknown>
    if ("reasonMessagePrefix" in expectedRecord) {
      const { reasonMessagePrefix, ...projectedExpected } = expectedRecord
      if (typeof actualRecord.reasonMessage !== "string" || !actualRecord.reasonMessage.startsWith(String(reasonMessagePrefix))) return false
      const { reasonMessage, ...projectedActual } = actualRecord
      return matches(projectedActual, projectedExpected)
    }
    const actualKeys = Object.keys(actualRecord).sort()
    const expectedKeys = Object.keys(expectedRecord).sort()
    return actualKeys.length === expectedKeys.length && actualKeys.every((key, index) => key === expectedKeys[index] && matches(actualRecord[key], expectedRecord[key]))
  }
  return actual === expected
}
