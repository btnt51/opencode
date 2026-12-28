import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const decode = Schema.decodeUnknownSync(Location.response(Schema.Array(Skill.Info)))
const definition = Rpc.define({
  id: "fixture.agent-context.a53",
  methods: {
    baseline: { input: {}, output: {} },
    read: { input: {}, output: {} },
    calls: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    disposeTransform: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a53",
  async setup(ctx) {
    const read = async () => {
      const response = await ctx.skill.list()
      decode(response)
      return response
    }
    await ctx.skill.transform((editor) => {
      editor.add(Schema.decodeUnknownSync(Skill.Info)({
        id: "zz-control",
        name: "ZZ Control",
        path: "/tmp/zz-control/SKILL.md",
        content: "control content",
      }))
    })
    const baseline = await read()
    let calls = 0
    const registration = await ctx.skill.transform((editor) => {
      calls += 1
      editor.add(Schema.decodeUnknownSync(Skill.Info)({
        id: "dc-skill",
        name: "DC Skill",
        path: "/tmp/dc-skill/SKILL.md",
        content: "fixture content",
      }))
    })

    await ctx.rpc.register(definition, {
      baseline: async () => baseline,
      read,
      calls: async () => ({ calls }),
      reload: async () => {
        const result = await ctx.skill.reload()
        return { calls, isUndefined: result === undefined }
      },
      disposeTransform: async () => {
        await registration.dispose()
        return { calls }
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a53-marker`, "finalized\n")
    }
  },
})
