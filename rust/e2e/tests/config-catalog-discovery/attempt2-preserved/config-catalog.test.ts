import { afterAll, expect, test } from "bun:test"
import { mkdir, readFile, writeFile } from "node:fs/promises"
import path from "node:path"
import { Effect } from "effect"
import { ServerProcess } from "@opencode/server/process"

const artifacts = process.env.CG_TEST_ARTIFACTS!
const cwd = process.env.CG_TEST_CWD!
const expected = JSON.parse(await readFile(process.env.CG_EXPECTED_INDEX!, "utf8"))
const password = "CG_PASSWORD"
const configDirectory = path.join(process.env.OPENCODE_TEST_HOME!, "opencode-config")
const configFile = path.join(configDirectory, "opencode.json")
const phases: Array<{ case: string; status: number | null; body: string; parsed?: unknown; error?: string }> = []
let serverPort: number | undefined

await mkdir(configDirectory, { recursive: true })
await Bun.write(configFile, "{}")

test("CG01–06 boot and observe the public Config integration catalog", async () => {
  const run = await Effect.runPromise(Effect.gen(function* () {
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
    const results = yield* Effect.promise(async () => {
      const collected = []
      const cases = [
        { id: "C1", config: {}, bindings: {} },
        { id: "C2", config: {}, bindings: { DASHSCOPE_API_KEY: "CATALOG_A" } },
        { id: "C3", config: { providers: { alibaba: { name: "CG Alibaba" } } }, bindings: { DASHSCOPE_API_KEY: "CATALOG_A" } },
        { id: "C4", config: { providers: { alibaba: { name: "CG Alibaba", env: ["CG_OVERRIDE"] } } }, bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
        { id: "C5", config: { providers: { alibaba: { name: "CG Alibaba", env: [] } } }, bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
        { id: "C6", config: { providers: { "cg-owned-provider": { name: "CG Owned" } } }, bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
        { id: "C7", config: { providers: { "cg-owned-provider": { name: "CG Owned", env: ["CG_MISSING", "CG_OVERRIDE"] } } }, bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
      ]

      for (const item of cases) {
        delete process.env.DASHSCOPE_API_KEY
        delete process.env.CG_OVERRIDE
        delete process.env.CG_MISSING
        Object.assign(process.env, item.bindings)
        if (item.id !== "C1" && item.id !== "C2") {
          await writeFile(configFile, JSON.stringify(item.config))
          const reload = await fetch(`${origin}/api/location/reload`, {
            method: "POST",
            headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
            signal: AbortSignal.timeout(30_000),
          })
          phases.push({ case: `${item.id}:reload`, status: reload.status, body: await reload.text() })
        }

        try {
          const response = await fetch(`${origin}/api/integration?location[directory]=${encodeURIComponent(cwd)}`, {
            headers: { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` },
            signal: AbortSignal.timeout(item.id === "C1" ? 60_000 : 30_000),
          })
          const body = await response.text()
          let parsed
          try { parsed = JSON.parse(body) } catch {}
          phases.push({ case: item.id, status: response.status, body, parsed })
          collected.push({ case: item.id, config: item.config, bindings: item.bindings, status: response.status, parsed })
        } catch (error) {
          phases.push({ case: item.id, status: null, body: "", error: "HTTP request failed" })
          collected.push({ case: item.id, config: item.config, bindings: item.bindings, status: null })
        }
      }
      await writeFile(path.join(artifacts, "full-responses.json"), JSON.stringify(phases, null, 2))
      return collected
    })
    return { results, port: server.address.port }
  }).pipe(Effect.scoped))

  const baseline = [...expected.catalog, ...expected.builtin_extras]
  const cases = [
    { id: "C1", bindings: {} },
    { id: "C2", bindings: { DASHSCOPE_API_KEY: "CATALOG_A" } },
    { id: "C3", bindings: { DASHSCOPE_API_KEY: "CATALOG_A" } },
    { id: "C4", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
    { id: "C5", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
    { id: "C6", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
    { id: "C7", bindings: { DASHSCOPE_API_KEY: "CATALOG_A", CG_OVERRIDE: "OVERRIDE_A" } },
  ]

  expect(results).toHaveLength(cases.length)
  for (const [index, item] of cases.entries()) {
    const observed = results[index]
    expect(observed.case).toBe(item.id)
    expect(observed.status).toBe(200)
    expect(phases.find((phase) => phase.case === item.id)?.status).toBe(200)
    const response = observed.parsed as { location: { directory: string }; data: Array<{ id: string; name: string; methods: Array<Record<string, unknown>>; connections: Array<Record<string, unknown>> }> }
    expect(response.location.directory).toBe(cwd)
    const expectedItems = baseline.map((entry: any) => ({ ...entry }))
    if (item.id === "C4") expectedItems.find((entry: any) => entry.id === "alibaba").env_method = { kind: "present", names: ["CG_OVERRIDE"] }
    if (item.id === "C5") expectedItems.find((entry: any) => entry.id === "alibaba").env_method = { kind: "present", names: [] }
    if (item.id === "C6" || item.id === "C7") expectedItems.push(expected.custom_projection[item.id])

    for (const contract of expectedItems) {
      const entry = response.data.find((candidate) => candidate.id === contract.id)
      expect(Boolean(entry), `${item.id} ${contract.id} presence`).toBe(contract.expected_presence)
      if (!entry) continue
      const methods = entry.methods
      const envMethod = methods.find((method) => method.type === "env") as { type: string; names: string[] } | undefined
      expect(envMethod ? { kind: "present", names: envMethod.names } : { kind: "absent" }, `${item.id} ${contract.id} env declaration`).toEqual(contract.env_method)
      expect(methods.some((method) => method.type === "key"), `${item.id} ${contract.id} key declaration`).toBe(contract.key_present)
      expect(methods.filter((method) => method.type === "oauth").map((method) => method.id).sort(), `${item.id} ${contract.id} OAuth IDs`).toEqual([...contract.oauth_ids].sort())
      expect(methods.filter((method) => method.type === "command").map((method) => method.id).sort(), `${item.id} ${contract.id} command IDs`).toEqual([...contract.command_ids].sort())
      const expectedConnections = contract.env_method.kind === "present"
        ? contract.env_method.names.filter((name: string) => item.bindings[name] !== undefined).map((name: string) => ({ type: "env", name }))
        : []
      expect(entry.connections.map((connection) => connection.type === "env" ? { type: "env", name: connection.name } : { type: "credential", id: connection.id, method: connection.method }).sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b))), `${item.id} ${contract.id} connections`).toEqual(expectedConnections.sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b))))
    }

    const extras = response.data.filter((entry) => !expectedItems.some((contract: any) => contract.id === entry.id)).map((entry) => entry.id)
    await writeFile(path.join(artifacts, `${item.id}-unindexed-response-ids.json`), JSON.stringify(extras, null, 2))
    if (item.id === "C3" || item.id === "C4" || item.id === "C5") expect(response.data.find((entry) => entry.id === "alibaba")?.name).toBe("CG Alibaba")
    if (item.id === "C6" || item.id === "C7") expect(response.data.find((entry) => entry.id === "alibaba")?.name).toBe(expected.baseline_alibaba_name)
    if (item.id === "C6" || item.id === "C7") expect(response.data.find((entry) => entry.id === "cg-owned-provider")?.name).toBe("CG Owned")
  }

  expect(phases.filter((phase) => phase.case.endsWith(":reload")).map((phase) => phase.status)).toEqual([204, 204, 204, 204, 204])
  try {
    await fetch(`http://127.0.0.1:${run.port}/api/integration`, { signal: AbortSignal.timeout(1_000) })
    throw new Error("server listener remained open after scope exit")
  } catch (error) {
    if (error instanceof Error && error.message === "server listener remained open after scope exit") throw error
  }
  await writeFile(path.join(artifacts, "public-verdict.json"), JSON.stringify({ cases: cases.map((item) => item.id), serverListenerClosed: true }, null, 2))
})

afterAll(async () => {
  if (phases.length) await writeFile(path.join(artifacts, "full-responses.json"), JSON.stringify(phases, null, 2))
})
