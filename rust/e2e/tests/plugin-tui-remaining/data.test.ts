import { expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("loaded plugin refreshes remaining public TUI data and submits forms", async () => {
  const root = process.env.OPENCODE_TEST_ROOT
  if (!root) throw new Error("OPENCODE_TEST_ROOT is required")

  let title = "A"
  let resource = "/tmp/a"
  const counts: Record<string, number> = {}
  const permission = () => ({
    id: "perm_fixture",
    projectID: "proj_fixture",
    action: "read",
    resource,
    time: { created: 1, updated: 1 },
  })
  const session = () => ({
    id: "ses_fixture",
    title,
    projectID: "proj_fixture",
    location: { directory: "/tmp/opencode/packages/tui" },
    cost: 0,
    tokens: { input: 0, output: 0, reasoning: 0, cache: { read: 0, write: 0 } },
    time: { created: 1, updated: 1 },
  })

  await using app = await createAppFixture({
    config: { animations: false, plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))] },
    fetch: async (url: URL, request: Request) => {
      const path = url.pathname
      counts[path] = (counts[path] ?? 0) + 1
      if (path === "/api/project") {
        return Response.json([{ id: "proj_fixture", name: "Fixture", canonical: "/tmp/project", time: { created: 1, updated: 1, active: 1 }, sandboxes: [] }])
      }
      if (path === "/api/agent") {
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = { directory, project: { id: "proj_fixture", directory, canonical: directory } }
        return Response.json({ location, data: [] })
      }
      if (path === "/api/permission/saved") return Response.json({ data: [permission()] })
      if (path === "/api/session") return Response.json({ data: [session()], cursor: {} })
      if (path === "/api/session/ses_fixture") return Response.json({ data: session() })
      if (path === "/api/session/ses_fixture/message") return Response.json({ data: [], cursor: {} })
      if (path === "/api/session/ses_fixture/permission" || path === "/api/session/ses_fixture/inbox") return Response.json({ data: [] })
      if (path === "/api/shell") {
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = { directory, project: { id: "proj_fixture", directory, canonical: directory } }
        return Response.json({ location, data: [] })
      }
      if (path === "/api/session/ses_fixture/form/form_reply/reply") {
        const body = await request.json()
        await Bun.write(`${root}/reply.json`, JSON.stringify({ method: request.method, body }))
        return new Response(null, { status: 204 })
      }
      if (path === "/api/session/ses_fixture/form/form_cancel") {
        await Bun.write(`${root}/cancel.json`, JSON.stringify({ method: request.method, message: url.searchParams.get("message"), body: await request.text() }))
        return new Response(null, { status: 204 })
      }
      return undefined
    },
  })

  const ready = app.ready
  try {
  await waitForResult(root, "baseline.json")
  expect(await result(root, "permission-a.json")).toEqual([{
    id: "perm_fixture",
    projectID: "proj_fixture",
    action: "read",
    resource: "/tmp/a",
    time: { created: 1, updated: 1 },
  }])
  expect(await result(root, "session-a.json")).toEqual({ id: "ses_fixture", title: "A" })
  expect(await result(root, "sessions-a.json")).toEqual([{ id: "ses_fixture", title: "A" }])

  resource = "/tmp/b"
  const projectPermissionBaseline = counts["/api/permission/saved"] ?? 0
  await signal(root, "project-permission")
  await waitForResult(root, "project-permission.json")
  expect(counts["/api/permission/saved"]).toBeGreaterThan(projectPermissionBaseline)
  expect(await result(root, "permission-b.json")).toEqual([{
    id: "perm_fixture",
    projectID: "proj_fixture",
    action: "read",
    resource: "/tmp/b",
    time: { created: 1, updated: 1 },
  }])
  expect(await result(root, "permission-b.json")).toEqual([{
    id: "perm_fixture",
    projectID: "proj_fixture",
    action: "read",
    resource: "/tmp/b",
    time: { created: 1, updated: 1 },
  }])

  const locationBaseline = counts["/api/agent"] ?? 0
  await signal(root, "location")
  await waitForResult(root, "location.json")
  expect(counts["/api/agent"]).toBeGreaterThan(locationBaseline)

  title = "B"
  const sessionBaseline = counts["/api/session/ses_fixture"] ?? 0
  await signal(root, "session")
  await waitForResult(root, "session.json")
  expect(counts["/api/session/ses_fixture"]).toBeGreaterThan(sessionBaseline)
  expect(await result(root, "session-b.json")).toEqual({ id: "ses_fixture", title: "B" })
  expect(await result(root, "sessions-b.json")).toEqual([{ id: "ses_fixture", title: "B" }])

  const messageBaseline = counts["/api/session/ses_fixture/message"] ?? 0
  await signal(root, "message")
  await waitForResult(root, "message.json")
  expect(counts["/api/session/ses_fixture/message"]).toBeGreaterThan(messageBaseline)

  const permissionBaseline = counts["/api/session/ses_fixture/permission"] ?? 0
  await signal(root, "session-permission")
  await waitForResult(root, "session-permission.json")
  expect(counts["/api/session/ses_fixture/permission"]).toBeGreaterThan(permissionBaseline)

  const shellBaseline = counts["/api/shell"] ?? 0
  await signal(root, "shell")
  await waitForResult(root, "shell.json")
  expect(counts["/api/shell"]).toBeGreaterThan(shellBaseline)

  await signal(root, "forms")
  await waitForResult(root, "form-calls-complete.json")
  await ready
  expect(await result(root, "form-calls-complete.json")).toEqual({ cancelVoid: true, replyVoid: true })
  expect(await result(root, "cancel.json")).toEqual({ method: "DELETE", message: "Skip", body: "" })
  expect(await result(root, "reply.json")).toEqual({ method: "POST", body: { answer: { choice: "yes" } } })
  } finally {
    await Bun.write(`${root}/release-all`, "go")
  }
}, 30_000)

async function signal(root: string, name: string) {
  await Bun.write(`${root}/continue-${name}`, "go")
}

async function waitForResult(root: string, name: string) {
  const file = Bun.file(`${root}/${name}`)
  const deadline = Date.now() + 15_000
  while (Date.now() < deadline) {
    if (await Bun.file(`${root}/setup-error.json`).exists()) {
      const failure = await Bun.file(`${root}/setup-error.json`).json()
      throw new Error(`Plugin setup failed during ${failure.stage}: ${failure.message}`)
    }
    if (await file.exists()) return
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error(`Timed out waiting for ${name}`)
}

async function result(root: string, name: string) {
  return Bun.file(`${root}/${name}`).json()
}
