import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: { get: { input: {}, output: {} }, put: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.cleanup.promise",
  async setup(ctx) {
    await ctx.rpc(state).get({ key: "cleanup" })
    return async () => {
      await new Promise((resolve) => setTimeout(resolve, 50))
      await ctx.rpc(state).put({ key: "cleanup", value: true })
      await writeFile(`${ctx.location.directory}/cleanup-marker`, "done")
    }
  },
})
