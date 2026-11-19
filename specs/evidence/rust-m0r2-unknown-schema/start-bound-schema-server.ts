import { appendFile } from "node:fs/promises"
import path from "node:path"
import { ServerProcess } from "@opencode/server/process"
import { Effect } from "effect"
import { HttpServer } from "effect/unstable/http"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
const port = Number(process.argv[2])
if (!root || !password || !Number.isInteger(port) || port < 1024 || port > 65535) {
  throw new Error("Owned root, synthetic password and bounded port are required")
}

const profile = "server-process-bun-persist"
const scopePath = path.join(root, "host-scope.jsonl")
const mark = (event: string) =>
  appendFile(scopePath, JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n")

await Effect.runPromise(
  Effect.scoped(
    Effect.gen(function* () {
      const server = yield* ServerProcess.start({
        hostname: "127.0.0.1",
        port,
        password,
        app: { version: "2.0.16" },
        database: { path: path.join(root, "data", "opencode.db") },
        events: { persist: true },
        config: { directory: path.join(root, "config"), project: false, content: "{}" },
        models: { fetch: false },
        fs: { filewatcher: false, fff: false },
      })
      process.stdout.write(
        JSON.stringify({ url: HttpServer.formatAddress(server.address), profile, pid: process.pid, version: "2.0.16" }) +
          "\n",
      )
      yield* Effect.promise(async () => {
        for await (const _chunk of process.stdin) {
          // The supervisor uses EOF to request scope teardown.
        }
        await mark("before-app-disposal")
      })
    }),
  ),
)
await mark("after-app-disposal")
