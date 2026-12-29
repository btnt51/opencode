import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d93"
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
    for (const result of [initial, initialImages]) {
      ok(Object.hasOwn(result, "data"))
      ok(Array.isArray(result.data))
      deepStrictEqual(result, { location, data: result.data })
    }
    const baseline = structuredClone(initial)
    const images = structuredClone(initialImages)
    const x = Provider.ID.make("zz-x")
    const headers = { "x-fixture": "d93" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d93", headers,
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
    const records: (typeof source)[] = []
    const provider = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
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
      for (const record of records) deepStrictEqual(record, source)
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
    const calls: string[] = []
    let providerCalls: number | undefined
    const expected = (item: Model.Info) => ({ ...item, package: "fixture-d93", headers })
    async function read(items: Model.Info[]) {
      const chat = items.filter((item) => item !== i && item !== d)
      deepStrictEqual(await ctx.model.list(), { location, data: chat.map(expected) })
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: items.includes(i) ? [expected(i)] : [],
      })
      if (providerCalls !== undefined) strictEqual(records.length, providerCalls)
      for (const record of records) deepStrictEqual(record, source)
    }
    const first = [i, d, wz]
    const second = [d, wz]
    let current: Model.Info[] = second
    async function register() {
      const a = await ctx.model.transform((editor) => {
        calls.push("A")
        remove(editor, x, z.id, original, first)
      })
      const b = await ctx.model.transform((editor) => {
        calls.push("B")
        strictEqual(editor.get(x, z.id), undefined)
        remove(editor, x, i.id, first, second)
      })
      const c = await ctx.model.transform((editor) => {
        calls.push("C")
        catalog(editor, current)
        strictEqual(editor.get(x, z.id), undefined)
        deepStrictEqual(editor.get(x, i.id), current === second ? undefined : i)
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
        await read(original)
        const base = Model.Info.default(x, z.id)
        const recreated = { ...base, name: "recreated", type: "chat", time: { ...base.time, released: 30 } }
        for (const [providerID, modelID, removed, recreate] of [
          [x, z.id, first, false],
          [x, d.id, [z, i, wz], false],
          [x, "missing", original, false],
          ["unknown", z.id, original, false],
          [y, z.id, original, false],
          [x, z.id, first, true],
        ] as const) {
          const remaining = [...removed]
          const result = recreate ? [i, d, recreated, wz] : remaining
          let applied = false
          const writer = await ctx.model.transform((editor) => {
            remove(editor, providerID, modelID, original, remaining)
            remove(editor, providerID, modelID, remaining, remaining)
            if (recreate) {
              const verify = snapshot(editor, remaining)
              let count = 0
              strictEqual(editor.update(x, z.id, (item) => {
                count++
                deepStrictEqual({ model: item }, { model: base })
                item.name = recreated.name
                item.type = "chat"
                item.time = { ...item.time, released: 30 }
              }), undefined)
              strictEqual(count, 1)
              verify(result)
            }
            applied = true
          })
          let observed = false
          const observer = await ctx.model.transform((editor) => {
            catalog(editor, result)
            if (!recreate) strictEqual(editor.get(providerID, modelID), undefined)
            observed = true
          })
          await read(result)
          ok(applied)
          ok(observed)
          await observer.dispose()
          await writer.dispose()
          await read(original)
        }
        const clear = await ctx.model.transform((editor) => {
          remove(editor, x, z.id, original, first)
          remove(editor, x, i.id, first, second)
          remove(editor, x, d.id, second, [wz])
          remove(editor, w, wz.id, [wz], [])
          remove(editor, w, wz.id, [], [])
        })
        let emptyObserved = false
        const observer = await ctx.model.transform((editor) => {
          catalog(editor, [])
          emptyObserved = true
        })
        await read([])
        ok(emptyObserved)
        await observer.dispose()
        await clear.dispose()
        await read(original)
        return location
      },
      reload: async () => {
        if (providerCalls === undefined) {
          transforms = await register()
          await read(second)
          providerCalls = records.length
          calls.length = 0
        }
        strictEqual(records.length, providerCalls)
        strictEqual(await ctx.model.reload(), undefined)
        return check(current === second ? "ABC" : "AC")
      },
      disposeB: async () => {
        current = first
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
        current = original
        await transforms.a.dispose()
        return check("")
      },
      restore: async () => {
        await provider.dispose()
        const restored = await ctx.model.list()
        const restoredImages = await ctx.model.list({ types: ["image"] })
        for (const result of [restored, restoredImages]) {
          ok(Object.hasOwn(result, "data"))
          ok(Array.isArray(result.data))
          deepStrictEqual(result, { location, data: result.data })
        }
        deepStrictEqual(restored, baseline)
        deepStrictEqual(restoredImages, images)
        strictEqual(records.length, providerCalls)
        for (const record of records) deepStrictEqual(record, source)
        strictEqual(calls.length, 0)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d93-marker`, "finalized\n")
    }
  },
})
