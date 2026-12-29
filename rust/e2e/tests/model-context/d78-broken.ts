import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d78.broken"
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
    const prefix = `${ctx.location.directory}/d78-broken`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d78" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d78", headers,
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
      const entries = editor.provider.list()
      deepStrictEqual(entries, expectedProviders)
      strictEqual(editor.provider.get("unknown"), undefined)
      strictEqual(editor.provider.get("unknown"), undefined)
      for (const [index, expected] of expectedProviders.entries()) {
        const record = editor.provider.get(expected.provider.id)
        ok(record)
        strictEqual(record, entries[index])
        strictEqual(editor.provider.get(expected.provider.id), record)
        deepStrictEqual(record, expected)
        deepStrictEqual([...record.models], [...expected.models])
      }
      const namesakes = entries.map((entry) => entry.models.get(z.id))
      strictEqual(new Set(namesakes).size, 3)
      const again = editor.provider.list()
      notStrictEqual(entries, again)
      deepStrictEqual(again, expectedProviders)
      entries.forEach((entry, index) => strictEqual(again[index], entry))
      strictEqual(editor.get(y, z.id), undefined)
      deepStrictEqual(editor.list(y), [])
      deepStrictEqual(editor.list(), [...editor.list(x), ...editor.list(w)])
      const saved = entries.map((entry) => ({
        record: entry,
        provider: entry.provider,
        connection: entry.sourceConnection,
        models: entry.models,
        pairs: [...entry.models],
      }))
      return () => {
        const after = editor.provider.list()
        notStrictEqual(entries, after)
        notStrictEqual(again, after)
        deepStrictEqual(entries, expectedProviders)
        deepStrictEqual(again, expectedProviders)
        deepStrictEqual(after, expectedProviders)
        saved.forEach((prior, index) => {
          const entry = after[index]
          ok(entry)
          strictEqual(entries[index], prior.record)
          strictEqual(again[index], prior.record)
          strictEqual(entry, prior.record)
          strictEqual(editor.provider.get(prior.provider.id), entry)
          strictEqual(entry.provider, prior.provider)
          strictEqual(entry.sourceConnection, prior.connection)
          strictEqual(entry.models, prior.models)
          deepStrictEqual([...entry.models], prior.pairs)
          for (const [key, model] of prior.pairs) strictEqual(entry.models.get(key), model)
        })
      }
    }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      if (!editor.get(x, z.id)) return
      const verifyProviders = checkProviders(editor)
      const all = editor.list()
      const again = editor.list()
      notStrictEqual(all, again)
      deepStrictEqual(all, [z, i, d, wz])
      deepStrictEqual(again, all)
      const filtered = [...editor.list(x), ...editor.list(w)]
      for (const [providerID, expected] of [[x, [z, i, d]], [w, [wz]], [y, []], ["unknown", []]] as const) {
        const first = editor.list(providerID)
        const second = editor.list(providerID)
        notStrictEqual(first, second)
        deepStrictEqual(first, expected)
        deepStrictEqual(second, expected)
        first.forEach((item, index) => strictEqual(second[index], item))
      }
      all.forEach((item, index) => {
        strictEqual(again[index], item)
        strictEqual(filtered[index], item)
        strictEqual(editor.get(index === 3 ? w : x, item.id), item)
      })
      const item = all[0]
      ok(item)
      item.name = "A"
      deepStrictEqual(editor.list(), [{ ...z, name: "A" }, i, d, wz])
      verifyProviders()
    })
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      if (!editor.get(x, z.id)) return
      const verifyProviders = checkProviders(editor)
      const before = editor.list()
      deepStrictEqual(before, [{ ...z, name: "A" }, i, d, wz])
      const item = before[0]
      ok(item)
      item.name = "B"
      deepStrictEqual(editor.list(), [{ ...z, name: "B" }, i, d, wz])
      verifyProviders()
      calls += 1
      if (!armed) return
      item.name = "z-partial"
      verifyProviders()
      editor.remove(x, i.id)
      deepStrictEqual(before, [{ ...z, name: "z-partial" }, i, d, wz])
      const after = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(after, [{ ...z, name: "z-partial" }, d, wz])
      deepStrictEqual(fromX, [{ ...z, name: "z-partial" }, d])
      deepStrictEqual(fromW, [wz])
      strictEqual(after[0], before[0])
      strictEqual(after[1], before[2])
      strictEqual(after[2], before[3])
      strictEqual(fromX[0], before[0])
      strictEqual(fromX[1], before[2])
      strictEqual(fromW[0], before[3])
      strictEqual(editor.get(x, z.id), before[0])
      strictEqual(editor.get(x, d.id), before[2])
      strictEqual(editor.get(w, wz.id), before[3])
      verifyProviders()
      const observed = after[0]?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D78 model transform failure")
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
