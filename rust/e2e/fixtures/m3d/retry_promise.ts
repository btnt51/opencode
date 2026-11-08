import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const directory = "__M3D_TEMP_DIRECTORY__"

export default Plugin.define({
  id: "fixture.retry.promise",
  async setup(ctx) {
    const control = { closing: false }
    const registration = await ctx.session.hook("retry", async (event) => {
      await appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "entered", location: ctx.location.directory, event,
      }) + "\n")
      while (!control.closing && await Bun.file(`${directory}/hold`).exists()
        && !await Bun.file(`${directory}/release`).exists()) {
        await Bun.sleep(10)
      }
      if (control.closing) return
      event.decision = { retry: true, delay: Number.NaN }
      await appendFile(`${directory}/events.jsonl`, JSON.stringify({
        kind: "mutated", sessionID: event.sessionID, attempt: event.attempt,
      }) + "\n")
    }, { providerID: "native" })
    return async () => {
      control.closing = true
      await registration.dispose()
      await appendFile(`${directory}/events.jsonl`, JSON.stringify({ kind: "cleanup" }) + "\n")
    }
  },
})
