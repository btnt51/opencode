import { pathToFileURL } from "node:url"

const requests: { method: string; path: string; status: number }[] = []
const fetchThrough = async (input: RequestInfo | URL, init?: RequestInit) => {
  const response = await fetch(input, init)
  const url = new URL(input instanceof Request ? input.url : input.toString())
  requests.push({
    method: init?.method ?? (input instanceof Request ? input.method : "GET"),
    path: url.pathname,
    status: response.status,
  })
  return response
}

try {
  const entry = process.env.OPENCODE_M3_CLIENT_ENTRY
  const token = process.env.OPENCODE_M3_BASIC_TOKEN
  const sessionID = process.env.OPENCODE_M3_SESSION_ID
  const baseUrl = process.env.OPENCODE_M3_BASE_URL
  const status = process.env.OPENCODE_M3_JOB_STATUS
  if (!entry || !token || !sessionID || !baseUrl ||
      (status !== "running" && status !== "completed" && status !== "error" && status !== "cancelled")) {
    throw new Error("missing public client input")
  }
  const { OpenCode } = await import(pathToFileURL(entry).href)
  const client = OpenCode.make({
    baseUrl,
    headers: { Authorization: `Basic ${Buffer.from(`opencode:${token}`).toString("base64")}` },
    fetch: fetchThrough,
  })
  const jobs = await client.experimental.job.list({ sessionID, kind: "shell", status })
  console.log(JSON.stringify({ jobs, requests }))
} catch {
  console.log(JSON.stringify({ error: "public Job client request failed" }))
  process.exitCode = 1
}
