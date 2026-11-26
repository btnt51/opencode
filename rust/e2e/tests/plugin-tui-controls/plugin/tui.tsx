import { Plugin } from "@opencode/plugin/tui"
import { mkdir, writeFile } from "node:fs/promises"
import path from "node:path"

export default Plugin.define({
  id: "fixture.controls",
  async setup(ctx) {
    const root = process.env.OPENCODE_TEST_ROOT
    if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
    await mkdir(root, { recursive: true })

    const result: Record<string, unknown> = {}
    const save = () => writeFile(path.join(root, "results.json"), JSON.stringify(result))
    const work = async () => {
      ctx.ui.slot({ append: "home.footer", render: () => <text>fixture.controls</text> })
      ctx.ui.toast.show({ message: "TD2 toast", variant: "info" })
      result.toastVisible = true

      result.pendingBeforeDispatch = ctx.keymap.pending()
      result.active = ctx.keymap.active()
      ctx.keymap.layer(() => ({
        mode: "global",
        commands: [
          {
            id: "td2.run",
            title: "TD2 run",
            bind: "f9",
            run(input) {
              result.commandId = "td2.run"
              result.dispatchPayload = input
            },
          },
        ],
      }))
      result.commands = ctx.keymap.commands()
      result.shortcuts = ctx.keymap.shortcuts("td2.run")
      const previousMode = ctx.keymap.mode.current()
      result.modeBeforePush = previousMode
      await ctx.keymap.dispatch("td2.run", "payload")
      const modeCleanup = ctx.keymap.mode.push("td2")
      result.modeAfterPush = ctx.keymap.mode.current()
      modeCleanup()
      result.modeAfterCleanup = ctx.keymap.mode.current()

      await writeFile(path.join(root, "ready"), "ready")
      await waitForFile(path.join(root, "show-custom"))
      ctx.ui.dialog.show(
        () => <text>TD2 custom</text>,
        () => {
          result.customDialogClosed = true
        },
      )
      ctx.ui.dialog.set({ size: "large", centered: true })
      result.customDialogSet = true
      await waitForFile(path.join(root, "clear-custom"))
      ctx.ui.dialog.clear()
      result.customDialogCleared = true

      result.alertResult = await ctx.ui.dialog.alert({ title: "TD2 alert", message: "TD2 alert" })
      result.confirmResult = await ctx.ui.dialog.confirm({ title: "TD2 confirm", message: "TD2 confirm" })
      result.promptResult = await ctx.ui.dialog.prompt({ title: "TD2 prompt", value: "draft" })
      result.selectResult = await ctx.ui.dialog.select({
        title: "TD2 select",
        options: [{ title: "Alpha", value: "a" }],
        current: "a",
      })

      result.tabsEnabled = ctx.ui.tabs.enabled()
      result.tabsOpenMissing = await ctx.ui.tabs.open("missing")
      result.tabsFocusMissing = await ctx.ui.tabs.focus("missing")
      result.tabsMoveMissing = await ctx.ui.tabs.move("missing", 0)
      result.tabsCloseMissing = await ctx.ui.tabs.close("missing")
      result.homePanel = ctx.ui.panel.current()
      result.panelOpenMissing = await ctx.ui.panel.open("missing")
      result.panelClose = await ctx.ui.panel.close()
      result.path = ctx.ui.format.path("literal")

      const target = { id: "evt_td2", type: "server.connected", data: {} }
      const dataOn = new Promise<void>((resolve) => {
        const unsubscribe = ctx.data.on("server.connected", (event) => {
          if (event.id !== target.id) return
          result.dataOnEvent = event
          unsubscribe()
          resolve()
        })
      })
      const dataListen = new Promise<void>((resolve) => {
        const unsubscribe = ctx.data.listen(({ details }) => {
          if (details.id !== target.id) return
          result.dataListenDetails = details
          unsubscribe()
          resolve()
        })
      })
      const iterator = ctx.client.event.subscribe()[Symbol.asyncIterator]()
      const clientEvent = (async () => {
        while (true) {
          const { value, done } = await iterator.next()
          if (done) return
          if (value.id !== target.id) continue
          result.clientEvent = value
          return
        }
      })()
      await writeFile(path.join(root, "events-ready"), "ready")
      await Promise.all([dataOn, dataListen, clientEvent])
      await iterator.return?.()
      await save()
    }

    void work().catch(async (error) => {
      await writeFile(path.join(root, "failure.json"), JSON.stringify({ message: error instanceof Error ? error.message : "TUI fixture failed" }))
    })
  },
})

async function waitForFile(file: string) {
  for (let attempt = 0; attempt < 500; attempt++) {
    if (await Bun.file(file).exists()) return
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error("Timed out waiting for custom dialog clear signal")
}
