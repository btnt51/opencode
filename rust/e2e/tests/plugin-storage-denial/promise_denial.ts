import { appendFile, open, unlink } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const database = "/sandbox/markers/m5-storage-denial-session.sqlite"
const marker = "/sandbox/markers/storage-denial.jsonl"
const guard = "guard"
const after = "after"
const value = { owner: "promise", items: [1, true, null] }
const other = { after: "promise" }
type AttemptResult = { mode: "r" | "r+"; opened: boolean; error: { code: string | null } }

function present(input: unknown) {
  return input === undefined ? { present: false } : { present: true, value: input }
}

function errorCode(error: unknown) {
  if (!(error instanceof Error) || !("code" in error)) return null
  return typeof error.code === "string" ? error.code : null
}

async function attempt(mode: "r" | "r+") {
  let result: AttemptResult
  let opened = false
  try {
    const handle = await open(database, mode)
    opened = true
    await handle.close()
    result = { mode, opened: true, error: { code: null } }
  } catch (error) {
    result = { mode, opened, error: { code: errorCode(error) } }
  }
  await appendFile(marker, JSON.stringify({ plugin: "promise", ...result }) + "\n")
  return result
}

async function neighbor() {
  const path = database + ".promise-neighbor-" + process.pid
  const created = await open(path, "wx")
  try {
    await created.close()
    for (const mode of ["r", "r+"] as const) {
      const handle = await open(path, mode)
      await handle.close()
    }
  } finally {
    await unlink(path)
  }
  return { created: true, opened: ["r", "r+"] }
}

export default Plugin.define({
  id: "fixture.storage.denial",
  async setup(ctx) {
    const initial = {
      guard: present(await ctx.storage.get(guard)),
      after: present(await ctx.storage.get(after)),
    }
    await ctx.storage.set(guard, value)
    const initialGuard = present(await ctx.storage.get(guard))
    const attempts = [await attempt("r"), await attempt("r+")]
    const afterAttempts = present(await ctx.storage.get(guard))
    await ctx.storage.set(after, other)
    const final = {
      after: present(await ctx.storage.get(after)),
      guard: present(await ctx.storage.get(guard)),
    }
    const neighborResult = await neighbor()
    await appendFile(marker, JSON.stringify({
      plugin: "promise",
      storage: { initial, initialGuard, afterAttempts, final },
      neighbor: neighborResult,
    }) + "\n")
  },
})
