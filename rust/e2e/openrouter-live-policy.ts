import { settleBefore } from "./zen-live-runtime"

export type Candidate = { id: string; prompt: number; completion: number }
export type CheckName = "stream" | "tool" | "cancel"
export type Outcome = { status: "pass" | "fail" | "blocked"; reason: string | null; cleanupConfirmed?: boolean }
export type Report = {
  schema_version: 1
  mode: "plan" | "run"
  status: Outcome["status"]
  selected_model: Candidate | null
  selection_criterion: string
  catalog_url: string
  pricing_per_million: { prompt: number; completion: number } | null
  requests_attempted: number
  checks: { name: CheckName; status: Outcome["status"]; reason: string | null }[]
  stop_reason: string | null
  rust_model_handle_support_qualified: false
}

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value)
}

export function selectCandidate(catalog: unknown): Candidate | null {
  if (!record(catalog) || !Array.isArray(catalog.data)) return null
  return (
    catalog.data
      .flatMap((entry): Candidate[] => {
        if (!record(entry) || typeof entry.id !== "string" || !entry.id.trim() || entry.id.includes(":free")) return []
        if (!record(entry.architecture) || !record(entry.pricing)) return []
        if (
          !Array.isArray(entry.architecture.input_modalities) ||
          !entry.architecture.input_modalities.includes("text")
        )
          return []
        if (
          !Array.isArray(entry.architecture.output_modalities) ||
          !entry.architecture.output_modalities.includes("text")
        )
          return []
        if (
          !Array.isArray(entry.supported_parameters) ||
          !entry.supported_parameters.includes("tools") ||
          !entry.supported_parameters.includes("tool_choice")
        )
          return []
        const prices = [entry.pricing.prompt, entry.pricing.completion]
        if (
          prices.some(
            (price) =>
              (typeof price !== "number" && typeof price !== "string") || (typeof price === "string" && !price.trim()),
          )
        )
          return []
        const prompt = Number(prices[0])
        const completion = Number(prices[1])
        if (![prompt, completion].every((price) => Number.isFinite(price) && price > 0)) return []
        return [{ id: entry.id, prompt, completion }]
      })
      .sort(
        (a, b) =>
          a.prompt + a.completion - (b.prompt + b.completion) ||
          a.completion - b.completion ||
          a.prompt - b.prompt ||
          (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
      )[0] ?? null
  )
}

const reasons = new Set([
  "provider restriction",
  "request failed",
  "request deadline exceeded",
  "global deadline exceeded",
  "stream did not return text and finish normally",
  "required tool call was not returned",
  "stream finished before cancellation could be qualified",
  "cancellation did not settle",
  "runner setup failed",
  "runtime disposal failed",
  "iterator cleanup unconfirmed",
])

export async function runProfile(options: {
  mode: "plan" | "run"
  apiKey?: string
  fetchCatalog: () => Promise<unknown>
  performCheck: (
    candidate: Candidate,
    name: CheckName,
    context: { signal: AbortSignal; timeoutMs: number },
  ) => Promise<Outcome>
  now?: () => number
}): Promise<Report> {
  const now = options.now ?? Date.now
  const deadline = now() + 180_000
  const report: Report = {
    schema_version: 1,
    mode: options.mode,
    status: "blocked",
    selected_model: null,
    selection_criterion: "Lowest equal-token prompt + completion USD/token cost; then completion, prompt, lexical ID",
    catalog_url: "https://openrouter.ai/api/v1/models",
    pricing_per_million: null,
    requests_attempted: 0,
    checks: [],
    stop_reason: null,
    rust_model_handle_support_qualified: false,
  }
  if (options.mode === "run" && !options.apiKey?.trim()) {
    report.stop_reason = "OPENROUTER_API_KEY required"
    return report
  }
  const catalog = await settleBefore(options.fetchCatalog, deadline, now)
  if (catalog.status !== "completed") {
    report.stop_reason = catalog.status === "deadline" ? "global deadline exceeded" : "catalog unavailable"
    return report
  }
  const selected = selectCandidate(catalog.value)
  if (!selected) {
    report.stop_reason = "no eligible candidates"
    return report
  }
  report.selected_model = selected
  report.pricing_per_million = { prompt: selected.prompt * 1e6, completion: selected.completion * 1e6 }
  if (options.mode === "plan") {
    report.status = "pass"
    return report
  }
  for (const name of ["stream", "tool", "cancel"] as const) {
    const timeoutMs = Math.min(45_000, deadline - now())
    if (timeoutMs <= 0) {
      report.stop_reason = "global deadline exceeded"
      return report
    }
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), timeoutMs)
    report.requests_attempted++
    const result = await settleBefore(
      () => options.performCheck(selected, name, { signal: controller.signal, timeoutMs }),
      now() + timeoutMs,
      now,
    )
    clearTimeout(timer)
    if (result.status === "deadline") controller.abort()
    const outcome: Outcome =
      result.status === "completed"
        ? result.value
        : {
            status: result.status === "failed" ? "fail" : "blocked",
            reason: result.status === "failed" ? "check callback failed" : "iterator cleanup unconfirmed",
          }
    const reason =
      outcome.status === "pass" ? null : reasons.has(outcome.reason ?? "") ? outcome.reason : "check unsuccessful"
    const check =
      outcome.cleanupConfirmed === false
        ? { name, status: "blocked" as const, reason: "iterator cleanup unconfirmed" }
        : { name, status: outcome.status, reason }
    report.checks.push(check)
    if (check.status !== "pass") {
      report.status = check.status
      report.stop_reason = check.reason
      return report
    }
  }
  report.status = "pass"
  return report
}
