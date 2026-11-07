import { Plugin, Rpc } from "@opencode/plugin"

const state = Rpc.define({
  id: "opencode.bridge.state",
  methods: {
    get: { input: {}, output: {}, errors: { INVALID_REQUEST: {}, LIMIT_EXCEEDED: {}, INVALID_HANDLE: {}, TIMEOUT: {} } },
    put: { input: {}, output: {}, errors: { INVALID_REQUEST: {}, LIMIT_EXCEEDED: {}, INVALID_HANDLE: {}, TIMEOUT: {} } },
  },
  events: {},
})
const fixture = Rpc.define({
  id: "fixture.m1c.errors",
  methods: { probe: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.errors",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      probe: async (input) => {
        try {
          return await ctx.rpc(state).put(input)
        } catch (error) {
          return { errorType: error.type }
        }
      },
    })
  },
})
