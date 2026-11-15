import { test } from "bun:test"
import { writeFileSync } from "node:fs"
import { connect } from "node:net"
import { createHash } from "node:crypto"
import { ServerProcess } from "@opencode/server/process"
import { Effect } from "effect"
import { readFile, writeFile } from "node:fs/promises"
import path from "node:path"

test("provider HTTP activation follows key, config, and environment changes", async () => {
  const root = process.env.OPENCODE_TEST_HOME
  const configDir = process.env.OPENCODE_CONFIG_DIR
  const configFile = process.env.OPENCODE_CONFIG_FILE
  const artifacts = process.env.OPENCODE_TEST_ARTIFACTS
  const markers = process.env.OPENCODE_MARKER_DIR
  const cwd = process.cwd()
  if (!root || !configDir || !configFile || !artifacts || !markers) throw new Error("server setup failed")
  const phases = [
    { id: "F0", env: {}, config: null, targets: { alibaba: { activation: "auto", listed: false }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "auto", listed: false } } },
    { id: "F1", env: { DASHSCOPE_API_KEY: "AV_KEY" }, config: null, targets: { alibaba: { activation: "auto", listed: true }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "auto", listed: false } } },
    { id: "F2", env: {}, config: null, targets: { alibaba: { activation: "auto", listed: false }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "auto", listed: false } } },
    { id: "F3", env: {}, config: { providers: { alibaba: { name: "AV Alibaba" } } }, targets: { alibaba: { activation: "enabled", listed: true }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "auto", listed: false } } },
    { id: "F4", env: { GOOGLE_CLOUD_PROJECT: "av-project" }, config: {}, targets: { alibaba: { activation: "auto", listed: false }, "google-vertex": { activation: "enabled", listed: true }, "amazon-bedrock": { activation: "auto", listed: false } } },
    { id: "F5", env: { AWS_PROFILE: "av-profile" }, config: {}, targets: { alibaba: { activation: "auto", listed: false }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "enabled", listed: true } } },
    { id: "F6", env: {}, config: {}, targets: { alibaba: { activation: "auto", listed: false }, "google-vertex": { activation: "auto", listed: false }, "amazon-bedrock": { activation: "auto", listed: false } } },
  ] as const
  const actualDir = path.join(artifacts, "server-actual")
  await Bun.$`mkdir -p ${actualDir}`.quiet()
  let checkIndex = 0
  const check = (label: string, actual: unknown, expected: unknown) => {
    checkIndex += 1
    writeFileSync(path.join(actualDir, `check-${checkIndex}.json`), JSON.stringify({ label, actual, expected }))
    if (JSON.stringify(actual) !== JSON.stringify(expected)) {
      writeFileSync(path.join(artifacts, "first-failure.json"), JSON.stringify({ phase: label.split("/")[0], check: label, actual, expected, category: "mismatch" }))
      throw new Error("server public check failed")
    }
  }
  const mark = (event: string) =>
    writeFileSync(path.join(markers, `${event}.json`), JSON.stringify({ event, at: performance.timeOrigin + performance.now() }))
  const infoOK = (value: unknown) => {
    if (!value || typeof value !== "object") return false
    const info = value as Record<string, unknown>
    return typeof info.id === "string" && typeof info.name === "string" && typeof info.package === "string" && ["auto", "enabled", "disabled"].includes(String(info.activation))
  }
  const recordConfig = async (label: string, text: string) => {
    const bytes = Buffer.from(text, "utf8")
    await writeFile(configFile, bytes)
    const readBack = await readFile(configFile)
    const record = {
      label,
      path: configFile,
      text,
      writtenHex: bytes.toString("hex"),
      writtenSha256: createHash("sha256").update(bytes).digest("hex"),
      readBackText: readBack.toString("utf8"),
      readBackHex: readBack.toString("hex"),
      readBackSha256: createHash("sha256").update(readBack).digest("hex"),
    }
    writeFileSync(path.join(actualDir, `${label}-config.json`), JSON.stringify(record))
    check(`${label}/config-readback`, record.readBackHex, record.writtenHex)
  }
  let integrationBarrierCount = 0
  let providerRequestCount = 0
  let reloadCount = 0
  const integrationBarrier = async (phase: string, origin: string, headers: { Authorization: string }) => {
    integrationBarrierCount += 1
    let status = -1
    let body = ""
    try {
      const response = await fetch(`${origin}/api/integration?location[directory]=${encodeURIComponent(cwd)}`, {
        headers,
        signal: AbortSignal.timeout(30000),
      })
      status = response.status
      body = await response.text()
    } catch {
      body = "request_error"
    }
    writeFileSync(path.join(actualDir, `${phase}-integration.json`), JSON.stringify({ status, body }))
    check(`${phase}/integration-status`, status, 200)
    let envelope: { location: { directory: string }; data: unknown[] }
    try {
      envelope = JSON.parse(body)
    } catch {
      check(`${phase}/integration-json`, body, "valid JSON")
      throw new Error("unreachable")
    }
    check(`${phase}/integration-envelope`, Boolean(envelope && typeof envelope === "object" && envelope.location && typeof envelope.location.directory === "string" && Array.isArray(envelope.data)), true)
    check(`${phase}/integration-location`, envelope.location.directory, cwd)
    check(`${phase}/integration-info-schema`, envelope.data.every((item) => {
      if (!item || typeof item !== "object") return false
      const integration = item as Record<string, unknown>
      return typeof integration.id === "string" && typeof integration.name === "string" && Array.isArray(integration.methods) && Array.isArray(integration.connections)
    }), true)
  }
  const options = {
    hostname: "127.0.0.1",
    port: 0,
    password: "AV_PASSWORD",
    database: { path: ":memory:" },
    models: { fetch: false, snapshot: true },
    config: { directory: configDir, file: configFile, project: false },
    fs: { filewatcher: false, fff: false },
  }
  writeFileSync(path.join(actualDir, "server-options.json"), JSON.stringify({ options, configPath: configFile }))
  await recordConfig("startup", "{}")
  let serverAddress = ""
  let settled = false
  let failed = false
  let listenerResult = "not_started"
  try {
    try {
      await Effect.runPromise(
        Effect.gen(function* () {
          const server = yield* ServerProcess.start<never, never>(options)
          serverAddress = `127.0.0.1:${server.address.port}`
          writeFileSync(path.join(actualDir, "server-address.json"), JSON.stringify({ serverAddress }))
          const origin = `http://${serverAddress}`
          const headers = { Authorization: `Basic ${Buffer.from("opencode:AV_PASSWORD").toString("base64")}` }
          yield* Effect.promise(async () => {
            for (const phase of phases) {
              for (const key of ["DASHSCOPE_API_KEY", "GOOGLE_CLOUD_PROJECT", "AWS_PROFILE"]) delete process.env[key]
              Object.assign(process.env, phase.env)
              if (phase.config !== null) {
                await recordConfig(phase.id, JSON.stringify(phase.config))
                let reloadStatus = -1
                let reloadBody = ""
                try {
                  const response = await fetch(`${origin}/api/location/reload`, { method: "POST", headers, signal: AbortSignal.timeout(30000) })
                  reloadStatus = response.status
                  reloadBody = await response.text()
                } catch {
                  reloadBody = "request_error"
                }
                writeFileSync(path.join(actualDir, `${phase.id}-reload.json`), JSON.stringify({ status: reloadStatus, body: reloadBody }))
                check(`${phase.id}/reload-status`, reloadStatus, 204)
                reloadCount += 1
              }
              if (phase.id === "F0" || phase.config !== null) await integrationBarrier(phase.id, origin, headers)
              let listStatus = -1
              let listBody = ""
              try {
                providerRequestCount += 1
                const response = await fetch(`${origin}/api/provider?location[directory]=${encodeURIComponent(cwd)}`, { headers, signal: AbortSignal.timeout(30000) })
                listStatus = response.status
                listBody = await response.text()
              } catch {
                listBody = "request_error"
              }
              writeFileSync(path.join(actualDir, `${phase.id}-list.json`), JSON.stringify({ status: listStatus, body: listBody }))
              check(`${phase.id}/list-status`, listStatus, 200)
              let list: { location: { directory: string }; data: unknown[] }
              try {
                list = JSON.parse(listBody)
              } catch {
                check(`${phase.id}/list-json`, listBody, "valid JSON")
                throw new Error("unreachable")
              }
              check(`${phase.id}/list-envelope`, Boolean(list && typeof list === "object" && list.location && typeof list.location.directory === "string" && Array.isArray(list.data)), true)
              check(`${phase.id}/list-location`, list.location.directory, cwd)
              check(`${phase.id}/list-info-schema`, list.data.every(infoOK), true)
              for (const [id, expected] of Object.entries(phase.targets)) {
                let status = -1
                let body = ""
                try {
                  providerRequestCount += 1
                  const response = await fetch(`${origin}/api/provider/${encodeURIComponent(id)}?location[directory]=${encodeURIComponent(cwd)}`, { headers, signal: AbortSignal.timeout(30000) })
                  status = response.status
                  body = await response.text()
                } catch {
                  body = "request_error"
                }
                writeFileSync(path.join(actualDir, `${phase.id}-${id}.json`), JSON.stringify({ status, body }))
                check(`${phase.id}/${id}/definition-status`, status, 200)
                let envelope: { location: { directory: string }; data: unknown }
                try {
                  envelope = JSON.parse(body)
                } catch {
                  check(`${phase.id}/${id}/definition-json`, body, "valid JSON")
                  throw new Error("unreachable")
                }
                check(`${phase.id}/${id}/definition-envelope`, Boolean(envelope && typeof envelope === "object" && envelope.location && typeof envelope.location.directory === "string" && envelope.data), true)
                check(`${phase.id}/${id}/definition-location`, envelope.location.directory, cwd)
                check(`${phase.id}/${id}/definition-info-schema`, infoOK(envelope.data), true)
                const definition = envelope.data as { id: string; name: string; activation: string; package: string }
                check(`${phase.id}/${id}/definition-id`, definition.id, id)
                check(`${phase.id}/${id}/activation`, definition.activation, expected.activation)
                check(`${phase.id}/${id}/list-presence`, list.data.some((item) => (item as { id: string }).id === id), expected.listed)
                if (phase.id === "F3" && id === "alibaba") check("F3/alibaba/name", definition.name, "AV Alibaba")
              }
            }
            const counts = { integrationBarrierCount, providerRequestCount, reloadCount }
            writeFileSync(path.join(actualDir, "operation-counts.json"), JSON.stringify(counts))
            check("server/operation-counts", counts, { integrationBarrierCount: 5, providerRequestCount: 28, reloadCount: 4 })
          })
        }).pipe(
          Effect.ensuring(Effect.sync(() => mark("close-start"))),
          Effect.scoped,
        ),
      )
    } catch {
      failed = true
      if (!Bun.file(path.join(artifacts, "first-failure.json")).size) {
        writeFileSync(path.join(artifacts, "first-failure.json"), JSON.stringify({ phase: "server", check: "operation", category: "operation_error" }))
      }
    }
  } finally {
    settled = true
    mark("close-end")
  }
  if (serverAddress) {
    listenerResult = await new Promise((resolve) => {
      const client = connect({ host: "127.0.0.1", port: Number(serverAddress.split(":")[1]) })
      const timeout = setTimeout(() => {
        client.destroy()
        resolve("timeout")
      }, 1000)
      client.once("connect", () => {
        clearTimeout(timeout)
        client.destroy()
        resolve("connected")
      })
      client.once("error", (error: NodeJS.ErrnoException) => {
        clearTimeout(timeout)
        resolve(error.code === "ECONNREFUSED" ? "ECONNREFUSED" : "other_error")
      })
    })
  }
  const settlement = { serverAddress, settled, failed, listenerResult }
  writeFileSync(path.join(artifacts, "server-settlement.json"), JSON.stringify(settlement))
  if (listenerResult !== "ECONNREFUSED") {
    writeFileSync(path.join(actualDir, "listener-closed-check.json"), JSON.stringify({ phase: "server", check: "listener-closed", actual: listenerResult, expected: "ECONNREFUSED" }))
    if (!Bun.file(path.join(artifacts, "first-failure.json")).size) {
      writeFileSync(path.join(artifacts, "first-failure.json"), JSON.stringify({ phase: "server", check: "listener-closed", actual: listenerResult, expected: "ECONNREFUSED", category: "listener_not_closed" }))
    }
    failed = true
  }
  if (failed || !settled) throw new Error("server operation failed")
})
