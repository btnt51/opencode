import { writeFile } from "node:fs/promises"
import path from "node:path"
import { Plugin, Rpc } from "@opencode/plugin"

const fixture = Rpc.define({
  id: "fixture.rpc.disconnect",
  methods: { hold: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.rpc.disconnect",
  async setup(ctx) {
    const workspace = ctx.location.directory
    await ctx.rpc.register(fixture, {
      hold: async (input, caller) =>
        new Promise((resolve, reject) => {
          let settled = false
          const stop = () => {
            clearTimeout(timer)
            caller.signal.removeEventListener("abort", abort)
          }
          const finish = (outcome: "aborted" | "completed") => {
            if (settled) return
            settled = true
            stop()
            writeFile(
              path.join(workspace, "disconnect-terminal.json"),
              JSON.stringify({ outcome, signalAborted: caller.signal.aborted, input }),
              { flag: "wx" },
            ).then(() => resolve(input), reject)
          }
          const abort = () => finish("aborted")
          const timer = setTimeout(() => finish("completed"), 20_000)
          caller.signal.addEventListener("abort", abort, { once: true })
          if (caller.signal.aborted) {
            abort()
            return
          }
          writeFile(
            path.join(workspace, "disconnect-started.json"),
            JSON.stringify({ input, signalAborted: false }),
            { flag: "wx" },
          ).catch((error) => {
            if (settled) return
            settled = true
            stop()
            reject(error)
          })
        }),
    })
    return async () => {
      await writeFile(path.join(workspace, "disconnect-cleanup-marker"), "done", { flag: "wx" })
    }
  },
})
