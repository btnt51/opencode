import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a70.broken",
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a70.broken",
  async setup(ctx) {
    const baseline = await ctx.skill.list()
    strictEqual(baseline.data.some((entry) => entry.id === "dc-missing"), false)
    let armed = false
    let secondCalls = 0
    const trace = `${ctx.location.directory}/a70-failure-trace`
    const existing = skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" })
    await ctx.skill.transform((editor) => {
      editor.add(existing)
    })
    await ctx.skill.transform((editor) => {
      secondCalls += 1
      if (!armed) return
      appendFileSync(trace, "entered\n")
      const partial = skill({ id: "dc-partial", name: "DC Partial", path: "/tmp/dc-partial/SKILL.md", content: "partial" })
      strictEqual(editor.get(partial.id), undefined)
      deepStrictEqual(editor.get(existing.id), existing)
      strictEqual(editor.add(partial), undefined)
      deepStrictEqual(editor.get(existing.id), existing)
      deepStrictEqual(editor.get(partial.id), partial)
      strictEqual(editor.get(skill({ ...partial, id: "dc-missing" }).id), undefined)
      appendFileSync(trace, "get-confirmed\n")
      throw new Error("A70 private callback failure")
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
      await appendFile(`${ctx.location.directory}/a70-broken-marker`, "finalized\n")
    }
  },
})
