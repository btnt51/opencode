import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a22.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a22.healthy",
  async setup(ctx) {
    let calls = 0
    await ctx.agent.transform((editor) => {
      calls += 1
      editor.update("a22-healthy-agent", (agent) => {
        agent.description = "A22 healthy agent"
        agent.mode = "primary"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        agent: await ctx.agent.get({ agentID: "a22-healthy-agent" }),
        list: await ctx.agent.list(),
        lookups: await Promise.all(
          ["a22-broken-agent", "a22-partial-agent"].map((agentID) =>
            ctx.agent.get({ agentID }).then(
              (response) => ({ response }),
              (reason: unknown) => ({ error: reason instanceof Error ? reason.message : String(reason) }),
            ),
          ),
        ),
      }),
      reload: async () => {
        const before = calls
        const voidResult = (await ctx.agent.reload()) === undefined
        return { before, after: calls, voidResult }
      },
      plugins: async () => {
        const result = await ctx.plugin.list()
        return result.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a22.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error : undefined,
            ref: plugin.state.status === "failed" ? plugin.state.ref : undefined,
          }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a22-healthy-marker`, "finalized\n")
    }
  },
})
