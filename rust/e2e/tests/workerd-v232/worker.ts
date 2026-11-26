import { DurableObject } from "cloudflare:workers"
import { Effect } from "effect"
import { OpenCodeWorkerd as PromiseWorkerd } from "@opencode/sdk/workerd"
import { OpenCodeWorkerd as EffectWorkerd } from "@opencode/sdk/workerd/effect"
import { OpenCode } from "@opencode/sdk/effect"
import { ServerWorkerd } from "@opencode/server/workerd"

interface Env {
  PROMISE: DurableObjectNamespace<PromiseCase>
  EFFECT: DurableObjectNamespace<EffectCase>
  LAYER: DurableObjectNamespace<LayerCase>
  SERVER: DurableObjectNamespace<ServerCase>
  PASSWORD: string
}

function sqlite(storage: DurableObjectStorage) {
  storage.sql.exec("CREATE TABLE IF NOT EXISTS workerd_evidence (entry TEXT PRIMARY KEY, value TEXT NOT NULL)")
  storage.sql.exec("INSERT OR REPLACE INTO workerd_evidence (entry, value) VALUES (?, ?)", "runtime", "sqlite-backed")
  const rows = storage.sql.exec("SELECT entry, value FROM workerd_evidence WHERE entry = ?", "runtime").toArray()
  return { rows, ok: rows.length === 1 && rows[0].entry === "runtime" && rows[0].value === "sqlite-backed" }
}

abstract class CaseDO extends DurableObject<Env> {
  protected async result(name: string, versions: string[], extra: Record<string, unknown> = {}) {
    return Response.json({
      case: name,
      calls: versions.length,
      versions,
      sqlite: sqlite(this.ctx.storage),
      ...extra,
    })
  }
}

export class PromiseCase extends CaseDO {
  private host = this.ctx.blockConcurrencyWhile(() => PromiseWorkerd.create({
    storage: this.ctx.storage,
    app: { version: "workerd-promise" },
    models: { fetch: false },
    config: {},
  }))

  async fetch() {
    const host = await this.host
    let versions: string[]
    let session: { createdID: string; readID: string; title: string }
    try {
      versions = [(await host.server.info()).version, (await host.server.info()).version]
      const created = await host.sessions.create({ title: "Workerd fixture", location: { directory: "/workspace" } })
      const readback = await host.sessions.get({ sessionID: created.id })
      session = { createdID: created.id, readID: readback.id, title: readback.title }
      if (session.createdID !== session.readID || session.title !== "Workerd fixture") {
        return Response.json({ case: "promise-create", error: "session round-trip differed from the expected contract" }, { status: 500 })
      }
    } finally {
      await host.close()
    }
    return this.result("promise-create", versions, { session, cleanup: { hostReleased: true } })
  }
}

export class EffectCase extends CaseDO {
  async fetch() {
    const storage = this.ctx.storage
    const versions = await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
      const api = yield* EffectWorkerd.create({
        storage,
        app: { version: "workerd-effect-create" },
        models: { fetch: false },
        config: {},
      })
      return [(yield* api.server.info()).version, (yield* api.server.info()).version]
    })))
    return this.result("effect-create", versions, { cleanup: { scopeClosed: true } })
  }
}

export class LayerCase extends CaseDO {
  async fetch() {
    const storage = this.ctx.storage
    const versions = await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
      const api = yield* OpenCode.Service
      return [(yield* api.server.info()).version, (yield* api.server.info()).version]
    }).pipe(Effect.provide(EffectWorkerd.layer({
      storage,
      app: { version: "workerd-effect-layer" },
      models: { fetch: false },
      config: {},
    })))))
    return this.result("effect-layer", versions, { cleanup: { scopeClosed: true } })
  }
}

export class ServerCase extends CaseDO {
  async fetch() {
    const storage = this.ctx.storage
    const password = this.env.PASSWORD
    const result = await Effect.runPromise(Effect.scoped(Effect.gen(function* () {
      const handler = yield* ServerWorkerd.create({
        storage,
        password,
        app: { version: "workerd-server" },
        config: { content: "{}" },
        models: { fetch: false },
      })
      const denied = yield* Effect.promise(() => handler(new Request("http://opencode.local/api/info")))
      const headers = { authorization: "Basic " + btoa("opencode:" + password) }
      const first = yield* Effect.promise(() => handler(new Request("http://opencode.local/api/info", { headers })))
      const second = yield* Effect.promise(() => handler(new Request("http://opencode.local/api/info", { headers })))
      const deniedBody = yield* Effect.promise(() => denied.text())
      const firstBody = yield* Effect.promise(async () => (await first.json()) as { version: string })
      const secondBody = yield* Effect.promise(async () => (await second.json()) as { version: string })
      const versions = [firstBody.version, secondBody.version]
      const statuses = [denied.status, first.status, second.status]
      if (statuses.join(",") !== "401,200,200" || versions.some((version) => version !== "workerd-server")) {
        throw new Error("ServerWorkerd authentication or version result differed from the expected contract")
      }
      return { versions, statuses, deniedBody }
    })))
    return this.result("server-create", result.versions, {
      statuses: result.statuses,
      cleanup: { handlerScopeClosed: true },
    })
  }
}

export default {
  async fetch(request: Request, env: Env) {
    const name = new URL(request.url).pathname.split("/").at(-1)
    if (name === "ready") return Response.json({ status: "ready" })
    const cases: Record<string, DurableObjectNamespace<unknown>> = {
      promise: env.PROMISE,
      effect: env.EFFECT,
      layer: env.LAYER,
      server: env.SERVER,
    }
    const namespace = name ? cases[name] : undefined
    if (!namespace) return new Response("not found", { status: 404 })
    const id = namespace.idFromName("m0.56.r03:" + name)
    return namespace.get(id).fetch("http://workerd-case/")
  },
}
