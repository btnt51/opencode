import { Plugin } from "@opencode/plugin/tui"
import { mkdir, writeFile } from "node:fs/promises"
import path from "node:path"

export default Plugin.define({
  id: "fixture.display",
  async setup(ctx) {
    const root = process.env.OPENCODE_TEST_ROOT
    if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
    await mkdir(root, { recursive: true })

    const result: Record<string, unknown> = {
      tabs: ctx.ui.tabs.list(),
      model: ctx.ui.model.current(),
    }
    let stage = "attention"
    try {
      result.attention = await ctx.attention.notify({
        title: "Fixture",
        message: "Ready",
        notification: { when: "always" },
        sound: false,
      })
      await writeFile(path.join(root, "results.json"), JSON.stringify(result))

      stage = "markdown-registration"
      const dispose = ctx.markdown.registerCodeBlockRenderer("javascript", () => undefined)
      result.markdownCleanupReturned = typeof dispose === "function"
      if (typeof dispose !== "function") throw new Error("Expected a Markdown registration cleanup")

      await writeFile(path.join(root, "results.json"), JSON.stringify(result))
      ctx.ui.slot({ append: "home.footer", render: () => <text>fixture.display ready</text> })
      await writeFile(path.join(root, "ready"), "ready")
      void exerciseMarkdownRegistration(dispose)
    } catch (error) {
      await saveFailure(stage, error)
      throw new Error(`Display fixture failed during ${stage}`)
    }

    async function exerciseMarkdownRegistration(dispose: () => void) {
      let currentStage = "await-exercise-signal"
      try {
        const signal = path.join(root, "exercise")
        const deadline = Date.now() + 90_000
        while (!(await Bun.file(signal).exists())) {
          if (Date.now() >= deadline) throw new Error("Timed out waiting for the exercise signal")
          await new Promise((resolve) => setTimeout(resolve, 10))
        }

        currentStage = "markdown-cleanup"
        dispose()

        currentStage = "markdown-reregistration"
        const unregisterAgain = ctx.markdown.registerCodeBlockRenderer("javascript", () => undefined)
        if (typeof unregisterAgain !== "function") throw new Error("Expected Markdown registration after cleanup")
        unregisterAgain()
        await writeFile(path.join(root, "results.json"), JSON.stringify({ markdownReregistered: true, markdownComplete: true }))
      } catch (error) {
        await saveFailure(currentStage, error)
      }
    }

    async function saveFailure(currentStage: string, error: unknown) {
      await writeFile(path.join(root, "failure.json"), JSON.stringify({
        stage: currentStage,
        message: error instanceof Error ? error.message : String(error),
      }))
    }
  },
})
