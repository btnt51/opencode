import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a78.broken",
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a78.broken",
  async setup(ctx) {
    const baseline = await ctx.skill.list()
    const broken = skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" })
    let armed = false
    let secondCalls = 0
    const trace = `${ctx.location.directory}/a78-failure-trace`
    await ctx.skill.transform((editor) => {
      editor.add(broken)
    })
    await ctx.skill.transform((editor) => {
      secondCalls += 1
      if (!armed) return
      appendFileSync(trace, "entered\n")
      const before = editor.list()
      deepStrictEqual(before, [...baseline.data, broken])
      const current = editor.get(broken.id)
      strictEqual(before.at(-1), current)
      const changed = skill({ ...broken, content: "partial" })
      editor.update(broken.id, (entry) => {
        strictEqual(entry, current)
        entry.content = "partial"
        strictEqual(editor.get(broken.id), entry)
        deepStrictEqual(editor.get(broken.id), changed)
        const after = editor.list()
        strictEqual(after.at(-1), entry)
        deepStrictEqual(after, [...baseline.data, changed])
        appendFileSync(trace, "update-confirmed\n")
        throw new Error("A78 private update failure")
      })
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      ping: async () => "pong",
      calls: async () => secondCalls,
      fail: async () => {
        armed = true
        return "armed"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a78-broken-marker`, "finalized\n")
    }
  },
})
