import {
  Alibaba, Anthropic, AnthropicCompatible, OpenAICompatible, Google, Azure,
  CloudflareAIGateway, AmazonBedrock, AmazonBedrockMantle, GoogleVertex,
  GoogleVertexChat, GoogleVertexMessages, GoogleVertexResponses, Cartesia,
  Stability, AssemblyAI, BlackForestLabs, ElevenLabs, Deepgram, Fal, TypeSafeAI,
  VercelAIGateway,
} from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { RequestExecutor } from "@opencode/ai/route/executor"
import { SpeechRequest, type SpeechModel } from "@opencode/ai/speech"
import { ImageRequest, type ImageModel } from "@opencode/ai/image"
import { TranscriptionRequest, type TranscriptionModel } from "@opencode/ai/transcription"
import { EvaluationRequest, type EvaluationModel } from "@opencode/ai/experimental/evaluation"
import type { AIError } from "@opencode/ai/schema/errors"
import { Media } from "@opencode/ai/media"
import { Effect, Config, ConfigProvider, Redacted } from "effect"
import { Headers } from "effect/unstable/http"
import { createConnection } from "node:net"
import { appendFile } from "node:fs/promises"
import { serve } from "bun"

const origin = requiredBinding("DR_ORIGIN")
const logPath = requiredBinding("DR_CASES")
const seed = { authorization: "OLD", "x-dr-keep": "KEEP" }
const cases: { id: string; run: () => Promise<{ actual: unknown; expected: unknown; cleanupFailure?: boolean }> }[] = []
let activeReceiver: { id: string; port: number; server: ReturnType<typeof serve> } | undefined
let activeCaseID: string | undefined

function requiredBinding(name: string) {
  const value = process.env[name]
  if (!value) throw new Error("synthetic runner bindings are missing")
  return value
}

async function listenerRefuses(port: number) {
  return new Promise<boolean>((resolve) => {
    const socket = createConnection({ host: "127.0.0.1", port })
    const timeout = setTimeout(() => { socket.destroy(); resolve(false) }, 1000)
    socket.once("connect", () => { clearTimeout(timeout); socket.destroy(); resolve(false) })
    socket.once("error", (error) => {
      clearTimeout(timeout)
      resolve(typeof error === "object" && error !== null && "code" in error && error.code === "ECONNREFUSED")
    })
  })
}

process.on("SIGTERM", () => {
  void (async () => {
    const receiver = activeReceiver
    let stopped = false
    let refused = false
    let listenerRefusedAt: number | undefined
    if (receiver) {
      try {
        await receiver.server.stop(true)
        stopped = true
        refused = await listenerRefuses(receiver.port)
        if (refused) listenerRefusedAt = Date.now()
      } catch {}
      await appendFile(logPath, `${JSON.stringify({ caseID: receiver.id, check: "termination-cleanup", scopeCloseStart: null, scopeCloseEnd: null, receiverStoppedAt: stopped ? Date.now() : null, listenerRefusedAt: listenerRefusedAt ?? null, stopped, refused, cleanupFailure: true })}\n`)
      activeReceiver = undefined
    }
    if (activeCaseID) await appendFile(logPath, `${JSON.stringify({ caseID: activeCaseID, check: "public-observation", status: "failed", stage: "termination" })}\n`)
    process.exit(143)
  })()
})

type OpaqueRun = (execute: RequestExecutor.Interface["execute"]) => Effect.Effect<unknown, AIError>
type OpaqueBuild = (baseURL: string, id: string, credential: string | undefined) => OpaqueRun

function add(id: string, run: () => Promise<{ actual: unknown; expected: unknown; cleanupFailure?: boolean }>) {
  cases.push({ id, run })
}

function authProjection(result: { _tag: "Success"; success: Headers.Headers } | { _tag: "Failure"; failure: Auth.AuthError }) {
  if (result._tag === "Success") return { tag: "Success", headers: result.success }
  const error = result.failure
  if (error._tag === "ConfigError") return { tag: error._tag, name: error.name }
  if ("source" in error) return { tag: error._tag, source: error.source, message: error.message }
  return { tag: error._tag }
}

const credentialBindings = ["DASHSCOPE_API_KEY", "ALIBABA_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY", "AZURE_OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN", "CF_AIG_TOKEN", "AWS_BEARER_TOKEN_BEDROCK", "GOOGLE_VERTEX_API_KEY", "ANTHROPIC_API_KEY", "CARTESIA_API_KEY", "STABILITY_API_KEY", "ASSEMBLYAI_API_KEY", "BFL_API_KEY", "ELEVENLABS_API_KEY", "DEEPGRAM_API_KEY", "FAL_KEY", "TYPESAFE_API_KEY", "AI_GATEWAY_API_KEY", "VERCEL_OIDC_TOKEN"]
function setBindings(bindings: Record<string, string>) {
  for (const key of credentialBindings) delete process.env[key]
  delete process.env.DR_OPTION
  Object.assign(process.env, bindings)
}

async function apply(id: string, build: () => Auth.Definition, bindings: Record<string, string>, expected: unknown, beforeBindings = bindings) {
  setBindings(beforeBindings)
  const auth = build()
  setBindings(bindings)
  const cp = ConfigProvider.fromEnv({ env: bindings })
  const input: Auth.AuthInput = {
    request: {}, method: "POST", url: `${origin}/probe`, body: "",
    headers: Headers.fromInput(seed),
  }
  const result = await Effect.runPromise(auth.apply(input).pipe(Effect.provideService(ConfigProvider.ConfigProvider, cp), Effect.result))
  return { actual: authProjection(result), expected }
}

const authExpected = (header: string, value: string, removeAuth = false) => {
  const headers: Record<string, string> = { ...seed, [header]: value }
  if (removeAuth) delete headers.authorization
  return { tag: "Success", headers }
}
const bearer = (value: string) => ({ tag: "Success", headers: { ...seed, authorization: `Bearer ${value}` } })
const missing = (source: string) => ({ tag: "MissingCredentialError", source, message: `Missing auth credential: ${source}` })
const ce = { tag: "ConfigError", name: "ConfigError" }
const env = (key: string, value?: string): Record<string, string> => value === undefined ? {} : { [key]: value }

for (const [id, value, e1, e2] of [
  ["AL01", "OPT", "ENV1", "ENV2"], ["AL02", "OPT", "ENV1", "ENV2"], ["AL03", "OPT", "ENV1", "ENV2"],
  ["AL04", undefined, "ENV1", "ENV2"], ["AL05", undefined, "ENV1", "ENV2"], ["AL06", "", "ENV1", "ENV2"],
  ["AL07", undefined, "", "ENV2"], ["AL08", undefined, undefined, undefined],
] as const) {
  const bindings = { ...env("DASHSCOPE_API_KEY", e1), ...env("ALIBABA_API_KEY", e2), ...(id === "AL03" ? { DR_OPTION: "OPT" } : {}) }
  add(id, () => apply(id, () => Alibaba.configure({ baseURL: origin, ...(value !== undefined || id === "AL04" ? { apiKey: id === "AL02" ? Redacted.make(value ?? "") : id === "AL03" || id === "AL04" ? Config.redacted("DR_OPTION") : value } : {}) }).model("qwen3.8-max").route.auth, bindings, id === "AL08" ? ce : bearer(value || e1 || e2 || "")))
}
add("AL09", () => apply("AL09", () => Alibaba.configure({ baseURL: origin }).model("qwen3.8-max").route.auth, { DASHSCOPE_API_KEY: "ENV1" }, bearer("ENV1"), {}))
add("AL10", () => apply("AL10", () => Alibaba.configure({ baseURL: origin, auth: Auth.none }).model("qwen3.8-max").route.auth, { DASHSCOPE_API_KEY: "ENV1", ALIBABA_API_KEY: "ENV2" }, { tag: "Success", headers: seed }))
add("AL11", () => apply("AL11", () => Alibaba.configure({ baseURL: origin, auth: Auth.headers({ "x-dr-auth": "CUSTOM" }) }).model("qwen3.8-max").route.auth, { DASHSCOPE_API_KEY: "ENV1", ALIBABA_API_KEY: "ENV2" }, { tag: "Success", headers: { ...seed, "x-dr-auth": "CUSTOM" } }))

for (const [prefix, provider, key, header] of [["GO", Google, "GOOGLE_GENERATIVE_AI_API_KEY", "x-goog-api-key"], ["AZ", Azure, "AZURE_OPENAI_API_KEY", "api-key"]] as const) {
  for (const [n, option, credential] of [["01", "OPT", "ENV1"], ["02", undefined, "ENV1"], ["03", undefined, undefined]] as const) {
    add(`${prefix}${n}`, () => apply(`${prefix}${n}`, () => provider.configure({ baseURL: origin, ...(option ? { apiKey: option } : {}) }).model("dr").route.auth, env(key, credential), credential ? authExpected(header, option || credential, prefix === "AZ") : ce))
  }
}
for (const [prefix, provider, header] of [["OC", OpenAICompatible, "authorization"], ["AC", AnthropicCompatible, "x-api-key"]] as const) {
  for (const [n, key] of [["01", "OPT"], ["02", undefined], ["03", ""]] as const) add(`${prefix}${n}`, () => apply(`${prefix}${n}`, () => provider.configure({ baseURL: origin, ...(key === undefined ? {} : { apiKey: key }) }).model("dr").route.auth, {}, key ? (header === "authorization" ? bearer(key) : authExpected(header, key)) : missing("apiKey")))
}
for (const [id, gateway, apiKey, bindings] of [
  ["CF01", "G", "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF02", "", "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF03", undefined, "OPT", { CLOUDFLARE_API_TOKEN: "ENV1", CF_AIG_TOKEN: "ENV2" }],
  ["CF04", undefined, undefined, { CF_AIG_TOKEN: "ENV2" }], ["CF05", undefined, undefined, {}],
] as const) add(id, () => apply(id, () => CloudflareAIGateway.configure({ baseURL: origin, ...(gateway === undefined ? {} : { gatewayApiKey: gateway }), ...(apiKey === undefined ? {} : { apiKey }) }).model("openai/dr").route.auth, bindings, id === "CF05" ? ce : bearer(gateway || (id === "CF04" ? "ENV2" : id === "CF03" ? "OPT" : "ENV1"))))

for (const [prefix, provider, pc] of [["BR", AmazonBedrock, "Amazon Bedrock bearer auth requires apiKey"], ["BM", AmazonBedrockMantle, "Amazon Bedrock Mantle bearer auth requires apiKey"]] as const) {
  for (const suffix of ["01", "02", "03", "04"] as const) {
    const id = `${prefix}${suffix}`
    add(id, async () => {
      const bindings: Record<string, string> = suffix === "01" || suffix === "03" ? { AWS_BEARER_TOKEN_BEDROCK: "ENV1" } : suffix === "02" ? { AWS_BEARER_TOKEN_BEDROCK: "AFTER" } : {}
      if (suffix === "04") {
        setBindings(bindings)
        try {
          provider.configure({ baseURL: origin, auth: "bearer", region: "us-east-1" }).model("amazon.nova-pro-v1:0")
          return { actual: { tag: "configured" }, expected: { tag: "ProviderConfiguration", provider: "amazon-bedrock", message: pc } }
        } catch (error) {
          const actual = typeof error === "object" && error !== null && "_tag" in error && "provider" in error && "message" in error
            ? { tag: error._tag, provider: error.provider, message: error.message }
            : { tag: "unknown" }
          return { actual, expected: { tag: "ProviderConfiguration", provider: "amazon-bedrock", message: pc } }
        }
      }
      return apply(id, () => provider.configure({ baseURL: origin, auth: "bearer", region: "us-east-1", ...(suffix === "01" ? { apiKey: "OPT" } : suffix === "03" ? { apiKey: "" } : {}) }).model("amazon.nova-pro-v1:0").route.auth, bindings, suffix === "03" ? missing("value") : bearer(suffix === "02" ? "BEFORE" : "OPT"), suffix === "02" ? { AWS_BEARER_TOKEN_BEDROCK: "BEFORE" } : bindings)
    })
  }
}
for (const [id, key, bindings] of [["VR01", "OPT", { GOOGLE_VERTEX_API_KEY: "ENV1" }], ["VR02", undefined, { GOOGLE_VERTEX_API_KEY: "AFTER" }], ["VR03", "", {}], ["VR04", undefined, {}]] as const) add(id, () => apply(id, () => GoogleVertex.configure({ baseURL: origin, ...(id === "VR04" ? { accessToken: "TOKEN" } : key === undefined ? {} : { apiKey: key }) }).model("gemini-2.5-flash").route.auth, bindings, id === "VR03" ? missing("value") : id === "VR04" ? bearer("TOKEN") : authExpected("x-goog-api-key", id === "VR02" ? "BEFORE" : key ?? ""), id === "VR02" ? { GOOGLE_VERTEX_API_KEY: "BEFORE" } : bindings))
for (const [prefix, provider] of [["VC", GoogleVertexChat], ["VM", GoogleVertexMessages], ["VS", GoogleVertexResponses]] as const) {
  for (const [suffix, accessToken] of [["01", "TOKEN"], ["02", ""]] as const) add(`${prefix}${suffix}`, () => apply(`${prefix}${suffix}`, () => provider.configure({ baseURL: origin, accessToken }).model("dr").route.auth, {}, accessToken ? bearer(accessToken) : missing("value")))
}
add("VC03", () => apply("VC03", () => GoogleVertexChat.configure({ baseURL: origin, auth: Auth.none }).model("dr").route.auth, {}, { tag: "Success", headers: seed }))
add("AN01", () => apply("AN01", () => Anthropic.model("dr", { baseURL: origin, authToken: "TOKEN" }).route.auth, { ANTHROPIC_API_KEY: "ENV1" }, bearer("TOKEN")))
add("AN02", () => apply("AN02", () => Anthropic.model("dr", { baseURL: origin, authToken: "" }).route.auth, { ANTHROPIC_API_KEY: "ENV1" }, missing("value")))

function speechOperation(model: SpeechModel, request: SpeechRequest): OpaqueRun {
  return (execute) => model.route.generate(request, execute)
}

function imageOperation(model: ImageModel, request: ImageRequest): OpaqueRun {
  return (execute) => model.route.kind === "queued" ? model.route.start(request, execute) : model.route.generate(request, execute)
}

function transcriptionOperation(model: TranscriptionModel, request: TranscriptionRequest): OpaqueRun {
  return (execute) => model.route.kind === "queued" ? model.route.start(request, execute) : model.route.generate(request, execute)
}

function evaluationOperation(model: EvaluationModel, request: EvaluationRequest): OpaqueRun {
  return (execute) => model.route.evaluate(request, execute)
}

const opaque = [
  { prefix: "CA", key: "CARTESIA_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = Cartesia.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).speech("sonic-3"); return speechOperation(model, new SpeechRequest({ model, text: "DR", voice: "dr-voice" })) } },
  { prefix: "ST", key: "STABILITY_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = Stability.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).image("core"); return imageOperation(model, new ImageRequest({ model, prompt: "DR" })) } },
  { prefix: "AS", key: "ASSEMBLYAI_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = AssemblyAI.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).transcription("universal"); return transcriptionOperation(model, new TranscriptionRequest({ model, audio: Media.url(`${baseURL}/unused.wav`, { mediaType: "audio/wav" }) })) } },
  { prefix: "BF", key: "BFL_API_KEY", authHeader: "x-key", build: (baseURL: string, id: string, credential: string | undefined) => { const model = BlackForestLabs.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).image("flux-pro"); return imageOperation(model, new ImageRequest({ model, prompt: "DR" })) } },
  { prefix: "EL", key: "ELEVENLABS_API_KEY", authHeader: "xi-api-key", build: (baseURL: string, id: string, credential: string | undefined) => { const model = ElevenLabs.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).speech("eleven_multilingual_v2"); return speechOperation(model, new SpeechRequest({ model, text: "DR", voice: "dr-voice" })) } },
  { prefix: "DG", key: "DEEPGRAM_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = Deepgram.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).speech("aura-2-thalia-en"); return speechOperation(model, new SpeechRequest({ model, text: "DR" })) } },
  { prefix: "FA", key: "FAL_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = Fal.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).image("fal-ai/dr"); return imageOperation(model, new ImageRequest({ model, prompt: "DR" })) } },
  { prefix: "TS", key: "TYPESAFE_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = TypeSafeAI.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).experimental.evaluation("dr"); return evaluationOperation(model, new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } })) } },
  { prefix: "VE", key: "AI_GATEWAY_API_KEY", authHeader: "authorization", build: (baseURL: string, id: string, credential: string | undefined) => { const model = VercelAIGateway.configure({ baseURL, headers: { "x-dr-case": id }, ...(credential === "OPT" ? { apiKey: credential } : {}) }).experimental.evaluation("dr"); return evaluationOperation(model, new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } })) } },
]

function opaqueProjection(result: { _tag: "Success"; success: unknown } | { _tag: "Failure"; failure: AIError }) {
  if (result._tag === "Success") return { tag: result._tag }
  if (result.failure._tag !== "AI.Error") return { tag: result.failure._tag }
  if (result.failure.reason._tag === "InvalidRequest") return { tag: result.failure._tag, reason: result.failure.reason._tag, reasonMessage: result.failure.reason.message }
  if (result.failure.reason._tag === "Authentication") return { tag: result.failure._tag, reason: result.failure.reason._tag, status: result.failure.reason.http?.status }
  return { tag: result.failure._tag, reason: result.failure.reason._tag }
}

async function executeOpaque(id: string, build: OpaqueBuild, bindings: Record<string, string>, expectedCredential: string | undefined, expectedHeaderName: string, expectedHeader: string, noAuth = false) {
  setBindings(bindings)
  const captures: Record<string, string | null>[] = []
  let server: ReturnType<typeof serve> | undefined
  let capturePort: number | undefined
  let scopeCloseStart: number | undefined
  let scopeCloseEnd: number | undefined
  let scopeTimeout: ReturnType<typeof setTimeout> | undefined
  let scopeCloseTimedOut = false
  let resolveScopeTimeout!: () => void
  const scopeTimeoutReached = new Promise<void>((resolve) => { resolveScopeTimeout = resolve })
  let receiverStoppedAt: number | undefined
  let listenerRefusedAt: number | undefined
  let observation: { actual: unknown; expected: unknown } | undefined
  let operationFailed = false
  let cleanupFailure = false
  try {
    server = serve({ hostname: "127.0.0.1", port: 0, fetch(request) {
      captures.push({ method: request.method, url: new URL(request.url).pathname, authorization: request.headers.get("authorization"), "x-api-key": request.headers.get("x-api-key"), "xi-api-key": request.headers.get("xi-api-key"), "x-key": request.headers.get("x-key"), "x-dr-case": request.headers.get("x-dr-case") })
      return Response.json({ error: { message: "DR_STOP" } }, { status: 401 })
    } })
    const port = server.port
    if (typeof port !== "number") throw new Error("receiver port is unavailable")
    capturePort = port
    activeReceiver = { id, port, server }
    const run = build(`${server.url.origin}/probe`, id, expectedCredential)
    setBindings(bindings)
    const cp = ConfigProvider.fromEnv({ env: bindings })
    const program = Effect.gen(function* () {
      const executor = yield* RequestExecutor.Service
      return yield* run(executor.execute).pipe(Effect.provideService(ConfigProvider.ConfigProvider, cp), Effect.result)
    })
    const running = Effect.runPromise(program.pipe(Effect.ensuring(Effect.sync(() => {
      scopeCloseStart = Date.now()
      scopeTimeout = setTimeout(resolveScopeTimeout, 10_000)
    })), Effect.scoped, Effect.provide(RequestExecutor.fetchLayer))).then(
      (result) => ({ state: "settled" as const, result }),
      () => ({ state: "failed" as const }),
    )
    const outcome = await Promise.race([running, scopeTimeoutReached.then(() => ({ state: "scope-timeout" as const }))])
    if (scopeTimeout) clearTimeout(scopeTimeout)
    if (outcome.state === "scope-timeout") {
      scopeCloseTimedOut = true
      operationFailed = true
    }
    if (outcome.state === "failed") operationFailed = true
    if (outcome.state === "settled") {
      scopeCloseEnd = Date.now()
      const received = captures[0]
      const capture = received && {
        "x-dr-case": received["x-dr-case"],
        authorization: received.authorization,
        "x-api-key": received["x-api-key"],
        "xi-api-key": received["xi-api-key"],
        "x-key": received["x-key"],
      }
      const error = opaqueProjection(outcome.result)
      const actual = { captures: captures.length, capture, error }
      const expectedCapture = expectedCredential || noAuth ? {
        "x-dr-case": id,
        authorization: expectedHeaderName === "authorization" && !noAuth ? expectedHeader : null,
        "x-api-key": expectedHeaderName === "x-api-key" ? expectedHeader : null,
        "xi-api-key": expectedHeaderName === "xi-api-key" ? expectedHeader : null,
        "x-key": expectedHeaderName === "x-key" ? expectedHeader : null,
      } : undefined
      observation = { actual, expected: { captures: noAuth || expectedCredential ? 1 : 0, capture: expectedCapture, error: noAuth || expectedCredential ? { tag: "AI.Error", reason: "Authentication", status: 401 } : { tag: "AI.Error", reason: "InvalidRequest", reasonMessagePrefix: "Failed to resolve auth config:" } } }
    }
  } catch {
    operationFailed = true
  } finally {
    let stopped = false
    let refused = false
    try {
      const receiverPort = capturePort
      if (!server || receiverPort === undefined) throw new Error("receiver setup failed")
      await server.stop(true)
      stopped = true
      receiverStoppedAt = Date.now()
      refused = await listenerRefuses(receiverPort)
      if (refused) listenerRefusedAt = Date.now()
    } catch {
      cleanupFailure = true
    }
    if (activeReceiver?.id === id) activeReceiver = undefined
    if (!scopeCloseStart || !scopeCloseEnd || scopeCloseEnd - scopeCloseStart > 10_000 || scopeCloseTimedOut || !stopped || !receiverStoppedAt || !listenerRefusedAt || !refused) cleanupFailure = true
    await appendFile(logPath, `${JSON.stringify({ caseID: id, check: "cleanup", capturePort: capturePort ?? null, scopeCloseStart, scopeCloseEnd, scopeCloseElapsedMs: scopeCloseStart && scopeCloseEnd ? scopeCloseEnd - scopeCloseStart : null, scopeCloseTimedOut, receiverStarted: server !== undefined, receiverStoppedAt, listenerRefusedAt, stopped, refused, cleanupFailure })}\n`)
    if (scopeCloseTimedOut) {
      await appendFile(logPath, `${JSON.stringify({ caseID: id, check: "public-observation", status: "failed", stage: "scope-close-timeout" })}\n`)
      process.exit(1)
    }
  }
  if (operationFailed) throw new Error(`public case ${id} operation failed`)
  if (!observation) throw new Error(`public case ${id} observation missing`)
  return { ...observation, cleanupFailure }
}

for (const test of opaque) {
  for (const suffix of ["01", "02", "03"] as const) {
    const id = `${test.prefix}${suffix}`
    const value = suffix === "01" ? "OPT" : suffix === "02" ? "ENV1" : undefined
    const headerValue = value === undefined ? "" : test.authHeader !== "authorization" || test.prefix === "AS" ? value : `${test.prefix === "DG" ? "Token" : test.prefix === "FA" ? "Key" : "Bearer"} ${value}`
    add(id, () => executeOpaque(id, (baseURL, caseID, credential) => test.build(baseURL, caseID, credential), value === "ENV1" ? { [test.key]: "ENV1" } : {}, value, test.authHeader, headerValue))
  }
}
add("VE04", () => executeOpaque("VE04", (baseURL, id) => {
  const model = VercelAIGateway.configure({ baseURL, headers: { "x-dr-case": "VE04" } }).experimental.evaluation("dr")
  return evaluationOperation(model, new EvaluationRequest({ model, state: "DR", questions: { q: { type: "boolean", instructions: "DR" } } }))
}, { VERCEL_OIDC_TOKEN: "ENV2" }, "ENV2", "authorization", "Bearer ENV2"))
add("DG04", () => executeOpaque("DG04", (baseURL, id) => {
  const model = Deepgram.configure({ baseURL, headers: { "x-dr-case": id }, auth: Auth.none }).speech("aura-2-thalia-en")
  return speechOperation(model, new SpeechRequest({ model, text: "DR" }))
}, { DEEPGRAM_API_KEY: "ENV1" }, undefined, "authorization", "", true))

const ids = cases.map((test) => test.id)
if (ids.length !== 78 || new Set(ids).size !== 78) throw new Error("public case inventory mismatch")
for (const test of cases) {
  const started = Date.now()
  activeCaseID = test.id
  await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "running", started })}\n`)
  let observed: { actual: unknown; expected: unknown; cleanupFailure?: boolean }
  try {
    observed = await test.run()
  } catch {
    await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "failed", stage: "public-operation" })}\n`)
    throw new Error(`public case ${test.id} failed; see public case JSON`)
  }
  await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", actual: observed.actual, expected: observed.expected, elapsedMs: Date.now() - started })}\n`)
  if (!matches(observed.actual, observed.expected)) {
    await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "failed", stage: "assertion" })}\n`)
    throw new Error(`public case ${test.id} failed; see public case JSON`)
  }
  if (observed.cleanupFailure) {
    await appendFile(logPath, `${JSON.stringify({ caseID: test.id, check: "public-observation", status: "failed", stage: "cleanup" })}\n`)
    throw new Error(`public case ${test.id} failed; see public case JSON`)
  }
  activeCaseID = undefined
}
await appendFile(logPath, `${JSON.stringify({ check: "inventory", actual: ids.length, unique: new Set(ids).size, expected: 78 })}\n`)

function matches(actual: unknown, expected: unknown): boolean {
  if (Array.isArray(actual) || Array.isArray(expected)) return Array.isArray(actual) && Array.isArray(expected) && actual.length === expected.length && expected.every((item, index) => matches(actual[index], item))
  if (isRecord(actual) && isRecord(expected)) {
    const actualRecord = actual
    const expectedRecord = expected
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}
