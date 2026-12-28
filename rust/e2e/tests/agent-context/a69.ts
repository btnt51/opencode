import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const id = "fixture.agent-context.a69"
const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Schema.decodeUnknownSync(Location.response(Schema.Array(Skill.Info)))
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const baseline = catalog(await ctx.skill.list())
    const calls: string[] = []
    const x = { id: "zz-x", name: "X", path: "/tmp/zz-x/SKILL.md" }
    const first = skill({ ...x, content: "first", description: "initial", autoinvoke: false })
    const other = skill({ id: "aa-y", name: "Y", path: "/tmp/aa-y/SKILL.md", content: "other" })
    const second = skill({ ...x, content: "second" })

    const missing = skill({ ...first, id: "a69-missing" }).id
    const a = await ctx.skill.transform((editor) => {
      strictEqual(editor.get(first.id), undefined)
      strictEqual(editor.get(other.id), undefined)
      strictEqual(editor.add(first), undefined)
      const current = editor.get(first.id)
      notStrictEqual(current, first)
      deepStrictEqual(current, first)
      strictEqual(editor.add(other), undefined)
      strictEqual(editor.get(missing), undefined)
      strictEqual(editor.get(first.id), current)
      notStrictEqual(editor.get(other.id), other)
      const entries = editor.list()
      const again = editor.list()
      deepStrictEqual(entries, [...baseline.data, first, other])
      strictEqual(entries.at(-2), current)
      strictEqual(entries.at(-1), editor.get(other.id))
      notStrictEqual(again, entries)
      strictEqual(again.length, entries.length)
      deepStrictEqual(again, entries)
      entries.forEach((entry, index) => strictEqual(again[index], entry))
      calls.push("A")
    })
    const b = await ctx.skill.transform((editor) => {
      const previous = editor.get(first.id)
      const y = editor.get(other.id)
      const before = editor.list()
      strictEqual(before.at(-2), previous)
      strictEqual(before.at(-1), y)
      deepStrictEqual(previous, first)
      deepStrictEqual(y, other)
      strictEqual(editor.add(second), undefined)
      const current = editor.get(second.id)
      notStrictEqual(current, second)
      notStrictEqual(current, previous)
      deepStrictEqual(current, second)
      const entries = editor.list()
      const again = editor.list()
      deepStrictEqual(entries, [...baseline.data, second, other])
      notStrictEqual(again, entries)
      strictEqual(again.length, entries.length)
      deepStrictEqual(again, entries)
      entries.forEach((entry, index) => strictEqual(again[index], entry))
      strictEqual(entries.at(-2), current)
      strictEqual(entries.at(-1), y)
      strictEqual(editor.get(other.id), y)
      strictEqual(editor.get(missing), undefined)
      calls.push("B")
    })

    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: () => ctx.skill.list(),
      calls: async () => [...calls],
      reload: async () => {
        calls.length = 0
        const result = await ctx.skill.reload()
        return { isUndefined: result === undefined, calls: [...calls] }
      },
      disposeB: async () => {
        await b.dispose()
        return [...calls]
      },
      disposeA: async () => {
        await a.dispose()
        return [...calls]
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a69-marker`, "finalized\n")
    }
  },
})
