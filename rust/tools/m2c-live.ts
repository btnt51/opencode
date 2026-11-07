import { mkdtemp, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { isAbsolute, join } from "node:path"
import { selectCandidate } from "../e2e/openrouter-live-policy"

type Name = "stream" | "tool" | "cancel"
type Status = "pass" | "fail" | "blocked"
const nativeErrorCodes = ["PROVIDER_FAILED", "PROVIDER_PROTOCOL", "TOOL_FAILED", "LIMIT_EXCEEDED", "STORAGE_FAILED"] as const
type NativeErrorCode = typeof nativeErrorCodes[number]
type Check = { name: Name; status: Status; reason: string | null; steps: number | null; native_error_code: NativeErrorCode | null; tool_calls_completed: number }
type Message = { role: string; content: string; tool_calls?: { id: string; function: { name: string; arguments: string } }[]; tool_call_id?: string }
type History = { messages: Message[]; lastExecution: { status: string; reason: string | null; steps: number } | null }
type Event = { sessionID?: string; itemID?: string; event: string; content?: string; reason?: string; code?: string; steps?: number; callID?: string }
const started = Date.now()
const workEnd = started + 170000
const report = {
  schema_version: 1, profile: "full" as "full" | "stream-only", mode: "plan" as "plan" | "run", status: "blocked" as Status,
  selected_model: null as ReturnType<typeof selectCandidate>,
  catalog_url: "https://openrouter.ai/api/v1/models",
  selection_criterion: "minimum prompt + completion USD/token; completion, prompt, lexical ID tie breaks",
  pricing_per_million: null as { prompt: number; completion: number } | null,
  requests_attempted: 0 as number | null, checks: [] as Check[], stop_reason: null as string | null,
  native_rust_qualified: false, full_m2_qualified: false, sdk_used: false,
}
class Failure extends Error {
  constructor(readonly reason: string, readonly status: Status = "blocked") { super(reason) }
}
const remaining = () => Math.max(1, workEnd - Date.now())
const deadline = (end: number) => AbortSignal.timeout(Math.max(1, end - Date.now()))
async function bounded<T>(promise: Promise<T>, end: number): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    return await Promise.race([promise, new Promise<never>((_, reject) => {
      timer = setTimeout(() => reject(new Failure(Date.now() >= workEnd ? "global deadline exceeded" : "request deadline exceeded")), Math.max(1, end - Date.now()))
    })])
  } finally { clearTimeout(timer) }
}
function fixture(value: string) {
  if (!/^http:\/\/127\.0\.0\.1:[0-9]+(?:\/[^?#]*)?$/.test(value)) throw new Failure("invalid arguments", "fail")
  const port = Number(value.slice("http://127.0.0.1:".length).split("/")[0])
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Failure("invalid arguments", "fail")
  try { new URL(value) } catch { throw new Failure("invalid arguments", "fail") }
  return value.replace(/\/+$/, "")
}
async function check(name: Name, base: string, key: string): Promise<Check> {
  const cleanupEnd = Math.min(Date.now() + 45000, started + 179500)
  const end = Math.min(cleanupEnd - 9000, workEnd)
  const result: Check = { name, status: "blocked", reason: "runner setup failed", steps: null, native_error_code: null, tool_calls_completed: 0 }
  let directory: string | undefined
  let child: ReturnType<typeof Bun.spawn> | undefined
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined
  let admitted = false
  let establishedFailure: Failure | undefined
  let terminalObserved = false
  let url = ""
  const token = crypto.randomUUID().replaceAll("-", "")
  let sequence = 0
  const command = async (op: string, extra: Record<string, unknown> = {}, until = end) => {
    const response = await fetch(url + "/experimental/m2/command", {
      method: "POST", headers: { authorization: `Bearer ${token}`, "content-type": "application/json" },
      body: JSON.stringify({ id: String(++sequence), op, sessionID: "m2c", ...extra }), signal: deadline(until), redirect: "error",
    })
    const value = await response.json() as { ok: boolean; result: unknown }
    if (!response.ok || !value.ok) throw new Error("command transport unavailable")
    return value.result
  }
  try {
    const paths = ["OPENCODE_RUST_BIN", "OPENCODE_BUN", "OPENCODE_BRIDGE_HOST"].map((item) => process.env[item] ?? "")
    if (paths.some((path) => !isAbsolute(path))) throw new Failure("runner setup failed")
    directory = await mkdtemp(join(tmpdir(), "opencode-m2c-"))
    const selected = report.selected_model!
    const prices = report.pricing_per_million!
    child = Bun.spawn([paths[0], "serve", "--db", join(directory, "agent.sqlite"), "--directory", directory,
      "--base-url", base, "--model", selected.id, "--bun", paths[1], "--host", paths[2],
      "--timeout-ms", "40000", "--max-steps", name === "tool" ? "2" : "1",
      "--tool-policy", report.profile === "stream-only" ? "auto" : name === "tool" ? "echo-once" : "none",
      "--openrouter-price-cap", `${prices.prompt},${prices.completion}`, "--allow-provider-env", "OPENROUTER_API_KEY"], {
      cwd: directory, detached: true, env: { PATH: process.env.PATH ?? "", OPENCODE_TEST_HOME: directory,
        XDG_CONFIG_HOME: join(directory, "config"), XDG_DATA_HOME: join(directory, "data"),
        XDG_CACHE_HOME: join(directory, "cache"), XDG_STATE_HOME: join(directory, "state"),
        TMPDIR: directory, OPENROUTER_API_KEY: key, OPENCODE_RUST_HTTP_TOKEN: token },
      stdin: "ignore", stdout: "pipe", stderr: "ignore",
    })
    const output = child.stdout
    if (typeof output === "number" || !output) throw new Failure("runner setup failed")
    const readyReader = output.getReader()
    const readyDecoder = new TextDecoder()
    let ready = ""
    while (!ready.includes("\n")) {
      const part = await bounded(readyReader.read(), end)
      if (part.done) throw new Failure("runner setup failed")
      ready += readyDecoder.decode(part.value, { stream: true })
      if (ready.length > 4096) throw new Failure("runner setup failed")
    }
    const parsed = JSON.parse(ready.split("\n")[0]) as { event: string; url: string }
    if (parsed.event !== "ready" || !/^http:\/\/127\.0\.0\.1:[0-9]+$/.test(parsed.url)) throw new Failure("runner setup failed")
    url = parsed.url
    await command("session.create")
    const events = await fetch(url + "/experimental/m2/events", { headers: { authorization: `Bearer ${token}` }, signal: deadline(end), redirect: "error" })
    if (!events.ok || !events.body) throw new Failure("runner setup failed")
    reader = events.body.getReader()
    const eventDecoder = new TextDecoder()
    let pending = ""
    const next = async (): Promise<Event> => {
      while (true) {
        const split = pending.indexOf("\n\n")
        if (split >= 0) {
          const frame = pending.slice(0, split); pending = pending.slice(split + 2)
          const data = frame.split("\n").filter((line) => line.startsWith("data:")).map((line) => line.slice(5).trimStart()).join("\n")
          if (data) return JSON.parse(data) as Event
          continue
        }
        const part = await bounded(reader!.read(), end)
        if (part.done) throw new Error("transport closed")
        pending += eventDecoder.decode(part.value, { stream: true })
        if (pending.length > 1048576) throw new Failure("native execution failed", "fail")
      }
    }
    await next() // Connected subscription precedes the only admission.
    admitted = true
    await command("session.prompt", { itemID: "m2c-item", text: name === "tool"
      ? 'Call echo with exactly {"text":"M2C_TOOL_OK"}, then acknowledge the returned result in text.'
      : name === "cancel" ? "Write a long detailed explanation of counting, continuing for many sentences." : "Reply with a short greeting in plain text." })
    let text = ""
    let tool: Event | undefined
    let interruptedAt: number | undefined
    let terminal: Event
    while (true) {
      const event = await next()
      if (event.sessionID !== "m2c" || event.itemID !== "m2c-item") continue
      if (event.event === "execution.failed") result.native_error_code = nativeErrorCodes.find((code) => code === event.code) ?? null
      if (event.event === "tool.completed") result.tool_calls_completed += 1
      if (event.event === "text.delta" && event.content) {
        text += event.content
        if (name === "cancel" && interruptedAt === undefined) {
          interruptedAt = Date.now()
          await command("session.interrupt", {}, Math.min(end, interruptedAt + 5000))
        }
      }
      if (event.event === "tool.completed") tool = event
      if (["execution.completed", "execution.failed", "execution.interrupted"].includes(event.event)) { terminal = event; terminalObserved = true; break }
    }
    if (terminal.event === "execution.failed") establishedFailure = new Failure(terminal.code === "PROVIDER_FAILED" ? "provider unavailable" : terminal.code === "PROVIDER_PROTOCOL" ? "provider protocol incompatibility" : "native execution failed", terminal.code === "PROVIDER_FAILED" ? "blocked" : "fail")
    if (name === "cancel" && terminal.event === "execution.completed") establishedFailure = new Failure("cancellation opportunity unavailable")
    const history = await command("session.history") as History
    const execution = history.lastExecution
    if (execution && execution.status !== "running" && Number.isInteger(execution.steps)) result.steps = execution.steps
    if (terminal.event === "execution.failed") throw new Failure(terminal.code === "PROVIDER_FAILED" ? "provider unavailable" : terminal.code === "PROVIDER_PROTOCOL" ? "provider protocol incompatibility" : "native execution failed", terminal.code === "PROVIDER_FAILED" ? "blocked" : "fail")
    if (name === "cancel") {
      if (terminal.event === "execution.completed") throw new Failure("cancellation opportunity unavailable")
      if (!interruptedAt || Date.now() - interruptedAt > 5000 || terminal.reason !== "user" || execution?.status !== "interrupted" || execution.reason !== "user" || history.messages.some((message) => message.role === "assistant")) throw new Failure("cancellation did not settle", "fail")
    } else if (name === "stream") {
      if (!text || terminal.event !== "execution.completed" || execution?.status !== "completed" || execution.steps !== 1 || history.messages.filter((message) => message.role === "assistant").map((message) => message.content).join("") !== text) throw new Failure("stream evidence missing", "fail")
    } else {
      const callIndex = history.messages.findIndex((message) => message.role === "assistant" && message.tool_calls?.some((call) => call.id === tool?.callID && call.function.name === "echo" && call.function.arguments && JSON.parse(call.function.arguments).text === "M2C_TOOL_OK"))
      const call = history.messages[callIndex]
      const response = history.messages[callIndex + 1]
      const continuation = history.messages[callIndex + 2]
      if (terminal.event !== "execution.completed" || execution?.status !== "completed" || execution.steps !== 2 || !tool || tool.content !== "JS:M2C_TOOL_OK" || !call || response?.role !== "tool" || response.tool_call_id !== tool.callID || response.content !== "JS:M2C_TOOL_OK" || continuation?.role !== "assistant" || !continuation.content) throw new Failure("tool evidence missing", "fail")
    }
    result.status = "pass"; result.reason = null
  } catch (error) {
    const failure = establishedFailure ?? (error instanceof Failure && (
      !admitted || terminalObserved || error.reason === "request deadline exceeded" || error.reason === "global deadline exceeded"
    ) ? error : undefined)
    result.status = failure ? failure.status : "blocked"
    result.reason = failure ? failure.reason : Date.now() >= end ? (Date.now() >= workEnd ? "global deadline exceeded" : "request deadline exceeded") : admitted ? "request accounting unconfirmed" : "runner setup failed"
  } finally {
    if (admitted && result.steps === null && url) {
      try {
        await command("session.interrupt", {}, Math.min(cleanupEnd - 7000, Date.now() + 1000))
        const history = await command("session.history", {}, Math.min(cleanupEnd - 6000, Date.now() + 1000)) as History
        if (history.lastExecution && history.lastExecution.status !== "running" && Number.isInteger(history.lastExecution.steps)) result.steps = history.lastExecution.steps
      } catch { /* Missing final public accounting stays unknown. */ }
    }
    let cleanupConfirmed = true
    if (reader) { try { await bounded(reader.cancel(), Math.min(cleanupEnd, Date.now() + 300)) } catch { /* Process cleanup is independent of transport. */ } }
    if (child) {
      const owned = child
      const groupAlive = () => {
        try { process.kill(-owned.pid, 0); return true } catch (error) {
          if ((error as NodeJS.ErrnoException).code === "ESRCH") return false
          throw error
        }
      }
      try {
        if (owned.exitCode === null) {
          owned.kill("SIGTERM")
          try { await bounded(owned.exited, cleanupEnd - 2200) } catch { /* Escalate within reserved cleanup time. */ }
        }
        if (groupAlive()) process.kill(-owned.pid, "SIGKILL")
        await bounded(owned.exited, cleanupEnd - 1500)
        while (groupAlive() && Date.now() < cleanupEnd - 1000) await new Promise((resolve) => setTimeout(resolve, 20))
        if (groupAlive()) cleanupConfirmed = false
      } catch {
        cleanupConfirmed = false
        try { process.kill(-owned.pid, "SIGKILL") } catch { /* Already gone or cleanup remains unconfirmed. */ }
        try { await bounded(owned.exited, cleanupEnd - 1000) } catch { /* Report uncertainty below. */ }
      }
    }
    if (directory) {
      try { await bounded(rm(directory, { recursive: true, force: true }), cleanupEnd) } catch { cleanupConfirmed = false }
    }
    if (!cleanupConfirmed) { result.status = "blocked"; result.reason = "cleanup unconfirmed" }
    if (!admitted) result.steps = 0
    if (result.steps !== null && result.reason === "request accounting unconfirmed") { result.status = "fail"; result.reason = "native execution failed" }
    if (admitted && result.steps === null && (result.status === "pass" || result.reason === "request accounting unconfirmed")) { result.status = "blocked"; result.reason = "request accounting unconfirmed" }
  }
  return result
}
try {
  const args = Bun.argv.slice(2)
  if (args[0] !== "--plan" && args[0] !== "--run") throw new Failure("invalid arguments", "fail")
  report.mode = args[0] === "--run" ? "run" : "plan"
  let fixtureBase: string | undefined
  let streamOnly = false
  for (let index = 1; index < args.length; index++) {
    if (args[index] === "--stream-only" && !streamOnly && report.mode === "run") {
      streamOnly = true
      continue
    }
    if (args[index] === "--fixture-base-url" && fixtureBase === undefined && args[index + 1] !== undefined) {
      fixtureBase = fixture(args[++index])
      continue
    }
    throw new Failure("invalid arguments", "fail")
  }
  report.profile = streamOnly ? "stream-only" : "full"
  const base = fixtureBase ?? "https://openrouter.ai/api/v1"
  report.catalog_url = base + "/models"
  const key = process.env.OPENROUTER_API_KEY ?? ""
  if (report.mode === "run" && !key.trim()) throw new Failure("OPENROUTER_API_KEY required")
  try {
    const response = await fetch(report.catalog_url, { signal: AbortSignal.timeout(Math.min(15000, remaining())), redirect: "error" })
    if (!response.ok) throw new Failure("catalog unavailable")
    report.selected_model = selectCandidate(await response.json())
  } catch { throw new Failure("catalog unavailable") }
  if (!report.selected_model) throw new Failure("no eligible candidates")
  report.pricing_per_million = { prompt: report.selected_model.prompt * 1000000, completion: report.selected_model.completion * 1000000 }
  if (report.mode === "run") {
    const names: Name[] = streamOnly ? ["stream"] : ["stream", "tool", "cancel"]
    for (const name of names) {
      if (Date.now() >= workEnd) throw new Failure("global deadline exceeded")
      const outcome = await check(name, base, key)
      report.checks.push(outcome)
      report.requests_attempted = report.checks.some((item) => item.steps === null) ? null : report.checks.reduce((sum, item) => sum + item.steps!, 0)
      if (report.requests_attempted !== null && report.requests_attempted > (streamOnly ? 1 : 4)) throw new Failure("request budget exceeded", "fail")
      if (outcome.status !== "pass") throw new Failure(outcome.reason!, outcome.status)
      if (report.requests_attempted === null) throw new Failure("request accounting unconfirmed")
    }
    report.native_rust_qualified = !streamOnly && fixtureBase === undefined
  }
  report.status = "pass"
} catch (error) {
  report.status = error instanceof Failure ? error.status : "blocked"
  report.stop_reason = error instanceof Failure ? error.reason : "runner setup failed"
}
console.log(JSON.stringify(report))
process.exitCode = report.status === "pass" ? 0 : 1
