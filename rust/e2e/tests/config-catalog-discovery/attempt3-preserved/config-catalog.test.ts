import { expect, test } from "bun:test"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { writeFileSync } from "node:fs"
import path from "node:path"
import { Effect } from "effect"
import { ServerProcess } from "@opencode/server/process"

const artifacts = process.env.CG_TEST_ARTIFACTS!
const cwd = process.env.CG_TEST_CWD!
const expected = JSON.parse(await readFile(process.env.CG_EXPECTED_INDEX!, "utf8"))
const password = "CG_PASSWORD"
const configDirectory = path.join(process.env.OPENCODE_TEST_HOME!, "opencode-config")
const configFile = path.join(configDirectory, "opencode.json")
const phases: Array<{ case: string; status: number | null; body: string }> = []
let serverPort: number | undefined
let scopeOutcome: { completed: boolean; elapsedMs: number; succeeded: boolean } | undefined

await mkdir(configDirectory, { recursive: true })
await Bun.write(configFile, "{}")

async function persistPhase(phase: { case: string; status: number | null; body: string }) {
  phases.push(phase)
  await writeFile(path.join(artifacts, "full-responses.json"), JSON.stringify(phases, null, 2))
}

async function recordProgress(startedCases: string[], completedCases: string[]) {
  await writeFile(path.join(artifacts, "test-progress.json"), JSON.stringify({ started_cases: startedCases, completed_cases: completedCases }, null, 2))
}

test("CG01–06 observe the public Config integration catalog", async () => {
  const startedCases: string[] = []
  const completedCases: string[] = []
  const program = Effect.gen(function* () {
    const server = yield* ServerProcess.start<never, never>({
      hostname: "127.0.0.1",
      port: 0,
      password,
      database: { path: ":memory:" },
      models: { fetch: false, snapshot: true },
      config: { directory: configDirectory, file: configFile, project: false },
      fs: { filewatcher: false, fff: false },
    })
    serverPort = server.address.port
    const origin = `http://127.0.0.1:${serverPort}`
    const bindings = [
      {},
      { DASHSCOPE_API_KEY: "CATALOG_A" },
      { DASHSCOPE_API_KEY: "CATALOG_A" },
      { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" },
      { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" },
      { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" },
      { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" },
    ]
    const configs = [
      {},
      {},
      { providers: { alibaba: { name: "CG Alibaba" } } },
      { providers: { alibaba: { name: "CG Alibaba", env: ["CG_OVERRIDE"] } } },
      { providers: { alibaba: { name: "CG Alibaba", env: [] } } },
      { providers: { "cg-owned-provider": { name: "CG Owned" } } },
      { providers: { "cg-owned-provider": { name: "CG Owned", env: ["CG_MISSING", "CG_OVERRIDE"] } } },
    ]
    const cases = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]
    const baseline = [...expected.catalog, ...expected.builtin_extras]

    for (const [index, caseId] of cases.entries()) {
      startedCases.push(caseId)
      yield* Effect.promise(() => recordProgress(startedCases, completedCases))
      delete process.env.DASHSCOPE_API_KEY
      delete process.env.CG_OVERRIDE
      delete process.env.CG_MISSING
      Object.assign(process.env, bindings[index])
      if (index > 1) {
        yield* Effect.promise(() => writeFile(configFile, JSON.stringify(configs[index])))
        const reload = yield* Effect.promise(async () => {
          try {
            return await fetch(`${origin}/api/location/reload`, {
              method: "POST",
              headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
              signal: AbortSignal.timeout(30_000),
            })
          } catch {
            await persistPhase({ case: `${caseId}:reload`, status: null, body: "" })
            throw new Error(`${caseId} reload request failed`)
          }
        })
        const reloadBody = yield* Effect.promise(async () => {
          try {
            return await reload.text()
          } catch {
            await persistPhase({ case: `${caseId}:reload`, status: reload.status, body: "" })
            throw new Error(`${caseId} reload response body was unavailable`)
          }
        })
        yield* Effect.promise(() => persistPhase({ case: `${caseId}:reload`, status: reload.status, body: reloadBody }))
        expect(reload.status, `${caseId} reload status`).toBe(204)
      }

      const response = yield* Effect.promise(async () => {
        try {
          return await fetch(`${origin}/api/integration?location[directory]=${encodeURIComponent(cwd)}`, {
            headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
            signal: AbortSignal.timeout(index === 0 ? 60_000 : 30_000),
          })
        } catch {
          await persistPhase({ case: caseId, status: null, body: "" })
          throw new Error(`${caseId} integration request failed`)
        }
      })
      const rawBody = yield* Effect.promise(async () => {
        try {
          return await response.text()
        } catch {
          await persistPhase({ case: caseId, status: response.status, body: "" })
          throw new Error(`${caseId} integration response body was unavailable`)
        }
      })
      yield* Effect.promise(() => persistPhase({ case: caseId, status: response.status, body: rawBody }))
      expect(response.status, `${caseId} integration status`).toBe(200)

      let result: { location: { directory: string }; data: Array<{ id: string; name: string; methods: Array<Record<string, unknown>>; connections: Array<Record<string, unknown>> }> }
      try {
        result = JSON.parse(rawBody)
      } catch {
        throw new Error(`${caseId} integration response was not JSON`)
      }
      expect(result).toMatchObject({ location: { directory: expect.any(String) }, data: expect.any(Array) })
      expect(result.location.directory, `${caseId} location`).toBe(cwd)
      expect(result.data.every((entry) => typeof entry.id === "string" && typeof entry.name === "string" && Array.isArray(entry.methods) && Array.isArray(entry.connections)), `${caseId} IntegrationInfo shape`).toBe(true)

      const contracts = baseline.map((entry: any) => ({ ...entry }))
      if (caseId === "C4") contracts.find((entry: any) => entry.id === "alibaba").env_method = { kind: "present", names: ["CG_OVERRIDE"] }
      if (caseId === "C5") contracts.find((entry: any) => entry.id === "alibaba").env_method = { kind: "present", names: [] }
      if (caseId === "C6" || caseId === "C7") contracts.push(expected.custom_projection[caseId])

      for (const contract of contracts) {
        const entry = result.data.find((candidate) => candidate.id === contract.id)
        expect(Boolean(entry), `${caseId} ${contract.id} presence`).toBe(contract.expected_presence)
        if (!entry) continue
        const environmentMethod = entry.methods.find((method) => method.type === "env") as { type: string; names: string[] } | undefined
        expect(environmentMethod ? { kind: "present", names: environmentMethod.names } : { kind: "absent" }, `${caseId} ${contract.id} env declaration`).toEqual(contract.env_method)
        expect(entry.methods.some((method) => method.type === "key"), `${caseId} ${contract.id} key declaration`).toBe(contract.key_present)
        expect(entry.methods.filter((method) => method.type === "oauth").map((method) => method.id).sort(), `${caseId} ${contract.id} OAuth IDs`).toEqual([...contract.oauth_ids].sort())
        expect(entry.methods.filter((method) => method.type === "command").map((method) => method.id).sort(), `${caseId} ${contract.id} command IDs`).toEqual([...contract.command_ids].sort())
        const expectedConnections = contract.env_method.kind === "present"
          ? contract.env_method.names.filter((name: string) => bindings[index][name] !== undefined).map((name: string) => ({ type: "env", name }))
          : []
        const actualConnections = entry.connections.map((connection) => connection.type === "env"
          ? { type: "env", name: connection.name }
          : { type: "credential", id: connection.id, method: connection.method })
        const order = (left: Record<string, unknown>, right: Record<string, unknown>) => JSON.stringify(left).localeCompare(JSON.stringify(right))
        expect(actualConnections.sort(order), `${caseId} ${contract.id} connections`).toEqual(expectedConnections.sort(order))
      }

      const unindexed = result.data.filter((entry) => !contracts.some((contract: any) => contract.id === entry.id)).map((entry) => entry.id)
      yield* Effect.promise(() => writeFile(path.join(artifacts, `${caseId}-unindexed-response-ids.json`), JSON.stringify(unindexed, null, 2)))
      if (["C3", "C4", "C5"].includes(caseId)) expect(result.data.find((entry) => entry.id === "alibaba")?.name).toBe("CG Alibaba")
      if (["C6", "C7"].includes(caseId)) {
        expect(result.data.find((entry) => entry.id === "alibaba")?.name).toBe(expected.baseline_alibaba_name)
        expect(result.data.find((entry) => entry.id === "cg-owned-provider")?.name).toBe("CG Owned")
      }
      completedCases.push(caseId)
      yield* Effect.promise(() => recordProgress(startedCases, completedCases))
    }

    const result = { port: server.address.port, completedCases }
    return result
  })

  let run: { port: number; completedCases: string[] } | undefined
  let failure = false
  let closeStart: number | undefined
  let closeSucceeded = false
  const recordCloseStart = () => {
    closeStart = Date.now()
    writeFileSync(path.join(artifacts, "scope-close-start.json"), JSON.stringify({ startedAtEpochMs: closeStart }))
  }
  const recordCloseEnd = () => writeFileSync(path.join(artifacts, "scope-close-end.json"), JSON.stringify({ endedAtEpochMs: Date.now(), succeeded: closeSucceeded }))
  try {
    run = await Effect.runPromise(program.pipe(
      Effect.ensuring(Effect.sync(recordCloseStart)),
      Effect.scoped,
    ))
    closeSucceeded = true
  } catch {
    failure = true
  } finally {
    recordCloseEnd()
  }
  scopeOutcome = { completed: true, elapsedMs: closeStart === undefined ? 0 : Date.now() - closeStart, succeeded: closeSucceeded }
  await writeFile(path.join(artifacts, "scope-outcome.json"), JSON.stringify(scopeOutcome, null, 2))
  expect(scopeOutcome.elapsedMs, "Effect.scoped completion time").toBeLessThanOrEqual(10_000)

  let listenerClosed: boolean | null = null
  if (serverPort !== undefined) {
    try {
      await fetch(`http://127.0.0.1:${serverPort}/api/integration`, { signal: AbortSignal.timeout(1_000) })
      listenerClosed = false
    } catch {
      listenerClosed = true
    }
  }
  await writeFile(path.join(artifacts, "listener-cleanup.json"), JSON.stringify({ serverListenerClosed: listenerClosed }))
  if (failure) throw new Error("public observation failed; sanitized public result is in the retained artifacts")
  expect(run?.completedCases).toEqual(["C1", "C2", "C3", "C4", "C5", "C6", "C7"])
  expect(phases.filter((phase) => phase.case.endsWith(":reload")).map((phase) => phase.status)).toEqual([204, 204, 204, 204, 204])
  expect(listenerClosed, "server listener closed after scope exit").toBe(true)
  await writeFile(path.join(artifacts, "public-verdict.json"), JSON.stringify({ cases: run?.completedCases, scopeClosureSucceeded: closeSucceeded, scopeClosureElapsedMs: scopeOutcome.elapsedMs, serverListenerClosed: listenerClosed }, null, 2))
})
