import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a38.broken",
  methods: {
    ping: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a38.broken",
  async setup(ctx) {
    let armed = false
    await ctx.command.transform((editor) => {
      editor.add({ name: "dc-broken", description: "broken command", execute: async () => undefined })
    })
    await ctx.command.transform((editor) => {
      if (!armed) return
      editor.add({ name: "dc-partial", description: "partial command", execute: async () => undefined })
      throw new Error("A38 private callback failure")
    })
    await ctx.rpc.register(definition, {
      ping: async () => "pong",
      fail: async () => {
        armed = true
        return "armed"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a38-broken-marker`, "finalized\n")
    }
  },
})
