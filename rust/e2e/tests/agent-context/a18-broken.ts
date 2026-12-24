import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a18.broken",
  methods: {
    read: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a18.broken",
  async setup(ctx) {
    let fail = false
    await ctx.agent.transform((editor) => {
      editor.update("a18-broken-agent", (agent) => {
        agent.description = "A18 broken agent"
        agent.mode = "primary"
        agent.hidden = false
      })
    })
    const registration = await ctx.agent.transform((editor) => {
      if (!fail) return
      editor.update("a18-partial-agent", (agent) => {
        agent.description = "A18 partial agent"
        agent.mode = "primary"
        agent.hidden = false
      })
      editor.default("a18-healthy-target")
      throw new Error("A18 private callback failure")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({ agent: await ctx.agent.get({ agentID: "a18-broken-agent" }) }),
      ping: async () => "pong",
      fail: async () => {
        fail = true
        return "failure enabled"
      },
    })
    return async () => {
      await registration.dispose()
      await appendFile(`${ctx.location.directory}/a18-broken-marker`, "finalized\n")
    }
  },
})
