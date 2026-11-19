import { appendFile, realpath } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { ServerProcess } from "@opencode/server/process"
import { Context, Effect, Layer } from "effect"
import { HttpServer } from "effect/unstable/http"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
if (!root || !password) throw new Error("Owned root and synthetic password are required")

const options = {
  hostname: "127.0.0.1",
  port: 0,
  password,
  app: { version: "2.0.16" },
  database: { path: path.join(root, "data", "opencode.db") },
  events: { persist: true },
  config: { directory: path.join(root, "config"), project: false, content: "{}" },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
}

const mark = (file: string, event: string) =>
  appendFile(path.join(root, file), JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n")

if (process.argv[2] === "observe-wake") {
  const { Database } = await import("bun:sqlite")
  const serverModule = await realpath(fileURLToPath(import.meta.resolve("@opencode/server/process")))
  const { NodeHttpServer } = await import(Bun.resolveSync("@effect/platform-node", path.dirname(serverModule)))
  const { Session } = await import("@opencode/core/session")
  const { SessionExecution } = await import("@opencode/core/session/execution")
  const { SessionMessage } = await import("@opencode/core/session/message")
  const { AbsolutePath } = await import("@opencode/core/schema")
  const { createRoutes } = await import("@opencode/server/routes")
  const databasePath = path.join(root, "data", "admission-core.db")

  const committed = (sessionID: string, id: string) => {
    const database = new Database(databasePath, { readonly: true })
    try {
      const inbox = database
        .query("SELECT id, session_id, type, delivery, payload, enqueued_seq, time_created FROM session_inbox WHERE id=? AND session_id=?")
        .all(id, sessionID)
      const events = database
        .query<{ id: string; aggregate_id: string; seq: number; type: string; data: string; created: number }, [string, string]>(
          "SELECT id, aggregate_id, seq, type, data, created FROM event WHERE aggregate_id=? AND type='session.inbox.enqueued.1' AND json_extract(data,'$.inboxID')=?",
        )
        .all(sessionID, id)
      return { inbox, events }
    } finally {
      database.close()
    }
  }

  let observingID: string | undefined
  let resumeCalls = 0
  const wakes: Array<{ id: string; sessionID: string; at: number; committed: ReturnType<typeof committed> }> = []
  const execution = Layer.succeed(
    SessionExecution.Service,
    SessionExecution.Service.of({
      active: Effect.succeed(new Set<never>()),
      isActive: () => Effect.succeed(false),
      resume: () => Effect.sync(() => { resumeCalls += 1 }),
      wake: (sessionID) => Effect.sync(() => {
        if (!observingID) throw new Error("No synthetic admission is pending")
        wakes.push({ id: observingID, sessionID, at: Date.now(), committed: committed(sessionID, observingID) })
      }),
      interrupt: () => Effect.succeed(false),
      awaitIdle: () => Effect.void,
    }),
  )

  const observation = await Effect.runPromise(
    Effect.scoped(
      Effect.gen(function* () {
        const app = yield* Layer.build(
          createRoutes(
            { ...options, database: { path: databasePath } },
            () => [],
            [SessionExecution.node.replace(execution)],
          ).pipe(Layer.provideMerge(NodeHttpServer.layerHttpServices)),
        )
        const sessions = Context.get(app, Session.Service)
        const session = yield* sessions.create({
          id: Session.ID.make("ses_da_core"),
          title: "Durable admission observer",
          location: { directory: AbsolutePath.make(path.join(root, "workspace")) },
        })
        const admissions = []
        for (const entry of [
          { id: "msg_da_default", text: "Default wake" },
          { id: "msg_da_true", text: "Explicit wake", resume: true },
          { id: "msg_da_false", text: "No wake", resume: false },
        ]) {
          observingID = entry.id
          const submittedAt = Date.now()
          const admitted = yield* sessions.prompt({ ...entry, id: SessionMessage.ID.make(entry.id), sessionID: session.id })
          const returnedAt = Date.now()
          observingID = undefined
          admissions.push({
            id: admitted.id,
            sessionID: admitted.sessionID,
            type: admitted.type,
            delivery: admitted.delivery,
            submittedAt,
            returnedAt,
            wakeCount: wakes.length,
            committed: committed(session.id, entry.id),
          })
        }
        yield* Effect.promise(() => mark("core-scope.jsonl", "before-app-disposal"))
        return { probe: "wake-observer", pid: process.pid, sessionID: session.id, admissions, wakes, resumeCalls }
      }),
    ),
  )
  await mark("core-scope.jsonl", "after-app-disposal")
  process.stdout.write(JSON.stringify(observation) + "\n")
} else {
  await Effect.runPromise(
    Effect.scoped(
      Effect.gen(function* () {
        const server = yield* ServerProcess.start(options)
        process.stdout.write(
          JSON.stringify({
            url: HttpServer.formatAddress(server.address),
            profile: "server-process-bun-persist",
            pid: process.pid,
            version: "2.0.16",
          }) + "\n",
        )
        yield* Effect.promise(async () => {
          for await (const _chunk of process.stdin) {
            // EOF disposes the owned HTTP scope.
          }
          await mark("host-scope.jsonl", "before-app-disposal")
        })
      }),
    ),
  )
  await mark("host-scope.jsonl", "after-app-disposal")
}
