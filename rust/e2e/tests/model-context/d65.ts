import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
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
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d65-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d65-unavailable",
    })
    const w = Provider.ID.make("fixture-d65-w")
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const wz = { ...Model.Info.default(w, z.id), name: "W-z", type: "chat", time: { released: 10 } }
    const models = [z, i, d]
    const source = [
      { info, models },
      { info: other, models: [wz] },
      { info: hidden, models: [Model.Info.default(y, z.id)] },
    ]
    const records: (typeof source)[] = []
    const provider = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      record.forEach((entry) => editor.add(entry))
      ok(editor.get(y)?.models.has(z.id))
    })
    const calls: string[] = []
    const a = await ctx.model.transform((editor) => {
      calls.push("A")
      const item = editor.get(x, z.id)
      ok(item)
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
      deepStrictEqual(editor.get(w, z.id), wz)
    })
    let current = "B"
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      deepStrictEqual(editor.get(x, z.id), { ...z, name: current })
      deepStrictEqual(editor.get(x, i.id), current === "B" ? undefined : i)
      deepStrictEqual(editor.get(x, d.id), d)
      deepStrictEqual(editor.get(w, z.id), wz)
    })
    let providerCalls: number | undefined
    async function read() {
      deepStrictEqual(await ctx.model.list(), {
        location, data: [
          { ...z, name: current, package: "fixture-d65", headers },
          { ...wz, package: "fixture-d65", headers },
        ],
      })
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const beforeImage = calls.length
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: current === "B" ? [] : [{ ...i, package: "fixture-d65", headers }],
      })
      strictEqual(records.length, providerCalls)
      strictEqual(calls.length, beforeImage)
      for (const record of records) deepStrictEqual(record, source)
    }
    async function check(order: string) {
      strictEqual(records.length, providerCalls)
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
        strictEqual(records.length, providerCalls)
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
