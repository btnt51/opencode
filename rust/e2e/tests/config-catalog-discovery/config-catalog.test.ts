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
  const cleanupCheck = diagnostic.case === "CG06"
  writeFileSync(path.join(artifacts, cleanupCheck ? "cleanup-last-check.json" : "last-check.json"), JSON.stringify(diagnostic, null, 2))
  if (diagnostic.stage === "failed") {
    const failureFile = path.join(artifacts, cleanupCheck ? "cleanup-failure.json" : "first-failure.json")
    if (!existsSync(failureFile)) writeFileSync(failureFile, JSON.stringify(diagnostic, null, 2))
  }
}

async function persistPhase(phase: { case: string; status: number | null; body: string }) {
  phases.push(phase)
  await writeFile(path.join(artifacts, "full-responses.json"), JSON.stringify(phases, null, 2))
}

async function recordProgress(startedCases: string[], completedCases: string[], summaries: CaseSummary[], operation: { case: string; stage: string }) {
  await writeFile(path.join(artifacts, "test-progress.json"), JSON.stringify({ started_cases: startedCases, completed_cases: completedCases, summaries, operation }, null, 2))
}

test("CG01–06 observe the public Config integration catalog", async () => {
  const startedCases: string[] = []
  const caseCompletions: string[] = []
  const summaries: CaseSummary[] = []
  const operation = { case: "", stage: "server_start" }
  const program = Effect.gen(function* () {
    operation.case = ""
    operation.stage = "server_start"
    yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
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
      operation.case = item.id
      operation.stage = "set_case_bindings"
      yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
      delete process.env.DASHSCOPE_API_KEY
      delete process.env.CG_OVERRIDE
      delete process.env.CG_MISSING
      Object.assign(process.env, item.bindings)
      if (index > 1) {
        operation.stage = "write_complete_config"
        yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
        yield* Effect.promise(() => writeFile(configFile, JSON.stringify(item.config)))
        let reload: Response
        try {
          operation.stage = "reload_http"
          yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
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
          operation.stage = "read_reload_response"
          yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
          reloadBody = yield* Effect.promise(() => reload.text())
        } catch {
          yield* Effect.promise(() => persistPhase({ case: `${item.id}:reload`, status: reload.status, body: "" }))
          assertPublic(item.id, "reload_http_status", reload.status, 204, recordCheck)
          assertPublic(item.id, "reload_response_body_available", false, true, recordCheck)
          throw new Error(`public contract check failed: ${item.id} reload_response_body_available`)
        }
        yield* Effect.promise(() => persistPhase({ case: `${item.id}:reload`, status: reload.status, body: reloadBody }))
        operation.stage = "assert_reload_status"
        yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
        assertPublic(item.id, "reload_http_status", reload.status, 204, recordCheck)
      }

      let response: Response
      try {
        operation.stage = "get_integration_http"
        yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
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
        operation.stage = "read_integration_response"
        yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
        rawBody = yield* Effect.promise(() => response.text())
      } catch {
        yield* Effect.promise(() => persistPhase({ case: item.id, status: response.status, body: "" }))
        assertPublic(item.id, "response_body_available", false, true, recordCheck)
        throw new Error(`public contract check failed: ${item.id} response_body_available`)
      }
      yield* Effect.promise(() => persistPhase({ case: item.id, status: response.status, body: rawBody }))
      operation.stage = "assert_catalog_projection"
      yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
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
      caseCompletions.push(item.id)
      operation.stage = "case_complete"
      yield* Effect.promise(() => recordProgress(startedCases, caseCompletions, summaries, operation))
    }
    return { completedCases: caseCompletions }
  })

  let completedCases: string[] = []
  let succeeded = false
  let observationFailed = false
  let ownErrorCategory: string | undefined
  let closeStartEpochMs: number | undefined
  let closeEndEpochMs: number | undefined
  let closeMarkerWriteFailed = false
  const recordCloseStart = () => {
    const startedAtEpochMs = Date.now()
    try {
      writeFileSync(path.join(artifacts, "scope-close-start.json"), JSON.stringify({ startedAtEpochMs }))
      closeStartEpochMs = startedAtEpochMs
    } catch {
      closeMarkerWriteFailed = true
      throw new Error("scope close start marker write failed")
    }
  }
  const recordCloseEnd = () => {
    const endedAtEpochMs = Date.now()
    try {
      writeFileSync(path.join(artifacts, "scope-close-end.json"), JSON.stringify({ endedAtEpochMs, succeeded }))
      closeEndEpochMs = Date.now()
    } catch {
      closeMarkerWriteFailed = true
    }
  }
  operation.case = "CG06"
  operation.stage = "scope_closure"
  try {
    completedCases = (await Effect.runPromise(program.pipe(Effect.ensuring(Effect.sync(recordCloseStart)), Effect.scoped))).completedCases
    succeeded = true
  } catch (error) {
    observationFailed = true
    ownErrorCategory = error instanceof Error ? "unexpected_error" : typeof error === "string" ? "unexpected_string" : "unexpected_value"
    const diagnostic = { case: operation.case, stage: operation.stage, category: ownErrorCategory }
    writeFileSync(path.join(artifacts, "own-error.json"), JSON.stringify(diagnostic, null, 2))
    const failureFile = path.join(artifacts, operation.case === "CG06" ? "cleanup-failure.json" : "first-failure.json")
    if (!existsSync(failureFile)) writeFileSync(failureFile, JSON.stringify(diagnostic, null, 2))
  } finally {
    recordCloseEnd()
  }
  const markersPresent = closeStartEpochMs !== undefined && closeEndEpochMs !== undefined
  const elapsedMs = markersPresent ? closeEndEpochMs - closeStartEpochMs : null
  await writeFile(path.join(artifacts, "scope-outcome.json"), JSON.stringify({ settled: true, succeeded, closeStartPresent: closeStartEpochMs !== undefined, closeEndPresent: closeEndEpochMs !== undefined, markerWriteFailed: closeMarkerWriteFailed, elapsedMs }))
  let cleanupChecksPassed = true
  try {
    assertPublic("CG06", "scope_close_markers_present", markersPresent, true, recordCheck)
  } catch {
    cleanupChecksPassed = false
  }
  if (markersPresent) {
    try {
      assertPublic("CG06", "scope_close_elapsed_ms", elapsedMs !== null && elapsedMs <= 10_000, true, recordCheck)
    } catch {
      cleanupChecksPassed = false
    }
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
  if (observationFailed || !cleanupChecksPassed) throw new Error(`public scoped observation failed${ownErrorCategory ? ` (${ownErrorCategory})` : ""}; see retained diagnostics`)
  await writeFile(path.join(artifacts, "public-verdict.json"), JSON.stringify({ completedCases, scopeClosureSucceeded: succeeded, scopeClosureElapsedMs: elapsedMs, serverListenerClosed: listenerClosed, summaries }, null, 2))
})
