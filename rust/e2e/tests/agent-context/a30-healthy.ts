import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Agent } from "@opencode/schema/agent"
import { ids, observe, primary } from "./a30-observe"

const definition = Rpc.define({
  id: "fixture.agent-context.a30.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a30.healthy",
  async setup(ctx) {
    let calls = 0
    await ctx.agent.transform((editor) => {
      calls += 1
      const capture = observe(editor, `${ctx.location.directory}/a30-healthy.jsonl`)
      capture("before")
      for (const id of primary) {
        const result = editor.update(id, (agent) => {
          capture("new", agent)
          agent.description = `healthy ${id}`
          if (id === "a30-z") agent.id = Agent.ID.make("a30-false")
        })
        capture("created", result === undefined)
      }
      editor.default("a30-m")
      capture("default")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        list: await ctx.agent.list(),
        gets: await Promise.all(ids.map((agentID) => ctx.agent.get({ agentID }).then(
          (response) => ({ response }),
          (error: unknown) => ({ error: error instanceof Error ? error.message : String(error) }),
        ))),
      }),
      reload: async () => {
        const before = calls
        const voidResult = (await ctx.agent.reload()) === undefined
        return { before, after: calls, voidResult }
      },
      plugins: async () => {
        const plugins = await ctx.plugin.list()
        return plugins.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a30.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error : null,
            ref: plugin.state.status === "failed" ? plugin.state.ref : null,
          }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a30-healthy-marker`, "finalized\n")
    }
  },
})
