import casesFile from "./public-cases.json" with { type: "json" }
import projections from "./sdk-projections.json" with { type: "json" }
import { Registry, Ipc } from "@opencode/plugin/gui/main"
import { Rpc } from "@opencode/plugin/rpc"
import { Schema } from "effect"
import { BrowserWindow, WebContentsView } from "electron"

type HttpCase = { sdkPath: string; input: unknown; hasInput: boolean; bodyKind: "none" | "json" | "binary"; body: unknown; response: unknown; expectedResult: "undefined" | "response" | "bytes" }
const counterSchema = Schema.Struct({ count: Schema.Int })
type Context = {
  client: unknown
  log: { write(level: "info", event: string, data?: Record<string, unknown>): void }
  onCleanup(callback: () => void): void
  storage: {
    store(name: string, options: { schema: typeof counterSchema; initial: { count: number } }): { ready(): boolean; value: { count: number }; set(value: { count: number }): void; update(callback: (draft: { count: number }) => void): void }
    remove(name: string): void
  }
  serverEndpoints: { get(name: string): { url: string } | undefined }
  windows: { list(): unknown[]; get(id: number): unknown; focused(): unknown; on(event: "open" | "close", callback: (window: unknown) => void): () => void }
  add(registry: ReturnType<typeof Registry.define<{ label: string }>>, value: { label: string }): () => void
  list(registry: ReturnType<typeof Registry.define<{ label: string }>>): { label: string }[]
  t(key: string, values: Record<string, unknown>): string
  plural(key: string, count: number): string
  provide(definition: unknown, implementation: { state(): string; echo(input: string, caller: { window: BrowserWindow }): string; withdraw(): void }): {
    changed(window: BrowserWindow): void
    emit(event: "changed", value: string, window: BrowserWindow): void
    dispose(): void
  }
  embeds: { create(view: WebContentsView, window: BrowserWindow): { id: string; show(visible: boolean): void; on(event: "visible", callback: (visible: boolean) => void): () => void; capture(): Promise<unknown>; dispose(): void } }
}
const cases = (casesFile as { cases: HttpCase[] }).cases
const unwrapData = new Set((projections as { unwrapData: string[] }).unwrapData)

export default {
  i18n: { en: { hello: "Hello {{name}}", "items.one": "{{count}} item", "items.other": "{{count}} items" } },
  async main(ctx: Context) {
    const check = (id: string, expected: unknown, actual: unknown) => {
      ctx.log.write("info", "dm.check", { id, passed: stable(expected) === stable(actual), expected: safe(expected), actual: safe(actual) })
    }
    const client = ctx.client as Record<string, unknown>
    for (const item of cases) {
      try {
        const parts = item.sdkPath.split(".")
        let owner = client
        for (const part of parts.slice(0, -1)) owner = owner[part] as Record<string, unknown>
        const method = owner[parts.at(-1)!] as (...args: unknown[]) => Promise<unknown>
        const input = item.bodyKind === "binary" ? { ...(item.input as Record<string, unknown>), payload: Uint8Array.from(item.body as number[]) } : item.input
        const options = { headers: { "x-epic-case": item.sdkPath } }
        const value = item.hasInput ? await method.call(owner, input, options) : await method.call(owner, options)
        const expected = item.expectedResult === "undefined" ? undefined : item.expectedResult === "bytes" ? item.response : unwrapData.has(item.sdkPath) ? (item.response as { data?: unknown }).data : item.response
        check(`http.${item.sdkPath}`, expected, value instanceof Uint8Array ? Array.from(value) : value)
      } catch (error) {
        check(`http.${item.sdkPath}`, "successful call", error instanceof Error ? error.message : String(error))
      }
    }

    ctx.log.write("info", "dm.empty")
    ctx.onCleanup(() => ctx.log.write("info", "dm.cleanup", { id: "A" }))
    ctx.onCleanup(() => ctx.log.write("info", "dm.cleanup", { id: "B" }))

    const store = ctx.storage.store("counter", { schema: counterSchema, initial: { count: 0 } })
    check("storage.ready", true, store.ready())
    check("storage.initial", { count: 0 }, store.value)
    store.set({ count: 1 })
    check("storage.set", { count: 1 }, store.value)
    store.update((draft) => { draft.count = 2 })
    check("storage.update", { count: 2 }, store.value)
    check("storage.reopen", { count: 2 }, ctx.storage.store("counter", { schema: counterSchema, initial: { count: 0 } }).value)
    ctx.storage.remove("counter")
    check("storage.removed", { count: 0 }, ctx.storage.store("counter", { schema: counterSchema, initial: { count: 0 } }).value)

    const endpoint = ctx.serverEndpoints.get("sidecar")
    check("serverEndpoint.sidecar", true, Boolean(endpoint?.url))
    check("serverEndpoint.missing", undefined, ctx.serverEndpoints.get("missing"))
    check("windows.list.initial", [], ctx.windows.list())
    check("windows.get.missing", undefined, ctx.windows.get(-1))
    check("windows.focused.initial", undefined, ctx.windows.focused())
    const opened = ctx.windows.on("open", () => undefined)
    const closed = ctx.windows.on("close", () => undefined)
    check("windows.subscriptions", true, typeof opened === "function" && typeof closed === "function")
    opened()
    closed()

    const registry = Registry.define<{ label: string }>("dm-fixture.items")
    const remove = ctx.add(registry, { label: "Fixture" })
    check("registry.add.list", [{ label: "Fixture" }], ctx.list(registry))
    remove()
    check("registry.remove.list", [], ctx.list(registry))
    check("i18n.translate", "Hello Ada", ctx.t("hello", { name: "Ada" }))
    check("i18n.plural.one", "1 item", ctx.plural("items", 1))
    check("i18n.plural.other", "2 items", ctx.plural("items", 2))

    const echo = Ipc.define({
      id: "dm-fixture.echo",
      state: Schema.String,
      methods: { echo: { input: Schema.String, output: Schema.String }, withdraw: {} },
      events: { changed: Schema.String },
    })
    let state = "ready"
    const handle = ctx.provide(echo, {
      state: () => state,
      echo: (input, caller) => {
        state = input
        handle.changed(caller.window)
        handle.emit("changed", input, caller.window)
        return input
      },
      withdraw: () => handle.dispose(),
    })

    const event = (client.event as Record<string, unknown>).subscribe as (options: { signal: AbortSignal }) => AsyncIterable<unknown>
    const eventController = new AbortController()
    const eventStream = event.call(client.event, { signal: eventController.signal })
    const eventIterator = eventStream[Symbol.asyncIterator]()
    const firstEvent = await eventIterator.next()
    await eventIterator.return?.()
    eventController.abort()
    check("stream.event.subscribe", { id: "evt_gui_remaining", created: 0, type: "server.connected", data: {} }, firstEvent.value)

    const experimental = client.experimental as Record<string, unknown>
    const session = experimental.session as Record<string, unknown>
    const sessionLog = session.log as (input: unknown) => Promise<AsyncIterable<unknown>>
    const logStream = await sessionLog.call(session, { sessionID: "ses_sdk", after: 5 })
    const logIterator = logStream[Symbol.asyncIterator]()
    const firstLog = await logIterator.next()
    const secondLog = await logIterator.next()
    await logIterator.return?.()
    check("stream.session.log", [
      { type: "session.model.selected", id: "evt_model", created: 1717171717000, durable: { aggregateID: "ses_sdk", seq: 6, version: 1 }, data: { sessionID: "ses_sdk", model: { id: "claude", providerID: "anthropic" } } },
      { type: "log.synced", aggregateID: "ses_sdk", seq: 6 },
    ], [firstLog.value, secondLog.value])

    const textObjectSchema = { type: "object", properties: { text: { type: "string" } }, required: ["text"] }
    const sdkRpc = Rpc.define({ id: "fixture.tui-sdk", methods: { echo: { input: textObjectSchema, output: textObjectSchema } }, events: {} })
    const rpcClient = (client.rpc as (definition: unknown) => { echo(input: { text: string }): Promise<{ text: string }> })(sdkRpc)
    check("rpc.sdk.echo", { text: "echo:owned" }, await rpcClient.echo({ text: "owned" }))

    const window = new BrowserWindow({ show: false, width: 320, height: 240 })
    const view = new WebContentsView()
    const embed = ctx.embeds.create(view, window)
    check("embeds.create.id", true, typeof embed.id === "string" && embed.id.length > 0)
    check("embeds.capture.hidden", undefined, await embed.capture())
    const visible = embed.on("visible", () => undefined)
    embed.show(false)
    visible()
    embed.dispose()
    window.destroy()
    ctx.log.write("info", "dm.complete", { checks: cases.length + 22, httpCases: cases.length, ipc: "retained" })
  },
}

function stable(value: unknown): string {
  if (value === undefined) return "undefined"
  if (Array.isArray(value)) return `[${value.map(stable).join(",")}]`
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b))
    return `{${entries.map(([key, item]) => `${JSON.stringify(key)}:${stable(item)}`).join(",")}}`
  }
  return JSON.stringify(value) ?? String(value)
}
function safe(value: unknown): unknown {
  if (value === undefined) return { type: "undefined" }
  if (value instanceof Uint8Array) return Array.from(value)
  if (value && typeof value === "object") return JSON.parse(JSON.stringify(value))
  return value
}
