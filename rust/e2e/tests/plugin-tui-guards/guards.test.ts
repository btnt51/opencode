import { expect, test } from "bun:test"
import { unlink, writeFile } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("TUI plugin guards and storage have the documented public behavior", async () => {
  const root = process.env.TG_STATE
  const boot = process.env.TG_BOOT
  if (!root) throw new Error("TG_STATE is required")
  if (boot !== "A" && boot !== "B" && boot !== "C") throw new Error("TG_BOOT must be A, B, or C")
  if (boot === "A") {
    for (const name of [
      "results.json", "failure.json", "markdown-original", "markdown-replacement", "route-original",
      "route-replacement", "slot-visible", "slot-disposed", "slot-invalid-content",
    ]) {
      const file = path.join(root, name)
      if (await Bun.file(file).exists()) await unlink(file)
    }
  }

  const session = {
    id: "ses_tg_guards",
    title: "Plugin guard fixture",
    projectID: "project",
    location: { directory: "/tmp/tg-guards" },
    agent: "build",
    model: { providerID: "fixture", id: "model" },
    cost: 0,
    tokens: { input: 0, output: 0, reasoning: 0, cache: { read: 0, write: 0 } },
    time: { created: 1, updated: 2 },
  }
  await using app = await createAppFixture({
    state: root,
    args: { sessionID: session.id },
    config: {
      animations: false,
      height: 55,
      tabs: { enabled: false },
      plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))],
    },
    fetch: async (url) => {
      if (url.pathname === `/api/session/${session.id}`) return json({ data: session })
      if (url.pathname === `/api/session/${session.id}/message`)
        return json({
          data: [{
            id: "msg_tg_guards",
            type: "assistant",
            agent: session.agent,
            model: session.model,
            time: { created: 2 },
            content: [{ type: "text", text: "```ts\nTG fence\n```" }],
          }],
          cursor: {},
        })
      if (url.pathname === `/api/session/${session.id}/inbox` || url.pathname === `/api/session/${session.id}/permission`)
        return json({ data: [] })
      return undefined
    },
  })
  await app.ready
  const result = await waitForResult(root, app)
  expect(result.boot).toBe(boot)
  expect(result.storage).toEqual({
    durableStart: boot === "A" ? 0 : boot === "B" ? 2 : 3,
    memoryStart: 0,
    durableEnd: boot === "A" ? 2 : boot === "B" ? 3 : 3,
    memoryEnd: boot === "A" ? 9 : 0,
  })

  if (boot === "A") {
    await waitForFrame(app, root, (frame) => frame.includes("TG original renderer"), "original markdown renderer")
    await writeFile(path.join(root, "markdown-original"), "TG original renderer")
    await waitForFrame(app, root, (frame) => frame.includes("TG replacement renderer"), "replacement markdown renderer")
    await writeFile(path.join(root, "markdown-replacement"), "TG replacement renderer")
    await waitForFrame(app, root, (frame) => frame.includes("TG original route"), "original plugin route")
    await writeFile(path.join(root, "route-original"), "TG original route")
    await waitForFrame(app, root, (frame) => frame.includes("TG replacement route"), "replacement plugin route")
    await writeFile(path.join(root, "route-replacement"), "TG replacement route")
    await waitForFrame(app, root, (frame) => frame.includes("TG slot"), "slot visibility")
    await writeFile(path.join(root, "slot-visible"), "true")
    await waitForFrame(app, root, (frame) => !frame.includes("TG slot"), "slot disposal")
    await writeFile(path.join(root, "slot-disposed"), "true")
    await waitForFrame(app, root, (frame) => !frame.includes("TG invalid empty") && !frame.includes("TG invalid multiple"), "invalid slot content")
    await writeFile(path.join(root, "slot-invalid-content"), "false")
  }
  if (boot === "A") {
    const guarded = await waitForResult(root, app, true)
    expect(guarded.guards).toEqual({
      blankLanguage: "Markdown code-block language is required",
      duplicateLanguage: "Markdown code-block renderer already registered: typescript",
      matchingFence: "TG original renderer",
      releasedRenderer: "TG replacement renderer",
      duplicateRoute: "Route already registered: tg-route",
      originalRoute: "TG original route",
      replacementRoute: "TG replacement route",
      slotVisible: true,
      slotDisposed: true,
      emptySlotClaim: "Slot claim requires exactly one placement key",
      multipleSlotClaim: "Slot claim requires exactly one placement key",
      invalidSlotContent: false,
    })
  }
}, 90_000)

async function waitForResult(root: string, app: Awaited<ReturnType<typeof createAppFixture>>, requireGuards = false) {
  const resultPath = path.join(root, "results.json")
  const deadline = Date.now() + 30_000
  while (Date.now() < deadline) {
    const failurePath = path.join(root, "failure.json")
    if (await Bun.file(failurePath).exists()) {
      const failure = await Bun.file(failurePath).json()
      const latestFrame = app.captureCharFrame()
      await writeFile(failurePath, JSON.stringify({ ...failure, status: "failed", latestFrame }))
      throw new Error(`TUI fixture operation failed at ${failure.stage} (${failure.key}): ${failure.message}\n${latestFrame}`)
    }
    if (await Bun.file(resultPath).exists()) {
      const result = await Bun.file(resultPath).json()
      if (result.boot === process.env.TG_BOOT && (!requireGuards || result.guards)) return result
    }
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error("Timed out waiting for TUI guard results")
}

async function waitForFrame(app: Awaited<ReturnType<typeof createAppFixture>>, root: string, predicate: (frame: string) => boolean, label: string) {
  const deadline = Date.now() + 30_000
  while (Date.now() < deadline) {
    const failurePath = path.join(root, "failure.json")
    if (await Bun.file(failurePath).exists()) {
      const failure = await Bun.file(failurePath).json()
      const latestFrame = app.captureCharFrame()
      await writeFile(failurePath, JSON.stringify({ ...failure, status: "failed", latestFrame }))
      throw new Error(`TUI fixture operation failed at ${failure.stage} (${failure.key}): ${failure.message}\n${latestFrame}`)
    }
    try {
      await app.waitForFrame(predicate, { maxPasses: 10 })
      return app.captureCharFrame()
    } catch {
    }
  }
  const latestFrame = app.captureCharFrame()
  await writeFile(path.join(root, "failure.json"), JSON.stringify({ status: "failed", stage: label, message: "Timed out waiting for public frame", key: label, latestFrame }))
  throw new Error(`Timed out waiting for public frame: ${label}\n${latestFrame}`)
}

function json(value: unknown) {
  return new Response(JSON.stringify(value), { headers: { "content-type": "application/json" } })
}
