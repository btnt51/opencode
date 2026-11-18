import { serve, write } from "bun"
import { Effect, Layer, Stream } from "effect"
import { LLM } from "@opencode/ai"
import { LLMClient, RequestExecutor } from "@opencode/ai/route"
import { OpenAIChat } from "@opencode/ai/protocols/openai-chat"
import { connect } from "node:net"
import { appendFile } from "node:fs/promises"

type ErrorValue = { name: string; message: string }

const args = Bun.argv.slice(2)
const resultIndex = args.indexOf("--result")
const lifecycleIndex = args.indexOf("--lifecycle")
const resultPath = resultIndex >= 0 ? args[resultIndex + 1] : undefined
const lifecyclePath = lifecycleIndex >= 0 ? args[lifecycleIndex + 1] : undefined

if (!resultPath || !lifecyclePath || args.length !== 4) {
  process.stderr.write("Expected --result ABS --lifecycle ABS\n")
  process.exit(1)
}

const now = () => Date.now()
const iso = (at: number) => new Date(at).toISOString()
const errorValue = (error: unknown): ErrorValue =>
  error instanceof Error
    ? { name: error.name, message: error.message }
    : { name: "UnknownError", message: typeof error === "string" ? error : "Unknown failure" }

const result = {
  case: "SC01.CANCEL",
  protocol: "protocol:openai-chat",
  baseline: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
  requestCount: 0,
  request: { method: "", path: "", body: null as unknown },
  events: [] as unknown[],
  consumerOutcome: "pending",
  firstEventAt: null as number | null,
  consumerCompletedAt: null as number | null,
  receiver: {
    port: 0,
    heldAt: null as number | null,
    requestAbortedAt: null as number | null,
    bodyCancelledAt: null as number | null,
    stopStartedAt: null as number | null,
    stoppedAt: null as number | null,
  },
  scope: { beforeDisposalAt: null as number | null, afterDisposalAt: null as number | null },
  refusal: { startedAt: null as number | null, completedAt: null as number | null, code: null as string | null },
  primaryError: null as ErrorValue | null,
  cleanupErrors: [] as { stage: string; name: string; message: string }[],
  completedAt: null as number | null,
}

const writeResult = async () => {
  result.completedAt = now()
  await Bun.write(resultPath, JSON.stringify(result))
}

let server: ReturnType<typeof serve> | undefined
let stopped = false

const sameJSON = (left: unknown, right: unknown): boolean => {
  if (left === right) return true
  if (typeof left !== "object" || left === null || typeof right !== "object" || right === null) return false
  if (Array.isArray(left) || Array.isArray(right)) {
    return Array.isArray(left) && Array.isArray(right) && left.length === right.length && left.every((value, index) => sameJSON(value, right[index]))
  }
  const leftEntries = Object.entries(left)
  const rightEntries = new Map(Object.entries(right))
  return leftEntries.length === rightEntries.size && leftEntries.every(([key, value]) => rightEntries.has(key) && sameJSON(value, rightEntries.get(key)))
}

const hasCancellation = () => result.receiver.requestAbortedAt !== null || result.receiver.bodyCancelledAt !== null
const waitForCancellation = async () => {
  const deadline = Date.now() + 3000
  while (!hasCancellation() && Date.now() < deadline) await new Promise((resolve) => setTimeout(resolve, 10))
  if (!hasCancellation()) throw new Error("No real cancellation callback was observed within 3 seconds")
}

const stopOwnedServer = async () => {
  if (!server || stopped) return
  result.receiver.stopStartedAt = now()
  await Promise.resolve(server.stop(true))
  result.receiver.stoppedAt = now()
  stopped = true
}

try {
  server = serve({
    hostname: "127.0.0.1",
    port: 0,
    fetch(request) {
      result.requestCount += 1
      result.request.method = request.method
      result.request.path = new URL(request.url).pathname
      request.signal.addEventListener("abort", () => {
        result.receiver.requestAbortedAt = now()
      })
      return (async () => {
        result.request.body = await request.json()
        result.receiver.heldAt = now()
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            controller.enqueue(new TextEncoder().encode(`data: ${JSON.stringify({ choices: [{ index: 0, delta: { role: "assistant", content: "Hello" }, finish_reason: null }] })}\n\n`))
          },
          cancel() {
            result.receiver.bodyCancelledAt = now()
          },
        })
        return new Response(body, { status: 200, headers: { "content-type": "text/event-stream" } })
      })()
    },
  })
  const port: unknown = server.port
  if (typeof port !== "number" || !Number.isInteger(port) || port <= 0 || port > 65535) throw new Error("Receiver did not bind a valid port")
  result.receiver.port = port

  const model = OpenAIChat.route.with({ endpoint: { baseURL: `http://127.0.0.1:${port}/v1` } }).model({ id: "gpt-4o-mini" })
  const request = LLM.request({
    id: "stream-cancel-reference-1",
    model,
    system: "You are concise.",
    prompt: "Say hello.",
    generation: { maxTokens: 20, temperature: 0 },
  })
  const client = LLMClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))
  const operation = Effect.scoped(Effect.gen(function* () {
    const events = yield* LLMClient.stream(request).pipe(
      Stream.take(1),
      Stream.runCollect,
      Effect.provide(client),
    )
    const collected = Array.from(events)
    if (collected.length !== 1 || collected[0]?.type !== "step-start" || collected[0]?.index !== 0) throw new Error("Consumer did not yield exactly the expected step-start event")
    result.events = collected
    result.firstEventAt = now()
    result.consumerOutcome = "success"
    result.consumerCompletedAt = now()
    yield* Effect.tryPromise({ try: waitForCancellation, catch: (error) => error })
    yield* Effect.ensuring(
      Effect.void,
      Effect.tryPromise({
        try: async () => {
          const at = now()
          await write(lifecyclePath, `${JSON.stringify({ event: "before-app-disposal", at: iso(at), pid: process.pid })}\n`)
          result.scope.beforeDisposalAt = at
        },
        catch: (error) => {
          result.cleanupErrors.push({ stage: "before-disposal-marker", ...errorValue(error) })
          return error
        },
      }).pipe(Effect.ignore),
    )
  }))

  await Effect.runPromise(operation)
  const afterDisposalAt = now()
  try {
    await appendFile(lifecyclePath, `${JSON.stringify({ event: "after-app-disposal", at: iso(afterDisposalAt), pid: process.pid })}\n`)
    result.scope.afterDisposalAt = afterDisposalAt
  } catch (error) {
    result.cleanupErrors.push({ stage: "after-disposal-marker", ...errorValue(error) })
  }
  const expectedBody = {
    model: "gpt-4o-mini",
    messages: [{ role: "system", content: "You are concise." }, { role: "user", content: "Say hello." }],
    stream: true,
    stream_options: { include_usage: true },
    max_completion_tokens: 20,
    temperature: 0,
    store: false,
  }
  if (result.requestCount !== 1 || result.request.method !== "POST" || result.request.path !== "/v1/chat/completions" || !sameJSON(result.request.body, expectedBody)) throw new Error("Observed request did not match the public request contract")
  if (result.events.length !== 1) throw new Error("Consumer did not yield exactly one event")
  if (result.consumerOutcome !== "success") throw new Error("Consumer did not complete successfully")

  await stopOwnedServer()

  result.refusal.startedAt = now()
  const refusal = await new Promise<string>((resolve, reject) => {
    const socket = connect({ host: "127.0.0.1", port: result.receiver.port })
    const timer = setTimeout(() => {
      socket.destroy()
      reject(new Error("TCP refusal check timed out"))
    }, 3000)
    socket.once("connect", () => {
      clearTimeout(timer)
      socket.destroy()
      reject(new Error("Receiver still accepted TCP connections after stop"))
    })
    socket.once("error", (error) => {
      clearTimeout(timer)
      socket.destroy()
      const code = "code" in error && typeof error.code === "string" ? error.code : ""
      if (code === "ECONNREFUSED") resolve(code)
      else reject(error)
    })
  })
  result.refusal.code = refusal
  result.refusal.completedAt = now()
} catch (error) {
  result.primaryError = errorValue(error)
} finally {
  if (server) {
    try {
      await stopOwnedServer()
    } catch (error) {
      result.cleanupErrors.push({ stage: "receiver-stop", ...errorValue(error) })
    }
  }
  try {
    await writeResult()
  } catch (error) {
    process.stderr.write(`Could not persist result: ${errorValue(error).message}\n`)
    process.exitCode = 1
  }
}

if (result.primaryError || result.cleanupErrors.length || !hasCancellation() || result.refusal.code !== "ECONNREFUSED") process.exitCode = 1
