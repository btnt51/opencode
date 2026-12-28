import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const id = "fixture.agent-context.a77"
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
    const second = skill({ ...first, content: "second", description: "changed" })
    const changed = skill({ ...first, id: "new-id" }).id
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
      const x = editor.get(first.id)
      const y = editor.get(other.id)
      strictEqual(before.at(-2), x)
      strictEqual(before.at(-1), y)
      strictEqual(editor.get(changed), undefined)
      strictEqual(editor.get(missing), undefined)
      let updates = 0
      const result = editor.update(first.id, (entry) => {
        updates += 1
        strictEqual(entry, x)
        strictEqual(entry, editor.get(first.id))
        entry.content = "second"
        entry.description = "changed"
        entry.id = changed
        strictEqual(entry.id, changed)
      })
      strictEqual(result, undefined)
      strictEqual(updates, 1)
      strictEqual(editor.get(first.id), x)
      strictEqual(editor.get(changed), undefined)
      deepStrictEqual(before, [...baseline.data, second, other])
      strictEqual(before.at(-2), x)
      strictEqual(editor.update(missing, () => {
        updates += 1
      }), undefined)
      strictEqual(updates, 1)
      strictEqual(editor.get(missing), undefined)
      strictEqual(before.length, baseline.data.length + 2)
      deepStrictEqual(before, [...baseline.data, second, other])
      strictEqual(before.at(-2), editor.get(first.id))
      strictEqual(before.at(-1), editor.get(other.id))
      const entries = editor.list()
      deepStrictEqual(entries, [...baseline.data, second, other])
      const again = editor.list()
      notStrictEqual(again, entries)
      strictEqual(again.length, entries.length)
      entries.forEach((entry, index) => {
        strictEqual(again[index], entry)
        strictEqual(editor.get(entry.id), entry)
      })
      strictEqual(entries.at(-2), x)
      strictEqual(entries.at(-1), y)
      calls.push("B")
    })

    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read: () => ctx.skill.list(),
      calls: async () => [...calls],
      reload: async () => {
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
      await appendFile(`${ctx.location.directory}/a77-marker`, "finalized\n")
    }
  },
})
