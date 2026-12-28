import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Skill } from "@opencode/schema/skill"
import { Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a54.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    refresh: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a54.healthy",
  async setup(ctx) {
    let content = "first"
    await ctx.skill.transform((editor) => {
      editor.add(skill({ id: "dc-good", name: "DC Good", path: "/tmp/dc-good/SKILL.md", content }))
    })
    await ctx.rpc.register(definition, {
      read: () => ctx.skill.list(),
      reload: async () => (await ctx.skill.reload()) === undefined,
      refresh: async () => {
        content = "second"
        return "ready"
      },
      ping: async () => "pong",
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) =>
            plugin.id === "fixture.agent-context.a54.broken" || plugin.id === "fixture.agent-context.a54.healthy"
          )
          .map((plugin) => {
            const state = { id: plugin.id, status: plugin.state.status }
            return plugin.state.status === "failed" ? { ...state, error: plugin.state.error } : state
          })
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a54-healthy-marker`, "finalized\n")
    }
  },
})
