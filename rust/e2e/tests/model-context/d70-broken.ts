import { deepStrictEqual, notStrictEqual, ok, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Model } from "@opencode/schema/model"
import { Provider } from "@opencode/schema/provider"

const id = "fixture.model-context.d70.broken"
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
    const prefix = `${ctx.location.directory}/d70-broken`
    let armed = false
    let calls = 0
    const x = Provider.ID.make("zz-x")
    const w = Provider.ID.make("aa-w")
    const z = { ...Model.Info.default(x, Model.ID.make("z")), name: "z", type: "chat", time: { released: 20 } }
    const i = { ...Model.Info.default(x, Model.ID.make("i")), name: "i", type: "image" }
    const d = { ...Model.Info.default(x, Model.ID.make("d")), name: "d", type: "chat", enabled: false }
    const y = Provider.ID.make("fixture-d70-unavailable")
    const apple = { ...Model.Info.default(w, Model.ID.make("a")), name: "a", type: "chat", time: { released: 10 } }
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "A\n")
      if (!editor.get(x, z.id)) return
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
    await ctx.model.transform((editor) => {
      if (armed) appendFileSync(`${prefix}-starts`, "B\n")
      if (!editor.get(x, z.id)) return
      const before = editor.list()
      deepStrictEqual(before, [{ ...z, name: "A" }, i, d, apple])
      const item = before[0]
      ok(item)
      item.name = "B"
      deepStrictEqual(editor.list(), [{ ...z, name: "B" }, i, d, apple])
      calls += 1
      if (!armed) return
      item.name = "z-partial"
      editor.remove(x, i.id)
      deepStrictEqual(before, [{ ...z, name: "z-partial" }, i, d, apple])
      const after = editor.list()
      const fromX = editor.list(x)
      const fromW = editor.list(w)
      deepStrictEqual(after, [{ ...z, name: "z-partial" }, d, apple])
      deepStrictEqual(fromX, [{ ...z, name: "z-partial" }, d])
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
      const observed = after[0]?.name
      strictEqual(observed, "z-partial")
      appendFileSync(`${prefix}-trace`, observed + "\n")
      throw new Error("D70 model transform failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => calls,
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
