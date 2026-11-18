import { serve } from "bun"
import { Effect, Layer, Stream } from "effect"
import { Speech, SpeechClient } from "@opencode/ai"
import { Auth, RequestExecutor } from "@opencode/ai/route"
import { OpenAISpeech } from "@opencode/ai/protocols/openai-speech"
import { connect } from "node:net"

type Event = { type: string; chunk?: number[] }
type Result = {
  case: string
  protocol: string
  baseline: string
  requestCount: number
  request: { method: string | null; path: string | null; body: unknown }
  events: Event[]
  consumerOutcome: string | null
  firstEventAt: number | null
  consumerCompletedAt: number | null
  receiver: { port: number | null; heldAt: number | null; requestAbortedAt: number | null; bodyCancelledAt: number | null; stopStartedAt: number | null; stoppedAt: number | null }
  scope: { beforeDisposalAt: number | null; afterDisposalAt: number | null }
  refusal: { startedAt: number | null; completedAt: number | null; code: string | null }
  primaryError: { name: string; message: string } | null
  cleanupErrors: { stage: string; name: string; message: string }[]
  completedAt: number | null
}

function argument(flag: string) {
  const index = Bun.argv.indexOf(flag)
  const value = index === -1 ? undefined : Bun.argv[index + 1]
  if (!value || !value.startsWith("/")) throw new Error(`Expected absolute ${flag} path`)
  return value
}
const resultPath = argument("--result")
const lifecyclePath = argument("--lifecycle")
const now = () => Date.now()
const result: Result = {
  case: "MS07.CANCEL", protocol: "media:openai-speech", baseline: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
  requestCount: 0, request: { method: null, path: null, body: null }, events: [], consumerOutcome: null,
  firstEventAt: null, consumerCompletedAt: null,
  receiver: { port: null, heldAt: null, requestAbortedAt: null, bodyCancelledAt: null, stopStartedAt: null, stoppedAt: null },
  scope: { beforeDisposalAt: null, afterDisposalAt: null }, refusal: { startedAt: null, completedAt: null, code: null },
  primaryError: null, cleanupErrors: [], completedAt: null,
}
const cancelObserved = Promise.withResolvers<void>()
let cancelSeen = false
function observeCancel(kind: "requestAbortedAt" | "bodyCancelledAt") {
  if (result.receiver[kind] !== null) return
  result.receiver[kind] = now()
  if (!cancelSeen) {
    cancelSeen = true
    cancelObserved.resolve()
  }
}
function errorFields(value: unknown) {
  if (value instanceof Error) return { name: value.name, message: value.message }
  return { name: "UnknownError", message: String(value) }
}
async function writeMarker(event: "before-app-disposal" | "after-app-disposal", at: string) {
  const line = JSON.stringify({ event, at, pid: process.pid }) + "\n"
  if (event === "before-app-disposal") await Bun.write(lifecyclePath, line)
  else await Bun.write(lifecyclePath, (await Bun.file(lifecyclePath).text()) + line)
}
async function persist() {
  if (result.completedAt === null) result.completedAt = now()
  await Bun.write(resultPath, JSON.stringify(result))
}
async function refusal(port: number) {
  result.refusal.startedAt = now()
  await new Promise<void>((resolve) => {
    let settled = false
    const socket = connect({ host: "127.0.0.1", port })
    const finish = () => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      socket.removeAllListeners("error")
      socket.removeAllListeners("connect")
      socket.destroy()
      result.refusal.completedAt = now()
      resolve()
    }
    const timer = setTimeout(finish, 3000)
    socket.once("error", (error) => {
      if ("code" in error && typeof error.code === "string") result.refusal.code = error.code
      finish()
    })
    socket.once("connect", () => {
      result.cleanupErrors.push({ stage: "refusal", name: "UnexpectedConnection", message: "Server accepted a connection after stop" })
      finish()
    })
  })
}
function waitForCancel() {
  if (cancelSeen) return Promise.resolve(true)
  return new Promise<boolean>((resolve) => {
    const timer = setTimeout(() => resolve(false), 3000)
    void cancelObserved.promise.then(() => {
      clearTimeout(timer)
      resolve(true)
    })
  })
}

async function main() {
  const server = serve({
    hostname: "127.0.0.1", port: 0,
    async fetch(request) {
      result.requestCount += 1
      result.request.method = request.method
      result.request.path = new URL(request.url).pathname
      request.signal.addEventListener("abort", () => observeCancel("requestAbortedAt"), { once: true })
      try { result.request.body = await request.json() }
      catch (error) { result.cleanupErrors.push({ stage: "request-body", ...errorFields(error) }) }
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          result.receiver.heldAt = now()
          controller.enqueue(new TextEncoder().encode('data: {"type":"speech.audio.delta","audio":"AQI="}\n\n'))
        },
        cancel() { observeCancel("bodyCancelledAt") },
      })
      return new Response(body, { headers: { "content-type": "text/event-stream" } })
    },
  })
  const port = server.port
  let failed = false
  try {
    if (typeof port !== "number" || !Number.isInteger(port) || port <= 0 || port > 65535) throw new Error("Invalid local server port")
    result.receiver.port = port
    const client = SpeechClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))
    const model = OpenAISpeech.model({ id: "gpt-4o-mini-tts", baseURL: `http://127.0.0.1:${port}/v1`, auth: Auth.none })
    const request = Speech.request({ model, text: "Hi", voice: "alloy", format: "pcm" })
    const operation = Effect.gen(function* () {
      const chunks = yield* Speech.stream(request).pipe(
        Stream.tap(() => Effect.sync(() => { result.firstEventAt = now() })),
        Stream.take(1),
        Stream.runCollect,
      )
      result.events = Array.from(chunks, (item) => item.type === "audio-delta" ? { type: item.type, chunk: Array.from(item.chunk) } : { type: item.type })
      result.consumerCompletedAt = now()
      result.consumerOutcome = "success"
      yield* Effect.ignore(
        Effect.tryPromise({
          try: async () => {
            if (!await waitForCancel()) throw new Error("No receiver cancellation callback before deadline")
          },
          catch: (error) => {
            result.cleanupErrors.push({ stage: "cancel-deadline", ...errorFields(error) })
            return errorFields(error)
          },
        }),
      )
    }).pipe(
      Effect.ensuring(
        Effect.ignore(
          Effect.tryPromise({
            try: async () => {
              result.scope.beforeDisposalAt = now()
              await writeMarker("before-app-disposal", new Date(result.scope.beforeDisposalAt).toISOString())
            },
            catch: (error) => {
              result.cleanupErrors.push({ stage: "before-disposal-marker", ...errorFields(error) })
              return errorFields(error)
            },
          }),
        ),
      ),
    )
    try {
      await Effect.runPromise(Effect.scoped(operation).pipe(Effect.provide(client)))
    } catch (error) {
      failed = true
      result.primaryError = errorFields(error)
      result.consumerOutcome = "failure"
    } finally {
      result.scope.afterDisposalAt = now()
      try {
        await writeMarker("after-app-disposal", new Date(result.scope.afterDisposalAt).toISOString())
      } catch (error) {
        result.cleanupErrors.push({ stage: "after-disposal-marker", ...errorFields(error) })
      }
    }
  } finally {
    result.receiver.stopStartedAt = now()
    try { await Promise.resolve(server.stop(true)); result.receiver.stoppedAt = now() }
    catch (error) { result.cleanupErrors.push({ stage: "server-stop", ...errorFields(error) }); failed = true }
    if (typeof port === "number" && Number.isInteger(port) && port > 0 && port <= 65535) {
      try { await refusal(port) }
      catch (error) { result.cleanupErrors.push({ stage: "refusal", ...errorFields(error) }); failed = true }
    }
  }
  const body = result.request.body
  const expectedBody = new Map(Object.entries({ model: "gpt-4o-mini-tts", input: "Hi", voice: "alloy", response_format: "pcm", stream_format: "sse" }))
  const actualBody = body && typeof body === "object" ? new Map(Object.entries(body)) : new Map<string, unknown>()
  if (result.requestCount !== 1 || result.request.method !== "POST" || result.request.path !== "/v1/audio/speech" || actualBody.size !== expectedBody.size || Array.from(expectedBody).some(([key, value]) => actualBody.get(key) !== value)) failed = true
  if (result.events.length !== 1 || result.events[0]?.type !== "audio-delta" || JSON.stringify(result.events[0]?.chunk) !== "[1,2]") failed = true
  if (result.consumerOutcome !== "success" || result.primaryError || result.cleanupErrors.length || (!cancelSeen && result.receiver.requestAbortedAt === null && result.receiver.bodyCancelledAt === null)) failed = true
  result.completedAt = now()
  const ordered = [result.receiver.heldAt, result.firstEventAt, result.consumerCompletedAt, result.scope.beforeDisposalAt, result.scope.afterDisposalAt, result.receiver.stopStartedAt, result.receiver.stoppedAt, result.refusal.startedAt, result.refusal.completedAt, result.completedAt]
  const observedOrder = ordered.filter((at): at is number => at !== null)
  if (observedOrder.length !== ordered.length || !observedOrder.every((at, index, all) => index === 0 || at >= all[index - 1])) failed = true
  const cancelAt = [result.receiver.requestAbortedAt, result.receiver.bodyCancelledAt].filter((at): at is number => at !== null).sort((left, right) => left - right)[0] ?? null
  if (cancelAt === null || result.receiver.heldAt === null || result.scope.beforeDisposalAt === null || cancelAt < result.receiver.heldAt || cancelAt > result.scope.beforeDisposalAt || (result.consumerCompletedAt !== null && cancelAt - result.consumerCompletedAt > 3000) || result.refusal.code !== "ECONNREFUSED") failed = true
  try { await persist() }
  catch (error) { result.cleanupErrors.push({ stage: "result-write", ...errorFields(error) }); failed = true }
  if (failed) process.exitCode = 1
}

main().catch(async (error: unknown) => {
  result.primaryError = errorFields(error)
  process.exitCode = 1
  try { await persist() } catch { /* Result persistence is best effort after a failure. */ }
})
