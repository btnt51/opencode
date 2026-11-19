import { appendFile, realpath } from "node:fs/promises"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { Bus } from "@opencode/core/bus"
import { Database } from "@opencode/core/database/database"
import { Session } from "@opencode/core/session"
import { SessionExecution } from "@opencode/core/session/execution"
import { SessionInbox } from "@opencode/core/session/inbox"
import { SessionMessage } from "@opencode/core/session/message"
import { SessionStore } from "@opencode/core/session/store"
import { FSUtil } from "@opencode/util/fs-util"
import { LayerNode } from "@opencode/util/effect/layer-node"
import { AbsolutePath } from "@opencode/core/schema"
import { createRoutes } from "@opencode/server/routes"
import { Cause, Context, Effect, Exit, Layer, Option, Schema } from "effect"

const root = process.env.OPENCODE_TEST_ROOT
const password = process.env.OPENCODE_PASSWORD
if (!root || !password) throw new Error("Owned root and synthetic password are required")

const { Database: Sqlite } = await import("bun:sqlite")
const serverModule = await realpath(fileURLToPath(import.meta.resolve("@opencode/server/process")))
const platform = await import(Bun.resolveSync("@effect/platform-node", path.dirname(serverModule)))
const { NodeHttpServer, NodeFileSystem } = platform
const handlesModule = await import("@opencode/core/session/session")
const workspace = path.join(root, "workspace")
const databasePath = path.join(root, "data", "opencode.db")
const scopeFile = path.join(root, "host-scope.jsonl")
const mark = (event: string) =>
  appendFile(scopeFile, JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() }) + "\n")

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

const observedExecution = { wakes: [] as { sessionID: string }[], resumes: 0 }
const executionService = SessionExecution.Service.of({
  active: Effect.succeed(new Set<never>()),
  isActive: () => Effect.succeed(false),
  resume: () => Effect.sync(() => { observedExecution.resumes += 1 }),
  wake: (sessionID) => Effect.sync(() => { observedExecution.wakes.push({ sessionID }) }),
  interrupt: () => Effect.succeed(false),
  awaitIdle: () => Effect.void,
})
const execution = Layer.succeed(SessionExecution.Service, executionService)

const user = {
  sessionID: "ses_cu_primary",
  id: "msg_cu_user",
  text: "Cancel me",
  metadata: { case: "user" },
  delivery: "steer",
  resume: false,
} as const
const synthetic = {
  sessionID: "ses_cu_primary",
  id: "msg_cu_synthetic",
  text: "Steer this",
  description: "Job",
  metadata: { case: "synthetic" },
  delivery: "queue",
  resume: false,
} as const
const sentinel = {
  sessionID: "ses_cu_other",
  id: "msg_cu_other",
  text: "Untouched",
  metadata: { case: "sentinel" },
  delivery: "queue",
  resume: false,
} as const
const readmit = {
  id: "msg_cu_user",
  text: "After cancel",
  metadata: { case: "readmit" },
  delivery: "queue",
  resume: false,
} as const


const observed = await Effect.runPromise(
  Effect.scoped(
    Effect.gen(function* () {
      const context = yield* Layer.build(
        createRoutes(
          {
            hostname: "127.0.0.1",
            port: 0,
            password,
            app: { version: "2.0.16" },
            database: { path: databasePath },
            events: { persist: true },
            config: { directory: path.join(root, "config"), project: false, content: "{}" },
            models: { fetch: false },
            fs: { filewatcher: false, fff: false },
          },
          () => [],
          [SessionExecution.node.replace(execution)],
        ).pipe(Layer.provideMerge(NodeHttpServer.layerHttpServices)),
      )
      const session = Context.get(context, Session.Service)
      const database = Context.get(context, Database.Service)
      const bus = Context.get(context, Bus.Service)
      const storeContext = yield* Layer.build(
        LayerNode.compile(SessionStore.node, {
          replacements: [Database.node.replace(Layer.succeed(Database.Service, database))],
        }),
      )
      const inboxContext = yield* Layer.build(
        SessionInbox.layer.pipe(
          Layer.provide(
            Layer.succeedContext(Context.make(Database.Service, database).pipe(Context.add(Bus.Service, bus))),
          ),
        ),
      )
      const fsContext = yield* Layer.build(FSUtil.layer.pipe(Layer.provide(NodeFileSystem.layer)))
      const handleContext = Context.add(
        Context.add(
          Context.add(
            Context.merge(context, storeContext),
            SessionInbox.Service,
            Context.get(inboxContext, SessionInbox.Service),
          ),
          FSUtil.Service,
          Context.get(fsContext, FSUtil.Service),
        ),
        SessionExecution.Service,
        executionService,
      )
      const handles = yield* handlesModule.Session.make().pipe(Effect.provideContext(handleContext))
      const primaryID = Session.ID.make("ses_cu_primary")
      const otherID = Session.ID.make("ses_cu_other")
      const userID = SessionMessage.ID.make(user.id)
      const syntheticID = SessionMessage.ID.make(synthetic.id)
      const primary = handles.forSession(primaryID)
      const other = handles.forSession(otherID)
      yield* session.create({
        id: primaryID,
        title: "Pending mutation primary",
        location: { directory: AbsolutePath.make(workspace) },
      })
      yield* session.create({
        id: otherID,
        title: "Pending mutation other",
        location: { directory: AbsolutePath.make(workspace) },
      })
      yield* primary.prompt({ id: userID, text: user.text, metadata: user.metadata, delivery: user.delivery, resume: false })
      yield* primary.synthetic({
        id: syntheticID,
        text: synthetic.text,
        description: synthetic.description,
        metadata: synthetic.metadata,
        delivery: synthetic.delivery,
        resume: false,
      })
      yield* other.prompt({
        id: SessionMessage.ID.make(sentinel.id),
        text: sentinel.text,
        metadata: sentinel.metadata,
        delivery: sentinel.delivery,
        resume: false,
      })
      const initial = { primary: snapshot(user.sessionID), other: snapshot(sentinel.sessionID) }
      const phases = []
      const record = (id: string, operation: Effect.Effect<unknown, unknown>) =>
        Effect.gen(function* () {
          const before = { primary: snapshot(user.sessionID), other: snapshot(sentinel.sessionID) }
          const exit = yield* operation.pipe(Effect.exit)
          const after = { primary: snapshot(user.sessionID), other: snapshot(sentinel.sessionID) }
          if (Exit.isSuccess(exit)) {
            const value = exit.value
            return {
              id,
              before,
              after,
              result: {
                kind: "success",
                value: typeof value === "number" ? value : value === undefined ? null : Schema.encodeSync(SessionInbox.Info)(value),
              },
            }
          }
          const failure = Cause.findErrorOption(exit.cause)
          if (Option.isNone(failure)) throw new Error("Expected a typed Core failure")
          const error = failure.value as { _tag?: string; sessionID?: string; inboxID?: string }
          return {
            id,
            before,
            after,
            result: {
              kind: "failure",
              error: { _tag: error._tag, sessionID: error.sessionID, inboxID: error.inboxID },
            },
          }
        })
      phases.push(yield* record("CU-STEER", primary.steerInbox(syntheticID)))
      phases.push(yield* record("CU-QUEUE", primary.queueInbox(syntheticID)))
      phases.push(yield* record("CU-SAME", primary.queueInbox(syntheticID)))
      phases.push(yield* record("CU-FOREIGN", other.cancelInbox(syntheticID)))
      phases.push(yield* record("CU-CANCEL", primary.cancelInbox(userID)))
      phases.push(yield* record("CU-REPEAT", primary.cancelInbox(userID)))
      phases.push(yield* record(
        "CU-READMIT",
        primary.prompt({
          id: userID,
          text: readmit.text,
          metadata: readmit.metadata,
          delivery: readmit.delivery,
          resume: false,
        }),
      ))
      phases.push(yield* record("CU-DELIVER", SessionInbox.promote(database.db, bus, primaryID, "input")))
      phases.push(yield* record("CU-DELIVERED", primary.queueInbox(syntheticID)))
      const finalPublicMessages = (yield* session.messages({ sessionID: primaryID })).map((item) =>
        Schema.encodeSync(SessionMessage.Info)(item),
      )
      yield* Effect.promise(() => mark("before-app-disposal"))
      return {
        probe: "pending-mutation",
        pid: process.pid,
        initial,
        phases,
        finalPublicMessages,
        wakes: observedExecution.wakes,
        resumes: observedExecution.resumes,
      }
    }),
  ),
)
await mark("after-app-disposal")
process.stdout.write(JSON.stringify(observed) + "\n")
