import type { LanguageModelV3FunctionTool, LanguageModelV3Prompt } from "@ai-sdk/provider"
import type { claudeStream } from "./claude-stream"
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
  claude: { executable?: string; configDirectory?: string } = {},
) {
  const models = new Map<string, { provider: "native"; model: LanguageModel } | Awaited<ReturnType<typeof claudeStream>>>()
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
      await Promise.all([...models.values()].filter((model) => model.provider === "claude-agent").map((model) => bounded(model.close())))
      models.clear()
      if (ai) await bounded(ai.dispose())
      ai = undefined
    },
    async request(request: Envelope, opened: boolean, directory?: string) {
      if (!["model.create", "model.release", "stream.start", "stream.cancel"].includes(request.op)) return false
      const valid =
        request.op === "model.create"
          ? ["openai-compatible", "openrouter", "claude-agent"].includes(String(request.provider)) &&
            nonempty(request.modelID) &&
            settings(request.settings) &&
            (request.provider !== "claude-agent" || nonempty(directory) &&
              (request.settings.headers === undefined || object(request.settings.headers) && Object.values(request.settings.headers).every((value) => typeof value === "string"))) &&
            (request.provider !== "openai-compatible" || url(request.settings.baseURL))
          : request.op === "stream.start"
            ? nonempty(request.handle) &&
              (typeof request.prompt === "string" || claudePrompt(request.prompt)) &&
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
            if (request.provider === "claude-agent") {
              const { claudeStream } = await import("./claude-stream")
              return claudeStream({ directory: directory!, modelID: request.modelID as string, settings: request.settings as Record<string, unknown>, ...claude })
            }
            if (request.provider === "openrouter") {
              const { model } = await import("@opencode/ai/providers/openrouter")
              return { provider: "native" as const, model: model(request.modelID as string, request.settings as Parameters<typeof model>[1]) }
            }
            const { model } = await import("@opencode/ai/providers/openai-compatible")
            return { provider: "native" as const, model: model(request.modelID as string, request.settings as Parameters<typeof model>[1]) }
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
        if (model.provider === "claude-agent") {
          try { await bounded(model.close()) } catch {
            await fail(request.id, "MODEL_FAILED", "Model release failed")
            return true
          }
        }
        models.delete(request.handle as string)
        await reply(request.id, null)
        return true
      }
      if (model.provider !== "claude-agent" && typeof request.prompt !== "string") {
        await fail(request.id, "INVALID_REQUEST", "Invalid operation fields")
        return true
      }
      if (running) {
        await fail(request.id, "RESOURCE_BUSY", "Stream is active")
        return true
      }
      if (model.provider === "native") {
        const { make } = await import("@opencode/ai/promise")
        ai ??= make()
      }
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
          if (model.provider === "claude-agent") {
            const response = await model.stream({
              prompt: typeof request.prompt === "string"
                ? [{ role: "user", content: [{ type: "text", text: request.prompt }] }]
                : request.prompt as LanguageModelV3Prompt,
              maxOutputTokens: Number(request.maxTokens ?? 512),
              abortSignal: stream.abort.signal,
              tools: (request.tools as Omit<LanguageModelV3FunctionTool, "type">[] | undefined)?.map((tool) => ({ ...tool, type: "function" as const })),
              toolChoice: request.toolChoice ? { type: "tool", toolName: (request.toolChoice as { name: string }).name } : undefined,
            })
            for await (const event of response.stream) {
              if (stream.abort.signal.aborted) break
              if (event.type === "error") throw new Error("Provider failed")
              if (event.type === "finish") finished = true
              await emit(event)
            }
          } else {
            const input = {
              model: model.model,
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

function claudePrompt(value: unknown): value is LanguageModelV3Prompt {
  return Array.isArray(value) && value.every((message) => {
    if (!object(message) || !providerOptions(message.providerOptions)) return false
    if (message.role === "system") return typeof message.content === "string"
    if (!["user", "assistant", "tool"].includes(String(message.role)) || !Array.isArray(message.content)) return false
    return message.content.every((part) => {
      if (!object(part) || !providerOptions(part.providerOptions)) return false
      if (part.type === "text") return message.role !== "tool" && typeof part.text === "string"
      if (part.type === "file") return message.role !== "tool" && typeof part.mediaType === "string" && typeof part.data === "string"
      if (part.type === "reasoning") return message.role === "assistant" && typeof part.text === "string"
      if (part.type === "tool-call") return message.role === "assistant" && nonempty(part.toolCallId) && nonempty(part.toolName) &&
        Object.hasOwn(part, "input") && (part.providerExecuted === undefined || typeof part.providerExecuted === "boolean")
      if (part.type === "tool-result") return message.role !== "user" && nonempty(part.toolCallId) && nonempty(part.toolName) && toolOutput(part.output)
      return message.role === "tool" && part.type === "tool-approval-response" && nonempty(part.approvalId) &&
        typeof part.approved === "boolean" && (part.reason === undefined || typeof part.reason === "string")
    })
  })
}

function providerOptions(value: unknown) {
  return value === undefined || object(value) && Object.values(value).every(object)
}

function toolOutput(value: unknown) {
  if (!object(value) || !providerOptions(value.providerOptions)) return false
  if (value.type === "text" || value.type === "error-text") return typeof value.value === "string"
  if (value.type === "json" || value.type === "error-json") return Object.hasOwn(value, "value")
  if (value.type === "execution-denied") return value.reason === undefined || typeof value.reason === "string"
  if (value.type !== "content" || !Array.isArray(value.value)) return false
  return value.value.every((part) => {
    if (!object(part) || !providerOptions(part.providerOptions)) return false
    if (part.type === "text") return typeof part.text === "string"
    if (part.type === "file-data" || part.type === "image-data") return typeof part.data === "string" && typeof part.mediaType === "string"
    if (part.type === "file-url" || part.type === "image-url") return typeof part.url === "string" && (part.mediaType === undefined || typeof part.mediaType === "string")
    if (part.type === "file-id" || part.type === "image-file-id") return typeof part.fileId === "string" ||
      object(part.fileId) && Object.values(part.fileId).every((id) => typeof id === "string")
    return part.type === "custom"
  })
}
