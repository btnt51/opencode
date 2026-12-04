import { Effect, Exit, Layer, Scope, Stream } from "effect"
import { Socket } from "effect/unstable/socket"
import { LLMClient } from "@opencode/ai/route"
import { request } from "@opencode/ai/llm"
import { RequestExecutor } from "@opencode/ai/route/executor"
import { OpenAIResponses } from "@opencode/ai/protocols/openai-responses"
import { AIError, InvalidProviderOutputError } from "@opencode/ai/schema/index"
import type { Usage } from "@opencode/ai/schema/index"
import { WebSocketTransport } from "@opencode/ai/route/transport/index"
import type { ChannelCheckpoint, WebSocketChannelExecutor, WebSocketConnection } from "@opencode/ai/route/transport/index"

type Envelope = Record<string, unknown> & { id: string | number; op: string }
type Message = { role: "user" | "assistant" | "system"; content: string }
type Channel = { scope: Scope.Closeable; connection?: WebSocketConnection; checkpoint?: ChannelCheckpoint; url?: string }
const layer = LLMClient.layer.pipe(Layer.provide(RequestExecutor.fetchLayer))
const object = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value)
const messages = (value: unknown): value is Message[] => Array.isArray(value) && value.every((message) =>
  object(message) && ["user", "assistant", "system"].includes(String(message.role)) && typeof message.content === "string")

// Rust owns admission, retries, counters, and history. This owner only retains
// provider sockets and opaque checkpoints, and executes one physical exchange.
export function modelWebSocket(send: (value: unknown) => Promise<void>) {
  const channels = new Map<string, Channel>()
  const running = new Map<string | number, { session: string; abort: AbortController; done: Promise<void> }>()
  let closed = false
  const closeChannel = async (session: string) => {
    const channel = channels.get(session)
    if (!channel) return
    channels.delete(session)
    await Effect.runPromise(Scope.close(channel.scope, Exit.void))
  }
  const perform = async (envelope: Envelope, session: string, signal: AbortSignal) => {
    if (envelope.mode === "rotate") await closeChannel(session)
    let channel = channels.get(session)
    if (!channel) {
      channel = { scope: await Effect.runPromise(Scope.make()) }
      channels.set(session, channel)
    }
    if (envelope.mode !== "normal") channel.checkpoint = undefined
    const owner = channel
    let content = ""
    let finished = false
    let usage: Usage | undefined
    const executor: WebSocketChannelExecutor = {
      execute: (exchange) => Effect.gen(function* () {
        if (owner.connection && owner.url !== exchange.connect.url) {
          yield* owner.connection.close
          owner.connection = undefined
          owner.checkpoint = undefined
        }
        if (!owner.connection) {
          const connection = yield* WebSocketTransport.open(exchange.connect).pipe(
            Effect.provideService(Socket.WebSocketConstructor, (url) => new WebSocket(url)),
          )
          owner.connection = connection
          owner.url = exchange.connect.url
          yield* Scope.addFinalizer(owner.scope, connection.close)
        }
        const connection = owner.connection
        const create = yield* exchange.driver.create(owner.checkpoint)
        if (create.mode === "full") owner.checkpoint = undefined
        yield* connection.sendText(create.message)
        let staged: ChannelCheckpoint | undefined
        return {
          frames: connection.messages.pipe(
            Stream.map((frame) => WebSocketTransport.messageText(frame, new TextDecoder())),
            Stream.mapEffect((frame) => exchange.driver.observe(create, frame)),
            Stream.takeUntil((observation) => observation.type !== "frame"),
            Stream.mapEffect((observation) => {
              if ("error" in observation) return Effect.fail(observation.error)
              if (observation.type === "completed") staged = observation.checkpoint
              return Effect.succeed(observation.frame)
            }),
          ),
          complete: Effect.sync(() => { owner.checkpoint = staged }),
        }
      }),
    }
    const model = OpenAIResponses.route.with({ endpoint: { baseURL: String(envelope.url), path: "" } }).model({ id: String(envelope.model) })
    // Per-request guidance belongs outside the persisted conversation prefix.
    // The provider driver still decides whether the complete request is compatible.
    const input = request({ model, system: typeof envelope.instructions === "string" ? envelope.instructions : undefined, messages: envelope.messages as Message[], generation: { maxTokens: 256 }, cache: "none" })
    const result = await Effect.runPromise(
      LLMClient.stream(input, { webSocket: executor }).pipe(
        Stream.runForEach((event) => Effect.sync(() => {
          if (event.type === "text-delta") content += event.text
          if (Buffer.byteLength(content) > 512 * 1024) throw new Error("Output limit")
          if (event.type === "finish") {
            finished = true
            usage = event.usage
          }
        })),
        Effect.flatMap(() => finished ? Effect.void : Effect.fail(new AIError({ reason: new InvalidProviderOutputError({ message: "Missing completion" }) }))),
        Effect.match({ onSuccess: () => ({ content, completed: true, usage }), onFailure: (error) => {
          const reason = error.reason
          // Recovery is the actual Responses continuation driver's typed result.
          const recovery = reason._tag === "Transport" ? reason.recovery : undefined
          return { content, completed: false, failure: {
            code: "PROVIDER_FAILED",
            error: { type: `provider.${reason._tag}`, message: reason.message, status: reason.http?.status },
            kind: { type: recovery === "retry-full" || recovery === "rotate-and-retry-full" ? "provider" : "terminal", retryable: false, interruptedStream: false,
              rejection: recovery === "retry-full" ? "full" : recovery === "rotate-and-retry-full" ? "rotate" : null },
          } }
        } }),
        Effect.provide(layer),
      ), { signal },
    )
    return result
  }
  return {
    async close() {
      closed = true
      for (const work of running.values()) work.abort.abort()
      await Promise.allSettled([...running.values()].map((work) => work.done))
      await Promise.allSettled([...channels.keys()].map(closeChannel))
    },
    async request(request: Envelope) {
      if (request.op === "model.ws.cancel") {
        running.get(request.requestID as string | number)?.abort.abort()
        return
      }
      if (request.op !== "model.ws.exchange") return false
      if (closed || typeof request.session !== "string" || !request.session.length || typeof request.model !== "string" || !request.model.length ||
        typeof request.url !== "string" || !URL.canParse(request.url) || !["http:", "https:"].includes(new URL(request.url).protocol) ||
        !["normal", "full", "rotate"].includes(String(request.mode)) || !messages(request.messages) ||
        (request.instructions !== undefined && request.instructions !== null && typeof request.instructions !== "string") ||
        [...running.values()].some((work) => work.session === request.session)) {
        await send({ id: request.id, ok: false, error: { code: "INVALID_REQUEST" } })
        return true
      }
      const work = { session: request.session, abort: new AbortController(), done: Promise.resolve() }
      running.set(request.id, work)
      work.done = (async () => {
        try {
          const result = await perform(request, work.session, work.abort.signal)
          await send({ id: request.id, ok: true, result })
        } catch {
          await closeChannel(work.session)
          await send({ id: request.id, ok: false, error: { code: work.abort.signal.aborted ? "INTERRUPTED" : "PROVIDER_FAILED" } })
        } finally { running.delete(request.id) }
      })()
      return true
    },
  }
}
