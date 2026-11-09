const project = process.env.OPENCODE_NI_REF_PROJECT!
const config = process.env.OPENCODE_NI_REF_CONFIG!
const database = process.env.OPENCODE_NI_REF_DATABASE!
const artifacts = process.env.OPENCODE_NI_ARTIFACTS!
const modelRequests: unknown[] = []
const httpRequests: any[] = []
const retryEvents: unknown[] = []
const contextEvents: unknown[] = []
const wireRequests: any[] = []
const usedHookEvents = new Set<number>()
let evidenceOrder = 0
const state = { sdkClosed: false, providerStopped: false }
let sdk: any
let retrySessionID = ""
let retryPrimaryCount = 0
let releaseRetry: (() => void) | undefined
let sawRetryPrimary: (() => void) | undefined
const retryGate = new Promise<void>((resolve) => { releaseRetry = resolve })
const firstRetryPrimary = new Promise<void>((resolve) => { sawRetryPrimary = resolve })

const answer = (id: string) => [
  `data: ${JSON.stringify({ type: "response.output_item.added", output_index: 0, item: { type: "message", id: "out_1", role: "assistant", content: [] } })}\n\n`,
  `data: ${JSON.stringify({ type: "response.output_text.delta", output_index: 0, content_index: 0, item_id: "out_1", delta: "fixture answer" })}\n\n`,
  `data: ${JSON.stringify({ type: "response.output_item.done", output_index: 0, item: { type: "message", id: "out_1", role: "assistant", content: [{ type: "output_text", text: "fixture answer" }] } })}\n\n`,
  `data: ${JSON.stringify({ type: "response.completed", response: { id, status: "completed", output: [{ type: "message", id: "out_1", role: "assistant", content: [{ type: "output_text", text: "fixture answer" }] }], usage: { input_tokens: 20, output_tokens: 4, total_tokens: 24 } } })}\n\n`,
].join("")

const provider = Bun.serve({
  hostname: "127.0.0.1",
  port: 0,
  async fetch(request) {
    const rawBody = await request.text()
    const body = rawBody ? JSON.parse(rawBody) : null
    const hookIndex = httpRequests.findIndex((hook, index) =>
      !usedHookEvents.has(index) && hook.method === request.method && hook.url === request.url && hook.body === rawBody,
    )
    const hook = hookIndex < 0 ? undefined : httpRequests[hookIndex]
    if (hookIndex >= 0) usedHookEvents.add(hookIndex)
    const wire = { occurrence: wireRequests.length + 1, order: ++evidenceOrder, method: request.method, url: request.url, body: rawBody, kind: hook?.kind ?? null, sessionID: hook?.sessionID ?? null, hookOccurrence: hookIndex < 0 ? null : hookIndex + 1 }
    wireRequests.push(wire)
    if (hook?.sessionID === retrySessionID && hook.kind === "primary") {
      retryPrimaryCount += 1
      if (retryPrimaryCount === 1) {
        sawRetryPrimary?.()
        await retryGate
        return new Response(JSON.stringify({ error: { message: "fixture server busy", type: "server_error" } }), {
          status: 503,
          headers: { "content-type": "application/json", "x-should-retry": "true" },
        })
      }
    }
    return new Response(answer(`resp_${wire.occurrence}`), { status: 200, headers: { "content-type": "text/event-stream" } })
  },
})
const loopback = `http://127.0.0.1:${provider.port}/v1`

const profile = {
  database: { path: database },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: config,
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: { apiKey: "fixture", baseURL: loopback, transport: "http" },
          models: { "fixture-model": { capabilities: { tools: true, input: ["text"], output: ["text"] }, limit: { context: 200000, output: 32000 } } },
        },
      },
    }),
  },
}

const addObserver = async () => {
  await sdk.plugin({
    id: "fixture.observe",
    async setup(ctx: any) {
      const registrations = [
        await ctx.session.hook("context", (event: unknown) => contextEvents.push({ order: ++evidenceOrder, event: JSON.parse(JSON.stringify(event)) })),
        await ctx.session.hook("model.request", (event: any) => modelRequests.push({ order: ++evidenceOrder, sessionID: event.sessionID, agent: event.agent, model: event.model, kind: event.kind, baseURL: event.baseURL })),
        await ctx.session.hook("http.request", async (event: any) => httpRequests.push({ order: ++evidenceOrder, sessionID: event.sessionID, agent: event.agent, model: event.model, kind: event.kind, method: event.request.method, url: event.request.url, body: await event.request.clone().text() })),
        await ctx.session.hook("retry", (event: unknown) => retryEvents.push({ order: ++evidenceOrder, event: JSON.parse(JSON.stringify(event)) })),
      ]
      return async () => { for (const registration of registrations.reverse()) await registration.dispose() }
    },
  })
}

const logs = async (sessionID: string) => {
  const result = []
  for await (const event of sdk.session.log({ sessionID, follow: false })) result.push(event)
  return result
}

const runPrompt = async (id: string, values: Array<{ key: string; value: unknown }>) => {
  const session = await sdk.session.create({ id, location: { directory: project }, model: { providerID: "fixture", id: "fixture-model" } })
  for (const entry of values) await sdk.session.instructions.entry.put({ sessionID: session.id, key: entry.key, value: entry.value })
  await sdk.session.prompt({ sessionID: session.id, id: `msg_${id}`, text: `fixture ${id}` })
  await sdk.session.wait({ sessionID: session.id })
  return { sessionID: session.id, entries: await sdk.session.instructions.entry.list({ sessionID: session.id }), events: await logs(session.id) }
}

let report: Record<string, unknown> = {}
try {
  const { OpenCode } = await import(process.env.OPENCODE_NI_SDK_ENTRY!)
  sdk = await OpenCode.create(profile)
  await addObserver()

  const firstStored = await runPrompt("ses_ni_first_blob", [
    { key: "a", value: { z: 1, a: 2 } },
    { key: "numeric", value: { "10": "ten", "2": "two", A: "upper" } },
  ])
  const laterEquivalent = await runPrompt("ses_ni_later_blob", [{ key: "b", value: { a: 2, z: 1 } }])
  const sameObservation = await runPrompt("ses_ni_same_observation", [
    { key: "aa", value: { north: 1, south: 2 } },
    { key: "bb", value: { south: 2, north: 1 } },
  ])
  const unicode = await runPrompt("ses_ni_unicode_wire", [
    { key: "lone", value: "left-\ud800-right" },
    { key: "literal", value: "\\ud800" },
    { key: "pair", value: "😀" },
    { key: "object", value: { escaped: "\\ud800" } },
  ])

  retrySessionID = "ses_ni_retry_reference"
  const retrySession = await sdk.session.create({ id: retrySessionID, location: { directory: project }, model: { providerID: "fixture", id: "fixture-model" } })
  await sdk.session.instructions.entry.put({ sessionID: retrySession.id, key: "retry", value: "before" })
  await sdk.session.prompt({ sessionID: retrySession.id, id: "msg_ni_retry_reference", text: "reference retry root" })
  let timeout: ReturnType<typeof setTimeout> | undefined
  try {
    await Promise.race([firstRetryPrimary, new Promise((_, reject) => { timeout = setTimeout(() => reject(new Error("SETUP_PRIMARY_TIMEOUT")), 75000) })])
  } finally {
    if (timeout) clearTimeout(timeout)
  }
  await sdk.session.instructions.entry.put({ sessionID: retrySession.id, key: "retry", value: "\ud800" })
  const beforeRetryEvents = await logs(retrySession.id)
  releaseRetry?.()
  await sdk.session.wait({ sessionID: retrySession.id })
  const afterRetryEvents = await logs(retrySession.id)
  const retryContext = await sdk.session.context({ sessionID: retrySession.id })
  const retryEntries = await sdk.session.instructions.entry.list({ sessionID: retrySession.id })

  report = {
    schema_version: 1,
    task: "native-instructions-reference-boundaries",
    baseline_commit: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
    observations: { first_stored: firstStored, later_equivalent: laterEquivalent, same_observation: sameObservation, unicode, before_retry_events: beforeRetryEvents, after_retry_events: afterRetryEvents, retry_context: retryContext, retry_entries: retryEntries },
    provider: { requests: wireRequests, model_requests: modelRequests, http_requests: httpRequests, retry_events: retryEvents, context_events: contextEvents },
    identities: {
      first_stored_primary: httpRequests.filter((item) => item.kind === "primary" && item.sessionID === firstStored.sessionID),
      later_equivalent_primary: httpRequests.filter((item) => item.kind === "primary" && item.sessionID === laterEquivalent.sessionID),
      same_observation_primary: httpRequests.filter((item) => item.kind === "primary" && item.sessionID === sameObservation.sessionID),
      unicode_primary: httpRequests.filter((item) => item.kind === "primary" && item.sessionID === unicode.sessionID),
      retry_primary: httpRequests.filter((item) => item.kind === "primary" && item.sessionID === retrySessionID),
    },
  }
} catch (cause) {
  report = { schema_version: 1, task: "native-instructions-reference-boundaries", baseline_commit: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", error: cause instanceof Error ? cause.message : String(cause), provider: { requests: wireRequests, model_requests: modelRequests, http_requests: httpRequests, retry_events: retryEvents, context_events: contextEvents } }
} finally {
  releaseRetry?.()
  if (sdk) {
    try {
      await sdk.close()
      state.sdkClosed = true
    } catch {
      state.sdkClosed = false
    }
  }
  try {
    provider.stop(true)
    state.providerStopped = true
  } catch {
    state.providerStopped = false
  }
  report.cleanup = state
  await Bun.write(`${artifacts}/reference-boundaries-v14-r2.json`, JSON.stringify(report, null, 2) + "\n")
}

if (!state.sdkClosed || !state.providerStopped || report.error) process.exitCode = 1
