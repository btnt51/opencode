import { appendFile, realpath } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { Bus } from "@opencode/core/bus"
import { Database } from "@opencode/core/database/database"
import { AbsolutePath } from "@opencode/core/schema"
import { Session } from "@opencode/core/session"
import { SessionExecution } from "@opencode/core/session/execution"
import { SessionInbox } from "@opencode/core/session/inbox"
import { SessionMessage } from "@opencode/core/session/message"
import { createRoutes } from "@opencode/server/routes"
import { Cause, Context, Effect, Exit, Layer, Schema } from "effect"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
if (!root || !password) throw new Error("Owned root and synthetic password are required")

const { Database: Sqlite } = await import("bun:sqlite")
const serverModule = await realpath(fileURLToPath(import.meta.resolve("@opencode/server/process")))
const { NodeHttpServer } = await import(Bun.resolveSync("@effect/platform-node", path.dirname(serverModule)))
const workspace = path.join(root, "workspace")
const databasePath = path.join(root, "data", "opencode.db")
const marker = "synthetic delivery rejected"
const trigger = "synthetic_delivery_insertion_guard"
const mark = (event: string) =>
  appendFile(path.join(root, "host-scope.jsonl"), JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n")

function snapshot(sessionID: string) {
  const sqlite = new Sqlite(databasePath, { readonly: true })
  try {
    return {
      inbox: sqlite.query("SELECT * FROM session_inbox WHERE session_id=? ORDER BY enqueued_seq,id").all(sessionID),
      messages: sqlite.query("SELECT * FROM session_message WHERE session_id=? ORDER BY seq,id").all(sessionID),
      events: sqlite.query("SELECT * FROM event WHERE aggregate_id=? ORDER BY seq,id").all(sessionID),
      watermark: sqlite.query("SELECT * FROM event_sequence WHERE aggregate_id=?").all(sessionID),
    }
  } finally {
    sqlite.close()
  }
}

function updateTrigger(statement: string) {
  const sqlite = new Sqlite(databasePath)
  try {
    sqlite.run(statement)
  } finally {
    sqlite.close()
  }
}

let wakes = 0
let resumes = 0
const execution = Layer.succeed(
  SessionExecution.Service,
  SessionExecution.Service.of({
    active: Effect.succeed(new Set<never>()),
    isActive: () => Effect.succeed(false),
    resume: () => Effect.sync(() => { resumes += 1 }),
    wake: () => Effect.sync(() => { wakes += 1 }),
    interrupt: () => Effect.succeed(false),
    awaitIdle: () => Effect.void,
  }),
)

const cases = [
  { type: "user", id: "msg_dd_user", sessionID: "ses_dd_user", text: "Atomic user delivery", metadata: { case: "user" } },
  { type: "synthetic", id: "msg_dd_synthetic", sessionID: "ses_dd_synthetic", text: "Atomic synthetic delivery", description: "Synthetic result", metadata: { case: "synthetic" } },
] as const

const observed = await Effect.runPromise(
  Effect.scoped(
    Effect.gen(function* () {
      const context = yield* Layer.build(
        createRoutes({
          hostname: "127.0.0.1",
          port: 0,
          password,
          app: { version: "2.0.16" },
          database: { path: databasePath },
          events: { persist: true },
          config: { directory: path.join(root, "config"), project: false, content: "{}" },
          models: { fetch: false },
          fs: { filewatcher: false, fff: false },
        }, () => [], [SessionExecution.node.replace(execution)]).pipe(
          Layer.provideMerge(NodeHttpServer.layerHttpServices),
        ),
      )
      const session = Context.get(context, Session.Service)
      const database = Context.get(context, Database.Service)
      const bus = Context.get(context, Bus.Service)
      const outcomes = []
      for (const sample of cases) {
        const sessionID = Session.ID.make(sample.sessionID)
        const id = SessionMessage.ID.make(sample.id)
        yield* session.create({ id: sessionID, title: "Delivery transaction fixture", location: { directory: AbsolutePath.make(workspace) } })
        const input = { sessionID, id, text: sample.text, metadata: sample.metadata, resume: false, delivery: "steer" as const }
        const admitted = yield* (sample.type === "user"
          ? session.prompt(input)
          : session.synthetic({ ...input, description: sample.description }))
        const pendingPublic = yield* session.message({ sessionID, messageID: id })
        const before = snapshot(sessionID)
        let failure
        let rolledBack
        const rejectedID = id.replaceAll("'", "''")
        updateTrigger(`CREATE TRIGGER ${trigger} BEFORE INSERT ON session_message WHEN NEW.id = '${rejectedID}' BEGIN SELECT RAISE(ABORT, '${marker}'); END`)
        try {
          failure = yield* SessionInbox.promote(database.db, bus, sessionID, "steer").pipe(Effect.exit)
          rolledBack = snapshot(sessionID)
        } finally {
          updateTrigger(`DROP TRIGGER ${trigger}`)
        }
        const promoted = yield* SessionInbox.promote(database.db, bus, sessionID, "steer")
        const after = snapshot(sessionID)
        const readback = yield* session.message({ sessionID, messageID: id })
        const messages = yield* session.messages({ sessionID })
        outcomes.push({
          case: sample.type,
          id,
          sessionID,
          admitted: Schema.encodeSync(SessionInbox.Info)(admitted),
          before,
          publicBefore: pendingPublic ? Schema.encodeSync(SessionMessage.Info)(pendingPublic) : null,
          rejected: { failed: Exit.isFailure(failure), matched: Exit.isFailure(failure) && Cause.pretty(failure.cause).includes(marker) },
          rolledBack,
          promoted,
          after,
          publicMessage: readback ? Schema.encodeSync(SessionMessage.Info)(readback) : null,
          publicMessages: messages.map((item) => Schema.encodeSync(SessionMessage.Info)(item)),
        })
      }
      const cleanupObserver = new Sqlite(databasePath, { readonly: true })
      const triggers = cleanupObserver.query("SELECT name FROM sqlite_master WHERE type='trigger' AND name=?").all(trigger)
      cleanupObserver.close()
      yield* Effect.promise(() => mark("before-app-disposal"))
      return { probe: "delivery-transaction", pid: process.pid, outcomes, wakes, resumes, triggersRemaining: triggers.length }
    }),
  ),
)
await mark("after-app-disposal")
process.stdout.write(JSON.stringify(observed) + "\n")
