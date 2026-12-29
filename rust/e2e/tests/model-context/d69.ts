import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"
import { Schema } from "effect"

const id = "fixture.model-context.d69"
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
    const x = Provider.ID.make("zz-x")
    const w = Provider.ID.make("aa-w")
    const headers = { "x-fixture": "d69" }
    const info = Schema.decodeUnknownSync(Provider.Info)({
      id: x, name: "X", activation: "enabled", package: "fixture-d69", headers,
    })
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d69-unavailable")
    const hidden = Schema.decodeUnknownSync(Provider.Info)({
      id: y, name: "Y", activation: "auto", package: "", integrationID: "fixture-d69-unavailable",
    })
    const other = Schema.decodeUnknownSync(Provider.Info)({ ...info, id: w, name: "W" })
    const apple = { ...Model.Info.default(w, Model.ID.make("a")), name: "a", type: "chat", time: { released: 10 } }
    const source = [
      { info, models: [z, i, d] },
      { info: other, models: [apple] },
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
      const all = editor.list()
      const again = editor.list()
      notStrictEqual(all, again)
      deepStrictEqual(all, [z, i, d, apple])
      deepStrictEqual(again, all)
      const filtered = [...editor.list(x), ...editor.list(w)]
      for (const [providerID, expected] of [[x, [z, i, d]], [w, [apple]], [y, []], ["unknown", []]] as const) {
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
      deepStrictEqual(editor.list(), [{ ...z, name: "A" }, i, d, apple])
    })
    const b = await ctx.model.transform((editor) => {
      calls.push("B")
      const before = editor.list()
      deepStrictEqual(before, [{ ...z, name: "A" }, i, d, apple])
      const item = before[0]
      ok(item)
      item.name = "B"
      editor.remove(x, i.id)
      deepStrictEqual(before, [{ ...z, name: "B" }, i, d, apple])
      const after = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(after, [{ ...z, name: "B" }, d, apple])
      deepStrictEqual(fromX, [{ ...z, name: "B" }, d])
      deepStrictEqual(fromW, [apple])
      strictEqual(after[0], before[0])
      strictEqual(after[1], before[2])
      strictEqual(after[2], before[3])
      strictEqual(fromX[0], before[0])
      strictEqual(fromX[1], before[2])
      strictEqual(fromW[0], before[3])
      strictEqual(editor.get(x, z.id), before[0])
      strictEqual(editor.get(x, d.id), before[2])
      strictEqual(editor.get(w, apple.id), before[3])
    })
    let current = "B"
    const c = await ctx.model.transform((editor) => {
      calls.push("C")
      const expected = [{ ...z, name: current }, ...(current === "B" ? [] : [i]), d]
      deepStrictEqual(editor.list(x), expected)
      deepStrictEqual(editor.list(), [...expected, apple])
    })
    let providerCalls: number | undefined
    async function read() {
      deepStrictEqual(await ctx.model.list(), {
        location, data: [
          { ...z, name: current, package: "fixture-d69", headers },
          { ...apple, package: "fixture-d69", headers },
        ],
      })
      providerCalls ??= records.length
      strictEqual(records.length, providerCalls)
      const beforeImage = calls.length
      deepStrictEqual(await ctx.model.list({ types: ["image"] }), {
        location, data: current === "B" ? [] : [{ ...i, package: "fixture-d69", headers }],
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
      await appendFile(`${location.directory}/d69-marker`, "finalized\n")
    }
  },
})
