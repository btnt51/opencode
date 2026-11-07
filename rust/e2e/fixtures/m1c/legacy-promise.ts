import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.legacy",
  methods: {
    echo: { input: {}, output: {} },
    hold: { input: {}, output: {} },
  },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.legacy",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      echo: async (input) => input,
      hold: async (input) => {
        await writeFile(`${ctx.location.directory}/started-marker`, "started")
        await new Promise((resolve) => setTimeout(resolve, 2000))
        return input
      },
    })
    return async () => {
      await new Promise((resolve) => setTimeout(resolve, 50))
      await writeFile(`${ctx.location.directory}/cleanup-marker`, "done")
    }
  },
})
