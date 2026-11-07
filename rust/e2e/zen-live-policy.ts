const endpoints = new Set(["https://opencode.ai/zen/v1", "https://opencode.ai/inference/openai/v1"])

export function selectCandidates(catalog: unknown, model: string | null): Array<{ id: string; endpoint: string }> {
  if (!catalog || typeof catalog !== "object" || !Array.isArray((catalog as { data?: unknown }).data)) return []
  const entries = (catalog as { data: unknown[] }).data
  const eligible = entries.flatMap((entry) => {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) return []
    const candidate = entry as Record<string, unknown>
    if (typeof candidate.id !== "string" || candidate.id.length === 0 || candidate.type !== "chat") return []
    if (!candidate.cost || typeof candidate.cost !== "object" || Array.isArray(candidate.cost)) return []
    const text = (candidate.cost as Record<string, unknown>).text
    if (!text || typeof text !== "object" || Array.isArray(text)) return []
    const textCost = text as Record<string, unknown>
    const input = textCost.input
    const output = textCost.output
    if (!input || typeof input !== "object" || Array.isArray(input)) return []
    if (!output || typeof output !== "object" || Array.isArray(output)) return []
    const inputCost = input as Record<string, unknown>
    if (inputCost.price !== 0 || (output as Record<string, unknown>).price !== 0) return []
    const cache = inputCost.cache
    if (cache !== undefined) {
      if (!cache || typeof cache !== "object" || Array.isArray(cache)) return []
      if (Object.values(cache as Record<string, unknown>).some((price) => typeof price !== "number" || price !== 0))
        return []
    }
    if (!candidate.api || typeof candidate.api !== "object" || Array.isArray(candidate.api)) return []
    const chat = (candidate.api as Record<string, unknown>)["chat-completions"]
    if (!chat || typeof chat !== "object" || Array.isArray(chat)) return []
    const advertised = (chat as Record<string, unknown>).base_url
    if (typeof advertised !== "string") return []
    const endpoint = advertised.endsWith("/") ? advertised.slice(0, -1) : advertised
    if (!endpoints.has(endpoint)) return []
    return [{ id: candidate.id, endpoint }]
  })
  const seen = new Set<string>()
  const unique = eligible.filter((candidate) => {
    if (seen.has(candidate.id)) return false
    seen.add(candidate.id)
    return true
  })
  if (model !== null) return unique.filter((candidate) => candidate.id === model)
  return unique.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0)).slice(0, 6)
}

type RestrictionInput = { tag?: string; message: string; body?: string; http_status?: number }
type Restriction = { scope: "model" | "global" | "unknown"; category: string }
type Candidate = { id: string; endpoint: string }
type CheckName = "stream" | "tool" | "cancel"
type Outcome = {
  status: "pass" | "fail" | "blocked"
  reason: string | null
  error?: RestrictionInput
  cleanupConfirmed?: boolean
}
type CheckResult = {
  name: CheckName
  status: Outcome["status"]
  reason: string | null
  error: { tag: string | null; http_status: number | null; scope: Restriction["scope"]; category: string } | null
}
type ModelResult = {
  model: string
  endpoint: string
  requests_attempted: number
  status: Outcome["status"]
  checks: CheckResult[]
}
type RotationReport = {
  schema_version: 2
  mode: "model" | "rotate"
  candidate_order: string[]
  budget: { max_models: number; max_sdk_inference_attempts: number; max_elapsed_seconds: number }
  models_attempted: number
  requests_attempted: number
  results: ModelResult[]
  status: Outcome["status"]
  stop_reason: string | null
  qualified_model: string | null
  rust_model_handle_support_qualified: false
}

const checkNames = ["stream", "tool", "cancel"] as const
const fixedBudget = { max_models: 6, max_sdk_inference_attempts: 8, max_elapsed_seconds: 360 }
const requestTimeoutMs = 45_000
const elapsedBudgetMs = fixedBudget.max_elapsed_seconds * 1_000

export async function runRotation(
  candidates: Candidate[],
  performCheck: (
    candidate: Candidate,
    name: CheckName,
    context: { signal: AbortSignal; timeoutMs: number },
  ) => Promise<Outcome>,
  options: { now?: () => number; startedAt?: number; mode?: "model" | "rotate" } = {},
): Promise<RotationReport> {
  const now = options.now ?? Date.now
  const startedAt = options.startedAt ?? now()
  const mode = options.mode ?? "rotate"
  const deadline = startedAt + elapsedBudgetMs
  const seen = new Set<string>()
  const unique = candidates.filter((candidate) => {
    if (seen.has(candidate.id)) return false
    seen.add(candidate.id)
    return true
  })
  const selected = unique.slice(0, mode === "model" ? 1 : fixedBudget.max_models)
  const report: RotationReport = {
    schema_version: 2,
    mode,
    candidate_order: selected.map((candidate) => candidate.id),
    budget: fixedBudget,
    models_attempted: 0,
    requests_attempted: 0,
    results: [],
    status: "blocked",
    stop_reason: null,
    qualified_model: null,
    rust_model_handle_support_qualified: false,
  }
  if (selected.length === 0) {
    report.status = "fail"
    report.stop_reason = "no eligible candidates"
    return report
  }

  for (const candidate of selected) {
    if (now() >= deadline) {
      report.stop_reason = "global deadline exceeded"
      break
    }
    if (report.requests_attempted >= fixedBudget.max_sdk_inference_attempts) {
      report.stop_reason = "request budget exhausted"
      return finish(report)
    }
    const result: ModelResult = {
      model: candidate.id,
      endpoint: candidate.endpoint,
      requests_attempted: 0,
      status: "blocked",
      checks: checkNames.map((name) => ({ name, status: "blocked", reason: "not attempted", error: null })),
    }
    report.results.push(result)
    report.models_attempted++
    let advanceModel = false
    for (const [index, name] of checkNames.entries()) {
      if (report.requests_attempted >= fixedBudget.max_sdk_inference_attempts) {
        report.stop_reason = "request budget exhausted"
        result.checks[index].reason = "request budget exhausted"
        return finish(report)
      }
      const remaining = deadline - now()
      if (remaining <= 0) {
        report.stop_reason = "global deadline exceeded"
        result.checks[index].reason = "global deadline exceeded"
        return finish(report)
      }
      const timeoutMs = Math.min(requestTimeoutMs, remaining)
      const controller = new AbortController()
      const timer = setTimeout(() => controller.abort(), timeoutMs)
      report.requests_attempted++
      result.requests_attempted++
      let outcome: Outcome
      try {
        outcome = await Promise.race([
          performCheck(candidate, name, { signal: controller.signal, timeoutMs }),
          new Promise<Outcome>((resolve) => {
            controller.signal.addEventListener(
              "abort",
              () => resolve({ status: "blocked", reason: "request deadline exceeded" }),
              {
                once: true,
              },
            )
          }),
        ])
      } catch (error) {
        clearTimeout(timer)
        result.checks[index] = {
          name,
          status: "fail",
          reason: "check callback failed",
          error: null,
        }
        result.status = "fail"
        report.status = "fail"
        report.stop_reason = "check callback failed"
        return finish(report)
      }
      clearTimeout(timer)
      if (controller.signal.aborted) {
        const globalDeadline = remaining <= requestTimeoutMs
        result.checks[index] = {
          name,
          status: globalDeadline ? "blocked" : "fail",
          reason: globalDeadline ? "global deadline exceeded" : "request deadline exceeded",
          error: null,
        }
        result.status = globalDeadline ? "blocked" : "fail"
        report.status = result.status
        report.stop_reason = globalDeadline ? "global deadline exceeded" : "request deadline exceeded"
        return finish(report)
      }
      if (outcome.cleanupConfirmed === false) {
        result.checks[index] = { name, status: "blocked", reason: "iterator cleanup unconfirmed", error: null }
        result.status = "blocked"
        report.stop_reason = "iterator cleanup unconfirmed"
        return finish(report)
      }
      const restriction = outcome.error ? classifyRestriction(outcome.error, candidate.id) : null
      if (restriction) {
        const error = {
          tag: outcome.error?.tag ?? null,
          http_status: outcome.error?.http_status ?? null,
          scope: restriction.scope,
          category: restriction.category,
        }
        result.checks[index] = { name, status: "blocked", reason: `${restriction.category} restriction`, error }
        result.status = "blocked"
        if (
          restriction.scope === "global" ||
          (restriction.category === "rate-limit" && restriction.scope === "unknown")
        ) {
          report.stop_reason = `${restriction.scope} ${restriction.category} restriction`
          return finish(report)
        }
        advanceModel = true
        report.stop_reason = `${restriction.scope} ${restriction.category} restriction; advancing model`
        break
      }
      if (outcome.status !== "pass") {
        result.checks[index] = { name, status: outcome.status, reason: outcome.reason, error: null }
        result.status = outcome.status
        report.status = outcome.status
        report.stop_reason = outcome.reason ?? `${name} check ${outcome.status}`
        return finish(report)
      }
      result.checks[index] = { name, status: "pass", reason: null, error: null }
    }
    if (!advanceModel && result.checks.every((check) => check.status === "pass")) {
      result.status = "pass"
      report.status = "pass"
      report.stop_reason = "qualified"
      report.qualified_model = candidate.id
      return finish(report)
    }
  }
  if (!report.stop_reason) report.stop_reason = "candidate rotation exhausted"
  return finish(report)
}

function finish(report: RotationReport) {
  if (report.qualified_model) report.status = "pass"
  return report
}

export function classifyRestriction(input: RestrictionInput, model: string): Restriction | null {
  const text = normalize(`${input.message} ${input.body ?? ""}`)
  const tag = input.tag?.toLowerCase() ?? ""
  if (tag === "authentication" || input.http_status === 401 || input.http_status === 403)
    return { scope: "global", category: "authentication" }
  if (phrase(text, ["freetiererror", "free tier"])) return { scope: "global", category: "free-tier" }
  if (
    phrase(text, [
      "account quota",
      "account limit",
      "account usage limit",
      "quota for account",
      "quota for this account",
      "workspace quota",
      "quota for workspace",
      "organization quota",
      "quota for organization",
      "project quota",
      "quota for project",
      "shared quota",
      "global quota",
      "quota across all models",
      "quota for all models",
      "insufficient credits",
      "insufficient balance",
      "out of credits",
    ])
  )
    return { scope: "global", category: "quota" }
  const modelQuota = phrase(text, ["model quota", "model specific quota", "quota for this model"])
  const selectedQuota = model.length > 0 && phrase(text, [`quota exceeded for model ${normalize(model)}`])
  if (
    tag === "quotaexceeded" ||
    input.http_status === 402 ||
    phrase(text, ["quota exceeded", "quota exhausted", "quota depleted"])
  )
    return { scope: modelQuota || selectedQuota ? "model" : "unknown", category: "quota" }
  if (tag === "ratelimit" || input.http_status === 429)
    return { scope: modelQuota || selectedQuota ? "model" : "unknown", category: "rate-limit" }
  return null
}

function normalize(value: string) {
  return value.toLowerCase().replace(/[-_]/g, " ").replace(/\s+/g, " ").trim()
}

function phrase(value: string, phrases: string[]) {
  return phrases.some((item) => new RegExp(`(?:^|\\b)${escapeRegex(item)}(?:$|\\b)`).test(value))
}

function escapeRegex(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
}
