import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d85"
const definition = Rpc.define({
  id,
  methods: {
    matrix: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    repeatB: { input: {}, output: {} },
    disposeC: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
    restore: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const location = { directory: ctx.location.directory }
    const initial = await ctx.model.list()
    const initialImages = await ctx.model.list({ types: ["image"] })
    const selected = await ctx.model.default()
    for (const result of [initial, initialImages, selected]) {
      ok(Object.hasOwn(result, "data"))
      deepStrictEqual(result, { location, data: result.data })
    }
    const baseline = structuredClone(initial)
    const images = structuredClone(initialImages)
    const originalDefault = structuredClone(selected)
    ok(Array.isArray(baseline.data))
    ok(Array.isArray(images.data))
    const x = Provider.ID.make("fixture-d85")
    const headers = { "x-fixture": "d85" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d85", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d85-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d85-unavailable",
    })
    const w = Provider.ID.make("fixture-d85-w")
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
    const expected = (model: Model.Info) => ({ ...model, package: "fixture-d85", headers })
    const calls: string[] = []
    let providerCalls: number | undefined
    async function read(chosen: Model.Info | null) {
      deepStrictEqual(await ctx.model.list(), { location, data: empty ? [] : [f, z, wz].map(expected) })
      const before = calls.length
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), { location, data: empty ? [] : [expected(i)] })
      deepStrictEqual(await ctx.model.default(), { location, data: chosen ? expected(chosen) : null })
      strictEqual(calls.length, before)
      if (providerCalls !== undefined) strictEqual(records.length, providerCalls)
      for (const record of records) deepStrictEqual(record, source)
    }
    const first = { providerID: x, modelID: z.id }
    const second = { providerID: w, modelID: wz.id }
    let current = wz
    async function register() {
      const a = await ctx.model.transform((editor) => {
        calls.push("A")
        strictEqual(editor.default.get(), undefined)
        strictEqual(editor.default.get(), undefined)
        strictEqual(editor.default.set(x, z.id), undefined)
        deepStrictEqual(editor.default.get(), first)
        strictEqual(editor.default.set(x, z.id), undefined)
        deepStrictEqual(editor.default.get(), first)
      })
      const b = await ctx.model.transform((editor) => {
        calls.push("B")
        const prior = editor.default.get()
        deepStrictEqual(prior, first)
        strictEqual(editor.default.set(w, wz.id), undefined)
        deepStrictEqual(editor.default.get(), second)
        strictEqual(editor.default.set(w, wz.id), undefined)
        deepStrictEqual(editor.default.get(), second)
        deepStrictEqual(prior, first)
      })
      const c = await ctx.model.transform((editor) => {
        calls.push("C")
        deepStrictEqual(editor.default.get(), current === wz ? second : first)
      })
      return { a, b, c }
    }
    let transforms: Awaited<ReturnType<typeof register>>
    async function check(order: string) {
      strictEqual(records.length, providerCalls)
      strictEqual(calls.join(""), order)
      await read(current)
      await read(current)
      strictEqual(calls.join(""), order)
      return calls.splice(0).join("")
    }
    await ctx.rpc.register(definition, {
      matrix: async () => {
        await read(null)
        empty = false
        await ctx.provider.reload()
        await read(f)
        const replacement = await ctx.model.transform((editor) => {
          strictEqual(editor.default.get(), undefined)
          strictEqual(editor.default.set(x, f.id), undefined)
          deepStrictEqual(editor.default.get(), { providerID: x, modelID: f.id })
          strictEqual(editor.default.set(x, z.id), undefined)
          deepStrictEqual(editor.default.get(), first)
        })
        await read(z)
        await replacement.dispose()
        await read(f)
        for (const [providerID, modelID] of [
          [x, Model.ID.make("missing")], [x, d.id], [x, i.id], [y, z.id],
        ] as const) {
          let applied = false
          const invalid = await ctx.model.transform((editor) => {
            strictEqual(editor.default.get(), undefined)
            strictEqual(editor.default.get(), undefined)
            strictEqual(editor.default.set(providerID, modelID), undefined)
            deepStrictEqual(editor.default.get(), { providerID, modelID })
            strictEqual(editor.default.set(providerID, modelID), undefined)
            deepStrictEqual(editor.default.get(), { providerID, modelID })
            applied = true
          })
          await read(f)
          ok(applied)
          await invalid.dispose()
          await read(f)
        }
        return location
      },
      reload: async () => {
        if (current === wz) {
          transforms = await register()
          await read(wz)
          providerCalls = records.length
          calls.length = 0
        }
        strictEqual(records.length, providerCalls)
        strictEqual(await ctx.model.reload(), undefined)
        return check(current === wz ? "ABC" : "AC")
      },
      disposeB: async () => {
        current = z
        await transforms.b.dispose()
        return check("AC")
      },
      repeatB: async () => {
        await transforms.b.dispose()
        return check("")
      },
      disposeC: async () => {
        await transforms.c.dispose()
        return check("A")
      },
      disposeA: async () => {
        current = f
        await transforms.a.dispose()
        return check("")
      },
      restore: async () => {
        await provider.dispose()
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        deepStrictEqual(await ctx.model.default(), originalDefault)
        strictEqual(records.length, providerCalls)
        for (const record of records) deepStrictEqual(record, source)
        strictEqual(calls.length, 0)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d85-marker`, "finalized\n")
    }
  },
})
