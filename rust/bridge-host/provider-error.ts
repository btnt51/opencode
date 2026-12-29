// Only the small structured provider error is eligible for public projection.
// Headers, arbitrary bodies and descriptions carrying credentials stay private.
export async function safeErrorBody(request: Request, response: Response) {
  const body = await response.clone().json() as unknown
  if (body === null || typeof body !== "object" || Array.isArray(body) || Object.keys(body).some((key) => key !== "error")) return
  if (!("error" in body)) return
  const error = body.error
  if (error === null || typeof error !== "object" || Array.isArray(error) || Object.keys(error).some((key) => !["message", "type", "code"].includes(key))) return
  if (!("message" in error) || typeof error.message !== "string") return
  const message = error.message
  const secrets = [...request.headers].flatMap(([key, value]) => /authorization|api.?key|token|secret|cookie/i.test(key)
    ? [value, value.replace(/^Bearer\s+/i, "")].filter((value) => value.length > 0) : [])
  if (Object.values(error).some((value) => typeof value !== "string" || value.length > 2048 ||
    /\bBearer\s+\S+|(?:access[_-]?token|refresh[_-]?token|api[_-]?key)["'\\]*\s*[:=]\s*\S+/i.test(value) || secrets.some((secret) => value.includes(secret)))) return
  return { body: JSON.stringify(body), message }
}
