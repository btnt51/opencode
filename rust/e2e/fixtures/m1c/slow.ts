import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.slow",
  methods: { pause: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.slow",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      pause: async () => {
        await writeFile(`${ctx.location.directory}/started-marker`, "started")
        await new Promise((resolve) => setTimeout(resolve, 500))
        return { done: true }
      },
    })
  },
})
