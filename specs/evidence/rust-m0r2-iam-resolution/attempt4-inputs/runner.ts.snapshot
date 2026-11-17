import { AmazonBedrock, AmazonBedrockMantle } from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { ConfigProvider, Effect } from "effect"
import { Headers } from "effect/unstable/http"
import { serve, write } from "bun"
import { createConnection } from "node:net"

function casesRecord(
  selector: "BD" | "MR" | "MC",
  values: { static?: boolean; session?: boolean; profile?: boolean; ecs?: boolean; invalidEcs?: boolean },
) {
  return { selector, ...values }
}

const cases = {
  BD_STATIC: casesRecord("BD", { static: true }),
  BD_STATIC_SESSION: casesRecord("BD", { static: true, session: true }),
  BD_ENV: casesRecord("BD", {}),
  BD_PROFILE: casesRecord("BD", { profile: true }),
  BD_ECS: casesRecord("BD", { ecs: true }),
  BD_EMPTY: casesRecord("BD", {}),
  BD_INVALID_ECS: casesRecord("BD", { ecs: true, invalidEcs: true }),
  MR_STATIC: casesRecord("MR", { static: true }),
  MR_STATIC_SESSION: casesRecord("MR", { static: true, session: true }),
  MR_ENV: casesRecord("MR", {}),
  MR_PROFILE: casesRecord("MR", { profile: true }),
  MR_ECS: casesRecord("MR", { ecs: true }),
  MR_EMPTY: casesRecord("MR", {}),
  MR_INVALID_ECS: casesRecord("MR", { ecs: true, invalidEcs: true }),
  MC_STATIC: casesRecord("MC", { static: true }),
  MC_ECS: casesRecord("MC", { ecs: true }),
}

const caseID = Bun.argv[2]
const evidencePath = process.env.IAM_EVIDENCE_PATH
const scopeStartPath = process.env.IAM_SCOPE_START
const scopeEndPath = process.env.IAM_SCOPE_END
if (!caseID || !evidencePath || !scopeStartPath || !scopeEndPath) throw new Error("missing case ID or evidence path")

const definition = Object.entries(cases).find(([id]) => id === caseID)?.[1]
if (!definition) throw new Error("unknown case ID")

let credentialRequests = 0
let modelRequests = 0
const receiverRequests: { method: string; path: string; query: string; authorization?: string }[] = []
const receiver = serve({
  hostname: "127.0.0.1",
  port: 0,
  fetch(request) {
    const url = new URL(request.url)
    receiverRequests.push({ method: request.method, path: url.pathname, query: url.search, authorization: request.headers.get("authorization") ?? undefined })
    if (url.pathname === "/credentials") {
      credentialRequests++
      const valid = request.method === "GET" &&
        url.search === "" &&
        request.headers.get("authorization") === "OWNED_CONTAINER_TOKEN"
      if (!valid) return new Response("unexpected credentials request", { status: 400 })
      return new Response(JSON.stringify(definition.invalidEcs
        ? { Code: "IAM_INVALID", Message: "missing credential fields" }
        : {
            AccessKeyId: "IAM_CONTAINER",
            SecretAccessKey: "container-secret",
            Token: "IAM_CONTAINER_SESSION",
            Expiration: "2099-01-01T00:00:00Z",
          }), { status: 200, headers: { "content-type": "application/json" } })
    }
    modelRequests++
    return new Response("model request is outside this test", { status: 404 })
  },
})

const origin = `http://127.0.0.1:${receiver.port}`
if (definition.ecs) process.env.AWS_CONTAINER_CREDENTIALS_FULL_URI = `${origin}/credentials`
const options = {
  auth: "sigv4",
  baseURL: origin,
  region: "us-west-2",
  ...(definition.static ? {
    credentials: {
      region: "eu-west-3",
      accessKeyId: "IAM_STATIC",
      secretAccessKey: "static-secret",
      ...(definition.session ? { sessionToken: "IAM_STATIC_SESSION" } : {}),
    },
  } : {}),
  ...(definition.profile ? { profile: "iam-owned" } : {}),
} satisfies AmazonBedrock.Config & AmazonBedrockMantle.Config
const provider = definition.selector === "BD"
  ? AmazonBedrock.configure(options).model("amazon.nova-pro-v1:0")
  : definition.selector === "MR"
    ? AmazonBedrockMantle.configure(options).responses("amazon.nova-pro-v1:0")
    : AmazonBedrockMantle.configure(options).chat("amazon.nova-pro-v1:0")

const input: Auth.AuthInput = {
  request: {},
  method: "POST",
  url: `${origin}/probe`,
  body: '{"iam":"probe"}',
  headers: Headers.fromInput({ authorization: "OLD", "x-iam-keep": "KEEP" }),
}

const boundPort = receiver.port
const syntheticBindings = Object.fromEntries(Object.entries(process.env).filter((entry): entry is [string, string] => entry[1] !== undefined))
const applied = Effect.result(provider.route.auth.apply(input)).pipe(
  Effect.provideService(ConfigProvider.ConfigProvider, ConfigProvider.fromEnv({ env: syntheticBindings })),
)
const scoped = Effect.scoped(applied.pipe(
  Effect.ensuring(Effect.promise(async () => {
    await write(scopeStartPath, JSON.stringify({ caseID, startedAtEpochMs: Date.now() }))
  })),
))
const settlement = await Effect.runPromise(scoped).then(
  (outcome) => ({ outcome }),
  () => ({ rejected: true }),
)
const scopeCloseEndMs = Date.now()
await write(scopeEndPath, JSON.stringify({ caseID, closedAtEpochMs: scopeCloseEndMs }))
if (typeof boundPort !== "number") throw new Error("receiver did not bind a numeric port")
await receiver.stop(true)
const receiverStoppedAtMs = Date.now()
const tcpProbe = await probeRefused(boundPort)
const outcome = "outcome" in settlement ? settlement.outcome : undefined
const startMarker: unknown = await Bun.file(scopeStartPath).json()
const scopeCloseStartMs = typeof startMarker === "object" && startMarker !== null && "startedAtEpochMs" in startMarker && typeof startMarker.startedAtEpochMs === "number"
  ? startMarker.startedAtEpochMs
  : undefined
const scopeMarkers = { scopeCloseStartMs, scopeCloseEndMs }
const captures = outcome && typeof outcome === "object" && "_tag" in outcome && outcome._tag === "Success"
  ? Object.fromEntries(Object.entries(outcome.success))
  : undefined
const safeError = outcome && typeof outcome === "object" && "_tag" in outcome && outcome._tag === "Failure"
  ? {
      _tag: outcome.failure._tag,
      reason: "reason" in outcome.failure && outcome.failure.reason && typeof outcome.failure.reason === "object"
        ? { _tag: "_tag" in outcome.failure.reason ? outcome.failure.reason._tag : undefined,
            message: "message" in outcome.failure.reason ? outcome.failure.reason.message : undefined }
        : undefined,
    }
  : undefined
const record = {
  caseID,
  input: { selector: definition.selector, method: input.method, url: input.url, body: input.body, headers: Object.fromEntries(Object.entries(input.headers)) },
  receiver: { port: boundPort, credentialRequests, modelRequests, receiverStoppedAtMs, requests: receiverRequests },
  scopeMarkers,
  tcpProbe,
  outcome: outcome && typeof outcome === "object" && "_tag" in outcome ? outcome._tag : "Rejected",
  captures,
  error: safeError,
}
await write(evidencePath, JSON.stringify(record))
console.log(JSON.stringify(record))

async function probeRefused(port: number) {
  return await new Promise<{ code?: string; listenerRefusedAtMs: number }>((resolve) => {
    const socket = createConnection({ host: "127.0.0.1", port })
    const timer = setTimeout(() => {
      socket.destroy()
      resolve({ code: "TIMEOUT", listenerRefusedAtMs: Date.now() })
    }, 2000)
    socket.once("connect", () => {
      clearTimeout(timer)
      socket.destroy()
      resolve({ code: "CONNECTED", listenerRefusedAtMs: Date.now() })
    })
    socket.once("error", (error) => {
      clearTimeout(timer)
      resolve({ code: tcpErrorCode(error), listenerRefusedAtMs: Date.now() })
    })
  })
}

function tcpErrorCode(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null || !("code" in error)) return undefined
  return typeof error.code === "string" ? error.code : undefined
}

