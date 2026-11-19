import { spawnSync } from "node:child_process"
import path from "node:path"
import { pathToFileURL } from "node:url"

function argument(name) {
  const index = process.argv.indexOf(name)
  const value = process.argv[index + 1]
  if (index < 0 || !value || value.startsWith("--")) throw new Error("missing argument")
  return value
}

const mode = argument("--mode")
const ownedRoot = path.resolve(argument("--owned-root"))
const workspace = mode === "seed" ? path.resolve(argument("--workspace")) : undefined
const registration = path.join(ownedRoot, "desktop", "opencode", "service-local.json")
const bun = process.env.DESKTOP_QUALIFICATION_BUN
const servicePath = process.env.DESKTOP_QUALIFICATION_CLIENT_SERVICE
const repository = process.env.DESKTOP_QUALIFICATION_REPO
if (!bun || !servicePath || !repository) throw new Error("public service helper configuration is unavailable")

const source = `
import { pathToFileURL } from "node:url"
const { Service } = await import(pathToFileURL(process.env.DESKTOP_QUALIFICATION_CLIENT_SERVICE).href)
const registration = process.env.DESKTOP_QUALIFICATION_SERVICE_FILE
const mode = process.env.DESKTOP_QUALIFICATION_MODE
let endpoint
let url
let headers
let info
const deadline = Date.now() + (mode === "stop" ? 8_000 : 80_000)
while (Date.now() < deadline) {
  endpoint = await Service.discover({ file: registration, version: "2.0.16" })
  if (endpoint) {
    url = new URL(endpoint.url)
    if (url.hostname === "0.0.0.0") url.hostname = "127.0.0.1"
    if (url.protocol !== "http:" || url.hostname !== "127.0.0.1" || !url.port || !endpoint.auth) throw new Error("owned service endpoint is invalid")
    headers = Service.headers(endpoint)
    try {
      const response = await fetch(url.origin + "/api/info", { headers, redirect: "error", signal: AbortSignal.timeout(1500) })
      const data = await response.json()
      if (response.status === 200 && data?.version === "2.0.16" && Number.isInteger(data?.pid)) {
        info = data
        break
      }
    } catch {}
  }
  await Bun.sleep(150)
}
if (!endpoint || !url || !headers || !info) throw new Error("owned service did not become ready")
if (mode === "seed") {
  const workspace = process.env.DESKTOP_QUALIFICATION_WORKSPACE
  const requestHeaders = { ...headers, "content-type": "application/json" }
  const response = await fetch(url.origin + "/api/session", {
    method: "POST",
    headers: requestHeaders,
    redirect: "error",
    body: JSON.stringify({ id: "ses_desktop_consumer", title: "DESKTOP_CONSUMER_SEEDED", location: { directory: workspace } }),
  })
  let result
  try { result = await response.json() } catch {}
  const session = result?.data
  if (response.status !== 200 || session?.id !== "ses_desktop_consumer" || session?.title !== "DESKTOP_CONSUMER_SEEDED") throw new Error("owned session setup failed")
  process.stdout.write(JSON.stringify({ baseUrl: url.origin, authorization: headers.authorization, serverPid: info.pid, seed: { status: response.status, id: session.id, title: session.title } }) + String.fromCharCode(10))
}
if (mode === "stop") {
  await Service.stop({ file: registration, pty: "clear" })
  process.stdout.write(JSON.stringify({ stopped: true, baseUrl: url.origin, serverPid: info.pid, registrationRemoved: !(await Bun.file(registration).exists()) }) + String.fromCharCode(10))
}
`

const result = spawnSync(bun, ["--eval", source], {
  cwd: repository,
  env: {
    ...process.env,
    DESKTOP_QUALIFICATION_SERVICE_FILE: registration,
    DESKTOP_QUALIFICATION_MODE: mode,
    ...(workspace ? { DESKTOP_QUALIFICATION_WORKSPACE: workspace } : {}),
  },
  encoding: "utf8",
  timeout: mode === "stop" ? 20_000 : 85_000,
  maxBuffer: 100_000,
})
if (result.error || result.status !== 0) {
  process.stderr.write(`SERVICE_${mode.toUpperCase()}_FAILED\n`)
  process.exitCode = 1
} else {
  const lines = result.stdout.trim().split(/\r?\n/).filter(Boolean)
  if (lines.length !== 1) {
    process.stderr.write(`SERVICE_${mode.toUpperCase()}_RESPONSE_INVALID\n`)
    process.exitCode = 1
  } else {
    try {
      JSON.parse(lines[0])
      process.stdout.write(lines[0] + "\n")
    } catch {
      process.stderr.write(`SERVICE_${mode.toUpperCase()}_RESPONSE_INVALID\n`)
      process.exitCode = 1
    }
  }
}
