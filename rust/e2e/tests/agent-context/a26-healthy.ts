import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a26.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a26.healthy",
  async setup(ctx) {
    let calls = 0
    await ctx.agent.transform((editor) => {
      calls += 1
      editor.update("a26-healthy-agent", (agent) => {
        agent.description = "A26 healthy agent"
        agent.mode = "primary"
      })
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        agent: await ctx.agent.get({ agentID: "a26-healthy-agent" }),
        list: await ctx.agent.list(),
        lookups: await Promise.all(
          ["a26-broken-agent", "a26-partial-agent"].map((agentID) =>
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
          .filter((plugin) => plugin.id === "fixture.agent-context.a26.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error : undefined,
            ref: plugin.state.status === "failed" ? plugin.state.ref : undefined,
          }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a26-healthy-marker`, "finalized\n")
    }
  },
})
