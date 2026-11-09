import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const directory = "__CANCEL_FIXTURE_DIRECTORY__"
const rpc = Rpc.define({
  id: "fixture.m3d.cancel.promise",
  methods: { ping: { input: {}, output: {} } },
  events: {},
})

export default Plugin.define({
  id: "fixture.m3d.cancel.promise",
  async setup(ctx) {
    await ctx.rpc.register(rpc, { ping: async () => ({ ok: true }) })
    await ctx.session.hook("retry", async (event) => {
      await appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "work-entered", sessionID: event.sessionID }) + "\n")
      try {
        while (!await Bun.file(`${directory}/work-release`).exists()) await Bun.sleep(10)
        event.decision = { retry: false }
      } finally {
        await appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "cleanup-entered", sessionID: event.sessionID }) + "\n")
        while (!await Bun.file(`${directory}/cleanup-release`).exists()) await Bun.sleep(10)
        await appendFile(`${directory}/markers.jsonl`, JSON.stringify({ kind: "cleanup-complete", sessionID: event.sessionID }) + "\n")
      }
    }, { providerID: "native" })
  },
})
