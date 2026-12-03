import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

export default Plugin.define({
  id: "fixture.instance.alpha",
  async setup(ctx) {
    const activation = crypto.randomUUID()
    let counter = 0
    await ctx.session.hook("retry", async (event) => {
      await appendFile(`${ctx.location.directory}/instance-retry.jsonl`, JSON.stringify({
        activation,
        count: ++counter,
        key: "alpha",
        location: ctx.location.directory,
        sessionID: event.sessionID,
        attempt: event.attempt,
      }) + "\n")
      event.decision = { retry: true, delay: 0 }
    })
  },
})
