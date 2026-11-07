import type { Candidate, CheckName, Outcome } from "./openrouter-live-policy"
import { settleBefore } from "./zen-live-runtime"

export async function createRuntime(apiKey: string, deadlineAt: number, setupDeadlineAt = deadlineAt) {
  const [{ AIError, ToolDefinition }, { make }, { configure }] = await Promise.all([
    import("@opencode/ai"),
    import("@opencode/ai/promise"),
    import("@opencode/ai/providers/openrouter"),
  ])
  if (Date.now() >= setupDeadlineAt) throw new Error("runner setup deadline exceeded")
  const ai = make()
  return {
    dispose: () => ai.dispose(),
    async performCheck(
      candidate: Candidate,
      name: CheckName,
      context: { signal: AbortSignal; timeoutMs: number },
    ): Promise<Outcome> {
      const controller = new AbortController()
      if (context.signal.aborted) return { status: "blocked", reason: "request deadline exceeded" }
      const abort = () => controller.abort()
      context.signal.addEventListener("abort", abort, { once: true })
      const model = configure({
        apiKey,
        providerOptions: {
          provider: {
            sort: "price",
            require_parameters: true,
            allow_fallbacks: false,
            max_price: { prompt: candidate.prompt * 1e6, completion: candidate.completion * 1e6, request: 0 },
          },
        },
      }).model(candidate.id)
      let localAbort = false
      let firstTextAt: number | null = null
      let settledAt: number | null = null
      let finishAt: number | null = null
      let normalFinish = false
      let text = ""
      let toolCall: { name: string; input: unknown } | undefined
      let iteratorFinished = false
      let resolveCancelStart: (() => void) | undefined
      let cancelTimer: ReturnType<typeof setTimeout> | undefined
      const prompt =
        name === "stream"
          ? "Reply with OPENROUTER_SMOKE_OK."
          : name === "tool"
            ? 'Call openrouter_probe with marker "OPENROUTER_TOOL_OK".'
            : "Emit a long sequence of synthetic words, beginning with OPENROUTER_CANCEL_OK."
      const input = {
        model,
        prompt,
        cache: "none" as const,
        ...(name === "tool"
          ? {
              tools: [
                ToolDefinition.make({
                  name: "openrouter_probe",
                  description: "Return the supplied synthetic marker.",
                  inputSchema: {
                    type: "object",
                    properties: { marker: { type: "string", enum: ["OPENROUTER_TOOL_OK"] } },
                    required: ["marker"],
                    additionalProperties: false,
                  },
                }),
              ],
              toolChoice: { type: "tool" as const, name: "openrouter_probe" },
            }
          : {}),
        generation: { maxTokens: 512 },
      }
      const iterator = ai.llm.stream(input, { signal: controller.signal })[Symbol.asyncIterator]()
      const cancelDeadline =
        name === "cancel"
          ? new Promise<{ kind: "cancel-timeout" }>((resolve) => {
              resolveCancelStart = () => {
                cancelTimer = setTimeout(() => resolve({ kind: "cancel-timeout" }), 5_000)
              }
            })
          : undefined
      const outcome = await (async (): Promise<Outcome> => {
        try {
          const task = (async () => {
            while (true) {
              const next = await iterator.next()
              if (next.done) {
                iteratorFinished = true
                break
              }
              if (next.value.type === "text-delta") {
                text += next.value.text
                if (name === "cancel" && next.value.text.length > 0 && firstTextAt === null) {
                  firstTextAt = Date.now()
                  localAbort = true
                  controller.abort()
                  resolveCancelStart?.()
                }
              }
              if (next.value.type === "tool-call") toolCall = { name: next.value.name, input: next.value.input }
              if (next.value.type === "finish") {
                finishAt = Date.now()
                normalFinish = next.value.reason.normalized === "stop"
              }
            }
            return { kind: "settled" as const }
          })()
          const deadline = new Promise<{ kind: "deadline" }>((resolve) =>
            context.signal.addEventListener("abort", () => resolve({ kind: "deadline" }), { once: true }),
          )
          const outcome = await Promise.race([task, deadline, ...(cancelDeadline ? [cancelDeadline] : [])])
          settledAt = Date.now()
          if (outcome.kind === "deadline") {
            controller.abort()
            return { status: "fail", reason: "request deadline exceeded" }
          }
          if (outcome.kind === "cancel-timeout") {
            return { status: "blocked", reason: "cancellation did not settle" }
          }
        } catch (error) {
          settledAt = Date.now()
          const evidence = error instanceof AIError ? error.reason : undefined
          if (evidence) {
            const status = evidence.http?.status
            const restricted =
              [401, 402, 403, 429].includes(status ?? 0) ||
              ["Authentication", "QuotaExceeded", "RateLimit"].includes(evidence._tag) ||
              /quota|credits|balance|rate.limit|authentication|unauthorized/i.test(
                `${evidence.message} ${evidence.body ?? ""}`,
              )
            if (restricted) return { status: "blocked", reason: "provider restriction" }
          }
          if (!localAbort) {
            return { status: "fail", reason: "request failed" }
          }
        }
        if (context.signal.aborted) return { status: "fail", reason: "request deadline exceeded" }
        if (name === "stream")
          return text.length > 0 && normalFinish && iteratorFinished
            ? { status: "pass", reason: null }
            : { status: "fail", reason: "stream did not return text and finish normally" }
        if (name === "tool") {
          const valid =
            toolCall?.name === "openrouter_probe" &&
            !!toolCall.input &&
            typeof toolCall.input === "object" &&
            !Array.isArray(toolCall.input) &&
            Object.keys(toolCall.input).length === 1 &&
            (toolCall.input as { marker?: unknown }).marker === "OPENROUTER_TOOL_OK"
          return valid
            ? { status: "pass", reason: null }
            : { status: "fail", reason: "required tool call was not returned" }
        }
        if (firstTextAt === null)
          return { status: "blocked", reason: "stream finished before cancellation could be qualified" }
        if (finishAt !== null && finishAt < firstTextAt)
          return { status: "blocked", reason: "stream finished before cancellation could be qualified" }
        return settledAt !== null && settledAt - firstTextAt <= 5_000
          ? { status: "pass", reason: null }
          : { status: "blocked", reason: "cancellation did not settle" }
      })()
      context.signal.removeEventListener("abort", abort)
      if (cancelTimer) clearTimeout(cancelTimer)
      if (iteratorFinished) return outcome
      const cleanup = await settleBefore(
        () => {
          if (!iterator.return) return Promise.reject(new Error("iterator return unavailable"))
          return iterator.return().then(() => undefined)
        },
        Math.min(Date.now() + 5_000, deadlineAt),
      )
      return cleanup.status === "completed" ? outcome : { ...outcome, cleanupConfirmed: false }
    },
  }
}
