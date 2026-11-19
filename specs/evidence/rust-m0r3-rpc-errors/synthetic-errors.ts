import { Plugin, Rpc } from "@opencode/plugin"

const string = (message: string) => ({
  "~standard": {
    version: 1 as const,
    vendor: "synthetic-rpc-test",
    validate(value: unknown) {
      return typeof value === "string" ? { value } : { issues: [{ message }] }
    },
  },
})

const fixture = Rpc.define({
  id: "fixture.rpc.errors",
  methods: {
    checked: { input: string("Expected synthetic string"), output: {} },
    badOutput: { input: {}, output: string("Expected synthetic output string") },
    declared: {
      input: {},
      output: {},
      errors: {
        "sample.denied": {
          type: "object",
          properties: { reason: { type: "string" } },
          required: ["reason"],
        },
      },
    },
    throws: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.rpc.errors",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      checked: async (input) => input,
      badOutput: async () => 17,
      declared: async (_input, caller) => caller.error("sample.denied", "Synthetic denied", { reason: "fixture" }),
      throws: async () => {
        throw new Error("synthetic private handler detail")
      },
    })
  },
})
