// Only the small structured provider error is eligible for public projection.
// Headers, arbitrary bodies and descriptions carrying credentials stay private.
export async function safeErrorBody(request: Request, response: Response) {
  const body = await response.clone().json() as unknown
  if (body === null || typeof body !== "object" || Array.isArray(body) || Object.keys(body).some((key) => key !== "error")) return
  const error = Reflect.get(body, "error") as unknown
  if (error === null || typeof error !== "object" || Array.isArray(error) || Object.keys(error).some((key) => !["message", "type", "code"].includes(key))) return
  const message = Reflect.get(error, "message") as unknown
  if (typeof message !== "string") return
  const secrets = [...request.headers].flatMap(([key, value]) => /authorization|api.?key|token|secret|cookie/i.test(key)
    ? [value, value.replace(/^Bearer\s+/i, "")].filter((value) => value.length > 0) : [])
  if (Object.values(error).some((value) => typeof value !== "string" || value.length > 2048 ||
    /\bBearer\s+\S+|(?:access[_-]?token|refresh[_-]?token|api[_-]?key)["'\\]*\s*[:=]\s*\S+/i.test(value) || secrets.some((secret) => value.includes(secret)))) return
  return { body: JSON.stringify(body), message }
}
