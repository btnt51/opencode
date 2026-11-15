import { test } from "bun:test"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { existsSync, writeFileSync } from "node:fs"
import path from "node:path"
import { Effect } from "effect"
import { ServerProcess } from "@opencode/server/process"
import { assertCatalogCase, assertPublic, type CaseSummary, type PublicDiagnostic, type PublicIndex } from "./public-contract"

const artifacts = process.env.CG_TEST_ARTIFACTS!
const cwd = process.env.CG_TEST_CWD!
const expected = JSON.parse(await readFile(process.env.CG_EXPECTED_INDEX!, "utf8")) as PublicIndex
const password = "CG_PASSWORD"
const configDirectory = path.join(process.env.OPENCODE_TEST_HOME!, "opencode-config")
const configFile = path.join(configDirectory, "opencode.json")
const phases: Array<{ case: string; status: number | null; body: string }> = []
let serverPort: number | undefined

await mkdir(configDirectory, { recursive: true })
await Bun.write(configFile, "{}")

function recordCheck(diagnostic: PublicDiagnostic) {
  writeFileSync(path.join(artifacts, "last-check.json"), JSON.stringify(diagnostic, null, 2))
  const firstFailure = path.join(artifacts, "first-failure.json")
  if (diagnostic.stage === "failed" && !existsSync(firstFailure)) {
    writeFileSync(firstFailure, JSON.stringify(diagnostic, null, 2))
  }
}

async function persistPhase(phase: { case: string; status: number | null; body: string }) {
  phases.push(phase)
  await writeFile(path.join(artifacts, "full-responses.json"), JSON.stringify(phases, null, 2))
}

async function recordProgress(startedCases: string[], completedCases: string[], summaries: CaseSummary[]) {
  await writeFile(path.join(artifacts, "test-progress.json"), JSON.stringify({ started_cases: startedCases, completed_cases: completedCases, summaries }, null, 2))
}

test("CG01–06 observe the public Config integration catalog", async () => {
  const startedCases: string[] = []
  const completedCases: string[] = []
  const summaries: CaseSummary[] = []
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
    const origin = `http://127.0.0.1:${server.address.port}`
    const cases = [
      { id: "C1", bindings: {}, config: {} },
      { id: "C2", bindings: { DASHSCOPE_API_KEY: "CATALOG_A" }, config: {} },
      { id: "C3", bindings: { DASHSCOPE_API_KEY: "CATALOG_A" }, config: { providers: { alibaba: { name: "CG Alibaba" } } } },
      { id: "C4", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" }, config: { providers: { alibaba: { name: "CG Alibaba", env: ["CG_OVERRIDE"] } } } },
      { id: "C5", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" }, config: { providers: { alibaba: { name: "CG Alibaba", env: [] } } } },
      { id: "C6", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" }, config: { providers: { "cg-owned-provider": { name: "CG Owned" } } } },
      { id: "C7", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" }, config: { providers: { "cg-owned-provider": { name: "CG Owned", env: ["CG_MISSING", "CG_OVERRIDE"] } } } },
    ]

    for (const [index, item] of cases.entries()) {
      startedCases.push(item.id)
      yield* Effect.promise(() => recordProgress(startedCases, completedCases, summaries))
      delete process.env.DASHSCOPE_API_KEY
      delete process.env.CG_OVERRIDE
      delete process.env.CG_MISSING
      Object.assign(process.env, item.bindings)
      if (index > 1) {
        yield* Effect.promise(() => writeFile(configFile, JSON.stringify(item.config)))
        let reload: Response
        try {
          reload = yield* Effect.promise(() => fetch(`${origin}/api/location/reload`, {
            method: "POST",
            headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
            signal: AbortSignal.timeout(30_000),
          }))
        } catch {
          yield* Effect.promise(() => persistPhase({ case: `${item.id}:reload`, status: null, body: "" }))
          assertPublic(item.id, "reload_http_status", null, 204, recordCheck)
          throw new Error(`public contract check failed: ${item.id} reload_http_status`)
        }
        let reloadBody: string
        try {
          reloadBody = yield* Effect.promise(() => reload.text())
        } catch {
          yield* Effect.promise(() => persistPhase({ case: `${item.id}:reload`, status: reload.status, body: "" }))
          assertPublic(item.id, "reload_http_status", reload.status, 204, recordCheck)
          assertPublic(item.id, "reload_response_body_available", false, true, recordCheck)
          throw new Error(`public contract check failed: ${item.id} reload_response_body_available`)
        }
        yield* Effect.promise(() => persistPhase({ case: `${item.id}:reload`, status: reload.status, body: reloadBody }))
        assertPublic(item.id, "reload_http_status", reload.status, 204, recordCheck)
      }

      let response: Response
      try {
        response = yield* Effect.promise(() => fetch(`${origin}/api/integration?location[directory]=${encodeURIComponent(cwd)}`, {
          headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
          signal: AbortSignal.timeout(index === 0 ? 60_000 : 30_000),
        }))
      } catch {
        yield* Effect.promise(() => persistPhase({ case: item.id, status: null, body: "" }))
        assertPublic(item.id, "http_status", null, 200, recordCheck)
        throw new Error(`public contract check failed: ${item.id} http_status`)
      }
      let rawBody: string
      try {
        rawBody = yield* Effect.promise(() => response.text())
      } catch {
        yield* Effect.promise(() => persistPhase({ case: item.id, status: response.status, body: "" }))
        assertPublic(item.id, "response_body_available", false, true, recordCheck)
        throw new Error(`public contract check failed: ${item.id} response_body_available`)
      }
      yield* Effect.promise(() => persistPhase({ case: item.id, status: response.status, body: rawBody }))
      const summary = assertCatalogCase({
        caseId: item.id,
        status: response.status,
        rawBody,
        index: expected,
        bindings: item.bindings,
        directory: cwd,
        record: recordCheck,
      })
      summaries.push(summary)
      completedCases.push(item.id)
      yield* Effect.promise(() => recordProgress(startedCases, completedCases, summaries))
    }
    return { completedCases }
  })

  let completedCases: string[] = []
  let succeeded = false
  let observationFailed = false
  let closeStartEpochMs: number | undefined
  const recordCloseStart = () => {
    closeStartEpochMs = Date.now()
    writeFileSync(path.join(artifacts, "scope-close-start.json"), JSON.stringify({ startedAtEpochMs: closeStartEpochMs }))
  }
  const recordCloseEnd = () => writeFileSync(path.join(artifacts, "scope-close-end.json"), JSON.stringify({ endedAtEpochMs: Date.now(), succeeded }))
  try {
    completedCases = (await Effect.runPromise(program.pipe(Effect.ensuring(Effect.sync(recordCloseStart)), Effect.scoped))).completedCases
    succeeded = true
  } catch {
    observationFailed = true
  } finally {
    recordCloseEnd()
  }
  const elapsedMs = closeStartEpochMs === undefined ? 0 : Date.now() - closeStartEpochMs
  await writeFile(path.join(artifacts, "scope-outcome.json"), JSON.stringify({ settled: true, succeeded, elapsedMs }))
  let cleanupChecksPassed = true
  try {
    assertPublic("CG06", "scope_close_elapsed_ms", elapsedMs <= 10_000, true, recordCheck)
  } catch {
    cleanupChecksPassed = false
  }
  if (!observationFailed) {
    try {
      assertPublic("CG06", "completed_cases", completedCases, ["C1", "C2", "C3", "C4", "C5", "C6", "C7"], recordCheck)
    } catch {
      cleanupChecksPassed = false
    }
  }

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
  try {
    assertPublic("CG06", "listener_closed", listenerClosed, true, recordCheck)
  } catch {
    cleanupChecksPassed = false
  }
  if (observationFailed || !cleanupChecksPassed) throw new Error("public scoped observation failed; see retained first public diagnostic")
  await writeFile(path.join(artifacts, "public-verdict.json"), JSON.stringify({ completedCases, scopeClosureSucceeded: succeeded, scopeClosureElapsedMs: elapsedMs, serverListenerClosed: listenerClosed, summaries }, null, 2))
})
