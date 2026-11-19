import { appendFile } from "node:fs/promises"
import path from "node:path"
import { createInterface } from "node:readline"
import { ServerProcess } from "@opencode/server/process"
import { Effect } from "effect"
import { HttpServer } from "effect/unstable/http"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
if (!root || !password) throw new Error("Owned root and synthetic password are required")

const profile = "server-process-bun-persist"
const output = (record: object) => process.stdout.write(JSON.stringify(record) + "\n")
const mark = (event: string) =>
  appendFile(
    path.join(root, "host-scope.jsonl"),
    JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n",
  )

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
        config: { directory: path.join(root, "config"), project: false, content: "{}" },
        models: { fetch: false },
        fs: { filewatcher: false, fff: false },
      })
      output({ url: HttpServer.formatAddress(server.address), profile, pid: process.pid, version: "2.0.16" })

      yield* Effect.promise(async () => {
        const input = createInterface({ input: process.stdin, crlfDelay: Infinity })
        const padding = "x".repeat(16_384)
        let next = 1
        let expectedMarker = "bp:ready"
        for await (const line of input) {
          const command = JSON.parse(line)
          if (command.marker === expectedMarker && expectedMarker && (expectedMarker !== "bp:final" || next === 6_145)) {
            await Effect.runPromise(server.updateAvailable(expectedMarker))
            output({ ack: "marker", marker: expectedMarker })
            expectedMarker = expectedMarker === "bp:ready" ? "bp:final" : expectedMarker === "bp:final" ? "bp:healthy" : ""
            continue
          }
          if (expectedMarker !== "bp:final" || command.emit?.first !== next || command.emit?.count !== 128 || next > 6_144) {
            throw new Error("Unexpected synthetic stream command")
          }
          const first = next
          const last = first + 127
          while (next <= last) {
            await Effect.runPromise(server.updateAvailable("bp:" + String(next).padStart(6, "0") + ":" + padding))
            next += 1
          }
          output({ ack: "emit", first, count: 128, last })
        }
        await mark("before-app-disposal")
      })
    }),
  ),
)
await mark("after-app-disposal")
