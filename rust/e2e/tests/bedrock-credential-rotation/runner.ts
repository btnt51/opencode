import { Effect, ConfigProvider } from "effect"
import { Headers } from "effect/unstable/http"
import { AmazonBedrock } from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { serve, file, write } from "bun"
import { connect } from "node:net"

const root = process.env.OPENCODE_TEST_ROOT
if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
const caseRoot = `${root}/BEDROCK_ROTATION`
const bindings = {
  AWS_SHARED_CREDENTIALS_FILE: `${caseRoot}/rotation-aws-credentials.ini`,
  AWS_CONFIG_FILE: `${caseRoot}/rotation-aws-config.ini`,
  AWS_EC2_METADATA_DISABLED: "true",
  AWS_CONTAINER_CREDENTIALS_FULL_URI: "",
  AWS_CONTAINER_AUTHORIZATION_TOKEN: "ROTATION_CONTAINER_AUTH",
}
for (const [key, value] of Object.entries(bindings)) process.env[key] = value

function errorRecord(stage: string, error: unknown) {
  const value = error instanceof Error ? error : new Error(String(error))
  return { stage, name: value.name, message: value.message, code: "code" in value && typeof value.code === "string" ? value.code : null }
}

const allocatedSetupFiles: string[] = []
const setupFailurePath = `${caseRoot}/setup-failure.json`
try {
  for (const path of [bindings.AWS_SHARED_CREDENTIALS_FILE, bindings.AWS_CONFIG_FILE]) {
    if (await file(path).exists()) {
      const occupied = new Error("Owned AWS file destination already exists")
      Object.assign(occupied, { code: "EISDIR" })
      throw occupied
    }
    allocatedSetupFiles.push(path)
    await write(path, "")
  }
} catch (error) {
  const operationError = errorRecord("owned-aws-file-setup", error)
  const cleanupErrors: ReturnType<typeof errorRecord>[] = []
  for (const path of allocatedSetupFiles.reverse()) {
    try {
      await file(path).delete()
    } catch (cleanupError) {
      cleanupErrors.push(errorRecord("owned-aws-file-cleanup", cleanupError))
    }
  }
  const failure = {
    schemaVersion: 1,
    kind: "BEDROCK_SETUP_FAILURE",
    case: "BEDROCK_ROTATION",
    pid: process.pid,
    operationError,
    cleanupError: cleanupErrors[0] ?? null,
    cleanupErrors,
    completedAt: new Date().toISOString(),
  }
  try {
    if (await file(setupFailurePath).exists()) throw new Error("Setup failure evidence path already exists")
    await write(setupFailurePath, JSON.stringify(failure))
  } catch (recordError) {
    cleanupErrors.push(errorRecord("setup-failure-record", recordError))
  }
  process.exit(1)
}
const requests: {
  sequence: number
  receivedAtEpochMs: number
  method: string
  path: string
  query: string
  headers: Record<string, string>
  response: { status: 200; body: { AccessKeyId: string; SecretAccessKey: string; Token: string; Expiration: string }; completedAtEpochMs: number }
}[] = []
const credentials = [
  { AccessKeyId: "ROTATE_ACCESS_A", SecretAccessKey: "rotation-secret-A", Token: "ROTATE_SESSION_A", Expiration: "2099-01-01T00:00:00Z" },
  { AccessKeyId: "ROTATE_ACCESS_B", SecretAccessKey: "rotation-secret-B", Token: "ROTATE_SESSION_B", Expiration: "2099-01-01T00:00:00Z" },
]
const applications: {
  name: "initial" | "rotated"
  startedAtEpochMs: number
  completedAtEpochMs: number
  outcome: { status: "Success"; headers: Record<string, string> } | { status: "Failure"; error: { tag: string; message: string } }
  requestsSoFar: number
}[] = []
let operationError: { stage: string; name: string; message: string; code: string | null } | null = null
let cleanupError: { stage: string; name: string; message: string; code: string | null } | null = null
const cleanupErrors: { stage: string; name: string; message: string; code: string | null }[] = []
let receiverStopStartedAt = ""
let receiverStoppedAt = ""
let refusal = { startedAt: "", observedAt: "", code: "" }
const sameAuthDefinition: boolean[] = []
let receiver: ReturnType<typeof serve> | undefined
let port: number | undefined
const markerPath = `${caseRoot}/lifecycle.jsonl`
try {
  const allocatedReceiver = serve({
    hostname: "127.0.0.1",
    port: 0,
    async fetch(request) {
      const sequence = requests.length + 1
      const url = new URL(request.url)
      const receivedAtEpochMs = Date.now()
      const body = credentials[Math.min(sequence - 1, 1)]
      const response = Response.json(body)
      requests.push({ sequence, receivedAtEpochMs, method: request.method, path: url.pathname, query: url.search, headers: Object.fromEntries(request.headers), response: { status: 200, body, completedAtEpochMs: Date.now() } })
      await write(`${caseRoot}/requests.json`, JSON.stringify(requests))
      if (sequence > 2 || request.method !== "GET" || url.pathname !== "/credentials" || url.search !== "" || request.headers.get("authorization") !== "ROTATION_CONTAINER_AUTH") {
        throw new Error("Unexpected credential receiver request")
      }
      requests[sequence - 1].response.completedAtEpochMs = Date.now()
      await write(`${caseRoot}/requests.json`, JSON.stringify(requests))
      return response
    },
  })
  receiver = allocatedReceiver
  const candidatePort = allocatedReceiver.port
  if (typeof candidatePort !== "number" || !Number.isInteger(candidatePort) || candidatePort < 1 || candidatePort > 65535) throw new Error("Owned receiver has no valid TCP port")
  port = candidatePort
  bindings.AWS_CONTAINER_CREDENTIALS_FULL_URI = `http://127.0.0.1:${candidatePort}/credentials`
  process.env.AWS_CONTAINER_CREDENTIALS_FULL_URI = bindings.AWS_CONTAINER_CREDENTIALS_FULL_URI

  const model = AmazonBedrock.configure({ auth: "sigv4", region: "us-west-2", baseURL: `http://127.0.0.1:${candidatePort}` }).model("amazon.nova-pro-v1:0")
  const auth = model.route.auth
  const input: Auth.AuthInput = {
    request: {},
    method: "POST",
    url: `http://127.0.0.1:${candidatePort}/probe`,
    body: '{"rotation":"probe"}',
    headers: Headers.fromInput({ authorization: "OLD", "x-rotation-keep": "KEEP" }),
  }
  const applicationScope = Effect.scoped(Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.tryPromise({
      try: async () => {
        const marker = { event: "before-app-disposal", at: new Date().toISOString(), pid: process.pid }
        const previous = await file(markerPath).exists() ? await file(markerPath).text() : ""
        await write(markerPath, `${previous}${JSON.stringify(marker)}\n`)
      },
      catch: (error) => error,
    }).pipe(Effect.result, Effect.flatMap((result) => {
      if (result._tag === "Failure") cleanupErrors.push(errorRecord("before-app-disposal-marker", result.failure))
      return Effect.succeed(undefined)
    })))
    for (const application of ["initial", "rotated"] as const) {
      const sameDefinition = model.route.auth === auth
      sameAuthDefinition.push(sameDefinition)
      if (!sameDefinition) throw new Error("Auth definition identity changed")
      const startedAtEpochMs = Date.now()
      const outcome = yield* auth.apply(input).pipe(Effect.result)
      const completedAtEpochMs = Date.now()
      applications.push({
        name: application,
        startedAtEpochMs,
        completedAtEpochMs,
        outcome: outcome._tag === "Success"
          ? { status: "Success", headers: Object.fromEntries(Object.entries(outcome.success)) }
          : { status: "Failure", error: { tag: String(outcome.failure._tag), message: String(outcome.failure.message ?? "") } },
        requestsSoFar: requests.length,
      })
    }
  }).pipe(Effect.provideService(ConfigProvider.ConfigProvider, ConfigProvider.fromEnv({ env: bindings }))))
  const exit = await Effect.runPromiseExit(Effect.scoped(Effect.gen(function* () {
    yield* Effect.addFinalizer(() => Effect.tryPromise({
      try: async () => {
        const marker = { event: "after-app-disposal", at: new Date().toISOString(), pid: process.pid }
        const previous = await file(markerPath).exists() ? await file(markerPath).text() : ""
        await write(markerPath, `${previous}${JSON.stringify(marker)}\n`)
      },
      catch: (error) => error,
    }).pipe(Effect.result, Effect.flatMap((result) => {
      if (result._tag === "Failure") cleanupErrors.push(errorRecord("after-app-disposal-marker", result.failure))
      return Effect.succeed(undefined)
    })))
    yield* applicationScope
  })))
  if (exit._tag === "Failure") operationError = { stage: "scoped-operation", name: "EffectFailure", message: "Public authentication application failed", code: null }
} catch (error) {
  operationError = errorRecord("owned-operation", error)
} finally {
  const allocatedReceiver = receiver
  if (allocatedReceiver) {
    receiverStopStartedAt = new Date().toISOString()
    try {
      await Promise.resolve(allocatedReceiver.stop(true))
      receiverStoppedAt = new Date().toISOString()
    } catch (error) {
      cleanupError = errorRecord("receiver-stop", error)
      cleanupErrors.push(cleanupError)
      receiverStoppedAt = new Date().toISOString()
    }
    const refusalPort = port
    if (typeof refusalPort === "number") {
      refusal.startedAt = new Date().toISOString()
      await new Promise<void>((resolve, reject) => {
        const socket = connect(refusalPort, "127.0.0.1")
        let timeout: ReturnType<typeof setTimeout>
        const finish = (error?: Error) => {
          clearTimeout(timeout)
          socket.removeAllListeners()
          socket.destroy()
          if (error) reject(error)
          else resolve()
        }
        timeout = setTimeout(() => finish(new Error("Receiver refusal probe timed out")), 3000)
        socket.once("error", (error) => {
          if ("code" in error && error.code === "ECONNREFUSED") {
            refusal.code = error.code
            refusal.observedAt = new Date().toISOString()
            finish()
            return
          }
          finish(error)
        })
        socket.once("connect", () => finish(new Error("Receiver still accepts connections")))
      }).catch((error) => {
        cleanupError = errorRecord("receiver-refusal", error)
        cleanupErrors.push(cleanupError)
      })
    } else {
      cleanupErrors.push({ stage: "receiver-refusal", name: "InvalidPort", message: "No valid TCP port was available for the refusal probe", code: null })
    }
  }
}
if (!cleanupError && cleanupErrors.length > 0) cleanupError = cleanupErrors[0]

const result = {
  schemaVersion: 1,
  kind: "BEDROCK_CREDENTIAL_ROTATION",
  case: "BEDROCK_ROTATION",
  pid: process.pid,
  sameAuthDefinition,
  applications,
  requests,
  receiver: { port: port ?? null, stopStartedAt: receiverStopStartedAt, stoppedAt: receiverStoppedAt, refusal },
  operationError,
  cleanupError,
  cleanupErrors,
  completedAt: new Date().toISOString(),
}
await write(`${caseRoot}/result.json`, JSON.stringify(result))
if (operationError || cleanupError || cleanupErrors.length > 0) process.exitCode = 1
