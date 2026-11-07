import { classifyRestriction, runRotation, selectCandidates } from "./zen-live-policy"
import { settleBefore } from "./zen-live-runtime"

const startedAt = Date.now()
const deadlineAt = startedAt + 360_000
const args = Bun.argv.slice(2)
const validModel = args.length === 2 && args[0] === "--model" && args[1].length > 0
const validRotate = args.length === 1 && args[0] === "--rotate"
const mode = validModel ? "model" : "rotate"

if (!validModel && !validRotate) {
  const report = await runRotation([], async () => ({ status: "fail", reason: "invalid arguments" }), {
    startedAt,
    mode,
  })
  report.stop_reason = "invalid arguments"
  console.log(JSON.stringify(report))
  process.exit(1)
}

let catalog
try {
  const response = await fetch("https://opencode.ai/zen/v1/models", {
    signal: AbortSignal.timeout(Math.min(10_000, Math.max(1, deadlineAt - Date.now()))),
  })
  if (!response.ok) throw new Error("catalog unavailable")
  catalog = await response.json()
} catch {
  const report = await runRotation([], async () => ({ status: "fail", reason: "catalog unavailable" }), {
    startedAt,
    mode,
  })
  report.stop_reason = "catalog unavailable"
  console.log(JSON.stringify(report))
  process.exit(1)
}

const candidates = selectCandidates(catalog, validModel ? args[1] : null)
let dispose: (() => Promise<void>) | undefined
let report
try {
  const setup = await settleBefore(
    () =>
      Promise.all([
        import("@opencode/ai"),
        import("@opencode/ai/promise"),
        import("@opencode/ai/providers/openai-compatible"),
      ]),
    deadlineAt,
  )
  if (setup.status !== "completed") {
    report = await runRotation([], async () => ({ status: "fail", reason: "runner setup failed" }), {
      startedAt,
      mode,
    })
    report.status = setup.status === "deadline" ? "blocked" : "fail"
    report.stop_reason =
      setup.status === "deadline" ? "global deadline exceeded during runtime setup" : "runner setup failed"
  } else {
    const [{ AIError, ToolDefinition }, { make }, { OpenAICompatible }] = setup.value
    const ai = make()
    dispose = () => ai.dispose()
    report = await runRotation(
      candidates,
      async (candidate, name, context) => {
        const controller = new AbortController()
        const abort = () => controller.abort()
        context.signal.addEventListener("abort", abort, { once: true })
        const model = OpenAICompatible.configure({
          provider: "opencode",
          baseURL: candidate.endpoint,
          apiKey: "public",
        }).model(candidate.id)
        let localAbort = false
        let firstTextAt: number | null = null
        let settledAt: number | null = null
        let finishAt: number | null = null
        let text = ""
        let toolCall: { name: string; input: unknown } | undefined
        let iteratorFinished = false
        let resolveCancelStart: (() => void) | undefined
        let cancelTimer: ReturnType<typeof setTimeout> | undefined
        const prompt =
          name === "stream"
            ? "Reply with ZEN_SMOKE_OK."
            : name === "tool"
              ? 'Call zen_probe with marker "ZEN_TOOL_OK".'
              : "Emit a long sequence of synthetic words, beginning with ZEN_CANCEL_OK."
        const input = {
          model,
          prompt,
          cache: "none" as const,
          ...(name === "tool"
            ? {
                tools: [
                  ToolDefinition.make({
                    name: "zen_probe",
                    description: "Return the supplied synthetic marker.",
                    inputSchema: {
                      type: "object",
                      properties: { marker: { type: "string", enum: ["ZEN_TOOL_OK"] } },
                      required: ["marker"],
                      additionalProperties: false,
                    },
                  }),
                ],
                toolChoice: { type: "tool" as const, name: "zen_probe" },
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
        const outcome = await (async () => {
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
                if (next.value.type === "finish") finishAt = Date.now()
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
              const restriction = classifyRestriction(
                {
                  tag: evidence._tag,
                  message: evidence.message,
                  body: evidence.body,
                  http_status: evidence.http?.status,
                },
                candidate.id,
              )
              if (restriction) {
                return {
                  status: "blocked",
                  reason: "provider restriction",
                  error: {
                    tag: evidence._tag,
                    message: evidence.message,
                    body: evidence.body,
                    http_status: evidence.http?.status,
                  },
                }
              }
            }
            if (!localAbort) {
              return { status: "fail", reason: "request failed" }
            }
          }
          if (context.signal.aborted) return { status: "fail", reason: "request deadline exceeded" }
          if (name === "stream")
            return text.length > 0 && finishAt !== null
              ? { status: "pass", reason: null }
              : { status: "fail", reason: "stream did not return text and finish normally" }
          if (name === "tool") {
            const valid =
              toolCall?.name === "zen_probe" &&
              !!toolCall.input &&
              typeof toolCall.input === "object" &&
              !Array.isArray(toolCall.input) &&
              Object.keys(toolCall.input).length === 1 &&
              (toolCall.input as { marker?: unknown }).marker === "ZEN_TOOL_OK"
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
      { startedAt, mode },
    )
  }
} catch {
  report = await runRotation([], async () => ({ status: "fail", reason: "runner setup failed" }), { startedAt, mode })
  report.stop_reason = "runner setup failed"
} finally {
  if (dispose) {
    let disposeTimer: ReturnType<typeof setTimeout> | undefined
    try {
      const disposal = dispose().then(
        () => "done" as const,
        () => "failed" as const,
      )
      const remaining = Math.max(0, deadlineAt - Date.now())
      const result = await Promise.race([
        disposal,
        new Promise<"deadline">((resolve) => {
          disposeTimer = setTimeout(() => resolve("deadline"), remaining)
        }),
      ])
      if (result === "deadline") {
        report.status = "blocked"
        report.qualified_model = null
        report.stop_reason = "global deadline exceeded during runtime disposal"
      }
      if (result === "failed" && report?.status === "pass") {
        report.status = "fail"
        report.qualified_model = null
        report.stop_reason = "runtime disposal failed"
      }
    } catch {
      if (report?.status === "pass") {
        report.status = "fail"
        report.qualified_model = null
        report.stop_reason = "runtime disposal failed"
      }
    } finally {
      if (disposeTimer) clearTimeout(disposeTimer)
    }
  }
}

console.log(JSON.stringify(report))
process.exit(report.status === "pass" ? 0 : 1)
