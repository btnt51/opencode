import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a82.broken",
  methods: {
    baseline: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a82.broken",
  async setup(ctx) {
    const baseline = await ctx.skill.list()
    const broken = skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" })
    const z = skill({ id: "dc-z", name: "Z", path: "/tmp/dc-z/SKILL.md", content: "control" })
    let armed = false
    let secondCalls = 0
    const trace = `${ctx.location.directory}/a82-failure-trace`
    await ctx.skill.transform((editor) => {
      editor.add(broken)
      editor.add(z)
    })
    await ctx.skill.transform((editor) => {
      secondCalls += 1
      if (!armed) return
      appendFileSync(trace, "entered\n")
      const before = editor.list()
      deepStrictEqual(before, [...baseline.data, broken, z])
      strictEqual(before.at(-2), editor.get(broken.id))
      const control = editor.get(z.id)
      strictEqual(before.at(-1), control)
      strictEqual(editor.remove(broken.id), undefined)
      strictEqual(editor.get(broken.id), undefined)
      const after = editor.list()
      notStrictEqual(after, before)
      strictEqual(editor.get(z.id), control)
      strictEqual(after.at(-1), control)
      deepStrictEqual(after, [...baseline.data, z])
      deepStrictEqual(before, [...baseline.data, broken, z])
      appendFileSync(trace, "remove-confirmed\n")
      throw new Error("A82 private callback failure")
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
      await appendFile(`${ctx.location.directory}/a82-broken-marker`, "finalized\n")
    }
  },
})
