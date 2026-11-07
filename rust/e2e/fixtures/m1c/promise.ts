import { Plugin, Rpc } from "@opencode/plugin"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: { get: { input: {}, output: {} }, put: { input: {}, output: {} } },
  events: {},
})
const fixture = Rpc.define({
  id: "fixture.m1c",
  methods: { roundtrip: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      roundtrip: async (input) => {
        await ctx.agent.list()
        await ctx.rpc(state).put(input)
        return ctx.rpc(state).get({ key: input.key })
      },
    })
  },
})
