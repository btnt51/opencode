import { chmod, readFile, writeFile } from "node:fs/promises"

const project = process.env.OPENCODE_NI_PROJECT!
const config = process.env.OPENCODE_NI_CONFIG!
const database = process.env.OPENCODE_NI_DATABASE!
const reportPath = process.env.OPENCODE_NI_REPORT!
const originalMessageID = "msg_native_ni05_baseline"
const originalText = "NI05 pinned public unreadable project instruction stimulus"
const agentsPath = `${project}/AGENTS.md`
const reports: Record<string, unknown> = {}
const state = {
  permissionDeniedBeforeSDK: false,
  permissionsRestored: false,
  sdkClosed: false,
}
const providerRequests: unknown[] = []
const modelRequests: unknown[] = []
const httpRequests: unknown[] = []

await writeFile(agentsPath, "Pinned baseline unreadability fixture.\n")
try {
  await chmod(agentsPath, 0)
} catch {
  await chmod(agentsPath, 0o644)
  state.permissionsRestored = true
  throw new Error("SETUP_CHMOD_FAILED")
}
try {
  await readFile(agentsPath, "utf8")
} catch (cause) {
  const code = cause !== null && typeof cause === "object" ? (cause as { code?: unknown }).code : undefined
  if (code === "EACCES" || code === "EPERM") state.permissionDeniedBeforeSDK = true
  else {
    await chmod(agentsPath, 0o644)
    state.permissionsRestored = true
    throw new Error("SETUP_READ_FAILED")
  }
}

if (!state.permissionDeniedBeforeSDK) {
  await chmod(agentsPath, 0o644)
  state.permissionsRestored = true
  throw new Error("SETUP_PERMISSION_DENIAL_FAILED")
}

const response = (event: unknown) => `data: ${JSON.stringify(event)}\n\n`
let provider: ReturnType<typeof Bun.serve> | undefined
try {
  provider = Bun.serve({
  hostname: "127.0.0.1",
  port: 0,
  async fetch(request) {
    const body = await request.text()
    providerRequests.push({
      method: request.method,
      url: request.url,
      headers: Object.fromEntries(
        [...request.headers].map(([key, value]) => [key, key.toLowerCase() === "authorization" ? "[REDACTED]" : value]),
      ),
      body: body ? JSON.parse(body) : null,
      raw_body: body || null,
    })
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(
          new TextEncoder().encode(
            [
              response({ type: "response.output_item.added", output_index: 0, item: { type: "message", id: "out_1", role: "assistant", content: [] } }),
              response({ type: "response.output_text.delta", output_index: 0, content_index: 0, item_id: "out_1", delta: "fixture answer" }),
              response({ type: "response.output_item.done", output_index: 0, item: { type: "message", id: "out_1", role: "assistant", content: [{ type: "output_text", text: "fixture answer" }] } }),
              response({ type: "response.completed", response: { id: `resp_${providerRequests.length}`, status: "completed", output: [{ type: "message", id: "out_1", role: "assistant", content: [{ type: "output_text", text: "fixture answer" }] }], usage: { input_tokens: 20, output_tokens: 4, total_tokens: 24 } } }),
            ].join(""),
          ),
        )
        controller.close()
      },
    })
    return new Response(stream, { status: 200, headers: { "content-type": "text/event-stream" } })
  },
  })
} catch (cause) {
  await chmod(agentsPath, 0o644)
  state.permissionsRestored = true
  throw cause
}

const error = (value: unknown) => {
  if (value === null || typeof value !== "object") return { message: String(value) }
  const item = value as Record<string, unknown>
  return {
    name: typeof item.name === "string" ? item.name : undefined,
    code: typeof item.code === "string" ? item.code : undefined,
    status: typeof item.status === "number" ? item.status : undefined,
    message: typeof item.message === "string" ? item.message : String(value),
  }
}

const snapshot = async (sdk: any, sessionID: string, phase: string) => {
  const result: Record<string, unknown> = {
    provider_requests: structuredClone(providerRequests),
    model_requests: structuredClone(modelRequests),
    http_requests: structuredClone(httpRequests),
  }
  for (const [key, operation] of [
    ["inbox", () => sdk.session.inbox.list({ sessionID })],
    ["messages", () => sdk.message.list({ sessionID, type: "user", order: "asc" })],
    ["context", () => sdk.session.context({ sessionID })],
    ["events", async () => {
      const events = []
      for await (const event of sdk.session.log({ sessionID, follow: false })) events.push(event)
      return events
    }],
  ] as const) {
    try {
      result[key] = await operation()
    } catch (cause) {
      result[`${key}_error`] = error(cause)
    }
  }
  result.phase = phase
  return result
}

const observeRequests = async (sdk: any) => {
  await sdk.plugin({
    id: "fixture.request-observer",
    async setup(ctx: any) {
      const model = await ctx.session.hook("model.request", (event: any) => {
        modelRequests.push({ sessionID: event.sessionID, agent: event.agent, model: event.model, kind: event.kind, baseURL: event.baseURL })
      })
      const http = await ctx.session.hook("http.request", async (event: any) => {
        httpRequests.push({
          sessionID: event.sessionID,
          agent: event.agent,
          model: event.model,
          kind: event.kind,
          method: event.request.method,
          url: event.request.url,
          body: await event.request.clone().text(),
        })
      })
      return async () => {
        await http.dispose()
        await model.dispose()
      }
    },
  })
}

const awaitAttempt = async (sdk: any, sessionID: string) => {
  const result: Record<string, unknown> = { prompt_error: null, wait_error: null, attempt_settled: false }
  try {
    await sdk.session.wait({ sessionID })
    result.attempt_settled = true
  } catch (cause) {
    result.wait_error = error(cause)
    result.attempt_settled = true
  }
  return result
}

let sdk: any
let sessionID = "ses_native_ni05_baseline"
const serverURL = `http://127.0.0.1:${provider!.port}/v1`
try {
  const { OpenCode } = await import(process.env.OPENCODE_NI_SDK_ENTRY!)
  const options = {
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
            settings: { apiKey: "fixture", baseURL: serverURL, transport: "http" },
            models: {
              "fixture-model": {
                capabilities: { tools: true, input: ["text"], output: ["text"] },
                limit: { context: 200000, output: 32000 },
              },
            },
          },
        },
      }),
    },
  }

  sdk = await OpenCode.create(options)
  await observeRequests(sdk)
  const session = await sdk.session.create({
    id: sessionID,
    location: { directory: project },
    model: { providerID: "fixture", id: "fixture-model" },
  })
  sessionID = session.id
  try {
    await sdk.session.prompt({ sessionID, id: originalMessageID, text: originalText })
  } catch (cause) {
    reports.initial_prompt_error = error(cause)
  }
  const beforeAttempt = await awaitAttempt(sdk, sessionID)
  reports.observations = {
    before_restore: { ...beforeAttempt, ...(await snapshot(sdk, sessionID, "before_restore")) },
  }

    await chmod(agentsPath, 0o644)
  state.permissionsRestored = true
  await sdk.close()
  sdk = undefined
  state.sdkClosed = true

  sdk = await OpenCode.create(options)
  await observeRequests(sdk)
  try {
    await sdk.session.prompt({ sessionID, id: originalMessageID, text: originalText, resume: true })
  } catch (cause) {
    reports.resumed_prompt_error = error(cause)
  }
  const afterAttempt = await awaitAttempt(sdk, sessionID)
  reports.observations.after_restore = { ...afterAttempt, ...(await snapshot(sdk, sessionID, "after_restore")) }
  const loopbackHTTP = httpRequests.filter((item: any) => item.url.startsWith(serverURL.replace(/\/v1$/, "")))
  const correlations = providerRequests.map((wire: any, wireIndex: number) => {
    const matches = loopbackHTTP.flatMap((hook: any, hookIndex: number) =>
      hook.method === wire.method && hook.url === wire.url && hook.body === wire.raw_body ? [hookIndex] : [],
    )
    return { wireIndex, hookIndices: matches, status: matches.length === 1 ? "matched" : matches.length === 0 ? "unmatched" : "ambiguous" }
  })
  const primaryModels = modelRequests.filter((item: any) => item.sessionID === sessionID && item.kind === "primary")
  const primaryWireIndices = correlations.filter((item: any) => item.status === "matched" && loopbackHTTP[item.hookIndices[0]]?.kind === "primary").map((item: any) => item.wireIndex)
  const correlatedHookIndices = correlations.flatMap((item: any) => item.status === "matched" ? item.hookIndices : [])
  reports.request_evidence = {
    model_requests: modelRequests,
    http_requests: httpRequests,
    wire_requests: providerRequests,
    correlations,
    unmatched_http_indices: loopbackHTTP.flatMap((_: unknown, index: number) => correlatedHookIndices.includes(index) ? [] : [index]),
  }
  reports.actual_baseline = {
    initial_pending_item_present: JSON.stringify(reports.observations.before_restore.inbox).includes(originalMessageID),
    initial_visible_user_message_present: JSON.stringify(reports.observations.before_restore.messages).includes(originalMessageID),
    initial_provider_request_count: (reports.observations.before_restore.provider_requests as unknown[]).length,
    after_restore_visible_user_message_present: JSON.stringify(reports.observations.after_restore.messages).includes(originalMessageID),
    after_restore_message_id_occurrences: JSON.stringify(reports.observations.after_restore.messages).split(originalMessageID).length - 1,
    after_restore_pending_item_present: JSON.stringify(reports.observations.after_restore.inbox).includes(originalMessageID),
    after_restore_provider_request_count: (reports.observations.after_restore.provider_requests as unknown[]).length,
    after_restore_primary_model_request_count: primaryModels.length,
    after_restore_primary_wire_count: primaryWireIndices.length,
    title_model_request_count: modelRequests.filter((item: any) => item.sessionID === sessionID && item.kind === "title").length,
    wire_correlations_complete: correlations.every((item: any) => item.status === "matched") && reports.request_evidence.unmatched_http_indices.length === 0,
  }
} catch (cause) {
  reports.fixture_error = error(cause)
} finally {
  if (!state.permissionsRestored) {
    try {
      await chmod(agentsPath, 0o644)
      state.permissionsRestored = true
    } catch {
      state.permissionsRestored = false
    }
  }
  if (sdk) {
    try {
      await sdk.close()
      state.sdkClosed = true
    } catch {
      state.sdkClosed = false
    }
  }
  let providerStopped = true
  if (provider) {
    try {
      provider.stop(true)
    } catch {
      providerStopped = false
    }
  }
  reports.cleanup = { permissions_restored: state.permissionsRestored, sdk_closed: state.sdkClosed, provider_stopped: providerStopped }
  reports.schema_version = 1
  reports.baseline_commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
  reports.permission_denied_before_sdk = state.permissionDeniedBeforeSDK
  reports.provider_requests = providerRequests
  await Bun.write(reportPath, JSON.stringify(reports, null, 2) + "\n")
}

if (reports.fixture_error || !state.permissionDeniedBeforeSDK || !state.permissionsRestored || !state.sdkClosed) process.exitCode = 1

