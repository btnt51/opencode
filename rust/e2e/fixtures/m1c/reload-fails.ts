import { access, unlink } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.reload.fail",
  methods: { echo: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.reload.fail",
  async setup(ctx) {
    const marker = `${ctx.location.directory}/fail-next-setup`
    const fail = await access(marker).then(() => true, () => false)
    if (fail) {
      await unlink(marker)
      throw new Error("fixture activation failure")
    }
    await ctx.rpc.register(fixture, { echo: async (input) => input })
  },
})
