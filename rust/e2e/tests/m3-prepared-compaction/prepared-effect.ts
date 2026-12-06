import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"
import { appendFile, readFile } from "node:fs/promises"
import { join } from "node:path"

export default Plugin.define({
  id: "fixture.prepared-compaction",
  effect: (ctx) =>
    Effect.gen(function* () {
      const config = JSON.parse(yield* Effect.promise(() => readFile(
        join(ctx.location.directory, ".pq-prepared-config.json"), "utf8",
      )))
      const observationPath = config.observations
      const record = (value: unknown) => appendFile(observationPath, JSON.stringify(value) + "\n")
      const recordEffect = (value: unknown) => Effect.promise(() => record(value))
      const identity = (session: {
        id: string
        location: { directory: string }
        model: { id: string; providerID: string }
        parentID?: string
      }) => ({
        id: session.id,
        directory: session.location.directory,
        modelID: session.model.id,
        providerID: session.model.providerID,
        parentIDPresent: session.parentID !== undefined,
      })

      yield* ctx.session.hook("context", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* recordEffect({ hook: "context", sessionID: event.sessionID, identity: identity(session) })
        }),
      )

      yield* ctx.session.hook("compaction", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* recordEffect({ hook: "compaction", sessionID: event.sessionID, kind: "compaction", identity: identity(session) })
          event.system.push({ type: "text", text: "PQ_SYSTEM" })
          event.messages.push({ role: "user", content: [{ type: "text", text: "PQ_MESSAGE" }] })
          event.options.maxTokens = 1234
          event.options.serviceTier = "auto"
          const known = event.tools.read
          known.description = "PQ_READ"
          known.input = {
            type: "object",
            properties: { path: { type: "string", description: "PQ_PATH" } },
            required: ["path"],
            additionalProperties: false,
          }
          event.tools.pq_read = known
          delete event.tools.read
          event.tools.invented = {
            description: "PQ_INVENTED",
            input: { type: "object", properties: {}, additionalProperties: false },
          }
        }),
      )
      yield* ctx.session.hook("model.request", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          yield* recordEffect({ hook: "model.request", sessionID: event.sessionID, kind: event.kind, identity: identity(session) })
          if (event.kind !== "compaction") return
          event.baseURL = config.alternateURL
          event.headers["x-pq-model"] = "compaction"
        }),
      )
      yield* ctx.session.hook("http.request", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          if (event.kind !== "compaction") return
          const text = yield* Effect.promise(() => event.request.clone().text())
          const body = JSON.parse(text)
          const items = Array.isArray(body.input) ? body.input : []
          const triggerIndex = items.findIndex((item) => item?.type === "compaction_trigger")
          const marker = { type: "message", role: "user", content: [{ type: "input_text", text: "PQ_HTTP_BODY" }] }
          if (triggerIndex >= 0) items.splice(triggerIndex, 0, marker)
          else items.push(marker)
          if (Array.isArray(body.input)) body.input = items
          const headers = new Headers(event.request.headers)
          headers.set("x-pq-http", "compaction")
          headers.delete("content-length")
          event.request = new Request(event.request.url, {
            method: event.request.method,
            headers,
            body: JSON.stringify(body),
          })
          yield* recordEffect({ hook: "http.request", sessionID: event.sessionID, kind: event.kind, identity: identity(session) })
        }),
      )
      yield* ctx.session.hook("http.response", (event) =>
        Effect.gen(function* () {
          const session = yield* ctx.session.get({ sessionID: event.sessionID })
          if (event.kind !== "compaction") return
          const body = yield* Effect.promise(() => event.response.clone().text())
          yield* recordEffect({
            hook: "http.response",
            sessionID: event.sessionID,
            kind: event.kind,
            status: event.response.status,
            body,
            identity: identity(session),
          })
        }),
      )
    }),
})
