import { deepStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a66.broken",
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a66.broken",
  async setup(ctx) {
    const baseline = await ctx.skill.list()
    let armed = false
    let secondCalls = 0
    const trace = `${ctx.location.directory}/a66-failure-trace`
    await ctx.skill.transform((editor) => {
      editor.add(skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" }))
    })
    await ctx.skill.transform((editor) => {
      secondCalls += 1
      if (!armed) return
      appendFileSync(trace, "entered\n")
      const partial = skill({ id: "dc-partial", name: "DC Partial", path: "/tmp/dc-partial/SKILL.md", content: "partial" })
      strictEqual(editor.add(partial), undefined)
      deepStrictEqual(editor.get(partial.id), partial)
      appendFileSync(trace, "added\n")
      throw new Error("A66 private callback failure")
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
      await appendFile(`${ctx.location.directory}/a66-broken-marker`, "finalized\n")
    }
  },
})
