import { Plugin } from "@opencode/plugin/tui"

const root = process.env.OPENCODE_TEST_ROOT

export default Plugin.define({
  id: "fixture.data.remaining",
  async setup(ctx) {
    if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
    const save = async (name: string, value: unknown) => Bun.write(`${root}/${name}.json`, JSON.stringify(value))
    const location = ctx.data.location.default()
    const sessionID = "ses_fixture"
    const projectID = "proj_fixture"
    let stage = "location-sync"

    try {
      await ctx.data.location.sync(location)
      await ctx.data.location.sync(location)
      stage = "session-sync"
      await ctx.data.session.sync(sessionID)
      await ctx.data.session.sync(sessionID)
      await ctx.data.session.message.sync(sessionID)
      await ctx.data.session.message.sync(sessionID)
      await ctx.data.session.permission.sync(sessionID)
      await ctx.data.session.permission.sync(sessionID)
      await ctx.data.shell.sync(location)
      await ctx.data.shell.sync(location)
      stage = "project-permission-sync"
      await ctx.data.project.permission.sync(projectID)
      await save("permission-a", ctx.data.project.permission.list(projectID))
      const sessionA = ctx.data.session.get(sessionID)
      await save("session-a", { id: sessionA?.id, title: sessionA?.title })
      await save("sessions-a", ctx.data.session.list().map((item) => ({ id: item.id, title: item.title })))
      await save("baseline", true)

      stage = "project-permission-invalidate-sync"
      if (!(await waitForSignal("project-permission"))) return
      ctx.data.project.permission.invalidate(projectID)
      await ctx.data.project.permission.sync(projectID)
      await save("permission-b", ctx.data.project.permission.list(projectID))
      await save("project-permission", true)

      stage = "location-invalidate-sync"
      if (!(await waitForSignal("location"))) return
      ctx.data.location.invalidate(location)
      await ctx.data.location.sync(location)
      await save("location", true)

      stage = "session-invalidate-sync"
      if (!(await waitForSignal("session"))) return
      ctx.data.session.invalidate(sessionID)
      await ctx.data.session.sync(sessionID)
      const sessionB = ctx.data.session.get(sessionID)
      await save("session-b", { id: sessionB?.id, title: sessionB?.title })
      await save("sessions-b", ctx.data.session.list().map((item) => ({ id: item.id, title: item.title })))
      await save("session", true)

      stage = "message-invalidate-sync"
      if (!(await waitForSignal("message"))) return
      ctx.data.session.message.invalidate(sessionID)
      await ctx.data.session.message.sync(sessionID)
      await save("message", true)

      stage = "session-permission-invalidate-sync"
      if (!(await waitForSignal("session-permission"))) return
      ctx.data.session.permission.invalidate(sessionID)
      await ctx.data.session.permission.sync(sessionID)
      await save("session-permission", true)

      stage = "shell-invalidate-sync"
      if (!(await waitForSignal("shell"))) return
      ctx.data.shell.invalidate(location)
      await ctx.data.shell.sync(location)
      await save("shell", true)

      stage = "form-calls"
      if (!(await waitForSignal("forms"))) return
      const cancelResult = await ctx.data.session.form.cancel({ sessionID, formID: "form_cancel", message: "Skip" })
      const replyResult = await ctx.data.session.form.reply({ sessionID, formID: "form_reply", answer: { choice: "yes" } })
      await save("form-calls-complete", { cancelVoid: cancelResult === undefined, replyVoid: replyResult === undefined })
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      await save("setup-error", { stage, message })
      throw new Error(`TUI data fixture failed during ${stage}`)
    }

    async function waitForSignal(name: string) {
      const file = `${root}/continue-${name}`
      const deadline = Date.now() + 15_000
      while (!(await Bun.file(file).exists()) && !(await Bun.file(`${root}/release-all`).exists())) {
        if (Date.now() >= deadline) throw new Error(`Timed out waiting for ${name} signal`)
        await new Promise((resolve) => setTimeout(resolve, 10))
      }
      return await Bun.file(file).exists()
    }
  },
})
