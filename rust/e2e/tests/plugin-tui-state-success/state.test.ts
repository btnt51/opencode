import { expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import { createAppFixture } from "../../../target/v2-base-upgrade/packages/tui/test/fixture/app"

test("loaded plugin reads and updates TUI data and storage", async () => {
  const root = process.env.OPENCODE_TEST_ROOT
  if (!root) throw new Error("OPENCODE_TEST_ROOT is required")

  let projectName = "A"
  const project = () => ({
    id: "proj_fixture",
    name: projectName,
    canonical: "/tmp/project",
    time: { created: 1, updated: 1, active: 1 },
    sandboxes: [],
  })
  const requestCounts: Record<string, number> = {}

  await using app = await createAppFixture({
    config: { animations: false, plugins: [fileURLToPath(new URL("./plugin/", import.meta.url))] },
    fetch: async (url: URL) => {
      if (url.pathname === "/api/project") return Response.json([project()])
      if (["/api/agent", "/api/command", "/api/integration", "/api/model", "/api/provider", "/api/reference", "/api/skill", "/api/mcp", "/api/mcp/resource", "/api/vcs"].includes(url.pathname)) {
        requestCounts[url.pathname] = (requestCounts[url.pathname] ?? 0) + 1
        const directory = url.searchParams.get("location[directory]") ?? "/tmp/opencode/packages/tui"
        const location = {
          directory,
          project: { id: "proj_fixture", directory, canonical: directory },
        }
        const data = url.pathname === "/api/mcp/resource"
          ? { resources: [], templates: [] }
          : url.pathname === "/api/vcs"
            ? { branch: { current: "main", default: "main" } }
            : []
        return Response.json({ location, data })
      }
      return undefined
    },
  })

  const ready = app.ready
  await waitForResult(root, "project-a.json")
  projectName = "B"
  await Bun.write(`${root}/refresh-project`, "go")
  await ready

  const names = [
    "project-a", "project-b", "location-agent", "location-command", "location-integration", "location-model",
    "location-provider", "location-reference", "location-skill", "location-mcp.server", "location-mcp.resource",
    "location-vcs", "location-vcs-after-invalidate", "shell", "session", "message", "pending", "storage-memory", "storage-store",
    "router-plugin", "router-home", "complete",
  ]
  for (const name of names) {
    const failure = await resultMaybe(root, "setup-error.json")
    if (failure) throw new Error(`Plugin setup failed during ${failure.stage}: ${failure.message}`)
    await waitForResult(root, `${name}.json`)
  }
  await app.waitForFrame((screen) => screen.includes("DATA OK"), { maxPasses: 500 })

  const projectA = await result(root, "project-a.json")
  expect(projectA.get.name).toBe("A")
  expect(projectA.list).toHaveLength(1)
  expect(projectA.list[0].name).toBe("A")

  const projectB = await result(root, "project-b.json")
  expect(projectB.get.name).toBe("B")
  expect(projectB.list).toHaveLength(1)
  expect(projectB.list[0].name).toBe("B")

  const paths = {
    agent: "/api/agent",
    command: "/api/command",
    integration: "/api/integration",
    model: "/api/model",
    provider: "/api/provider",
    reference: "/api/reference",
    skill: "/api/skill",
    "mcp.server": "/api/mcp",
    "mcp.resource": "/api/mcp/resource",
  }
  for (const [name, path] of Object.entries(paths)) {
    expect(await result(root, `location-${name}.json`)).toEqual([])
    expect(await result(root, `location-${name}-after-invalidate.json`)).toEqual([])
    expect(requestCounts[path]).toBeGreaterThanOrEqual(2)
  }
  expect(await result(root, "location-vcs.json")).toEqual({ branch: { current: "main", default: "main" } })
  expect(await result(root, "location-vcs-after-invalidate.json")).toEqual({ branch: { current: "main", default: "main" } })
  expect(requestCounts["/api/vcs"]).toBeGreaterThanOrEqual(2)

  expect((await result(root, "shell.json")).list).toEqual([])
  expect((await result(root, "shell.json")).absent).toBeUndefined()
  const session = await result(root, "session.json")
  expect(session.get).toBeUndefined()
  expect(session.cost).toBe(0)
  expect(session.status).toBe("idle")
  expect((await result(root, "message.json")).list).toEqual([])
  expect((await result(root, "message.json")).get).toBeUndefined()
  expect(await result(root, "pending.json")).toEqual([])

  expect(await result(root, "storage-memory.json")).toBe(1)
  expect(await result(root, "storage-store.json")).toBe(1)
  const pluginRoute = await result(root, "router-plugin.json")
  expect(pluginRoute.type).toBe("plugin")
  expect(pluginRoute.name).toBe("fixture.data.page")
  expect(pluginRoute.data).toEqual({ k: "fixture" })
  expect((await result(root, "router-home.json")).type).toBe("home")
  expect(await result(root, "complete.json")).toBe(true)
}, 90_000)

async function waitForResult(root: string, name: string) {
  const file = Bun.file(`${root}/${name}`)
  const deadline = Date.now() + 90_000
  while (Date.now() < deadline) {
    if (await Bun.file(`${root}/setup-error.json`).exists()) {
      const failure = await result(root, "setup-error.json")
      throw new Error(`Plugin setup failed during ${failure.stage}: ${failure.message}`)
    }
    if (await file.exists()) return
    await new Promise((resolve) => setTimeout(resolve, 10))
  }
  throw new Error(`Timed out waiting for ${name}`)
}

async function resultMaybe(root: string, name: string) {
  if (!(await Bun.file(`${root}/${name}`).exists())) return undefined
  return result(root, name)
}

async function result(root: string, name: string) {
  return Bun.file(`${root}/${name}`).json()
}
