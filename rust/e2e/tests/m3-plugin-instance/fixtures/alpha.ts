import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

export default Plugin.define({
  id: "fixture.instance.alpha",
  async setup(ctx) {
    const activation = crypto.randomUUID()
    const lifecycle = `${ctx.location.directory}/instance-lifecycle.jsonl`
    await appendFile(lifecycle, JSON.stringify({
      kind: "setup",
      activation,
      profile: "promise",
      key: "alpha",
      location: ctx.location.directory,
    }) + "\n")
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
    return async () => {
      await appendFile(lifecycle, JSON.stringify({
        kind: "release",
        activation,
        profile: "promise",
        key: "alpha",
        location: ctx.location.directory,
      }) + "\n")
    }
  },
})
