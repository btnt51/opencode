import { Effect, ConfigProvider } from "effect"
import { Headers } from "effect/unstable/http"
import { serve, write } from "bun"
import { connect } from "node:net"
import {
  GoogleVertex,
  GoogleVertexChat,
  GoogleVertexMessages,
  GoogleVertexResponses,
} from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"

const ids = [
  "ROOT_FILE_OK", "CHAT_FILE_OK", "MESSAGES_FILE_OK", "RESPONSES_FILE_OK",
  "ROOT_FILE_MISSING", "CHAT_FILE_MISSING", "MESSAGES_FILE_MISSING", "RESPONSES_FILE_MISSING",
  "ROOT_FILE_EMPTY", "ROOT_FILE_REJECT", "ROOT_FILE_MALFORMED", "ROOT_FILE_TYPE",
  "ROOT_METADATA_OK", "ROOT_METADATA_EMPTY", "ROOT_METADATA_MISSING", "ROOT_CUSTOM",
] as const

const id = ids.find((candidate) => candidate === process.argv[2])
const root = process.argv[3]
if (!id || !root) process.exit(2)

const requests: Array<{ method: string; path: string; query: string; fields: Record<string, string>; headers: Record<string, string> }> = []
const subjectPath = `${root}/subject.txt`
const credentialPath = `${root}/credential.json`
const missingPath = `${root}/missing.json`
const audience = "//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr"
await write(subjectPath, "ADC_SUBJECT")

let requestFailure: string | undefined
const responseMode = id === "ROOT_FILE_EMPTY" || id === "ROOT_METADATA_EMPTY" ? "empty" : id === "ROOT_FILE_REJECT" ? "reject" : id === "ROOT_METADATA_MISSING" ? "missing" : "ok"
const server: ReturnType<typeof serve> = serve({
  hostname: "127.0.0.1",
  port: 0,
  async fetch(request) {
    const url = new URL(request.url)
    const fields = request.method === "POST" ? Object.fromEntries(new URLSearchParams(await request.text())) : {}
    const headers = Object.fromEntries(request.headers.entries())
    requests.push({ method: request.method, path: url.pathname, query: url.search, fields, headers })
    if (url.pathname === "/sts" && request.method === "POST") {
      if (Object.keys(fields).sort().join(",") !== ["audience", "grant_type", "requested_token_type", "scope", "subject_token", "subject_token_type"].sort().join(",") || fields.grant_type !== "urn:ietf:params:oauth:grant-type:token-exchange" || fields.audience !== audience || fields.requested_token_type !== "urn:ietf:params:oauth:token-type:access_token" || fields.subject_token_type !== "urn:ietf:params:oauth:token-type:jwt" || fields.subject_token !== "ADC_SUBJECT" || fields.scope !== "https://www.googleapis.com/auth/cloud-platform") requestFailure = "Unexpected STS form"
      if (responseMode === "reject") return Response.json({ error: "invalid_grant", error_description: "ADC_REJECT" }, { status: 400 })
      return Response.json({ access_token: responseMode === "empty" ? "" : "ADC_TOKEN", token_type: "Bearer", expires_in: 3600, issued_token_type: "urn:ietf:params:oauth:token-type:access_token" })
    }
    if (url.pathname === "/computeMetadata/v1/instance/service-accounts/default/token" && request.method === "GET") {
      const queryKeys = [...url.searchParams.keys()]
      if (queryKeys.length !== 1 || queryKeys[0] !== "scopes" || url.searchParams.get("scopes") !== "https://www.googleapis.com/auth/cloud-platform" || headers["metadata-flavor"] !== "Google") requestFailure = "Unexpected metadata request"
      if (responseMode === "missing") return Response.json({ error: "ADC_MISSING" }, { status: 404 })
      return Response.json({ access_token: responseMode === "empty" ? "" : "ADC_METADATA", token_type: "Bearer", expires_in: 3600 }, { headers: { "Metadata-Flavor": "Google" } })
    }
    requestFailure = `Unexpected receiver request ${request.method} ${url.pathname}`
    return new Response("unexpected", { status: 500 })
  },
})

const port = server.port
if (typeof port !== "number") {
  await server.stop(true)
  process.exit(2)
}
const origin = `http://127.0.0.1:${port}`
await write(`${root}/receiver.json`, JSON.stringify({ port }))
let receiverStopped = false
let receiverStopStartedAt = 0
let receiverStopEndedAt = 0
let tcpProbeStartedAt = 0
let tcpProbeEndedAt = 0
const stopReceiver = async () => {
  if (!receiverStopped) {
    receiverStopStartedAt = performance.now()
    await server.stop(true)
    receiverStopped = true
    receiverStopEndedAt = performance.now()
  }
  tcpProbeStartedAt = performance.now()
  const tcpResult = await new Promise<{ refused: boolean; code?: string }>((resolve) => {
    const socket = connect(port, "127.0.0.1")
    socket.once("connect", () => {
      socket.destroy()
      resolve({ refused: false })
    })
    socket.once("error", (error) => {
      socket.destroy()
      const code = "code" in error && typeof error.code === "string" ? error.code : undefined
      resolve({ refused: code === "ECONNREFUSED", code })
    })
  })
  tcpProbeEndedAt = performance.now()
  await write(`${root}/receiver-cleanup.json`, JSON.stringify({ stopped: receiverStopped, tcpRefused: tcpResult.refused, tcpCode: tcpResult.code, receiverStopStartedAt, receiverStopEndedAt, tcpProbeStartedAt, tcpProbeEndedAt }))
  return tcpResult.refused
}
process.once("SIGTERM", () => {
  void stopReceiver().then((refused) => {
    process.exitCode = refused ? 143 : 1
  })
})
process.once("SIGINT", () => {
  void stopReceiver().then((refused) => {
    process.exitCode = refused ? 130 : 1
  })
})

const fileCase = ["ROOT_FILE_OK", "CHAT_FILE_OK", "MESSAGES_FILE_OK", "RESPONSES_FILE_OK", "ROOT_FILE_EMPTY", "ROOT_FILE_REJECT"].includes(id)
const malformed = id === "ROOT_FILE_MALFORMED"
const wrongType = id === "ROOT_FILE_TYPE"
const metadataCase = id.startsWith("ROOT_METADATA_")
const custom = id === "ROOT_CUSTOM"
if (fileCase) {
  await write(credentialPath, JSON.stringify({
    type: "external_account",
    audience,
    subject_token_type: "urn:ietf:params:oauth:token-type:jwt",
    token_url: `${origin}/sts`,
    credential_source: { file: subjectPath, format: { type: "text" } },
  }))
}
if (malformed) await write(credentialPath, "{")
if (wrongType) await write(credentialPath, JSON.stringify({ type: "adc-unsupported" }))

const credential = fileCase || malformed || wrongType ? credentialPath : custom ? missingPath : id.endsWith("FILE_MISSING") ? missingPath : undefined
const env = {
  GCE_METADATA_HOST: `127.0.0.1:${port}`,
  METADATA_SERVER_DETECTION: "assume-present",
  ...(credential ? { GOOGLE_APPLICATION_CREDENTIALS: credential } : {}),
}
process.env.GCE_METADATA_HOST = env.GCE_METADATA_HOST
process.env.METADATA_SERVER_DETECTION = env.METADATA_SERVER_DETECTION
delete process.env.GOOGLE_APPLICATION_CREDENTIALS
if (credential) process.env.GOOGLE_APPLICATION_CREDENTIALS = credential

const facade = id.startsWith("CHAT_") ? GoogleVertexChat : id.startsWith("MESSAGES_") ? GoogleVertexMessages : id.startsWith("RESPONSES_") ? GoogleVertexResponses : GoogleVertex
const selected = facade.configure({
  project: "adc-project",
  baseURL: origin,
  location: "us-central1",
  ...(custom ? { auth: Auth.headers({ "x-adc-auth": "CUSTOM" }) } : {}),
}).model(id.startsWith("ROOT_") ? "gemini-2.5-flash" : "adc-model")
const input: Auth.AuthInput = {
  request: {}, method: "POST", url: `${origin}/probe`, body: "",
  headers: Headers.fromInput({ authorization: "OLD", "x-adc-keep": "KEEP" }),
}
let scopeCloseStartedAt = 0
const outcome = await Effect.runPromise(Effect.scoped(
  selected.route.auth.apply(input).pipe(
    Effect.provideService(ConfigProvider.ConfigProvider, ConfigProvider.fromEnv({ env })),
    Effect.result,
    Effect.tap(() => Effect.promise(async () => {
      scopeCloseStartedAt = performance.now()
      await write(`${root}/scope-start.json`, JSON.stringify({ startedAtEpochMs: Date.now(), scopeCloseStartedAt }))
    })),
  ),
))
const scopeCloseEndedAt = performance.now()
const scopeMs = scopeCloseEndedAt - scopeCloseStartedAt
const refused = await stopReceiver()

const projection = outcome._tag === "Success"
  ? { kind: "Success", headers: Object.fromEntries(Object.entries(outcome.success)) }
  : { kind: "Failure", tag: outcome.failure._tag, source: "source" in outcome.failure ? outcome.failure.source : undefined, message: outcome.failure.message }
const expected = id === "ROOT_CUSTOM"
  ? { kind: "Success", headers: { authorization: "OLD", "x-adc-keep": "KEEP", "x-adc-auth": "CUSTOM" } }
  : id.includes("MISSING") || id.includes("EMPTY") || id === "ROOT_FILE_REJECT" || malformed || wrongType
    ? { kind: "Failure", tag: "MissingCredentialError", source: "Google Application Default Credentials", message: "Missing auth credential: Google Application Default Credentials" }
    : { kind: "Success", headers: { authorization: `Bearer ${metadataCase ? "ADC_METADATA" : "ADC_TOKEN"}`, "x-adc-keep": "KEEP" } }
const expectedRequests = custom || id.endsWith("FILE_MISSING") || malformed || wrongType ? 0 : 1
const result = { id, expected, actual: projection, requests, expectedRequests, requestFailure, scopeMs, receiverStopped, tcpRefused: refused, tcpCode: refused ? "ECONNREFUSED" : "unexpected-connect", receiverStopStartedAt, receiverStopEndedAt, tcpProbeStartedAt, tcpProbeEndedAt, scopeCloseStartedAt, scopeCloseEndedAt }
await write(`${root}/result.json`, JSON.stringify(result))
