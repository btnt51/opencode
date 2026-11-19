import { createHash } from "node:crypto"
import { appendFile, mkdir, readFile, writeFile } from "node:fs/promises"
import path from "node:path"
import { ServerProcess } from "@opencode/server/process"
import { Effect } from "effect"
import { HttpServer } from "effect/unstable/http"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
const fixtureSource = process.argv[2]
if (!root || !password || !fixtureSource) throw new Error("Owned root, synthetic password and fixture are required")

const fixtureHash = "63ea8fff287df21a4ec870f8d99bd2a885b9dac7905c69b70886f8ece7f69ac7"
const source = await readFile(fixtureSource)
if (createHash("sha256").update(source).digest("hex") !== fixtureHash) throw new Error("Fixture digest mismatch")
const pluginDirectory = path.join(root, "plugin")
await mkdir(pluginDirectory)
await writeFile(path.join(pluginDirectory, "index.ts"), source, { flag: "wx" })

const profile = "server-process-bun-persist"
const scopePath = path.join(root, "host-scope.jsonl")
const mark = (event: string) =>
  appendFile(scopePath, JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n")

await Effect.runPromise(
  Effect.scoped(
    Effect.gen(function* () {
      const server = yield* ServerProcess.start({
        hostname: "127.0.0.1",
        port: 0,
        password,
        app: { version: "2.0.16" },
        database: { path: path.join(root, "data", "opencode.db") },
        events: { persist: true },
        config: {
          directory: path.join(root, "config"),
          project: false,
          content: JSON.stringify({ plugins: [pluginDirectory] }),
        },
        models: { fetch: false },
        fs: { filewatcher: false, fff: false },
      })
      process.stdout.write(
        JSON.stringify({ url: HttpServer.formatAddress(server.address), profile, pid: process.pid, version: "2.0.16" }) +
          "\n",
      )
      yield* Effect.promise(async () => {
        for await (const _chunk of process.stdin) {
          // The test supervisor closes stdin to dispose the scope.
        }
        await mark("before-app-disposal")
      })
    }),
  ),
)
await mark("after-app-disposal")
