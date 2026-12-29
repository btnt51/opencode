import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d90.broken"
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
    const prefix = `${ctx.location.directory}/d90-broken`
    const order = `${ctx.location.directory}/d90-order`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d90" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d90", headers,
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
    function catalog(editor: Editor, expected: Model.Info[]) {
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(all, expected)
      deepStrictEqual(fromX, expected.filter((item) => item.providerID === x))
      deepStrictEqual(fromW, expected.filter((item) => item.providerID === w))
      const filtered = [...fromX, ...fromW]
      expected.forEach((model, index) => {
        const found = editor.get(model.providerID, model.id)
        deepStrictEqual(found, model)
        strictEqual(found, all[index])
        strictEqual(found, filtered[index])
      })
      for (const id of [x, w]) strictEqual(editor.get(id, "redirect"), undefined)
      for (const id of [y, "unknown"]) {
        strictEqual(editor.get(id, z.id), undefined)
        deepStrictEqual(editor.list(id), [])
      }
      deepStrictEqual(editor.provider.list(), expectedProviders)
      for (const entry of expectedProviders) {
        const record = editor.provider.get(entry.provider.id)
        ok(record)
        deepStrictEqual(record, entry)
        deepStrictEqual([...record.models], [...entry.models])
      }
      return [...all]
    }
    function edit(editor: Editor, prior: Model.Info, next: Model.Info) {
      const before = catalog(editor, [prior, i, d, wz])
      const existing = editor.get(x, z.id)
      ok(existing)
      let count = 0
      strictEqual(editor.update(x, z.id, (item) => {
        count++
        strictEqual(item, existing)
        strictEqual(item, editor.list()[0])
        strictEqual(item, editor.get(x, z.id))
        item.name = next.name
      }), undefined)
      strictEqual(count, 1)
      strictEqual(editor.get(x, z.id), existing)
      const after = catalog(editor, [next, i, d, wz])
      strictEqual(before[3], after[3])
    }
    const first = { ...z, name: "A" }
    const second = { ...z, name: "B" }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(order, "A\n")
      if (!editor.get(x, z.id)) return
      edit(editor, z, first)
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(order, "B\n")
      if (!editor.get(x, z.id)) return
      edit(editor, first, second)
      calls += 1
      if (!armed) return
      editor.update(x, z.id, (item) => {
        strictEqual(item, editor.get(x, z.id))
        strictEqual(item, editor.list()[0])
        item.name = "z-partial"
        catalog(editor, [{ ...z, name: "z-partial" }, i, d, wz])
        appendFileSync(`${prefix}-trace`, item.name + "\n")
        throw new Error("D90 model transform failure")
      })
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
