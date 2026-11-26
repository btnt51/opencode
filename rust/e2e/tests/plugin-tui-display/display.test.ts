import { expect, test } from "bun:test"
import { rm, writeFile } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("loaded plugin exposes empty tab and model state plus scoped attention and Markdown registration", async () => {
  const root = process.env.OPENCODE_TEST_ROOT
  if (!root) throw new Error("OPENCODE_TEST_ROOT is required")
  await Promise.all(["results.json", "failure.json", "exercise"].map((name) => rm(path.join(root, name), { force: true })))

  await using app = await createAppFixture({
    config: {
      animations: false,
      tabs: { enabled: false },
      attention: false,
      plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))],
    },
    fetch: async (url: URL) => {
      if (url.pathname !== "/api/model") return undefined
      const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
      return Response.json({
        location: { directory, project: { id: "proj_fixture", directory, canonical: directory } },
        data: [],
      })
    },
  })
  await app.ready
  const resultPath = path.join(root, "results.json")
  const initial = await waitForResult(root, async () => Bun.file(resultPath).json())
  await waitForFile(root, "ready")
  await app.waitForFrame((frame) => frame.includes("fixture.display ready"), { maxPasses: 500 })
  const registered = await Bun.file(resultPath).json()

  expect(initial.tabs).toEqual([])
  expect(initial.model).toBeUndefined()
  expect(initial.attention).toEqual({
    ok: false,
    notification: false,
    sound: false,
    skipped: "attention_disabled",
  })

  await writeFile(path.join(root, "exercise"), "exercise")
  const complete = await waitForResult(root, async () => {
    const result = await Bun.file(resultPath).json()
    return result.markdownComplete ? result : undefined
  })
  expect(registered.markdownCleanupReturned).toBe(true)
  expect(complete.markdownReregistered).toBe(true)
}, 90_000)

async function waitForResult<T>(root: string, read: () => Promise<T | undefined>) {
  const resultPath = path.join(root, "results.json")
  const failurePath = path.join(root, "failure.json")
  const deadline = Date.now() + 90_000
  while (Date.now() < deadline) {
    if (await Bun.file(failurePath).exists()) {
      const failure = await Bun.file(failurePath).json()
      throw new Error(`Plugin fixture failed during ${failure.stage}: ${failure.message}`)
    }
    if (await Bun.file(resultPath).exists()) {
      const result = await read()
      if (result !== undefined) return result
    }
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error(`Timed out waiting for ${path.basename(resultPath)}`)
}

async function waitForFile(root: string, name: string) {
  const file = path.join(root, name)
  const failurePath = path.join(root, "failure.json")
  const deadline = Date.now() + 90_000
  while (Date.now() < deadline) {
    if (await Bun.file(failurePath).exists()) {
      const failure = await Bun.file(failurePath).json()
      throw new Error(`Plugin fixture failed during ${failure.stage}: ${failure.message}`)
    }
    if (await Bun.file(file).exists()) return
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error(`Timed out waiting for ${name}`)
}
