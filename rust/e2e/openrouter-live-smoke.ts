import { runProfile } from "./openrouter-live-policy"
import type { createRuntime } from "./openrouter-live-runtime"
import { settleBefore } from "./zen-live-runtime"

const deadlineAt = Date.now() + 180_000
const args = Bun.argv.slice(2)
const mode = args[0] === "--run" ? "run" : "plan"
const valid = args.length === 1 && ["--plan", "--run"].includes(args[0])
const apiKey = process.env.OPENROUTER_API_KEY
let runtime: Awaited<ReturnType<typeof createRuntime>> | undefined
const report = await runProfile({
  mode,
  apiKey,
  fetchCatalog: async () => {
    if (!valid) throw new Error("invalid arguments")
    const response = await fetch("https://openrouter.ai/api/v1/models", {
      signal: AbortSignal.timeout(Math.max(1, Math.min(10_000, deadlineAt - Date.now()))),
    })
    if (!response.ok) throw new Error("catalog unavailable")
    return response.json()
  },
  performCheck: async (candidate, name, context) => {
    if (!runtime) {
      const setupDeadlineAt = Math.min(deadlineAt, Date.now() + context.timeoutMs)
      const setup = await settleBefore(async () => {
        const { createRuntime } = await import("./openrouter-live-runtime")
        return createRuntime(apiKey!, deadlineAt, setupDeadlineAt)
      }, setupDeadlineAt)
      if (setup.status !== "completed") return { status: "blocked", reason: "runner setup failed" }
      runtime = setup.value
    }
    return runtime.performCheck(candidate, name, context)
  },
})
if (!valid) {
  report.status = "fail"
  report.stop_reason = "invalid arguments"
}
if (runtime) {
  const cleanup = await settleBefore(() => runtime!.dispose(), deadlineAt)
  if (cleanup.status !== "completed") {
    report.status = "blocked"
    report.stop_reason = "runtime disposal failed"
  }
}
console.log(JSON.stringify(report))
process.exit(report.status === "pass" ? 0 : 1)
