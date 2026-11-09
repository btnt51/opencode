import type { Lane } from "./catalog"
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json }
export type Status = "pass" | "fail" | "unproven"
export type Operation = {
  id: string
  case_id: string
  lane: Lane
  ordinal: number
  kind: "library" | "sdk" | "http" | "event" | "provider" | "lifecycle" | "hook"
  request: Json
  response: Json
  raw: { request: string | null; response: string | null }
  error: null | { code: string; message: string }
}
export type Outcome = { id: string; status: Status; operation_ids: string[]; reason: string | null }
export const json = (value: unknown): Json => (value === undefined ? null : JSON.parse(JSON.stringify(value)))
export const rank = (values: Status[]): Status =>
  values.includes("fail") ? "fail" : values.includes("unproven") ? "unproven" : "pass"
export const counts = (values: Status[]) => ({
  total: values.length,
  pass: values.filter((value) => value === "pass").length,
  fail: values.filter((value) => value === "fail").length,
  unproven: values.filter((value) => value === "unproven").length,
})
export function headers(value: Headers) {
  const entries = [...value.entries()].map(([key, item]) => [
    key.toLowerCase(),
    key.toLowerCase() === "authorization" ? "[REDACTED]" : item,
  ])
  return {
    headers: Object.fromEntries(entries) as Record<string, string>,
    redacted_headers: value.has("authorization") ? ["authorization"] : [],
  }
}
export const parse = (text: string, contentType: string | null): Json =>
  !text ? null : contentType?.includes("json") ? JSON.parse(text) : text
export async function request(value: Request) {
  const body = await value.clone().text()
  return {
    value: {
      method: value.method,
      url: value.url,
      ...headers(value.headers),
      body: parse(body, value.headers.get("content-type")),
    },
    raw: value.body === null ? null : body,
  }
}
