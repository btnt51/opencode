import { Effect, ConfigProvider } from "effect"
import { Headers } from "effect/unstable/http"
import { GoogleVertex } from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { serve, file, write } from "bun"
import { connect } from "node:net"

const caseName = "ADC_RENEWAL"
const subject = "ADC_SUBJECT"
const audience = "//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr"
const subjectType = "urn:ietf:params:oauth:token-type:jwt"
const tokenType = "urn:ietf:params:oauth:token-type:access_token"

type RequestRecord = {
  sequence: number
  receivedAtEpochMs: number
  method: string
  path: string
  query: string
  headers: Record<string, string>
  bodyText: string
  response: { status: number; body: string; completedAtEpochMs: number }
}

const epoch = () => Date.now()
const iso = (value: number) => new Date(value).toISOString()
const errorRecord = (stage: string, error: unknown) => ({
  stage,
  name: error instanceof Error ? error.name : "Error",
  message: error instanceof Error ? error.message : String(error),
  code: error instanceof Error && "code" in error && typeof error.code === "string" ? error.code : null,
})

async function main() {
  const [operation, resultPath, lifecyclePath, ownedDirectory] = Bun.argv.slice(2)
  if (operation !== caseName || !resultPath || !lifecyclePath || !ownedDirectory) {
    throw new Error("expected ADC_RENEWAL <result> <lifecycle> <owned-directory>")
  }
  const requests: RequestRecord[] = []
  const sameAuthDefinition: boolean[] = []
  const lifecycle: { event: string; at: string; pid: number }[] = []
  const cleanupErrors: ReturnType<typeof errorRecord>[] = []
  let operationError: ReturnType<typeof errorRecord> | null = null
  let cleanupError: ReturnType<typeof errorRecord> | null = null
  let server: ReturnType<typeof serve> | undefined
  let stopStartedAt: number | undefined
  let stoppedAt: number | undefined
  let refusal: { startedAt: string; observedAt: string; code: "ECONNREFUSED" } | undefined
  let port: number | undefined
  const applications: {
    name: "initial" | "renewed" | "cached"
    startedAtEpochMs: number
    completedAtEpochMs: number
    outcome: { _tag: "Success"; headers: Record<string, string> } | { _tag: "Failure"; error: { _tag: string; message: string; source: string | null } }
    requestsSoFar: number
  }[] = []
  let waitStartedAtEpochMs: number | null = null
  let waitCompletedAtEpochMs: number | null = null
  const pid = process.pid
  const credentialPath = `${ownedDirectory}/adc-credentials.json`
  const subjectPath = `${ownedDirectory}/adc-subject.txt`
  const writeEvidence = async (path: string, value: unknown) => {
    await write(path, JSON.stringify(value, null, 2))
  }
  const normalizeOwnedError = (stage: string, cause: unknown) => errorRecord(stage, cause)
  const recordCleanupFailure = (failure: ReturnType<typeof errorRecord>) => {
    cleanupError ??= failure
    cleanupErrors.push(failure)
  }
  const markLifecycle = (event: string, stage: string) => {
    return Effect.tryPromise({
      try: async () => {
        lifecycle.push({ event, at: new Date().toISOString(), pid })
        const markerText = `${lifecycle.map((item) => JSON.stringify(item)).join("\n")}\n`
        const markerPath = lifecyclePath
        await write(markerPath, markerText)
      },
      catch: (cause) => normalizeOwnedError(stage, cause),
    })
  }
  const bindings: Record<string, string> = {}
  const serverHandle = serve({
    hostname: "127.0.0.1",
    port: 0,
    async fetch(request) {
      const receivedAtEpochMs = epoch()
      const url = new URL(request.url)
      const bodyText = await request.text()
      const headers = Object.fromEntries(request.headers.entries())
      const sequence = requests.length + 1
      let responseBody = ""
      let status = 200
      const form = new URLSearchParams(bodyText)
      const keys = [...form.keys()]
      const uniqueKeys = new Set(keys)
      const expected = new Map([
        ["grant_type", "urn:ietf:params:oauth:grant-type:token-exchange"],
        ["audience", audience],
        ["requested_token_type", tokenType],
        ["subject_token_type", subjectType],
        ["subject_token", subject],
        ["scope", "https://www.googleapis.com/auth/cloud-platform"],
      ])
      if (
        request.method !== "POST" || url.pathname !== "/sts" || url.search !== "" ||
        headers.authorization !== undefined || headers.Authorization !== undefined ||
        keys.length !== 6 || uniqueKeys.size !== 6 || uniqueKeys.size !== expected.size ||
        [...expected].some(([key, value]) => form.get(key) !== value)
      ) {
        status = 400
        responseBody = JSON.stringify({ error: "unexpected STS request" })
      } else {
        const token = sequence === 1 ? "ADC_RENEW_1" : "ADC_RENEW_2"
        responseBody = JSON.stringify({
          access_token: token,
          token_type: "Bearer",
          expires_in: sequence === 1 ? 1 : 3600,
          issued_token_type: tokenType,
        })
      }
      const response = new Response(responseBody, { status, headers: { "content-type": "application/json" } })
      requests.push({
        sequence, receivedAtEpochMs, method: request.method, path: url.pathname, query: url.search,
        headers, bodyText, response: { status, body: responseBody, completedAtEpochMs: epoch() },
      })
      return response
    },
  })
  server = serverHandle
  const portValue: unknown = serverHandle.port
  try {
    if (typeof portValue !== "number" || !Number.isInteger(portValue) || portValue < 1 || portValue > 65535) throw new Error("receiver did not provide a valid bound port")
    const receiverPort = portValue
    port = receiverPort
    const origin = `http://127.0.0.1:${receiverPort}`
    const credential = {
      type: "external_account",
      audience: "//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr",
      subject_token_type: subjectType,
      token_url: `${origin}/sts`,
      credential_source: { file: subjectPath, format: { type: "text" } },
    }
    await write(subjectPath, subject)
    await write(credentialPath, JSON.stringify(credential))
    bindings.GOOGLE_APPLICATION_CREDENTIALS = credentialPath
    bindings.GCE_METADATA_HOST = `127.0.0.1:${receiverPort}`
    bindings.METADATA_SERVER_DETECTION = "assume-present"
    Object.assign(process.env, bindings)
    const model = GoogleVertex.configure({ project: "adc-renew-project", baseURL: origin, location: "us-central1" }).model("gemini-2.5-flash")
    const auth = model.route.auth
    const input: Auth.AuthInput = {
      request: {}, method: "POST", url: `${origin}/probe`, body: "",
      headers: Headers.fromInput({ authorization: "OLD", "x-adc-keep": "KEEP" }),
    }
    const operation = Effect.gen(function* () {
        const apply = (name: "initial" | "renewed" | "cached") => Effect.gen(function* () {
          sameAuthDefinition.push(model.route.auth === auth)
          const startedAtEpochMs = epoch()
          const outcome = yield* auth.apply(input).pipe(Effect.result)
          const completedAtEpochMs = epoch()
          applications.push({
            name, startedAtEpochMs, completedAtEpochMs,
            outcome: outcome._tag === "Success"
              ? { _tag: "Success", headers: Object.fromEntries(Object.entries(outcome.success)) }
              : { _tag: "Failure", error: { _tag: outcome.failure._tag, message: outcome.failure.message, source: "source" in outcome.failure && typeof outcome.failure.source === "string" ? outcome.failure.source : null } },
            requestsSoFar: requests.length,
          })
        })
        yield* apply("initial")
        waitStartedAtEpochMs = epoch()
        yield* Effect.sleep("1100 millis")
        waitCompletedAtEpochMs = epoch()
        yield* apply("renewed")
        yield* apply("cached")
        return undefined
    })
    const program = Effect.scoped(
      Effect.ensuring(
        operation.pipe(Effect.provideService(ConfigProvider.ConfigProvider, ConfigProvider.fromEnv({ env: bindings }))),
        markLifecycle("before-app-disposal", "before-app-disposal").pipe(
          Effect.result,
          Effect.map((outcome) => {
            if (outcome._tag === "Failure") recordCleanupFailure(outcome.failure)
            return undefined
          }),
        ),
      ),
    )
    const exit = await Effect.runPromiseExit(program)
    if (exit._tag === "Failure") operationError = { stage: "operation", name: "EffectFailure", message: "The public auth operation failed", code: null }
    await Effect.runPromise(markLifecycle("after-app-disposal", "after-app-disposal").pipe(
      Effect.result,
      Effect.map((outcome) => {
        if (outcome._tag === "Failure") recordCleanupFailure(outcome.failure)
        return undefined
      }),
    ))
  } catch (error) {
    operationError = errorRecord("operation", error)
  } finally {
    stopStartedAt = epoch()
    try {
      if (!server) throw new Error("receiver was unavailable for stop")
      await Promise.resolve(server.stop(true))
      stoppedAt = epoch()
    } catch (error) {
      recordCleanupFailure(normalizeOwnedError("receiver-stop", error))
    }
    try {
      const stoppedPort = port
      if (typeof stoppedPort !== "number") throw new Error("receiver port was unavailable for refusal check")
      const startedAtEpochMs = epoch()
      await new Promise<void>((resolve, reject) => {
        const socket = connect({ host: "127.0.0.1", port: stoppedPort })
        const probeTimeoutMs = 2900
        let settled = false
        const finish = (error?: Error) => {
          if (settled) return
          settled = true
          clearTimeout(deadlineTimer)
          let timeoutResetError: Error | undefined
          try {
            socket.setTimeout(0)
          } catch (cause) {
            timeoutResetError = cause instanceof Error ? cause : new Error("socket timeout reset failed")
          }
          socket.removeListener("error", onError)
          socket.removeListener("connect", onConnect)
          socket.removeListener("timeout", onTimeout)
          socket.removeListener("close", onClose)
          socket.destroy()
          if (error ?? timeoutResetError) reject(error ?? timeoutResetError)
          else resolve()
        }
        const onError = (error: NodeJS.ErrnoException) => {
          if (error.code === "ECONNREFUSED") finish()
          else finish(error)
        }
        const onConnect = () => finish(new Error("receiver still accepted connections"))
        const onTimeout = () => finish(new Error("receiver refusal probe timed out"))
        const onClose = () => finish(new Error("receiver refusal probe closed without ECONNREFUSED"))
        const deadlineTimer = setTimeout(() => finish(new Error("receiver refusal probe deadline elapsed")), probeTimeoutMs)
        try {
          socket.once("error", onError)
          socket.once("connect", onConnect)
          socket.once("timeout", onTimeout)
          socket.once("close", onClose)
          socket.setTimeout(probeTimeoutMs)
        } catch (cause) {
          finish(cause instanceof Error ? cause : new Error("receiver refusal probe setup failed"))
        }
      })
      const observedAtEpochMs = epoch()
      if (observedAtEpochMs - startedAtEpochMs > 3000) throw new Error("receiver refusal probe exceeded three seconds")
      refusal = { startedAt: iso(startedAtEpochMs), observedAt: iso(observedAtEpochMs), code: "ECONNREFUSED" }
    } catch (error) {
      recordCleanupFailure(normalizeOwnedError("receiver-refusal", error))
    }
  }
  const result = {
    schemaVersion: 1,
    kind: "VERTEX_ADC_RENEWAL",
    case: caseName,
    pid,
    sameAuthDefinition,
    applications,
    realWait: { startedAtEpochMs: waitStartedAtEpochMs, completedAtEpochMs: waitCompletedAtEpochMs },
    requests,
    receiver: { port: port ?? null, stopStartedAt: stopStartedAt === undefined ? null : iso(stopStartedAt), stoppedAt: stoppedAt === undefined ? null : iso(stoppedAt), refusal: refusal ?? null },
    operationError,
    cleanupError,
    cleanupErrors,
    completedAt: new Date().toISOString(),
  }
  await writeEvidence(resultPath, result)
  process.exitCode = operationError || cleanupError ? 1 : 0
}

await main()
