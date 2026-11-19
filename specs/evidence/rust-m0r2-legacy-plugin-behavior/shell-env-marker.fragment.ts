import { afterEach, describe, expect, test } from "bun:test"
import { createHash } from "crypto"
import { Context, Schema } from "effect"
import { Location } from "@opencode-ai/core/location"
import { Pty } from "@opencode-ai/core/pty"
import { HttpApiApp } from "../../src/server/routes/instance/httpapi/server"
import { resetDatabase } from "../fixture/db"
import { disposeAllInstances, tmpdir } from "../fixture/fixture"
import { pathToFileURL } from "url"
import path from "path"
import { mkdir } from "fs/promises"

const context = Context.empty() as Context.Context<unknown>

function request(route: string, directory: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers)
  headers.set("x-opencode-directory", directory)
  return HttpApiApp.webHandler().handler(
    new Request(`http://localhost${route}`, { ...init, headers }),
    context,
  )
}

function pluginSource() {
  return [
    "export default async () => ({",
    '  "shell.env": (input, output) => {',
    '    output.env.SHARED = "plugin"',
    '    output.env.PLUGIN = "plugin"',
    '    output.env.TERM = "plugin"',
    "    output.env.HOOK_CWD = input.cwd",
    "  },",
    "})",
    "",
  ].join("\n")
}

async function readPty(id: string, directory: string) {
  const response = await request(`/api/pty/${id}`, directory)
  if (response.status !== 200) return { status: response.status }
  const body = Schema.decodeUnknownSync(Location.response(Pty.Info))(await response.json())
  return {
    status: response.status,
    location: String(body.location.directory),
    data: body.data,
  }
}

afterEach(async () => {
  await disposeAllInstances()
  await resetDatabase()
})

describe("v2 pty HttpApi", () => {
  test("observes plugin shell environment through a real PTY child marker", async () => {
    await using tmp = await tmpdir({ git: true, config: { formatter: false, lsp: false } })
    const plugin = path.join(tmp.path, "plugin.ts")
    const childCwd = path.join(tmp.path, "child")
    const markerPath = path.join(tmp.path, "child-environment.txt")
    const source = pluginSource()
    const pluginBytes = new TextEncoder().encode(source)
    await mkdir(childCwd)
    await Bun.write(plugin, source)
    await Bun.write(
      path.join(tmp.path, "opencode.json"),
      JSON.stringify({ plugin: [pathToFileURL(plugin).href], formatter: false, lsp: false }),
    )
    const script = [
      "test -t 0 && test -t 1 || exit 70",
      "sleep 0.2",
      'printf "%s|%s|%s|%s|%s\\n" "$CALLER" "$SHARED" "$PLUGIN" "$TERM" "$HOOK_CWD" > "$1"',
    ].join("; ")
    const created = await request("/api/pty", tmp.path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        command: "/bin/sh",
        args: ["-c", script, "owned-marker", markerPath],
        cwd: childCwd,
        env: { CALLER: "caller", SHARED: "caller", TERM: "caller" },
        title: "legacy-shell-env-marker",
      }),
    })
    let info: Pty.Info | undefined
    let createdLocation: string | undefined
    if (created.status === 200) {
      const decoded = Schema.decodeUnknownSync(Location.response(Pty.Info))(await created.json())
      createdLocation = String(decoded.location.directory)
      info = decoded.data
    }
    const gets: Array<Record<string, unknown>> = []
    if (info) gets.push({ phase: "before-marker", ...(await readPty(info.id, tmp.path)) })
    const deadline = Date.now() + 8_000
    while (!(await Bun.file(markerPath).exists()) && Date.now() < deadline) {
      if (info) gets.push({ phase: "while-child-runs", ...(await readPty(info.id, tmp.path)) })
      await Bun.sleep(50)
    }
    const markerBytes = (await Bun.file(markerPath).exists())
      ? new Uint8Array(await Bun.file(markerPath).arrayBuffer())
      : new Uint8Array()
    const marker = new TextDecoder().decode(markerBytes)
    let exitedGet: Record<string, unknown> = { status: 0 }
    const exitDeadline = Date.now() + 5_000
    while (info && Date.now() < exitDeadline) {
      exitedGet = await readPty(info.id, tmp.path)
      if ((exitedGet as { data?: { status?: string } }).data?.status === "exited" || exitedGet.status === 404) break
      await Bun.sleep(25)
    }
    const deleted = info ? await request(`/api/pty/${info.id}`, tmp.path, { method: "DELETE" }) : undefined
    const afterDelete = info ? await request(`/api/pty/${info.id}`, tmp.path) : undefined
    const observed = {
      projectDirectory: tmp.path,
      childCwd,
      markerPath,
      pluginSource: {
        path: plugin,
        bytes: pluginBytes.byteLength,
        sha256: createHash("sha256").update(pluginBytes).digest("hex"),
      },
      pluginSourceText: source,
      request: { status: created.status, location: createdLocation, info },
      gets,
      exitedGet,
      deletedStatus: deleted?.status,
      afterDeleteStatus: afterDelete?.status,
      marker: {
        text: marker,
        bytes: markerBytes.byteLength,
        sha256: createHash("sha256").update(markerBytes).digest("hex"),
        base64: Buffer.from(markerBytes).toString("base64"),
      },
    }
    await Bun.write(Bun.env.SL_RESULT, JSON.stringify(observed))
    const expected = `caller|plugin|plugin|xterm-256color|${childCwd}\n`
    expect(Bun.env.SL_RESULT).toBeTruthy()
    expect(created.status).toBe(200)
    expect(createdLocation).toBe(tmp.path)
    expect(info?.pid).toBeGreaterThan(0)
    expect(marker).toBe(expected)
    expect(exitedGet).toMatchObject({ status: 200, data: { status: "exited", exitCode: 0 } })
    expect(deleted?.status).toBe(204)
    expect(afterDelete?.status).toBe(404)
  })
})
