import { isDeepStrictEqual } from "node:util"

export type EnvProjection = { kind: "absent" } | { kind: "present"; names: string[] }

export type ProviderProjection = {
  id: string
  expected_presence: boolean
  env_method: EnvProjection
  key_present: boolean
  oauth_ids: string[]
  command_ids: string[]
}

export type PublicIndex = {
  catalog: ProviderProjection[]
  builtin_extras: ProviderProjection[]
  baseline_alibaba_name: string
  custom_projection: { C6: ProviderProjection; C7: ProviderProjection }
}

export type IntegrationMethod =
  | { type: "env"; names: string[] }
  | { type: "key"; label?: string; form?: unknown }
  | { type: "oauth"; id: string; label: string; form?: unknown }
  | { type: "command"; id: string; label: string; command: string[] }

export type IntegrationConnection =
  | { type: "env"; name: string }
  | { type: "credential"; id: string; label: string; method: "key" | "oauth" }

export type IntegrationInfo = {
  id: string
  name: string
  metadata?: unknown
  methods: IntegrationMethod[]
  connections: IntegrationConnection[]
}

export type IntegrationResponse = {
  location: { directory: string }
  data: IntegrationInfo[]
}

export type PublicDiagnostic = {
  case: string
  check: string
  stage: "before-assert" | "passed" | "failed"
  actual: unknown
  expected: unknown
}

export type CaseSummary = {
  case: string
  http_status: number | null
  projected_entries: number
  unindexed_ids: string[]
  completed: boolean
}

export type DiagnosticWriter = (diagnostic: PublicDiagnostic) => void

export function assertPublic(caseId: string, check: string, actual: unknown, expected: unknown, record: DiagnosticWriter) {
  record({ case: caseId, check, stage: "before-assert", actual, expected })
  if (!isDeepStrictEqual(actual, expected)) {
    record({ case: caseId, check, stage: "failed", actual, expected })
    throw new Error(`public contract check failed: ${caseId} ${check}`)
  }
  record({ case: caseId, check, stage: "passed", actual, expected })
}

export function assertCatalogCase(input: {
  caseId: string
  status: number | null
  rawBody: string
  index: PublicIndex
  bindings: Record<string, string>
  directory: string
  record: DiagnosticWriter
}): CaseSummary {
  assertPublic(input.caseId, "http_status", input.status, 200, input.record)

  let parsed: unknown
  try {
    parsed = JSON.parse(input.rawBody)
  } catch {
    assertPublic(input.caseId, "json_response", { valid: false, length: input.rawBody.length }, { valid: true }, input.record)
    throw new Error(`public contract check failed: ${input.caseId} json_response`)
  }

  assertPublic(input.caseId, "integration_response_schema", summarizeResponseSchema(parsed), {
    location_directory: "string",
    data: "array",
    entries: "IntegrationInfo[]",
  }, input.record)
  const response = parsed as IntegrationResponse
  assertPublic(input.caseId, "location_directory", response.location.directory, input.directory, input.record)

  const expectedEntries = [...input.index.catalog, ...input.index.builtin_extras].map((entry) => ({ ...entry }))
  if (input.caseId === "C4") {
    const alibaba = expectedEntries.find((entry) => entry.id === "alibaba")
    if (alibaba) alibaba.env_method = { kind: "present", names: ["CG_OVERRIDE"] }
  }
  if (input.caseId === "C5") {
    const alibaba = expectedEntries.find((entry) => entry.id === "alibaba")
    if (alibaba) alibaba.env_method = { kind: "present", names: [] }
  }
  if (input.caseId === "C6" || input.caseId === "C7") expectedEntries.push(input.index.custom_projection[input.caseId])

  for (const expected of expectedEntries) {
    const found = response.data.find((entry) => entry.id === expected.id)
    assertPublic(input.caseId, `${expected.id}.presence`, Boolean(found), expected.expected_presence, input.record)
    if (!found) continue

    const environment = found.methods.find((method) => method.type === "env")
    assertPublic(input.caseId, `${expected.id}.env_method`, environment ? { kind: "present", names: environment.names } : { kind: "absent" }, expected.env_method, input.record)
    assertPublic(input.caseId, `${expected.id}.key_present`, found.methods.some((method) => method.type === "key"), expected.key_present, input.record)
    assertPublic(input.caseId, `${expected.id}.oauth_ids`, found.methods.filter((method) => method.type === "oauth").map((method) => method.id).sort(), [...expected.oauth_ids].sort(), input.record)
    assertPublic(input.caseId, `${expected.id}.command_ids`, found.methods.filter((method) => method.type === "command").map((method) => method.id).sort(), [...expected.command_ids].sort(), input.record)
    const expectedConnections = expected.env_method.kind === "present"
      ? expected.env_method.names.filter((name) => input.bindings[name] !== undefined).map((name) => ({ type: "env", name }))
      : []
    const actualConnections = found.connections.map((connection) => connection.type === "env"
      ? { type: "env", name: connection.name }
      : { type: "credential", id: connection.id, method: connection.method })
    const canonical = (left: Record<string, unknown>, right: Record<string, unknown>) => JSON.stringify(left).localeCompare(JSON.stringify(right))
    assertPublic(input.caseId, `${expected.id}.connections`, actualConnections.sort(canonical), expectedConnections.sort(canonical), input.record)
  }

  const unindexedIds = response.data.filter((entry) => !expectedEntries.some((expected) => expected.id === entry.id)).map((entry) => entry.id).sort()
  assertPublic(input.caseId, "unindexed_ids_empty", unindexedIds, [], input.record)
  if (["C3", "C4", "C5"].includes(input.caseId)) {
    assertPublic(input.caseId, "alibaba_custom_name", response.data.find((entry) => entry.id === "alibaba")?.name, "CG Alibaba", input.record)
  }
  if (["C6", "C7"].includes(input.caseId)) {
    assertPublic(input.caseId, "alibaba_baseline_name", response.data.find((entry) => entry.id === "alibaba")?.name, input.index.baseline_alibaba_name, input.record)
    assertPublic(input.caseId, "custom_provider_name", response.data.find((entry) => entry.id === "cg-owned-provider")?.name, "CG Owned", input.record)
  }

  return { case: input.caseId, http_status: input.status, projected_entries: expectedEntries.length, unindexed_ids: unindexedIds, completed: true }
}

function summarizeResponseSchema(value: unknown) {
  if (!isRecord(value)) return { location_directory: "missing", data: typeof value, entries: "invalid" }
  const location = isRecord(value.location) ? value.location : undefined
  if (!location || typeof location.directory !== "string" || !Array.isArray(value.data)) {
    return { location_directory: location ? typeof location.directory : "missing", data: Array.isArray(value.data) ? "array" : typeof value.data, entries: "invalid" }
  }
  const entriesValid = value.data.every((entry) => isRecord(entry)
    && typeof entry.id === "string"
    && typeof entry.name === "string"
    && Array.isArray(entry.methods)
    && entry.methods.every(isIntegrationMethod)
    && Array.isArray(entry.connections)
    && entry.connections.every(isIntegrationConnection))
  return { location_directory: "string", data: "array", entries: entriesValid ? "IntegrationInfo[]" : "invalid" }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}

function isIntegrationMethod(value: unknown): value is IntegrationMethod {
  if (!isRecord(value) || typeof value.type !== "string") return false
  if (value.type === "env") return Array.isArray(value.names) && value.names.every((name) => typeof name === "string")
  if (value.type === "key") return true
  if (value.type === "oauth") return typeof value.id === "string" && typeof value.label === "string"
  if (value.type === "command") return typeof value.id === "string" && typeof value.label === "string" && Array.isArray(value.command) && value.command.every((part) => typeof part === "string")
  return false
}

function isIntegrationConnection(value: unknown): value is IntegrationConnection {
  if (!isRecord(value) || typeof value.type !== "string") return false
  if (value.type === "env") return typeof value.name === "string"
  if (value.type === "credential") return typeof value.id === "string" && typeof value.label === "string" && (value.method === "key" || value.method === "oauth")
  return false
}
