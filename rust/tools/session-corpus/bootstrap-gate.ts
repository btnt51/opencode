import { mkdir, appendFile, writeFile } from "node:fs/promises"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import { launch } from "./transport"

const [bun, root, directory] = Bun.argv.slice(2)
await mkdir(directory, { recursive: true })
const events = join(directory, "parent.jsonl")
const mark = (event: string) => { void appendFile(events, JSON.stringify({ event, at: performance.now() }) + "\n") }
const worker = launch([bun, "--no-env-file", fileURLToPath(new URL("worker.ts", import.meta.url))], directory, {
  PATH: "/usr/bin:/bin",
  HOME: directory,
  OPENCODE_TEST_HOME: directory,
  XDG_CONFIG_HOME: join(directory, "config"),
  XDG_DATA_HOME: join(directory, "data"),
  XDG_CACHE_HOME: join(directory, "cache"),
  XDG_STATE_HOME: join(directory, "state"),
  M0E_BASELINE_ROOT: root,
  M0E_EVIDENCE: join(directory, "imports.json"),
  M0E_DIAGNOSTIC: join(directory, "child.jsonl"),
}, mark)
try {
  const ready = await worker.next()
  mark("ready.received")
  await Bun.sleep(250)
  const reply = await worker.send({ id: "delayed-close", op: "close" })
  worker.child.stdin.end()
  const exit = await worker.closed
  await writeFile(join(directory, "result.json"), JSON.stringify({ ready, reply, exit }) + "\n")
  if (exit !== 0) process.exitCode = 1
} catch (error) {
  await writeFile(join(directory, "exception.json"), JSON.stringify(error instanceof Error ? { name: error.name, message: error.message, stack: error.stack } : { error: String(error) }, null, 2) + "\n")
  process.exitCode = 1
} finally {
  await worker.dispose()
  await writeFile(join(directory, "stderr.txt"), worker.stderr())
}
