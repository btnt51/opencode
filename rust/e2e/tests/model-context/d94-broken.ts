import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d94.broken"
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
    const prefix = `${ctx.location.directory}/d94-broken`
    const order = `${ctx.location.directory}/d94-order`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d94" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d94", headers,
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
    type Editor = Parameters<Parameters<typeof ctx.model.transform>[0]>[0]
    const original = [...models, wz]
    function catalog(editor: Editor, expected: Model.Info[]) {
      for (const id of [undefined, x, w, y]) {
        const first = id === undefined ? editor.list() : editor.list(id)
        const second = id === undefined ? editor.list() : editor.list(id)
        notStrictEqual(first, second)
        deepStrictEqual(first, id === undefined ? expected : expected.filter((item) => item.providerID === id))
        deepStrictEqual(second, first)
        first.forEach((item, index) => strictEqual(second[index], item))
      }
      for (const model of expected) deepStrictEqual(editor.get(model.providerID, model.id), model)
      deepStrictEqual(editor.provider.list(), expectedProviders)
      for (const entry of expectedProviders) {
        const record = editor.provider.get(entry.provider.id)
        ok(record)
        deepStrictEqual(record, entry)
        deepStrictEqual([...record.models], [...entry.models])
      }
    }
    function snapshot(editor: Editor, before: Model.Info[]) {
      catalog(editor, before)
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      const saved = [...all]
      const savedX = [...fromX]
      const savedW = [...fromW]
      const byProvider = [...savedX, ...savedW]
      before.forEach((item, index) => {
        strictEqual(byProvider[index], saved[index])
        strictEqual(editor.get(item.providerID, item.id), saved[index])
      })
      return (after: Model.Info[]) => {
        catalog(editor, after)
        deepStrictEqual(all, before)
        deepStrictEqual(fromX, before.filter((item) => item.providerID === x))
        deepStrictEqual(fromW, before.filter((item) => item.providerID === w))
        saved.forEach((item, index) => strictEqual(all[index], item))
        savedX.forEach((item, index) => strictEqual(fromX[index], item))
        savedW.forEach((item, index) => strictEqual(fromW[index], item))
        const fresh = editor.list()
        const filtered = [...editor.list(x), ...editor.list(w)]
        after.forEach((item, index) => {
          const prior = saved.find((entry) => entry.providerID === item.providerID && entry.id === item.id)
          const current = editor.get(item.providerID, item.id)
          ok(current)
          if (prior) strictEqual(current, prior)
          strictEqual(fresh[index], current)
          strictEqual(filtered[index], current)
        })
      }
    }
    function remove(editor: Editor, providerID: string, modelID: string, before: Model.Info[], after: Model.Info[]) {
      const verify = snapshot(editor, before)
      strictEqual(editor.remove(providerID, modelID), undefined)
      strictEqual(editor.get(providerID, modelID), undefined)
      if (providerID !== x) deepStrictEqual(editor.list(providerID), [])
      verify(after)
    }
    const first = [i, d, wz]
    const second = [d, wz]
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(order, "A\n")
      if (!editor.get(x, z.id)) return
      remove(editor, x, z.id, original, first)
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(order, "B\n")
      if (!editor.get(x, i.id)) return
      strictEqual(editor.get(x, z.id), undefined)
      remove(editor, x, i.id, first, second)
      calls += 1
      if (!armed) return
      remove(editor, x, d.id, second, [wz])
      deepStrictEqual(editor.list(x), [])
      appendFileSync(`${prefix}-trace`, editor.list().map((item) => item.name).join(",") + "\n")
      throw new Error("D94 model transform failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => {
        appendFileSync(`${prefix}-pings`, "ping\n")
        return calls
      },
      arm: async () => {
        appendFileSync(order, "")
        armed = true
        return armed
      },
    })
    return async () => {
      await appendFile(`${prefix}-marker`, "finalized\n")
    }
  },
})
