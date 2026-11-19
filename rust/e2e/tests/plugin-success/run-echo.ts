import { createHash } from "node:crypto"
import { readFile, writeFile } from "node:fs/promises"
import path from "node:path"

const started = Date.now()
const mode = process.argv[2]
const expectedHashes = {
  promise: "63ea8fff287df21a4ec870f8d99bd2a885b9dac7905c69b70886f8ece7f69ac7",
  effect: "f6a155259c2cfe9707b49dfa89266531b48ebfce9bf61261330acc9f75e7f115",
}
const cwd = process.cwd()
const workspaceDir = path.resolve(cwd, "workspace")
const configDir = path.resolve(cwd, "config")
const location = { directory: workspaceDir }
const fixturePath = path.resolve(cwd, "fixture.ts")
const lifecyclePath = path.resolve(cwd, "lifecycle.jsonl")
const resultPath = path.resolve(cwd, "result.json")
const markerPath = path.resolve(workspaceDir, "cleanup-marker")
let phase = "setup"
let output: unknown
let activated = false
let markerCheck = false
let beforeHash: string | undefined
let afterHash: string | undefined
let failure: { name: string; message: string } | undefined
let primaryErrorPhase: string | undefined

function hash(bytes: Uint8Array) {
  return createHash("sha256").update(bytes).digest("hex")
}

async function record(event: string) {
  await writeFile(
    lifecyclePath,
    `${JSON.stringify({ event, pid: process.pid, at: new Date().toISOString() })}\n`,
    { flag: "a" },
  )
}

async function runPromise() {
  const [{ OpenCode }, { Rpc }, fixtureModule] = await Promise.all([
    import("@opencode/sdk"),
    import("@opencode/plugin"),
    import("./fixture.ts"),
  ])
  const fixture = fixtureModule.default
  const sdk = await OpenCode.create({
    database: { path: ":memory:" },
    config: { directory: configDir, project: false, content: "{}" },
    models: { fetch: false },
    fs: { filewatcher: false, fff: false },
  })
  try {
    phase = "plugin-registration"
    await sdk.plugin(fixture)
    const deadline = Date.now() + 20_000
    while (Date.now() < deadline) {
      const rows = (await sdk.plugin.list({ location })).data
      if (rows.some((row) => row.id === "fixture.m1c.legacy" && row.state.status === "active")) {
        activated = true
        break
      }
      await new Promise((resolve) => setTimeout(resolve, 100))
    }
    if (!activated) throw new Error("plugin activation timed out")
    phase = "echo"
    output = await sdk.rpc(
      Rpc.define({ id: "fixture.m1c.legacy", methods: { echo: { input: {}, output: {} } }, events: {} }),
    ).echo({ text: "hi" }, { location })
    if (JSON.stringify(output) !== JSON.stringify({ text: "hi" })) throw new Error("echo output did not match input")
  } catch {
    primaryErrorPhase = phase
    throw new Error("operation failed")
  } finally {
    try {
      await record("before-app-disposal")
    } finally {
      phase = "app-disposal"
      try {
        await sdk.close()
      } finally {
        await record("after-app-disposal")
      }
    }
  }
}

async function runEffect() {
  const [{ OpenCode }, { Rpc }, { Effect, Schema }, fixtureModule] = await Promise.all([
    import("@opencode/sdk/effect"),
    import("@opencode/plugin/effect"),
    import("effect"),
    import("./fixture.ts"),
  ])
  const fixture = fixtureModule.default
  const options = {
    database: { path: ":memory:" },
    config: { directory: configDir, project: false, content: "{}" },
    models: { fetch: false },
    fs: { filewatcher: false, fff: false },
  }
  let scopeEntered = false
  try {
    await Effect.runPromise(
      Effect.scoped(
        Effect.gen(function* () {
          const sdk = yield* OpenCode.create(options)
          scopeEntered = true
          try {
            phase = "plugin-registration"
            yield* sdk.plugin(fixture)
            const deadline = Date.now() + 20_000
            while (Date.now() < deadline) {
              const rows = (yield* sdk.plugin.list({ location })).data
              if (rows.some((row: { id?: string; state?: { status?: string } }) => row.id === "fixture.m1c.legacy" && row.state?.status === "active")) {
                activated = true
                break
              }
              yield* Effect.sleep("100 millis")
            }
            if (!activated) throw new Error("plugin activation timed out")
            phase = "echo"
            output = yield* sdk.rpc(
              Rpc.define({
                id: "fixture.m1c.legacy",
                methods: { echo: { input: Schema.Unknown, output: Schema.Unknown } },
                events: {},
              }),
            ).echo({ text: "hi" }, { location })
            if (JSON.stringify(output) !== JSON.stringify({ text: "hi" })) throw new Error("echo output did not match input")
          } catch {
            primaryErrorPhase = phase
            throw new Error("operation failed")
          } finally {
            phase = "app-disposal"
            yield* Effect.promise(() => record("before-app-disposal"))
          }
        }),
      ),
    )
  } finally {
    if (scopeEntered) await record("after-app-disposal")
  }
}

async function main() {
  if (!(mode in expectedHashes)) throw new Error("mode must be promise or effect")
  beforeHash = hash(await readFile(fixturePath))
  if (beforeHash !== expectedHashes[mode as keyof typeof expectedHashes]) throw new Error("fixture hash mismatch before execution")
  phase = "application"
  if (mode === "promise") await runPromise()
  else await runEffect()
  phase = "cleanup-marker"
  markerCheck = (await readFile(markerPath, "utf8")) === "done"
  if (!markerCheck) throw new Error("cleanup marker was not done")
  afterHash = hash(await readFile(fixturePath))
  if (afterHash !== beforeHash) throw new Error("fixture hash changed during execution")
}

try {
  await main()
} catch {
  primaryErrorPhase ??= phase
  failure = { name: "Error", message: "operation failed" }
} finally {
  try {
    afterHash ??= hash(await readFile(fixturePath))
  } catch {}
  await writeFile(
    resultPath,
    `${JSON.stringify({
      mode,
      status: failure ? "failed" : "passed",
      output,
      activation: activated,
      markerCheck,
      hashBefore: beforeHash,
      hashAfter: afterHash,
      elapsedMs: Date.now() - started,
      primaryErrorPhase: failure ? primaryErrorPhase : undefined,
      error: failure,
    })}\n`,
  )
}

if (failure) process.exitCode = 1
