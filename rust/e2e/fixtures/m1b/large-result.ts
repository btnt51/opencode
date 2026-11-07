import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.m1b.large",
  methods: { result: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.m1b.large",
  async setup(ctx) {
    await ctx.rpc.register(definition, { result: async () => "x".repeat(1024 * 1024 + 1) })
  },
})
