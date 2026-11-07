import type { Client } from "@opencode/ai/promise"
import type { LanguageModel } from "@opencode/ai/schema/index"
import type { RequestInput } from "@opencode/ai/llm"

type Envelope = Record<string, unknown> & { id: string | number; op: string }
const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value)
const nonempty = (value: unknown): value is string => typeof value === "string" && value.length > 0
const integer = (value: unknown, max: number) =>
  value === undefined || (Number.isInteger(value) && Number(value) >= 1 && Number(value) <= max)
const url = (value: unknown) =>
  typeof value === "string" && URL.canParse(value) && ["http:", "https:"].includes(new URL(value).protocol)

export function generation(
  send: (value: unknown) => Promise<void>,
  fail: (id: unknown, code: string, error: unknown) => Promise<void>,
) {
  const models = new Map<string, LanguageModel>()
  let ai: Client | undefined
  let running:
    | { id: string; handle: string; abort: AbortController; done: Promise<void>; cancelled: boolean }
    | undefined
  const reply = (id: unknown, result: unknown) => send({ id, ok: true, result })
  const stop = async () => {
    if (!running) return
    running.cancelled = true
    running.abort.abort()
    await bounded(running.done)
  }
  return {
    async close() {
      await stop()
      models.clear()
      if (ai) await bounded(ai.dispose())
      ai = undefined
    },
    async request(request: Envelope, opened: boolean) {
      if (!["model.create", "model.release", "stream.start", "stream.cancel"].includes(request.op)) return false
      const valid =
        request.op === "model.create"
          ? ["openai-compatible", "openrouter"].includes(String(request.provider)) &&
            nonempty(request.modelID) &&
            settings(request.settings) &&
            (request.provider !== "openai-compatible" || url(request.settings.baseURL))
          : request.op === "stream.start"
            ? nonempty(request.handle) &&
              typeof request.prompt === "string" &&
              integer(request.maxTokens, 512) &&
              integer(request.timeoutMs, 45000) &&
              (request.tools === undefined ||
                (Array.isArray(request.tools) &&
                  request.tools.every(
                    (tool) =>
                      object(tool) &&
                      nonempty(tool.name) &&
                      (tool.description === undefined || typeof tool.description === "string") &&
                      object(tool.inputSchema),
                  ))) &&
              (request.toolChoice === undefined ||
                (object(request.toolChoice) &&
                  request.toolChoice.type === "tool" &&
                  nonempty(request.toolChoice.name) &&
                  Array.isArray(request.tools) &&
                  request.tools.some(
                    (tool) => object(tool) && tool.name === (request.toolChoice as Record<string, unknown>).name,
                  )))
            : nonempty(request[request.op === "model.release" ? "handle" : "stream"])
      if (!valid) {
        await fail(request.id, "INVALID_REQUEST", "Invalid operation fields")
        return true
      }
      if (!opened) {
        await fail(request.id, "INVALID_STATE", "SDK is not open")
        return true
      }
      if (request.op === "model.create") {
        if (models.size >= 64) {
          await fail(request.id, "LIMIT_EXCEEDED", "Model handle limit reached")
          return true
        }
        try {
          const selected = await (async () => {
            if (request.provider === "openrouter") {
              const { model } = await import("@opencode/ai/providers/openrouter")
              return model(request.modelID as string, request.settings as Parameters<typeof model>[1])
            }
            const { model } = await import("@opencode/ai/providers/openai-compatible")
            return model(request.modelID as string, request.settings as Parameters<typeof model>[1])
          })()
          const handle = crypto.randomUUID()
          models.set(handle, selected)
          await reply(request.id, { handle })
        } catch {
          await fail(request.id, "MODEL_FAILED", "Model creation failed")
        }
        return true
      }
      if (request.op === "stream.cancel") {
        if (!running || running.id !== request.stream) {
          await fail(request.id, "INVALID_HANDLE", "Unknown stream")
          return true
        }
        try {
          await stop()
        } catch {
          await fail(request.id, "STREAM_FAILED", "Stream cleanup deadline exceeded")
          process.exit(1)
        }
        await reply(request.id, null)
        return true
      }
      const model = models.get(request.handle as string)
      if (!model) {
        await fail(request.id, "INVALID_HANDLE", "Unknown model handle")
        return true
      }
      if (request.op === "model.release") {
        if (running?.handle === request.handle) {
          await fail(request.id, "RESOURCE_BUSY", "Model is active")
          return true
        }
        models.delete(request.handle as string)
        await reply(request.id, null)
        return true
      }
      if (running) {
        await fail(request.id, "RESOURCE_BUSY", "Stream is active")
        return true
      }
      const { make } = await import("@opencode/ai/promise")
      ai ??= make()
      const stream = {
        id: crypto.randomUUID(),
        handle: request.handle as string,
        abort: new AbortController(),
        done: Promise.resolve(),
        cancelled: false,
      }
      running = stream
      await reply(request.id, { stream: stream.id })
      stream.done = (async () => {
        let seq = 0
        let bytes = 0
        let finished = false
        let code = "STREAM_FAILED"
        const timer = setTimeout(
          () => {
            code = "TIMEOUT"
            stream.abort.abort()
          },
          Number(request.timeoutMs ?? 45000),
        )
        const emit = async (event: unknown, limited = true) => {
          const record = { stream: stream.id, seq, event }
          const length = Buffer.byteLength(JSON.stringify(record)) + 1
          // Terminal records contain fixed strings, a UUID, and a sequence number; all fit in 512 bytes.
          if (bytes + length + (limited ? 512 : 0) > 8 * 1024 * 1024) {
            code = "LIMIT_EXCEEDED"
            throw new Error(code)
          }
          bytes += length
          await send(record)
          seq++
        }
        try {
          const input = {
            model,
            prompt: request.prompt as string,
            cache: "none",
            generation: { maxTokens: Number(request.maxTokens ?? 512) },
            tools: request.tools,
            toolChoice: request.toolChoice,
          } as RequestInput
          for await (const event of ai!.llm.stream(input, { signal: stream.abort.signal })) {
            if (stream.abort.signal.aborted) break
            if (event.type === "text-delta") await emit({ type: event.type, text: event.text })
            if (event.type === "tool-call")
              await emit({ type: event.type, id: event.id, name: event.name, input: event.input })
            if (event.type === "finish") {
              finished = true
              await emit({
                type: event.type,
                reason: event.reason.normalized,
                usage: {
                  inputTokens: event.usage?.inputTokens,
                  outputTokens: event.usage?.outputTokens,
                  totalTokens: event.usage?.totalTokens,
                },
              })
            }
            if (event.type === "provider-error") throw new Error("Provider failed")
          }
          if (!finished || stream.abort.signal.aborted) throw new Error("Incomplete stream")
          await emit({ type: "end", status: "completed" }, false)
        } catch {
          await emit(
            stream.cancelled
              ? { type: "end", status: "cancelled" }
              : {
                  type: "end",
                  status: "failed",
                  error: {
                    code,
                    message:
                      code === "TIMEOUT"
                        ? "Stream deadline exceeded"
                        : code === "LIMIT_EXCEEDED"
                          ? "Stream output limit exceeded"
                          : "Stream failed",
                  },
                },
            false,
          )
        } finally {
          clearTimeout(timer)
          if (running === stream) running = undefined
        }
      })()
      return true
    },
  }
}

async function bounded(work: Promise<void>) {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    await Promise.race([
      work,
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new Error("Cleanup deadline exceeded")), 5000)
      }),
    ])
  } finally {
    clearTimeout(timer)
  }
}

function settings(value: unknown): value is Record<string, unknown> {
  if (!object(value)) return false
  const body = value.body
  if (Object.hasOwn(value, "body") && !object(body)) return false
  return ["model", "messages", "stream", "max_tokens", "max_completion_tokens", "tools", "tool_choice"].every(
    (field) => !Object.hasOwn(value, field) && !(body && Object.hasOwn(body, field)),
  )
}
