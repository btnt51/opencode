import { expect, test } from "bun:test"
import { writeFile } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("loaded TUI plugin dispatches controls and delivers events", async () => {
  const testRoot = process.env.OPENCODE_TEST_ROOT
  if (!testRoot) throw new Error("OPENCODE_TEST_ROOT is required")

  await using app = await createAppFixture({
    config: {
      animations: false,
      tabs: { enabled: false },
      plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))],
    },
    fetch: async () => undefined,
  })
  await app.ready

  const waitForFrame = async (text: string) => {
    for (let attempt = 0; attempt < 50; attempt++) {
      await throwIfFailed(testRoot)
      try {
        await app.waitForFrame((frame) => frame.includes(text), { maxPasses: 10 })
        return
      } catch {
        await throwIfFailed(testRoot)
      }
    }
    throw new Error(`Timed out waiting for visible UI text: ${text}`)
  }

  await waitForFrame("fixture.controls")
  await waitForFrame("TD2 toast")
  await waitForFile(path.join(testRoot, "ready"))
  await writeFile(path.join(testRoot, "show-custom"), "show")
  await waitForFrame("TD2 custom")
  await writeFile(path.join(testRoot, "clear-custom"), "clear")
  await waitForFrame("TD2 alert")
  await app.mockInput.pressEnter()
  await waitForFrame("TD2 confirm")
  await app.mockInput.pressEnter()
  await waitForFrame("TD2 prompt")
  await app.mockInput.pressEnter()
  await waitForFrame("TD2 select")
  await app.mockInput.pressEnter()

  await waitForFile(path.join(testRoot, "events-ready"))
  app.events.emit({ id: "evt_td2", type: "server.connected", data: {} })
  const result = await waitForResult(testRoot)

  expect(result.commandId).toBe("td2.run")
  expect(result.commands.some((command) => command.id === "td2.run" && command.title === "TD2 run")).toBe(true)
  expect(result.shortcuts.some((shortcut) => shortcut.toLowerCase() === "f9")).toBe(true)
  expect(result.pendingBeforeDispatch).toEqual([])
  expect(Array.isArray(result.active)).toBe(true)
  expect(result.dispatchPayload).toBe("payload")
  expect(result.modeAfterPush).toBe("td2")
  expect(result.modeAfterCleanup).toBe(result.modeBeforePush)
  expect(result.toastVisible).toBe(true)
  expect(result.customDialogSet).toBe(true)
  expect(result.customDialogCleared).toBe(true)
  expect(result.customDialogClosed).toBe(true)
  expect(result.alertResult).toBeUndefined()
  expect(result.confirmResult).toBe(true)
  expect(result.promptResult).toBe("draft")
  expect(result.selectResult).toBe("a")
  expect(result.tabsEnabled).toBe(false)
  expect(result.tabsOpenMissing).toBe(false)
  expect(result.tabsFocusMissing).toBe(false)
  expect(result.tabsMoveMissing).toBe(false)
  expect(result.tabsCloseMissing).toBe(false)
  expect(result.homePanel).toBeUndefined()
  expect(result.panelOpenMissing).toBe(false)
  expect(result.panelClose).toBeUndefined()
  expect(result.path).toBe("literal")
  expect(result.dataOnEvent).toEqual({ id: "evt_td2", type: "server.connected", data: {} })
  expect(result.dataListenDetails).toEqual({ id: "evt_td2", type: "server.connected", data: {} })
  expect(result.clientEvent).toEqual({ id: "evt_td2", type: "server.connected", data: {} })
}, 90_000)

async function waitForFile(file: string) {
  for (let attempt = 0; attempt < 500; attempt++) {
    await throwIfFailed(path.dirname(file))
    if (await Bun.file(file).exists()) return
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error(`Timed out waiting for test handshake: ${path.basename(file)}`)
}

async function waitForResult(testRoot: string) {
  const resultPath = path.join(testRoot, "results.json")
  for (let attempt = 0; attempt < 500; attempt++) {
    if (await Bun.file(path.join(testRoot, "failure.json")).exists()) {
      const failure = await Bun.file(path.join(testRoot, "failure.json")).json()
      throw new Error(`TUI fixture operation failed: ${failure.message}`)
    }
    if (await Bun.file(resultPath).exists()) {
      const result = await Bun.file(resultPath).json()
      if (result.clientEvent) return result
    }
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error("Timed out waiting for TUI event delivery")
}

async function throwIfFailed(testRoot: string) {
  const failurePath = path.join(testRoot, "failure.json")
  if (!await Bun.file(failurePath).exists()) return
  const failure = await Bun.file(failurePath).json()
  throw new Error(`TUI fixture operation failed: ${failure.message}`)
}
