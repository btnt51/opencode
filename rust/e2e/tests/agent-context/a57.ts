import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const id = "fixture.agent-context.a57"
const decode = Schema.decodeUnknownSync(Location.response(Schema.Array(Skill.Info)))
const skill = Schema.decodeUnknownSync(Skill.Info)
const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeB: { input: {}, output: {} },
    disposeA: { input: {}, output: {} },
    status: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id,
  async setup(ctx) {
    const read = async () => {
      const response = await ctx.skill.list()
      decode(response)
      return response
    }
    const baseline = await read()
    const calls: string[] = []
    const a = await ctx.skill.transform((editor) => {
      calls.push("A")
      editor.add(skill({ id: "zz-first", name: "ZZ First", path: "/tmp/zz-first/SKILL.md", content: "first" }))
    })
    const b = await ctx.skill.transform((editor) => {
      calls.push("B")
      editor.add(skill({ id: "aa-second", name: "AA Second", path: "/tmp/aa-second/SKILL.md", content: "second" }))
    })
    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read,
      calls: async () => [...calls],
      reload: async () => {
        calls.length = 0
        const result = await ctx.skill.reload()
        return { calls: [...calls], isUndefined: result === undefined }
      },
      disposeB: async () => {
        await b.dispose()
        return [...calls]
      },
      disposeA: async () => {
        await a.dispose()
        return [...calls]
      },
      status: async () => {
        const result = await ctx.plugin.list()
        return result.data.find((plugin) => plugin.id === id)?.state.status ?? "missing"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a57-marker`, "finalized\n")
    }
  },
})
