import { rename, rm } from "node:fs/promises"
import { dirname, isAbsolute, join } from "node:path"
import { fileURLToPath } from "node:url"

// Only the pinned Git blobs are inputs; application code and configuration are never loaded.
const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const root = fileURLToPath(new URL("../../", import.meta.url))
const usage = "usage: reconcile-http.ts [--stdout|--check] [--output <absolute-path>]"
function git(...args: string[]) {
  const result = Bun.spawnSync(["git", ...args], { cwd: root })
  if (result.exitCode !== 0) throw new Error("required baseline Git data unavailable")
  return result.stdout.toString("utf8")
}
const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)
type Route = { method: string; path: string; operation_id: string }
const key = (route: Route) => JSON.stringify([route.method, route.path, route.operation_id])
const order = (a: Route, b: Route) =>
  compare(a.method, b.method) || compare(a.path, b.path) || compare(a.operation_id, b.operation_id)

async function main() {
  const args = Bun.argv.slice(2)
  const seen = new Set<string>()
  let destination = join(root, "rust/baseline.http.json")
  for (let i = 0; i < args.length; i++) {
    const arg = args[i]
    if (!["--stdout", "--check", "--output"].includes(arg) || seen.has(arg)) {
      console.error(usage)
      return 2
    }
    seen.add(arg)
    if (arg !== "--output") continue
    const value = args[++i]
    if (!value || !isAbsolute(value)) {
      console.error(usage)
      return 2
    }
    destination = value
  }
  if (seen.has("--stdout") && seen.size !== 1) {
    console.error(usage)
    return 2
  }
  const paths = ["packages/protocol/openapi.json", "V2_HTTP_API_AUDIT.md"]
  const sources = paths.map((path) => ({ path, blob: git("rev-parse", `${commit}:${path}`).trim() }))
  const document: unknown = JSON.parse(git("show", `${commit}:${paths[0]}`))
  if (typeof document !== "object" || document === null || !("paths" in document))
    throw new Error("invalid OpenAPI document")
  const declarations = document.paths
  if (typeof declarations !== "object" || declarations === null || Array.isArray(declarations))
    throw new Error("invalid OpenAPI paths")
  const methods = ["get", "post", "put", "patch", "delete", "head", "options", "trace"]
  const operations = Object.entries(declarations).flatMap(([path, item]) => {
    if (typeof item !== "object" || item === null || Array.isArray(item)) throw new Error("invalid OpenAPI path")
    return Object.entries(item).filter(([method]) => methods.includes(method)).map(([method, operation]) => {
      if (typeof operation !== "object" || operation === null || !("operationId" in operation) ||
          typeof operation.operationId !== "string") throw new Error("invalid OpenAPI operation")
      return { method: method.toUpperCase(), path, operation_id: operation.operationId }
    })
  }).sort(order)
  const audit = git("show", `${commit}:${paths[1]}`)
  const rows = audit.split("\n").filter((line) => /^\| \[x\] /.test(line)).map((line) => {
    // Pipes inside inline code in Notes are content rather than table delimiters.
    const cells = line.match(/`[^`]*`|[^|`]+|\|/g) ?? []
    const fields: string[] = []
    let current = ""
    for (const cell of cells) {
      if (cell !== "|") { current += cell; continue }
      fields.push(current.trim())
      current = ""
    }
    if (fields.length !== 7) throw new Error("invalid audit row")
    const clean = (value: string) => value.replace(/^`(.*)`$/, "$1")
    const label = fields[1].replace(/^\[x\] /, "")
    if (!/^\d{3}[a-z]?(?:–\d{3})?$/.test(label)) throw new Error("invalid audit label")
    return { audit_label: label, method: clean(fields[2]), path: clean(fields[3]),
      operation_id: clean(fields[4]), decision: fields[5], notes: fields[6] }
  })
  const routes = rows.filter((row) => row.method !== "—")
  const auditKeys = new Map(routes.map((row) => [key(row), row]))
  const operationKeys = new Set(operations.map(key))
  const matched = operations.flatMap((operation) => {
    const row = auditKeys.get(key(operation))
    return row ? [{ ...operation, audit_label: row.audit_label, decision: row.decision }] : []
  })
  const openapi_only = operations.filter((operation) => !auditKeys.has(key(operation)))
  const audit_only = routes.filter((row) => !operationKeys.has(key(row))).map((row) => ({
    method: row.method, path: row.path, operation_id: row.operation_id,
    audit_label: row.audit_label, decision: row.decision,
  })).sort(order)
  const audit_non_routes = rows.filter((row) => row.method === "—").map((row) => ({
    audit_label: row.audit_label, decision: row.decision, notes: row.notes,
  }))
  const declared = audit.match(/\*\*Current endpoint count:\*\* (\d+)/)
  if (!declared) throw new Error("missing audit declared endpoint count")
  const output = JSON.stringify({
    schema_version: 1, baseline: { commit }, sources,
    summary: { openapi_operations: operations.length, openapi_paths: Object.keys(declarations).length,
      audit_declared_endpoints: Number(declared[1]), audit_rows: rows.length,
      audit_route_rows: routes.length, audit_non_route_rows: audit_non_routes.length,
      matched: matched.length, openapi_only: openapi_only.length, audit_only: audit_only.length },
    matched, openapi_only, audit_only, audit_non_routes,
    limitations: [
      "Reconciles only the pinned declared OpenAPI snapshot and audit checklist; audit labels and ranges are not operation counts.",
      "Does not establish the assembled server route surface or live HTTP behavior.",
      "Does not establish current consumer usage or Rust implementation parity.",
      "Full M0 remains open; this reconciliation is one baseline deliverable.",
    ],
  }, null, 2) + "\n"
  if (seen.has("--stdout")) {
    process.stdout.write(output)
    return 0
  }
  if (seen.has("--check")) {
    if (!(await Bun.file(destination).exists()) || await Bun.file(destination).text() !== output)
      throw new Error("HTTP reconciliation differs from pinned baseline; regenerate it")
    return 0
  }
  const temporary = join(dirname(destination), `.baseline.http.${crypto.randomUUID()}.tmp`)
  try {
    await Bun.write(temporary, output)
    await rename(temporary, destination)
  } finally {
    await rm(temporary, { force: true })
  }
  return 0
}
try {
  process.exitCode = await main()
} catch (error) {
  console.error(`error: ${error instanceof Error ? error.message.split("\n")[0] : "HTTP reconciliation failed"}`)
  process.exitCode = 1
}
