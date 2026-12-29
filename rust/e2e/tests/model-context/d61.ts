import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d61"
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
    const x = Provider.ID.make("fixture-d61")
    const headers = { "x-fixture": "d61" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d61", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const source = { info, models: [z, i] }
    const records: (typeof source)[] = []
    const provider = await ctx.provider.transform((editor) => {
      editor.list().forEach((record) => editor.remove(record.provider.id))
      const record = structuredClone(source)
      records.push(record)
      editor.add(record)
    })
    const calls: string[] = []
    const a = await ctx.model.transform((editor) => {
      calls.push("A")
      editor.update(x, z.id, (item) => {
        strictEqual(item.name, "z")
        item.name = "A"
      })
    })
    const b = await ctx.model.transform((editor) => {
      calls.push("B")
      editor.update(x, z.id, (item) => {
        strictEqual(item.name, "A")
        item.name = "B"
      })
    })
    let current = "B"
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      strictEqual(editor.get(x, z.id)?.name, current)
    })
    let providerCalls: number | undefined
    async function read() {
      deepStrictEqual(await ctx.model.list(), {
        location, data: [{ ...z, name: current, package: "fixture-d61", headers }],
      })
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const beforeImage = calls.length
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: [{ ...i, package: "fixture-d61", headers }],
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
      await appendFile(`${location.directory}/d61-marker`, "finalized\n")
    }
  },
})
