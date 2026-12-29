import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d74.broken"
const definition = Rpc.define({
  id,
  methods: {
    ping: { input: {}, output: {} },
    arm: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const prefix = `${ctx.location.directory}/d74-broken`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d74" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d74", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("mm-y")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: y, name: "Y" })
    const yz = { ...Model.Info.default(y, z.id), name: "Y-z", type: "chat" }
    const sourceConnection = { type: "env", name: "TEST_UNUSED" } as const
    const w = Provider.ID.make("aa-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const models = [z, i, d]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [yz], sourceConnection },
    ]
    const expectedProviders = source.map((entry) => ({
      provider: entry.info,
      models: new Map<string, Model.Info>(entry.models.map((model) => [model.id, model] as const)),
      sourceConnection: entry.sourceConnection,
    }))
    function checkProviders(editor: Parameters<Parameters<typeof ctx.model.transform>[0]>[0]) {
      const saved = [x, y, w].map((id) => {
        const expected = expectedProviders.find((entry) => entry.provider.id === id)
        ok(expected)
        const record = editor.provider.get(id)
        ok(record)
        deepStrictEqual(record, expected)
        deepStrictEqual([...record.models], [...expected.models])
        strictEqual(editor.provider.get(id), record)
        return {
          id, expected, record, provider: record.provider, models: record.models,
          connection: record.sourceConnection, pairs: [...record.models],
        }
      })
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(new Set(saved.map((entry) => entry.models.get(z.id))).size, 3)
      function verify() {
        const entries = editor.provider.list()
        deepStrictEqual(entries, expectedProviders)
        for (const prior of saved) {
          const record = editor.provider.get(prior.id)
          ok(record)
          strictEqual(record, prior.record)
          strictEqual(entries.find((entry) => entry.provider.id === prior.id), record)
          strictEqual(record.provider, prior.provider)
          strictEqual(record.models, prior.models)
          strictEqual(record.sourceConnection, prior.connection)
          deepStrictEqual(record, prior.expected)
          deepStrictEqual([...record.models], [...prior.expected.models])
          for (const [key, model] of prior.pairs) strictEqual(record.models.get(key), model)
        }
        strictEqual(editor.get(y, z.id), undefined)
        deepStrictEqual(editor.list(y), [])
        deepStrictEqual(editor.list(), [...editor.list(x), ...editor.list(w)])
      }
      verify()
      return verify
    }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      const item = editor.get(x, z.id)
      if (!item) return
      const verifyProviders = checkProviders(editor)
      const peer = editor.get(w, z.id)
      deepStrictEqual(peer, wz)
      notStrictEqual(peer, item)
      strictEqual(editor.list(w)[0], peer)
      for (const expected of models) {
        const found = editor.get(x, expected.id)
        deepStrictEqual(found, expected)
        strictEqual(editor.get(x, expected.id), found)
        strictEqual(editor.list(x).find((model) => model.id === expected.id), found)
      }
      for (const providerID of [y, "unknown"]) {
        strictEqual(editor.get(providerID, z.id), undefined)
        strictEqual(editor.get(providerID, z.id), undefined)
        deepStrictEqual(editor.list(providerID), [])
      }
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.get(x, "missing"), undefined)
      strictEqual(editor.list().length, models.length + 1)
      item.name = "A"
      strictEqual(editor.get(x, z.id), item)
      strictEqual(editor.get(w, z.id), peer)
      deepStrictEqual(peer, wz)
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "A" })
      verifyProviders()
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      const item = editor.get(x, z.id)
      if (!item) return
      const verifyProviders = checkProviders(editor)
      deepStrictEqual(item, { ...z, name: "A" })
      item.name = "B"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "B" })
      deepStrictEqual(editor.get(w, z.id), wz)
      verifyProviders()
      calls += 1
      if (!armed) return
      item.name = "z-partial"
      verifyProviders()
      editor.remove(x, i.id)
      strictEqual(editor.get(x, i.id), undefined)
      deepStrictEqual(editor.get(w, z.id), wz)
      verifyProviders()
      const observed = editor.get(x, z.id)?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D74 model transform failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => {
        appendFileSync(`${prefix}-pings`, "ping\n")
        return calls
      },
      arm: async () => {
        armed = true
        return armed
      },
    })
    return async () => {
      await appendFile(`${prefix}-marker`, "finalized\n")
    }
  },
})
