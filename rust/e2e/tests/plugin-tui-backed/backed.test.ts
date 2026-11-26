import { expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"
import { agent, model } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/local"

test("loaded plugin reads backed session, pending, form, permission, and model data", async () => {
  const root = process.env.OPENCODE_TEST_ROOT
  if (!root) throw new Error("OPENCODE_TEST_ROOT is required")

  const counts: Record<string, number> = {}
  const session = (id: string, parentID?: string) => ({
    id,
    parentID,
    title: id,
    projectID: "proj_fixture",
    location: { directory: "/tmp/opencode/packages/tui" },
    cost: 0,
    tokens: { input: 0, output: 0, reasoning: 0, cache: { read: 0, write: 0 } },
    time: { created: 1, updated: 1 },
  })
  const sessions = [session("ses_ed_root"), session("ses_ed_child", "ses_ed_root")]
  const models = [model("first", ["low", "high"])]
  const agents = [agent("build", { providerID: "provider", id: "first" })]

  await using app = await createAppFixture({
    config: { animations: false, plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))] },
    fetch: async (url: URL) => {
      const path = url.pathname
      counts[path] = (counts[path] ?? 0) + 1
      if (path === "/api/project") return Response.json([{ id: "proj_fixture", name: "Fixture", canonical: "/tmp/project", time: { created: 1, updated: 1, active: 1 }, sandboxes: [] }])
      if (path === "/api/agent" || path === "/api/shell") {
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = { directory, project: { id: "proj_fixture", directory, canonical: directory } }
        return Response.json({ location, data: path === "/api/agent" ? agents : [] })
      }
      if (path === "/api/session") return Response.json({ data: sessions, cursor: {} })
      if (path === "/api/session/ses_ed_root") return Response.json({ data: sessions[0] })
      if (path === "/api/session/ses_ed_child") return Response.json({ data: sessions[1] })
      if (path === "/api/session/ses_ed_root/permission" || path === "/api/session/ses_ed_root/inbox" || path === "/api/session/ses_ed_root/form") return Response.json({ data: [] })
      if (path === "/api/model") {
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = { directory, project: { id: "proj_fixture", directory, canonical: directory } }
        return Response.json({ location, data: models })
      }
      if (path === "/api/model/default") {
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = { directory, project: { id: "proj_fixture", directory, canonical: directory } }
        return Response.json({ location, data: models[0] })
      }
      return undefined
    },
  })

  const ready = app.ready
  try {
    await waitForResult(root, "baseline.json")
    await signal(root, "continue-family")
    await waitForResult(root, "family.json")
    await signal(root, "continue-permission")
    await waitForResult(root, "permission.json")
    const inboxBaseline = counts["/api/session/ses_ed_root/inbox"] ?? 0
    await signal(root, "continue-pending")
    await waitForResult(root, "pending.json")
    expect(counts["/api/session/ses_ed_root/inbox"]).toBeGreaterThan(inboxBaseline)
    const formBaseline = counts["/api/session/ses_ed_root/form"] ?? 0
    await signal(root, "continue-form")
    await waitForResult(root, "form.json")
    expect(counts["/api/session/ses_ed_root/form"]).toBeGreaterThan(formBaseline)
    await signal(root, "continue-model")
    await waitForResult(root, "model.json")
    await ready

    expect(await result(root, "family.json")).toEqual({ root: "ses_ed_root", family: ["ses_ed_root", "ses_ed_child"] })
    expect(await result(root, "permission.json")).toEqual([])
    expect(await result(root, "pending.json")).toEqual({ sync: true, data: [] })
    expect(await result(root, "form.json")).toEqual({ sync: true, data: [], list: [] })
    expect(await result(root, "model.json")).toEqual({ variants: ["low", "high"], selected: true, current: "high", cleared: true, rejected: false })
  } finally {
    await Bun.write(`${root}/release-all`, "go")
  }
}, 30_000)

async function signal(root: string, name: string) {
  await Bun.write(`${root}/${name}`, "go")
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
