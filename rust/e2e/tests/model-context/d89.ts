import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d89"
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
    const headers = { "x-fixture": "d89" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d89", headers,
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
      const all = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(all, expected)
      deepStrictEqual(fromX, expected.filter((item) => item.providerID === x))
      deepStrictEqual(fromW, [wz])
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
      for (const record of records) deepStrictEqual(record, source)
      return [...all]
    }
    const calls: string[] = []
    let providerCalls: number | undefined
    async function read(chat: Model.Info[]) {
      deepStrictEqual(await ctx.model.list(), {
        location, data: chat.map((item) => ({ ...item, package: "fixture-d89", headers })),
      })
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: [{ ...i, package: "fixture-d89", headers }],
      })
      if (providerCalls !== undefined) strictEqual(records.length, providerCalls)
      for (const record of records) deepStrictEqual(record, source)
    }
    function edit(editor: Editor, prior: Model.Info, next: Model.Info, replace = false) {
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
        if (replace) {
          ok(item.time)
          item.time.released = 25
          item.id = Model.ID.make("redirect")
          item.providerID = w
          item.modelID = Model.ID.make("override")
        }
      }), undefined)
      strictEqual(count, 1)
      strictEqual(editor.get(x, z.id), existing)
      const after = catalog(editor, [next, i, d, wz])
      before.forEach((item, index) => strictEqual(after[index], item))
    }
    const first = { ...z, name: "A" }
    const second = { ...z, name: "B" }
    let current = second
    async function register() {
      const a = await ctx.model.transform((editor) => {
        calls.push("A")
        edit(editor, z, first)
      })
      const b = await ctx.model.transform((editor) => {
        calls.push("B")
        edit(editor, first, second)
      })
      const c = await ctx.model.transform((editor) => {
        calls.push("C")
        catalog(editor, [current, i, d, wz])
      })
      return { a, b, c }
    }
    let transforms: Awaited<ReturnType<typeof register>>
    async function check(order: string) {
      strictEqual(records.length, providerCalls)
      strictEqual(calls.join(""), order)
      await read([current, wz])
      await read([current, wz])
      strictEqual(calls.join(""), order)
      return calls.splice(0).join("")
    }
    await ctx.rpc.register(definition, {
      matrix: async () => {
        await read([z, wz])
        const changed = { ...z, name: "edited", time: { ...z.time, released: 25 }, modelID: Model.ID.make("override") }
        const t = Model.Info.default(x, Model.ID.make("t"))
        const created = { ...t, name: "created", type: "chat", time: { ...t.time, released: 30 } }
        const repeated = { ...created, name: "repeated" }
        const u = Model.Info.default(x, Model.ID.make("u"))
        const added = { ...u, name: "added", type: "chat", time: { ...u.time, released: 40 } }
        for (const scenario of ["existing", "create", "repeat", y, "unknown"]) {
          const extra = scenario === "create" ? created : scenario === "repeat" ? repeated : undefined
          const head = scenario === "existing" ? changed : z
          const extras = scenario === "repeat" ? [repeated, added] : extra ? [extra] : []
          const expected = [head, i, d, ...extras, wz]
          const chat = [...extras.slice().reverse(), head, wz]
          let applied = false
          const writer = await ctx.model.transform((editor) => {
            const initialRefs = catalog(editor, original)
            if (scenario === "existing") {
              edit(editor, z, changed, true)
            } else if (extra) {
              strictEqual(editor.get(x, t.id), undefined)
              let count = 0
              strictEqual(editor.update(x, t.id, (item) => {
                count++
                deepStrictEqual({ model: item }, { model: t })
                item.name = created.name
                item.type = "chat"
                item.time = { ...item.time, released: 30 }
              }), undefined)
              strictEqual(count, 1)
              const withT = catalog(editor, [...models, created, wz])
              strictEqual(withT[4], initialRefs[3])
              if (scenario === "repeat") {
                strictEqual(editor.get(x, u.id), undefined)
                let additions = 0
                strictEqual(editor.update(x, u.id, (item) => {
                  additions++
                  deepStrictEqual({ model: item }, { model: u })
                  item.name = added.name
                  item.type = "chat"
                  item.time = { ...item.time, released: 40 }
                }), undefined)
                strictEqual(additions, 1)
                const before = catalog(editor, [...models, created, added, wz])
                strictEqual(before[3], withT[3])
                strictEqual(before[5], withT[4])
                strictEqual(editor.update(x, t.id, (item) => {
                  count++
                  strictEqual(item, before[3])
                  deepStrictEqual(item, created)
                  item.name = repeated.name
                }), undefined)
                strictEqual(count, 2)
                const after = catalog(editor, expected)
                before.forEach((item, index) => strictEqual(after[index], item))
              }
            } else {
              let count = 0
              strictEqual(editor.update(scenario, z.id, () => { count++ }), undefined)
              strictEqual(count, 0)
              strictEqual(editor.get(scenario, z.id), undefined)
              deepStrictEqual(editor.list(scenario), [])
            }
            const result = catalog(editor, expected)
            strictEqual(result.at(-1), initialRefs[3])
            applied = true
          })
          let observed = false
          const observer = await ctx.model.transform((editor) => {
            catalog(editor, expected)
            observed = true
          })
          await read(chat)
          ok(applied)
          ok(observed)
          await observer.dispose()
          await writer.dispose()
          await read([z, wz])
        }
        return location
      },
      reload: async () => {
        if (providerCalls === undefined) {
          transforms = await register()
          await read([second, wz])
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
        current = z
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
      await appendFile(`${location.directory}/d89-marker`, "finalized\n")
    }
  },
})
