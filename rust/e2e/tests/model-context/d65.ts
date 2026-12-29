import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d65"
const definition = Rpc.define({
  id,
  methods: {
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
    const baseline = structuredClone(await ctx.model.list())
    const images = structuredClone(await ctx.model.list({ types: ["image"] }))
    const x = Provider.ID.make("fixture-d65")
    const headers = { "x-fixture": "d65" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d65", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d65-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d65-unavailable",
    })
    const source = { info, models: [z, i, d] }
    const records: (typeof source)[] = []
    const provider = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      editor.add(record)
      editor.add({ info: structuredClone(hidden), models: [Model.Info.default(y, z.id)] })
      ok(editor.get(y)?.models.has(z.id))
    })
    const calls: string[] = []
    const a = await ctx.model.transform((editor) => {
      calls.push("A")
      const item = editor.get(x, z.id)
      ok(item)
      for (const expected of source.models) {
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
      strictEqual(editor.list().length, source.models.length)
      item.name = "A"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "A" })
    })
    const b = await ctx.model.transform((editor) => {
      calls.push("B")
      const item = editor.get(x, z.id)
      ok(item)
      deepStrictEqual(item, { ...z, name: "A" })
      item.name = "B"
      deepStrictEqual(editor.get(x, z.id), { ...z, name: "B" })
      editor.remove(x, i.id)
      strictEqual(editor.get(x, i.id), undefined)
    })
    let current = "B"
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      deepStrictEqual(editor.get(x, z.id), { ...z, name: current })
      deepStrictEqual(editor.get(x, i.id), current === "B" ? undefined : i)
      deepStrictEqual(editor.get(x, d.id), d)
    })
    async function read() {
      deepStrictEqual(await ctx.model.list(), {
        location, data: [{ ...z, name: current, package: "fixture-d65", headers }],
      })
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: current === "B" ? [] : [{ ...i, package: "fixture-d65", headers }],
      })
      for (const record of records) deepStrictEqual(record, source)
    }
    async function check(order: string) {
      strictEqual(calls.join(""), order)
      await read()
      await read()
      strictEqual(calls.join(""), order)
      return calls.splice(0).join("")
    }
    await ctx.rpc.register(definition, {
      reload: async () => {
        if (current === "B") {
          await read()
          calls.length = 0
        }
        strictEqual(await ctx.model.reload(), undefined)
        return check(current === "B" ? "ABC" : "AC")
      },
      disposeB: async () => {
        current = "A"
        await b.dispose()
        return check("AC")
      },
      repeatB: async () => {
        await b.dispose()
        return check("")
      },
      disposeC: async () => {
        await c.dispose()
        return check("A")
      },
      disposeA: async () => {
        current = "z"
        await a.dispose()
        return check("")
      },
      restore: async () => {
        await provider.dispose()
        deepStrictEqual(await ctx.model.list(), baseline)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), images)
        strictEqual(calls.length, 0)
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d65-marker`, "finalized\n")
    }
  },
})
