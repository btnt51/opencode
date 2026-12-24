import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a14.broken",
  methods: {
    read: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a14.broken",
  async setup(ctx) {
    let fail = false
    await ctx.agent.transform((editor) => {
      editor.update("a14-broken-agent", (agent) => {
        agent.description = "A14 broken agent"
      })
    })
    const registration = await ctx.agent.transform((editor) => {
      if (!fail) return
      editor.update("a14-partial-agent", (agent) => {
        agent.description = "A14 partial agent"
      })
      throw new Error("A14 private callback failure")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({ agent: await ctx.agent.get({ agentID: "a14-broken-agent" }) }),
      ping: async () => "pong",
      fail: async () => {
        fail = true
        return "failure enabled"
      },
    })
    return async () => {
      await registration.dispose()
      await appendFile(`${ctx.location.directory}/a14-broken-marker`, "finalized\n")
    }
  },
})
