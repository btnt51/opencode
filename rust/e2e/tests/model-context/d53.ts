import { deepStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d53"
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    select: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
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
    const original = structuredClone(await ctx.model.list())
    const originalImages = structuredClone(await ctx.model.list({ types: ["image"] }))
    deepStrictEqual(original, { location, data: original.data })
    deepStrictEqual(originalImages, { location, data: originalImages.data })
    const providerID = Provider.ID.make("fixture-d53")
    const headers = { "x-fixture": "d53" }
    const provider = Schema.decodeUnknownSync(Provider.Info)({
      id: providerID, name: "D53", activation: "enabled", package: "fixture-d53", headers,
    })
    const z = { ...Model.Info.default(providerID, Model.ID.make("z")), name: "z", type: "chat" }
    const i = { ...Model.Info.default(providerID, Model.ID.make("i")), name: "i", type: "image" }
    const calls: string[] = []
    const providers = await ctx.provider.transform((editor) => {
      calls.push("provider")
      editor.list().forEach((record) => editor.remove(record.provider.id))
      editor.add({ info: structuredClone(provider), models: structuredClone([z, i]) })
    })
    let selected = "A1"
    let active = "ABC"
    const a = await ctx.model.transform((editor) => {
      calls.push("A")
      editor.update(providerID, z.id, (item) => {
        strictEqual(item.name, "z")
        item.name = selected
      })
    })
    const b = await ctx.model.transform((editor) => {
      calls.push("B")
      editor.update(providerID, z.id, (item) => {
        strictEqual(item.name, selected)
        item.name += "-B"
      })
    })
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      strictEqual(editor.get(providerID, z.id)?.name, active === "ABC" ? `${selected}-B` : selected)
    })

    async function read(name: string) {
      const chat = await ctx.model.list()
      deepStrictEqual(chat, { location, data: [{ ...z, name, package: "fixture-d53", headers }] })
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: [{ ...i, package: "fixture-d53", headers }],
      })
      return chat.data[0]?.name
    }
    let offset = 0
    async function check(expected: string, name: string) {
      deepStrictEqual(calls.slice(offset), [...expected])
      await read(name)
      const actual = await read(name)
      const journal = calls.slice(offset)
      deepStrictEqual(journal, [...expected])
      offset = calls.length
      return { journal: journal.join(""), name: actual }
    }
    await ctx.rpc.register(definition, {
      baseline: async () => {
        await read("A1-B")
        ok(calls.includes("provider"))
        offset = calls.length
        return check("", "A1-B")
      },
      select: async () => {
        selected = "A2"
        return check("", "A1-B")
      },
      reload: async () => {
        strictEqual(await ctx.model.reload(), undefined)
        return check(active, active === "ABC" ? "A2-B" : active ? "A2" : "z")
      },
      disposeB: async () => {
        const expected = active === "ABC" ? "AC" : ""
        active = "AC"
        await b.dispose()
        return check(expected, "A2")
      },
      disposeC: async () => {
        active = "A"
        await c.dispose()
        return check("A", "A2")
      },
      disposeA: async () => {
        active = ""
        await a.dispose()
        return check("", "z")
      },
      restore: async () => {
        await providers.dispose()
        deepStrictEqual(await ctx.model.list(), original)
        deepStrictEqual(await ctx.model.list({ types: ["image"] }), originalImages)
        deepStrictEqual(calls.slice(offset), [])
        return location
      },
    })
    return async () => {
      await appendFile(`${location.directory}/d53-marker`, "finalized\n")
    }
  },
})
