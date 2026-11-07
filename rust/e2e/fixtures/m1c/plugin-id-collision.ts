import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.reserved.plugin",
  methods: { echo: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "opencode.bridge.state",
  async setup(ctx) {
    await ctx.rpc.register(fixture, { echo: async (input) => input })
  },
})
