import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.uncooperative.rpc",
  methods: { pause: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.uncooperative.rpc",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      pause: async () => {
        await writeFile(`${ctx.location.directory}/rpc-started`, "started")
        return new Promise(() => {})
      },
    })
    return async () => {
      await writeFile(`${ctx.location.directory}/cleanup-started`, "started")
    }
  },
})
