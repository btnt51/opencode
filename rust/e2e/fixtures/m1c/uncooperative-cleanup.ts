import { writeFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.m1c.uncooperative.cleanup",
  methods: { pause: { input: {}, output: {} } },
  events: {},
})
export default Plugin.define({
  id: "fixture.m1c.uncooperative.cleanup",
  async setup(ctx) {
    await ctx.rpc.register(fixture, {
      pause: async (_, { signal }) => {
        await writeFile(`${ctx.location.directory}/rpc-started`, "started")
        return new Promise((resolve) => {
          signal.addEventListener("abort", () => resolve({ done: false }), { once: true })
        })
      },
    })
    return async () => {
      await writeFile(`${ctx.location.directory}/cleanup-started`, "started")
      return new Promise<void>(() => {})
    }
  },
})
