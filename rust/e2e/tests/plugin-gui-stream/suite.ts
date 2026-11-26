import { mountPlugins, until } from "@fixture/host"
import { OpenCode } from "@opencode/client"
import { Rpc } from "@opencode/schema/rpc"
import { z } from "zod"

type Result = {
  status: "passed" | "failed"
  mounted: boolean
  cleaned: boolean
  observations: unknown[]
  errors: string[]
}

declare global {
  interface Window {
    __pluginGuiStreamResult?: Result
  }
}

const result: Result = {
  status: "failed",
  mounted: false,
  cleaned: false,
  observations: [],
  errors: [],
}
let work: Promise<void> | undefined
let controller: Awaited<ReturnType<typeof mountPlugins>> | undefined

const selected = {
  id: "evt_model",
  created: 1717171717000,
  type: "session.model.selected",
  durable: { aggregateID: "ses_sdk", seq: 6, version: 1 },
  data: { sessionID: "ses_sdk", model: { id: "claude", providerID: "anthropic" } },
}
const synced = { type: "log.synced", aggregateID: "ses_sdk", seq: 6 }
const rpc = Rpc.define({
  id: "fixture.tui-sdk",
  methods: {
    echo: {
      input: z.object({ text: z.string() }),
      output: z.object({ text: z.string() }),
    },
  },
  events: {},
})

function fail(message: string) {
  result.errors.push(message)
}

function same(actual: unknown, expected: unknown, label: string) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    fail(`${label} mismatch: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)
  }
}

function publish() {
  window.__pluginGuiStreamResult = result
  const target = document.querySelector<HTMLElement>("#result")
  if (!target) return
  target.dataset.status = result.status
  target.textContent = JSON.stringify(result)
}

async function main() {
  const requests: { method: string; pathname: string; query: [string, string][]; body?: unknown }[] = []
  const fixtureFetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init)
    const url = new URL(request.url)
    if (url.origin !== "http://fixture.local") throw new Error(`Unexpected request origin: ${url.origin}`)

    const trace: (typeof requests)[number] = {
      method: request.method,
      pathname: url.pathname,
      query: [...url.searchParams.entries()],
    }
    if (request.method === "POST") trace.body = await request.json()
    requests.push(trace)

    if (request.method === "GET" && url.pathname === "/api/event") {
      return new Response(
        `: heartbeat\n\ndata: ${JSON.stringify({ id: "evt_gui_remaining", created: 0, type: "server.connected", data: {} })}\n\n`,
        { headers: { "content-type": "text/event-stream" } },
      )
    }
    if (request.method === "GET" && url.pathname === "/api/experimental/session/ses_sdk/log") {
      return new Response([selected, synced].map((event) => `data: ${JSON.stringify(event)}\n\n`).join(""), {
        headers: { "content-type": "text/event-stream" },
      })
    }
    if (request.method === "POST" && url.pathname === "/api/rpc/fixture.tui-sdk/echo") {
      return Response.json({ output: { text: "echo:owned" } })
    }
    throw new Error(`Unexpected request: ${request.method} ${url.pathname}`)
  }

  try {
    const client = OpenCode.make({ baseUrl: "http://fixture.local", fetch: fixtureFetch })
    controller = await mountPlugins({
      plugin: () => ({ options: {}, client: () => client }),
      definitions: [
        {
          id: "fixture.gui-stream",
          windowEntry: async () => ({
            default: (ctx: { client: typeof client }) => {
              work = (async () => {
                const eventIterator = ctx.client.event.subscribe()[Symbol.asyncIterator]()
                try {
                  const event = await eventIterator.next()
                  if (event.done) fail("event.subscribe ended before yielding an event")
                  else {
                    const observed = {
                      id: event.value.id,
                      created: event.value.created,
                      type: event.value.type,
                      data: event.value.data,
                    }
                    result.observations.push(observed)
                    same(observed, {
                      id: "evt_gui_remaining",
                      created: 0,
                      type: "server.connected",
                      data: {},
                    }, "event.subscribe event")
                  }
                } finally {
                  await eventIterator.return?.()
                }

                let logEvents: unknown[] = []
                for await (const event of ctx.client.experimental.session.log({ sessionID: "ses_sdk", after: 5 })) {
                  logEvents = [...logEvents, event]
                }
                result.observations.push(...logEvents)
                same(logEvents, [selected, synced], "session.log events")

                const response = await ctx.client.rpc(rpc).echo({ text: "owned" })
                result.observations.push(response)
                same(response, { text: "echo:owned" }, "typed RPC response")
              })()
              return () => {
                result.cleaned = true
              }
            },
          }),
        },
      ],
    })
    result.mounted = true
    await until(() => work !== undefined)
  } catch (error) {
    fail(`startup: ${error instanceof Error ? error.message : String(error)}`)
  } finally {
    if (work) {
      try {
        await work
      } catch (error) {
        fail(`plugin work: ${error instanceof Error ? error.message : String(error)}`)
      }
    }
    if (controller) {
      try {
        await controller.unmount()
      } catch (error) {
        fail(`unmount: ${error instanceof Error ? error.message : String(error)}`)
      }
    }

    same(requests, [
      { method: "GET", pathname: "/api/event", query: [] },
      { method: "GET", pathname: "/api/experimental/session/ses_sdk/log", query: [["after", "5"]] },
      { method: "POST", pathname: "/api/rpc/fixture.tui-sdk/echo", query: [], body: { input: { text: "owned" } } },
    ], "HTTP requests")
    if (result.mounted && !result.cleaned) fail("plugin cleanup was not observed after unmount")
    result.status = result.errors.length === 0 ? "passed" : "failed"
    publish()
  }
}

void main()
