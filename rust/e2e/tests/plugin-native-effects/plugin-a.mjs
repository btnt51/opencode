import { Plugin } from "@opencode/plugin"
import { Rpc } from "@opencode/plugin/rpc"

const object = (properties, required = Object.keys(properties)) => ({
  type: "object",
  properties,
  required,
  additionalProperties: false,
})

const definition = Rpc.define({
  id: "native-effects.a",
  methods: {
    get: { input: object({ key: { type: "string" } }), output: {} },
    set: { input: object({ key: { type: "string" }, value: {} }), output: { type: "null" } },
    scan: { input: object({ prefix: { type: "string" }, limit: { type: "integer" } }), output: {} },
    remove: { input: object({ key: { type: "string" } }), output: { type: "null" } },
    readTerminal: {
      input: object({ sessionID: { type: "string" }, lines: { type: "integer" } }),
      output: {},
    },
  },
  events: {},
})

export default Plugin.define({
  id: "native-effects.a",
  async setup(ctx) {
    await ctx.rpc.register(definition, {
      get: async ({ key }) => {
        const value = await ctx.storage.get(key)
        return value === undefined ? { present: false } : { present: true, value }
      },
      set: async ({ key, value }) => {
        await ctx.storage.set(key, value)
        return null
      },
      scan: async ({ prefix, limit }) => ctx.storage.scan({ prefix, limit }),
      remove: async ({ key }) => {
        await ctx.storage.remove(key)
        return null
      },
      readTerminal: async ({ sessionID, lines }) => ctx.experimental.terminal.read({ sessionID, lines }),
    })
  },
})
