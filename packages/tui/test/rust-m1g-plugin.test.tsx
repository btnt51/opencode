import { existsSync, readFileSync } from "node:fs"
import path from "node:path"
import { InputRenderable } from "@opentui/core"
import { describe, expect, test } from "bun:test"
import { createAppFixture } from "./fixture/app"
import { tmpdir } from "./fixture/fixture"

const plugin = path.resolve(import.meta.dir, "fixture/m1g/valid")

describe("M1G retained TUI plugin", () => {
  for (const width of [44, 100]) {
    test(`renders and invokes the plugin at width ${width}`, async () => {
      await using temporary = await tmpdir()
      const marker = path.join(temporary.path, "disposed.txt")
      const app = await createAppFixture({
        width,
        state: temporary.path,
        config: {
          animations: false,
          plugins: [{ package: plugin, options: { marker } }],
        },
      })

      try {
        await app.ready
        const deadline = Date.now() + 30_000
        let settled = false
        while (Date.now() < deadline) {
          await app.renderOnce()
          const frame = app.captureCharFrame()
          const normalized = frame.toLowerCase().replace(/\s+/g, " ")
          if (
            !normalized.includes("loading plugins") &&
            !normalized.includes("finishing startup") &&
            frame.includes("M1 probe 0")
          ) {
            settled = true
            break
          }
          await new Promise((resolve) => setTimeout(resolve, 50))
        }
        expect(settled).toBe(true)
        expect(app.captureCharFrame()).toContain("M1 probe 0")

        await app.mockInput.pressKey("F6")
        await app.waitForFrame((frame) => frame.includes("M1 probe 1"))
        expect(app.captureCharFrame()).toContain("M1 probe 1")

        await app.mockInput.pressKey("p", { ctrl: true })
        const paletteDeadline = Date.now() + 30_000
        let paletteReady = false
        while (Date.now() < paletteDeadline) {
          await app.renderOnce()
          const frame = app.captureCharFrame()
          if (frame.includes("Commands") && app.renderer.currentFocusedRenderable instanceof InputRenderable) {
            paletteReady = true
            break
          }
          await new Promise((resolve) => setTimeout(resolve, 50))
        }
        expect(paletteReady).toBe(true)
        expect(app.captureCharFrame()).toContain("Commands")
        await app.mockInput.typeText("M1 probe")
        const focused = app.renderer.currentFocusedRenderable
        expect(focused).toBeInstanceOf(InputRenderable)
        if (!(focused instanceof InputRenderable)) throw new Error("Commands search input did not retain focus")
        expect(focused.value).toBe("M1 probe")
        await app.waitForFrame((frame) =>
          frame.split("\n").some((line) => {
            const normalized = line.toLowerCase()
            return normalized.includes("m1 probe") && normalized.includes("f6")
          }),
        )
        await app.mockInput.pressEnter()
        await app.waitForFrame((frame) => frame.includes("M1 probe 2"))
        expect(app.captureCharFrame()).toContain("M1 probe 2")
        expect(app.captureCharFrame()).not.toContain("Commands")

        expect(existsSync(marker)).toBe(false)
      } finally {
        await app[Symbol.asyncDispose]()
      }
      expect(readFileSync(marker, "utf8")).toBe("disposed\n")
    })
  }
})
