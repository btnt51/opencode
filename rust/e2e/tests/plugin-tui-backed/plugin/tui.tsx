import { Plugin } from "@opencode/plugin/tui"

const root = process.env.OPENCODE_TEST_ROOT

export default Plugin.define({
  id: "fixture.tui.backed",
  async setup(ctx) {
    if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
    const save = async (name: string, value: unknown) => Bun.write(`${root}/${name}.json`, JSON.stringify(value))
    const rootID = "ses_ed_root"
    const childID = "ses_ed_child"
    let stage = "session-sync"
    try {
      await ctx.data.session.sync(rootID)
      await ctx.data.session.sync(childID)
      await save("baseline", true)

      stage = "session-family"
      if (!(await waitForSignal("continue-family"))) return
      const family = ctx.data.session.family(rootID)
      await save("family", { root: ctx.data.session.root(childID), family })

      stage = "session-permission"
      if (!(await waitForSignal("continue-permission"))) return
      await ctx.data.session.permission.sync(rootID)
      await save("permission", ctx.data.session.permission.list(rootID))

      stage = "session-pending-sync"
      await ctx.data.session.pending.sync(rootID)
      if (!(await waitForSignal("continue-pending"))) return
      ctx.data.session.pending.invalidate(rootID)
      await ctx.data.session.pending.sync(rootID)
      await save("pending", { sync: true, data: [] })

      stage = "session-form-sync"
      await ctx.data.session.form.sync(rootID)
      if (!(await waitForSignal("continue-form"))) return
      ctx.data.session.form.invalidate(rootID)
      await ctx.data.session.form.sync(rootID)
      await save("form", { sync: true, data: [], list: ctx.data.session.form.list(rootID) })

      stage = "model-variants"
      if (!(await waitForSignal("continue-model"))) return
      const location = ctx.data.location.default()
      await ctx.data.location.agent.sync(location)
      await ctx.data.location.model.sync(location)
      const deadline = Date.now() + 15_000
      while (Date.now() < deadline) {
        const current = ctx.ui.model.current()
        if (current?.providerID === "provider" && current.modelID === "first") break
        await new Promise((resolve) => setTimeout(resolve, 10))
      }
      const active = ctx.ui.model.current()
      if (active?.providerID !== "provider" || active.modelID !== "first") {
        throw new Error(`Expected provider/first; current=${JSON.stringify(active)}; candidates=${ctx.ui.model.variant.list().join(",")}`)
      }
      const variants = ctx.ui.model.variant.list()
      const selected = ctx.ui.model.variant.set("high")
      const current = ctx.ui.model.current()?.variant
      const cleared = ctx.ui.model.variant.set(undefined)
      const rejected = ctx.ui.model.variant.set("missing")
      await save("model", { variants, selected, current, cleared, rejected })
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      await save("setup-error", { stage, message, current: ctx.ui.model.current(), candidates: ctx.ui.model.variant.list() })
      throw new Error(`TUI backed fixture failed during ${stage}`)
    }

    async function waitForSignal(name: string) {
      const file = `${root}/${name}`
      const deadline = Date.now() + 15_000
      while (!(await Bun.file(file).exists()) && !(await Bun.file(`${root}/release-all`).exists())) {
        if (Date.now() >= deadline) throw new Error(`Timed out waiting for ${name} signal`)
        await new Promise((resolve) => setTimeout(resolve, 10))
      }
      return await Bun.file(file).exists()
    }
  },
})
