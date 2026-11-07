import { Plugin } from "@opencode/plugin"

export default Plugin.define({
  id: "fixture.transform.second",
  async setup(ctx) {
    await ctx.agent.transform((editor) => {
      editor.update("fixture.agent", (agent) => { agent.description = `${agent.description ?? ""}|second` })
    })
  },
})
