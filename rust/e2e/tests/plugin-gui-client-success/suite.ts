import { mountPlugins, until } from "@fixture/host"
import { OpenCode } from "@opencode/client"
import casesFile from "./public-cases.json" with { type: "json" }
import projections from "./sdk-projections.json" with { type: "json" }

type Case = {
  sdkPath: string
  input: unknown
  hasInput: boolean
  verb: string
  path: string
  query: [string, string][]
  headers: Record<string, string>
  bodyKind: "none" | "json" | "binary"
  body: unknown
  status: number
  response: unknown
  expectedResult: "undefined" | "response" | "bytes"
  responseMedia?: string
}
type Trace = {
  tag: string
  method: string
  path: string
  query: [string, string][]
  headers: Record<string, string>
  body: unknown
}
type Result = {
  status: "passed" | "failed"
  requests: Trace[]
  results: { sdkPath: string; value?: unknown; error?: string }[]
  errors: string[]
  mounted: boolean
  cleaned: boolean
  statusBefore?: unknown
  statusAfter?: unknown
  escaped?: unknown
}

declare global {
  interface Window {
    __pluginGuiClientSuccessResult?: Result
  }
}

const result: Result = {
  status: "failed",
  requests: [],
  results: [],
  errors: [],
  mounted: false,
  cleaned: false,
}
const traces: Trace[] = []
const contractCases = (casesFile as { cases: Case[] }).cases
const caseByTag = new Map(contractCases.map((item) => [item.sdkPath, item]))
const unwrapData = new Set((projections as { unwrapData: string[] }).unwrapData)
let work: Promise<void> | undefined
let controller: Awaited<ReturnType<typeof mountPlugins>> | undefined

function publish() {
  window.__pluginGuiClientSuccessResult = result
  const target = document.querySelector<HTMLElement>("#result")
  if (target) {
    target.dataset.status = result.status
    target.textContent = JSON.stringify(result)
  }
}

function fail(message: string) {
  result.errors.push(message)
}

function stable(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b))
    return `{${entries.map(([key, item]) => `${JSON.stringify(key)}:${stable(item)}`).join(",")}}`
  }
  return JSON.stringify(value) ?? String(value)
}

function safeValue(value: unknown): unknown {
  if (value === undefined) return { type: "undefined" }
  if (value instanceof Uint8Array) return Array.from(value)
  return JSON.parse(JSON.stringify(value))
}

function same(actual: unknown, expected: unknown, label: string, sdkPath: string) {
  if (stable(actual) !== stable(expected)) {
    fail(`${sdkPath}: ${label} mismatch; expected ${stable(expected)}, got ${stable(actual)}`)
  }
}

function resolveMethod(client: unknown, sdkPath: string) {
  const parts = sdkPath.split(".")
  let owner = client as Record<string, unknown>
  for (const part of parts.slice(0, -1)) {
    const next = owner[part]
    if (!next || (typeof next !== "object" && typeof next !== "function")) {
      throw new Error(`${sdkPath}: public method path is unavailable`)
    }
    owner = next as Record<string, unknown>
  }
  const name = parts.at(-1)!
  const method = owner[name]
  if (typeof method !== "function") throw new Error(`${sdkPath}: public method is not callable`)
  if (sdkPath === "rpc.call" && !Object.hasOwn(owner, "call")) {
    throw new Error("rpc.call: expected an own callable public property")
  }
  return { owner, method: method as (...args: unknown[]) => Promise<unknown> }
}

async function fetchCase(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = new Request(input, init)
  const url = new URL(request.url)
  if (url.origin !== "http://fixture.local") throw new Error(`Unexpected non-local request origin: ${url.origin}`)
  const tag = request.headers.get("x-positive-case") ?? ""
  const item = caseByTag.get(tag)
  if (!item) throw new Error(`Request missing an approved x-positive-case tag: ${tag || "<empty>"}`)
  const requestBody = request.body === null ? null : await request.clone().arrayBuffer()
  let body: unknown = null
  if (item.bodyKind === "json") body = requestBody === null ? null : JSON.parse(new TextDecoder().decode(requestBody))
  if (item.bodyKind === "binary") body = requestBody === null ? null : Array.from(new Uint8Array(requestBody))
  if (item.bodyKind === "none" && requestBody && requestBody.byteLength > 0) {
    body = Array.from(new Uint8Array(requestBody))
  }

  const trace: Trace = {
    tag,
    method: request.method,
    path: url.pathname,
    query: [...url.searchParams.entries()],
    headers: Object.fromEntries(
      [...new Set([...Object.keys(item.headers), "x-positive-case"])].map((name) => [name, request.headers.get(name) ?? ""]),
    ),
    body,
  }
  traces.push(trace)

  same(trace.method, item.verb, "HTTP method", tag)
  same(trace.path, item.path, "HTTP path", tag)
  same(trace.query, item.query, "query", tag)
  for (const [name, value] of Object.entries(item.headers)) {
    same(request.headers.get(name), value, `header ${name}`, tag)
  }
  same(request.headers.get("x-positive-case"), tag, "case tag header", tag)
  if (item.bodyKind === "none") same(body, null, "request body", tag)
  else same(body, item.body, "request body", tag)

  if (item.status === 204) return new Response(null, { status: 204 })
  if (item.expectedResult === "bytes") {
    return new Response(new Uint8Array(Array.isArray(item.response) ? item.response : []), {
      status: item.status,
      headers: { "content-type": item.responseMedia },
    })
  }
  return new Response(JSON.stringify(item.response), {
    status: item.status,
    headers: { "content-type": "application/json" },
  })
}

async function runCases(client: unknown) {
  for (const item of contractCases) {
    const evidence = { sdkPath: item.sdkPath } as { sdkPath: string; value?: unknown; error?: string }
    const before = traces.filter((trace) => trace.tag === item.sdkPath).length
    try {
      const { owner, method } = resolveMethod(client, item.sdkPath)
      const options = { headers: { "x-positive-case": item.sdkPath } }
      const input = item.bodyKind === "binary"
        ? { ...(item.input as Record<string, unknown>), payload: Uint8Array.from(item.body as number[]) }
        : item.input
      const value = item.hasInput
        ? await method.call(owner, input, options)
        : await method.call(owner, options)
      if (item.expectedResult === "undefined") {
        if (value !== undefined) fail(`${item.sdkPath}: expected undefined, got ${stable(safeValue(value))}`)
        evidence.value = { type: "undefined" }
      } else if (item.expectedResult === "bytes") {
        if (!(value instanceof Uint8Array)) fail(`${item.sdkPath}: expected Uint8Array result`)
        const actual = value instanceof Uint8Array ? Array.from(value) : safeValue(value)
        same(actual, item.response, "byte result", item.sdkPath)
        evidence.value = actual
      } else {
        const expected = unwrapData.has(item.sdkPath)
          ? (item.response as { data?: unknown }).data
          : item.response
        same(value, expected, "SDK result", item.sdkPath)
        evidence.value = safeValue(value)
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      evidence.error = message
      fail(`${item.sdkPath}: call failed: ${message}`)
    }
    const matched = traces.filter((trace) => trace.tag === item.sdkPath)
    if (matched.length !== 1) fail(`${item.sdkPath}: expected exactly one tagged HTTP request, got ${matched.length - before}`)
    result.results.push(evidence)
  }
}

async function main() {
  try {
    if (new Set(contractCases.map((item) => item.sdkPath)).size !== contractCases.length) {
      fail("public cases contain duplicate sdkPath IDs")
    }
    const client = OpenCode.make({ baseUrl: "http://fixture.local", fetch: fetchCase })
    controller = await mountPlugins({
      plugin: () => ({ options: {}, client: () => client }),
      definitions: [
        {
          id: "fixture.http",
          windowEntry: async () => ({
            default: (ctx: { client: unknown }) => {
              work = runCases(ctx.client)
              return () => {
                result.cleaned = true
              }
            },
          }),
        },
      ],
    })
    result.mounted = true
    result.statusBefore = safeValue(controller.status("fixture.http"))
    await until(() => work !== undefined)
  } catch (error) {
    fail(`startup: ${error instanceof Error ? error.message : String(error)}`)
  } finally {
    if (work) {
      try {
        await work
      } catch (error) {
        fail(`component work: ${error instanceof Error ? error.message : String(error)}`)
      }
    }
    if (controller) {
      try {
        await controller.unmount()
      } catch (error) {
        fail(`unmount: ${error instanceof Error ? error.message : String(error)}`)
      }
      try {
        result.statusAfter = safeValue(controller.status("fixture.http"))
      } catch (error) {
        fail(`status after unmount: ${error instanceof Error ? error.message : String(error)}`)
      }
      try {
        const escaped = await controller.escaped()
        result.escaped = safeValue(escaped)
        const empty = escaped === undefined || escaped === null || escaped === false || escaped === ""
          || (Array.isArray(escaped) && escaped.length === 0)
          || (typeof escaped === "object" && Object.keys(escaped as Record<string, unknown>).length === 0)
        if (!empty) fail(`escaped observation was not empty: ${stable(safeValue(escaped))}`)
      } catch (error) {
        fail(`escaped observation: ${error instanceof Error ? error.message : String(error)}`)
      }
    }
    result.requests = traces
    if (result.mounted && !result.cleaned) fail("component cleanup was not observed after unmount")
    if (result.results.length !== contractCases.length) fail(`expected ${contractCases.length} result records, got ${result.results.length}`)
    if (traces.length !== contractCases.length) fail(`expected ${contractCases.length} total HTTP requests, got ${traces.length}`)
    result.status = result.errors.length === 0 ? "passed" : "failed"
    publish()
  }
}

void main()
