import { appendFile, open, unlink } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const database = "/sandbox/markers/m5-storage-denial-session.sqlite"
const marker = "/sandbox/markers/storage-denial.jsonl"
const guard = "guard"
const after = "after"
const value = { owner: "effect", items: [1, true, null] }
const other = { after: "effect" }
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
  await appendFile(marker, JSON.stringify({ plugin: "effect", ...result }) + "\n")
  return result
}

async function neighbor() {
  const path = database + ".effect-neighbor-" + process.pid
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
  effect: (ctx) => Effect.gen(function* () {
    const initial = {
      guard: present(yield* ctx.storage.get(guard)),
      after: present(yield* ctx.storage.get(after)),
    }
    yield* ctx.storage.set(guard, value)
    const initialGuard = present(yield* ctx.storage.get(guard))
    const attempts = [
      yield* Effect.promise(() => attempt("r")),
      yield* Effect.promise(() => attempt("r+")),
    ]
    const afterAttempts = present(yield* ctx.storage.get(guard))
    yield* ctx.storage.set(after, other)
    const final = {
      after: present(yield* ctx.storage.get(after)),
      guard: present(yield* ctx.storage.get(guard)),
    }
    const neighborResult = yield* Effect.promise(neighbor)
    yield* Effect.promise(async () => {
      await appendFile(marker, JSON.stringify({
        plugin: "effect",
        storage: { initial, initialGuard, afterAttempts, final },
        neighbor: neighborResult,
      }) + "\n")
    })
  }),
})
