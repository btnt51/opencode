import { Plugin, Rpc } from "@opencode/plugin"
import { appendFile } from "node:fs/promises"

const revision = "B"
const method = { input: {}, output: {} }
const contract = Rpc.define({
  id: "fixture.reload",
  methods: { version: method, onlyB: method },
  events: {},
})

export default Plugin.define({
  id: "fixture.reload",
  async setup(ctx) {
    const record = (event) => appendFile(ctx.location.directory + "/reload.jsonl", JSON.stringify({ event, revision }) + "\n")
    await ctx.rpc.register(contract, {
      version: async (input) => ({ revision, input }),
      onlyB: async (input) => ({ method: "onlyB", input }),
    })
    await record("setup")
    return () => record("cleanup")
  },
})
