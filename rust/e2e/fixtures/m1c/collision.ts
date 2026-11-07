import { Plugin, Rpc } from "@opencode/plugin"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: { get: { input: {}, output: {} }, put: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.collision",
  async setup(ctx) {
    await ctx.rpc.register(state, {
      get: async (input) => input,
      put: async (input) => input,
    })
  },
})
