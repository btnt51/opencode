import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d82"
const definition = Rpc.define({
  id,
  methods: {
    matrix: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const initial = await ctx.model.list()
    const initialImages = await ctx.model.list({ types: ["image"] })
    const initialDefault = await ctx.model.default()
    for (const result of [initial, initialImages, initialDefault]) {
      ok(Object.hasOwn(result, "data"))
      deepStrictEqual(result, { location, data: result.data })
    }
    ok(Array.isArray(initial.data))
    ok(Array.isArray(initialImages.data))
    const baseline = structuredClone(initial)
    const images = structuredClone(initialImages)
    const originalDefault = structuredClone(initialDefault)
    const x = Provider.ID.make("fixture-d82")
    const headers = { "x-fixture": "d82" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d82", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d82-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d82-unavailable",
    })
    const w = Provider.ID.make("fixture-d82-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const f = { ...Model.Info.default(x, Model.ID.make("f")), name: "f", type: "chat", time: { released: 30 } }
    const models = [z, i, d, f]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const records: (typeof source)[] = []
    let empty = true
    const provider = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      if (empty) return
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const expected = (model: Model.Info) => ({ ...model, package: "fixture-d82", headers })
    async function read(chosen: Model.Info | null) {
      deepStrictEqual(await ctx.model.list(), { location, data: empty ? [] : [f, z, wz].map(expected) })
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), { location, data: empty ? [] : [expected(i)] })
      deepStrictEqual(await ctx.model.default(), { location, data: chosen ? expected(chosen) : null })
      for (const record of records) deepStrictEqual(record, source)
    }
    await ctx.rpc.register(definition, {
      matrix: async () => {
        await read(null)
        empty = false
        await ctx.provider.reload()
        await read(f)
        for (const [providerID, modelID] of [
          [x, Model.ID.make("missing")], [x, d.id], [x, i.id], [y, z.id],
        ] as const) {
          let applied = false
          const invalid = await ctx.model.transform((editor) => {
            deepStrictEqual(editor.list(), [...models, wz])
            strictEqual(editor.default.get(), undefined)
            strictEqual(editor.default.get(), undefined)
            strictEqual(editor.default.set(providerID, modelID), undefined)
            deepStrictEqual(editor.list(), [...models, wz])
            deepStrictEqual(editor.default.get(), { providerID, modelID })
            deepStrictEqual(editor.default.get(), { providerID, modelID })
            applied = true
          })
          let observed = false
          const observer = await ctx.model.transform((editor) => {
            deepStrictEqual(editor.list(), [...models, wz])
            deepStrictEqual(editor.default.get(), { providerID, modelID })
            observed = true
          })
          await read(f)
          ok(applied)
          ok(observed)
          await observer.dispose()
          await invalid.dispose()
          await read(f)
        }
        await provider.dispose()
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        deepStrictEqual(await ctx.model.default(), originalDefault)
        for (const record of records) deepStrictEqual(record, source)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d82-marker`, "finalized\n")
    }
  },
})
