import { TextRenderable } from "@opentui/core"
import { Plugin } from "@opencode/plugin/tui"
import { mkdir, writeFile } from "node:fs/promises"
import path from "node:path"

export default Plugin.define({
  id: "tg-storage",
  async setup(ctx) {
    const root = process.env.TG_STATE
    const boot = process.env.TG_BOOT
    if (!root) throw new Error("TG_STATE is required")
    if (boot !== "A" && boot !== "B" && boot !== "C") throw new Error("TG_BOOT must be A, B, or C")

    const result: Record<string, unknown> = { boot }
    const save = () => writeFile(path.join(root, "results.json"), JSON.stringify(result))
    const [durable, setDurable] = ctx.storage.store("counter", { initial: { count: 0 } })
    const [memory, setMemory] = ctx.storage.memory("counter", { initial: { count: 0 } })
    const storageStart = { durableStart: durable.count, memoryStart: memory.count }
    result.storage = storageStart
    const guards: Record<string, unknown> = {}
    const releaseMarkdown = boot === "A"
      ? ctx.markdown.registerCodeBlockRenderer("ts", () =>
          new TextRenderable(ctx.renderer, { content: "TG original renderer", height: 1 }),
        )
      : undefined
    let currentPhase = "guards.startup"
    let currentKey = "markdown-original"
    if (boot === "A") {
      try {
        ctx.markdown.registerCodeBlockRenderer("   ", () => undefined)
      } catch (error) {
        guards.blankLanguage = error instanceof Error ? error.message : String(error)
      }
      try {
        ctx.markdown.registerCodeBlockRenderer(" TYPESCRIPT metadata", () => undefined)
      } catch (error) {
        guards.duplicateLanguage = error instanceof Error ? error.message : String(error)
      }
    }

    void runStorage().catch((error) => recordFailure(error, "storage", "counter"))
    if (boot === "A") void runGuards().catch((error) => recordFailure(error, currentPhase, currentKey))

    async function runGuards() {
      currentPhase = "markdown.original-frame"
      currentKey = "markdown-original"
      guards.matchingFence = await waitForFile(path.join(root, currentKey))
      releaseMarkdown?.()
      ctx.markdown.registerCodeBlockRenderer("typescript", () =>
        new TextRenderable(ctx.renderer, { content: "TG replacement renderer", height: 1 }),
      )
      currentPhase = "markdown.replacement-frame"
      currentKey = "markdown-replacement"
      guards.releasedRenderer = await waitForFile(path.join(root, currentKey))

      const releaseRoute = ctx.ui.router.register({ name: "tg-route", render: () => <text>TG original route</text> })
      try {
        ctx.ui.router.register({ name: "tg-route", render: () => <text>TG duplicate route</text> })
      } catch (error) {
        guards.duplicateRoute = error instanceof Error ? error.message : String(error)
      }
      ctx.ui.router.navigate({ type: "plugin", name: "tg-route" })
      currentPhase = "route.original-frame"
      currentKey = "route-original"
      guards.originalRoute = await waitForFile(path.join(root, currentKey))
      releaseRoute()
      ctx.ui.router.register({ name: "tg-route", render: () => <text>TG replacement route</text> })
      ctx.ui.router.navigate({ type: "plugin", name: "tg-route" })
      currentPhase = "route.replacement-frame"
      currentKey = "route-replacement"
      guards.replacementRoute = await waitForFile(path.join(root, currentKey))
      ctx.ui.router.navigate({ type: "home" })

      const releaseSlot = ctx.ui.slot({ append: "home.footer", render: () => <text>TG slot</text> })
      currentPhase = "slot.visible-frame"
      currentKey = "slot-visible"
      guards.slotVisible = (await waitForFile(path.join(root, currentKey))) === "true"
      releaseSlot()
      currentPhase = "slot.disposed-frame"
      currentKey = "slot-disposed"
      guards.slotDisposed = (await waitForFile(path.join(root, currentKey))) === "true"
      for (const [name, claim] of [
        ["emptySlotClaim", { render: () => <text>TG invalid empty</text> }],
        ["multipleSlotClaim", { append: "home.footer", prepend: "home.footer", render: () => <text>TG invalid multiple</text> }],
      ] as const) {
        try {
          ctx.ui.slot(claim as never)
        } catch (error) {
          guards[name] = error instanceof Error ? error.message : String(error)
        }
      }
      currentPhase = "slot.invalid-frame"
      currentKey = "slot-invalid-content"
      guards.invalidSlotContent = (await waitForFile(path.join(root, currentKey))) === "true"
      result.guards = guards
      await save()
    }

    async function runStorage() {
      await mkdir(root, { recursive: true })
      if (boot === "A") {
        await setDurable((draft) => { draft.count = 2 })
        setMemory((draft) => { draft.count = 9 })
      }
      if (boot === "B") await setDurable((draft) => { draft.count = 3 })
      result.storage = { ...storageStart, durableEnd: durable.count, memoryEnd: memory.count }
      await save()
    }

    async function recordFailure(error: unknown, stage: string, key: string) {
      await mkdir(root, { recursive: true })
      const message = error instanceof Error ? error.message : String(error)
      await writeFile(path.join(root, "failure.json"), JSON.stringify({ status: "failed", stage, message, key }))
    }
  },
})

async function waitForFile(file: string) {
  for (let attempt = 0; attempt < 3000; attempt++) {
    if (await Bun.file(file).exists()) return await Bun.file(file).text()
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error("Timed out waiting for public frame signal")
}
