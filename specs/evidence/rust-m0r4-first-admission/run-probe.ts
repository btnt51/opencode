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
import { Context, Effect, Layer, Schema } from "effect"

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

function removeEnqueue(sessionID: string, id: string) {
  const sqlite = new Sqlite(databasePath)
  try {
    const event = sqlite
      .query("SELECT id FROM event WHERE aggregate_id=? AND type=? AND json_extract(data,'$.inboxID')=?")
      .get(sessionID, "session.inbox.enqueued.1", id) as { id: string } | null
    if (!event) throw new Error("Expected enqueue event is missing")
    const result = sqlite
      .query("DELETE FROM event WHERE id=? AND aggregate_id=? AND type=?")
      .run(event.id, sessionID, "session.inbox.enqueued.1")
    return result.changes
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

const cases = [
  {
    case: "user",
    sessionID: "ses_fi_user",
    id: "msg_fi_user",
    caseIDs: { pending: "FI-U-PENDING", delivered: "FI-U-DELIVERED" },
    firstInput: { text: "Keep this", metadata: { source: "first" }, delivery: "steer", resume: false },
    pendingInput: { text: "Ignore pending", metadata: { source: "pending-retry" }, delivery: "queue", resume: true },
    deliveredInput: { text: "Ignore delivered", metadata: { source: "delivered-retry" }, delivery: "queue" },
  },
  {
    case: "synthetic",
    sessionID: "ses_fi_synthetic",
    id: "msg_fi_synthetic",
    caseIDs: { pending: "FI-S-PENDING", delivered: "FI-S-DELIVERED" },
    firstInput: { text: "Original completion", description: "Job", metadata: { source: "first" }, delivery: "queue", resume: false },
    pendingInput: { text: "Ignore pending completion", description: "Pending retry", metadata: { source: "pending-retry" }, delivery: "steer", resume: true },
    deliveredInput: { text: "Ignore delivered completion", description: "Delivered retry", metadata: { source: "delivered-retry" }, delivery: "steer" },
  },
] as const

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
      const outcomes = []

      for (const sample of cases) {
        const sessionID = Session.ID.make(sample.sessionID)
        const messageID = SessionMessage.ID.make(sample.id)
        yield* session.create({
          id: sessionID,
          title: "First admission fixture",
          location: { directory: AbsolutePath.make(workspace) },
        })
        const firstHandle = handles.forSession(sessionID)
        const retryHandle = handles.forSession(sessionID)
        const first = yield* (sample.case === "user"
          ? firstHandle.prompt({ id: messageID, ...sample.firstInput })
          : firstHandle.synthetic({ id: messageID, ...sample.firstInput }))
        const pendingBefore = snapshot(sample.sessionID)
        const pendingRetry = yield* (sample.case === "user"
          ? retryHandle.prompt({ id: messageID, ...sample.pendingInput })
          : retryHandle.synthetic({ id: messageID, ...sample.pendingInput }))
        const pendingAfter = snapshot(sample.sessionID)
        const promoted = yield* SessionInbox.promote(database.db, bus, sessionID, "input")
        const beforePurge = snapshot(sample.sessionID)
        const purgedEnqueues = removeEnqueue(sample.sessionID, sample.id)
        const afterPurge = snapshot(sample.sessionID)
        const deliveredRetry = yield* (sample.case === "user"
          ? retryHandle.prompt({ id: messageID, ...sample.deliveredInput })
          : retryHandle.synthetic({ id: messageID, ...sample.deliveredInput }))
        const deliveredAfter = snapshot(sample.sessionID)
        const publicMessages = (yield* session.messages({ sessionID })).map((item) =>
          Schema.encodeSync(SessionMessage.Info)(item),
        )
        outcomes.push({
          case: sample.case,
          sessionID: sample.sessionID,
          id: sample.id,
          caseIDs: sample.caseIDs,
          first: Schema.encodeSync(SessionInbox.Info)(first),
          pendingRetry: Schema.encodeSync(SessionInbox.Info)(pendingRetry),
          pendingBefore,
          pendingAfter,
          promoted,
          beforePurge,
          afterPurge,
          purgedEnqueues,
          deliveredRetry: Schema.encodeSync(SessionInbox.Info)(deliveredRetry),
          deliveredAfter,
          publicMessages,
        })
      }
      yield* Effect.promise(() => mark("before-app-disposal"))
      return {
        probe: "first-admission",
        pid: process.pid,
        outcomes,
        wakes: observedExecution.wakes,
        resumes: observedExecution.resumes,
      }
    }),
  ),
)
await mark("after-app-disposal")
process.stdout.write(JSON.stringify(observed) + "\n")
