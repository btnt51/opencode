import { Plugin, Rpc } from "@opencode/plugin"
import { writeFile } from "node:fs/promises"

const definition = Rpc.define({
  id: "fixture.promise",
  methods: { echo: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.promise",
  async setup(ctx) {
    console.log("fixture.promise.setup")
    await ctx.rpc.register(definition, { echo: async (input) => {
      console.log("fixture.promise.rpc")
      return input
    } })
    await writeFile(`${ctx.location.directory}/resource-acquired`, "promise-resource")
    return async () => {
      await new Promise((resolve) => setTimeout(resolve, 50))
      console.log("fixture.promise.cleanup")
      await writeFile(`${ctx.location.directory}/cleanup-marker`, "promise-cleanup")
    }
  },
})
