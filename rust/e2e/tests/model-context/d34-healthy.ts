import { deepStrictEqual, ok, rejects, strictEqual } from "node:assert"
import { readFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { deserialize } from "node:v8"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d34.healthy"
const info = Schema.decodeUnknownSync(Provider.Info)
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    replay: { input: {}, output: {} },
    fail: { input: {}, output: {} },
    recover: { input: {}, output: {} },
    read: { input: {}, output: {} },
    status: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const prior = info({ id: "d34-broken", name: "X", activation: "enabled", package: "", headers: { "x-fixture": "before" } })
    const partial = Provider.ID.make("d34-partial")
    const initial = await ctx.provider.list()
    deepStrictEqual(initial, { location, data: initial.data })
    ok(Array.isArray(initial.data))
    const originals: typeof initial.data = deserialize(readFileSync(`${location.directory}/d34-baseline`))
    const snapshot: unknown[] = deserialize(readFileSync(`${location.directory}/d34-editor`))
    const byID = (a: { id: string }, b: { id: string }) => a.id.localeCompare(b.id)
    deepStrictEqual([...initial.data].sort(byID), [...originals, prior].sort(byID))
    let calls = 0
    let failed = false
    let checkedAt = 0
    let name = "D34 healthy"
    const active = () => info({ id: "d34-healthy", name, activation: "enabled", package: "" })
    await ctx.provider.transform((editor) => {
      calls += 1
      const current = active()
      const before = [...editor.list()]
      editor.add({ info: current, models: [] })
      const all = editor.list()
      strictEqual(all.length, before.length + 1)
      before.forEach((entry, index) => strictEqual(all[index], entry))
      strictEqual(all.at(-1), editor.get(current.id))
      const x = editor.get(prior.id)
      if (name === "D34 recovered") {
        strictEqual(x, undefined)
        strictEqual(all.some((entry) => entry.provider.id === prior.id), false)
        checkedAt = calls
      }
      strictEqual(all.length, snapshot.length + (x ? 2 : 1))
      if (!failed) ok(x)
      if (x) {
        strictEqual(all.at(-2), x)
        deepStrictEqual(x.provider, prior)
        deepStrictEqual([...x.models], ["z", "a"].map((name) => [
          name, { ...Model.Info.default(prior.id, Model.ID.make(name)), name },
        ]))
        strictEqual(x.sourceConnection, undefined)
      }
      strictEqual(editor.get(partial), undefined)
      strictEqual(editor.get("d34-temporary"), undefined)
      strictEqual(editor.get("d34-unknown"), undefined)
      const entries = all.slice(0, snapshot.length)
      deepStrictEqual(entries.map((entry) => ({
        provider: entry.provider, models: [...entry.models], sourceConnection: entry.sourceConnection,
      })), snapshot)
    })

    const read = async () => {
      const before = calls
      const list = await ctx.provider.list()
      const afterList = calls
      deepStrictEqual(list, { location, data: list.data })
      ok(Array.isArray(list.data))
      const expected = failed ? [...originals, active()] : [...originals, active(), prior]
      deepStrictEqual([...list.data].sort(byID), expected.sort(byID))
      if (failed) {
        await rejects(ctx.provider.get({ providerID: prior.id }), { message: `Provider not found: ${prior.id}` })
      } else {
        deepStrictEqual(await ctx.provider.get({ providerID: prior.id }), { location, data: prior })
      }
      await rejects(ctx.provider.get({ providerID: partial }), { message: `Provider not found: ${partial}` })
      await rejects(ctx.provider.get({ providerID: Provider.ID.make("d34-temporary") }), {
        message: "Provider not found: d34-temporary",
      })
      await rejects(ctx.provider.get({ providerID: Provider.ID.make("d34-unknown") }), {
        message: "Provider not found: d34-unknown",
      })
      const get = await ctx.provider.get({ providerID: active().id })
      deepStrictEqual(get, { location, data: active() })
      return { before, list, afterList, get, after: calls }
    }
    const reload = async () => {
      const before = calls
      strictEqual(await ctx.provider.reload(), undefined)
      return { before, read: await read() }
    }
    await read()
    await ctx.rpc.register(definition, {
      ping: async () => calls,
      replay: reload,
      fail: async () => {
        failed = true
        return reload()
      },
      recover: async () => {
        name = "D34 recovered"
        const result = await reload()
        return { ...result, checkedAt }
      },
      read,
      status: async () => {
        const plugins = await ctx.plugin.list()
        const broken = plugins.data.find((plugin) => plugin.id === "fixture.model-context.d34.broken")?.state
        const healthy = plugins.data.find((plugin) => plugin.id === id)?.state
        return { broken, healthy: healthy?.status }
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d34-healthy-marker`, "finalized\n")
    }
  },
})
