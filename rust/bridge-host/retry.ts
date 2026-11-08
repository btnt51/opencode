import type { SessionRetry } from "@opencode/plugin/effect/session"

const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value)

export function validRetry(value: unknown): value is SessionRetry {
  if (!object(value) || !object(value.model) || !object(value.error) || !object(value.decision)) return false
  return (
    typeof value.sessionID === "string" && value.sessionID.length > 0 &&
    typeof value.agent === "string" && value.agent.length > 0 &&
    typeof value.model.id === "string" && value.model.id.length > 0 &&
    typeof value.model.providerID === "string" && value.model.providerID.length > 0 &&
    (value.model.variant === undefined || typeof value.model.variant === "string") &&
    typeof value.error.type === "string" && typeof value.error.message === "string" &&
    (value.error.status === undefined ||
      (Number.isInteger(value.error.status) && Number(value.error.status) >= 100 && Number(value.error.status) <= 599)) &&
    Number.isSafeInteger(value.attempt) && Number(value.attempt) > 0 &&
    (value.decision.retry === false ||
      (value.decision.retry === true && typeof value.decision.delay === "number" &&
        Number.isFinite(value.decision.delay) && value.decision.delay >= 0))
  )
}

export function retryResult(event: SessionRetry) {
  if (event.decision.retry === false) return { decision: { retry: false } }
  if (event.decision.retry !== true) throw new Error("Invalid retry decision")
  const delay = Number.isFinite(event.decision.delay) && event.decision.delay >= 0
    ? event.decision.delay
    : null
  return { decision: { retry: true, delay } }
}
