import { DurableObject } from "cloudflare:workers"
import { OpenCodeWorkerd } from "@opencode/sdk/workerd"

interface Env {
  SQLITE: DurableObjectNamespace<SqliteDiagnostics>
  PROMISE: DurableObjectNamespace<PromiseDiagnostics>
}

function diagnostic(value: unknown, depth = 0, seen = new Set<object>()): unknown {
  if (depth >= 5) return "<depth-limit>"
  if (typeof value === "string") return value.slice(0, 500)
  if (value === null || typeof value !== "object") return value
  if (Array.isArray(value)) return value.slice(0, 5).map((item) => diagnostic(item, depth + 1, seen))
  if (seen.has(value)) return "<cycle>"
  seen.add(value)
  const error = value as Record<string, unknown>
  const output: Record<string, unknown> = {}
  for (const key of ["name", "message", "reason", "_tag", "cause", "Cause", "errors"]) {
    if (key in error) output[key] = diagnostic(error[key], depth + 1, seen)
  }
  if (Object.keys(output).length === 0) output.type = value.constructor?.name ?? "object"
  return output
}

function record<T>(operation: string, run: () => T) {
  try {
    return { operation, status: "passed", result: run() }
  } catch (error) {
    return { operation, status: "failed", error: diagnostic(error) }
  }
}

export class SqliteDiagnostics extends DurableObject<Env> {
  async fetch() {
    const storage = this.ctx.storage
    let sql: DurableObjectStorage["sql"] | undefined
    const availability = record("sql-availability", () => {
      if (!("sql" in storage)) return false
      sql = storage.sql
      return sql !== undefined
    })
    if (availability.status === "failed") return Response.json({ available: false, operations: [availability] })
    if (!availability.result || !sql) return Response.json({ available: false, operations: [availability] })
    const migrationQuery = "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' AND substr(name, 1, 1) <> '_'"
    return Response.json({
      available: true,
      operations: [
        availability,
        record("select-toArray", () => sql!.exec("SELECT 1 AS value").toArray()),
        record("select-columnNames", () => sql!.exec("SELECT 1 AS value").columnNames),
        record("select-raw", () => Array.from(sql!.exec("SELECT 1 AS value").raw())),
        record("migration-toArray", () => sql!.exec(migrationQuery).toArray()),
        record("migration-columnNames", () => sql!.exec(migrationQuery).columnNames),
        record("migration-raw", () => Array.from(sql!.exec(migrationQuery).raw())),
      ],
    })
  }
}

export class PromiseDiagnostics extends DurableObject<Env> {
  async fetch() {
    let host: Awaited<ReturnType<typeof OpenCodeWorkerd.create>>
    try {
      host = await OpenCodeWorkerd.create({
        storage: this.ctx.storage,
        app: { version: "workerd-promise" },
        models: { fetch: false },
        config: {},
      })
    } catch (error) {
      return Response.json({ case: "promise-create", status: "failed", error: diagnostic(error) })
    }

    try {
      const versions = [(await host.server.info()).version, (await host.server.info()).version]
      return Response.json({ case: "promise-create", status: "passed", versions })
    } catch (error) {
      return Response.json({ case: "promise-create", status: "failed", error: diagnostic(error) })
    } finally {
      await host.close()
    }
  }
}

export default {
  async fetch(request: Request, env: Env) {
    const path = new URL(request.url).pathname
    if (path === "/ready") return Response.json({ status: "ready" })
    const match = path === "/sqlite" ? env.SQLITE : path === "/promise" ? env.PROMISE : undefined
    if (!match) return new Response("not found", { status: 404 })
    return match.get(match.idFromName(path)).fetch("http://workerd-diagnostic/")
  },
}
