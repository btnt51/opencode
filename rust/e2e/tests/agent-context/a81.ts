import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const id = "fixture.agent-context.a81"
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
    const missing = skill({ ...first, id: "missing" }).id

    const a = await ctx.skill.transform((editor) => {
      deepStrictEqual(editor.list(), baseline.data)
      strictEqual(editor.add(first), undefined)
      strictEqual(editor.add(other), undefined)
      const entries = editor.list()
      deepStrictEqual(entries, [...baseline.data, first, other])
      const again = editor.list()
      notStrictEqual(again, entries)
      strictEqual(again.length, entries.length)
      entries.forEach((entry, index) => {
        strictEqual(again[index], entry)
        strictEqual(editor.get(entry.id), entry)
      })
      calls.push("A")
    })
    const b = await ctx.skill.transform((editor) => {
      const before = editor.list()
      deepStrictEqual(before, [...baseline.data, first, other])
      const current = editor.get(first.id)
      const y = editor.get(other.id)
      strictEqual(before.at(-2), current)
      strictEqual(before.at(-1), y)
      strictEqual(editor.get(missing), undefined)
      for (const target of [first.id, first.id, missing]) {
        strictEqual(editor.remove(target), undefined)
        strictEqual(editor.get(first.id), undefined)
        strictEqual(editor.get(missing), undefined)
        const entries = editor.list()
        deepStrictEqual(entries, [...baseline.data, other])
        strictEqual(entries.at(-1), y)
        const again = editor.list()
        notStrictEqual(again, entries)
        strictEqual(again.length, entries.length)
        entries.forEach((entry, index) => {
          strictEqual(again[index], entry)
          strictEqual(editor.get(entry.id), entry)
        })
        deepStrictEqual(before, [...baseline.data, first, other])
        strictEqual(before.at(-2), current)
        strictEqual(before.at(-1), y)
      }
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
      await appendFile(`${ctx.location.directory}/a81-marker`, "finalized\n")
    }
  },
})
