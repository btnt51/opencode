import { Plugin } from "@opencode/plugin/tui"

const root = process.env.OPENCODE_TEST_ROOT

export default Plugin.define({
  id: "fixture.data",
  async setup(ctx) {
    if (!root) throw new Error("OPENCODE_TEST_ROOT is required")

    const save = async (name: string, value: unknown) => {
      await Bun.write(`${root}/${name}.json`, JSON.stringify(value))
    }

    let stage = "project-sync"
    try {
    const project = { id: "proj_fixture", name: "A", canonical: "/tmp/project", time: { created: 1, updated: 1, active: 1 }, sandboxes: [] }
    await ctx.data.project.sync()
    const projectA = {
      get: ctx.data.project.get(project.id),
      list: ctx.data.project.list(),
    }
    await save("project-a", projectA)

    const flag = `${root}/refresh-project`
    const flagDeadline = Date.now() + 90_000
    while (!(await Bun.file(flag).exists())) {
      if (Date.now() >= flagDeadline) throw new Error("Timed out waiting for project refresh signal")
      await new Promise((resolve) => setTimeout(resolve, 10))
    }

    ctx.data.project.invalidate()
    await ctx.data.project.sync()
    const projectB = {
      get: ctx.data.project.get(project.id),
      list: ctx.data.project.list(),
    }
    await save("project-b", projectB)

    stage = "location-sync"
    const location = ctx.data.location.default()
    await ctx.data.location.sync(location)
    const collections = {
      agent: ctx.data.location.agent,
      command: ctx.data.location.command,
      integration: ctx.data.location.integration,
      model: ctx.data.location.model,
      provider: ctx.data.location.provider,
      reference: ctx.data.location.reference,
      skill: ctx.data.location.skill,
      "mcp.server": ctx.data.location.mcp.server,
      "mcp.resource": ctx.data.location.mcp.resource,
    }
    for (const [name, collection] of Object.entries(collections)) {
      stage = `location-${name}-sync`
      await collection.sync(location)
      await save(`location-${name}`, collection.list(location))
      stage = `location-${name}-invalidate-sync`
      collection.invalidate(location)
      await collection.sync(location)
      await save(`location-${name}-after-invalidate`, collection.list(location))
    }

    stage = "location-vcs-sync"
    await ctx.data.location.vcs.sync(location)
    await save("location-vcs", ctx.data.location.vcs.info(location))
    ctx.data.location.vcs.invalidate(location)
    await ctx.data.location.vcs.sync(location)
    await save("location-vcs-after-invalidate", ctx.data.location.vcs.info(location))

    stage = "shell-sync"
    await ctx.data.shell.sync(location)
    await save("shell", {
      list: ctx.data.shell.list(location),
      absent: ctx.data.shell.get("shell_missing_fixture"),
    })

    stage = "session-reads"
    const sessionID = "session_missing_fixture"
    await save("session", {
      get: ctx.data.session.get(sessionID),
      cost: ctx.data.session.cost(sessionID),
      status: ctx.data.session.status(sessionID),
    })

    await save("message", {
      list: ctx.data.session.message.list(sessionID),
      get: ctx.data.session.message.get(sessionID, "message_missing_fixture"),
    })

    await save("pending", ctx.data.session.pending.list(sessionID))

    stage = "storage"
    const [memory, mutateMemory] = ctx.storage.memory("fixture.data.memory", { initial: { count: 0 } })
    mutateMemory((draft) => { draft.count = 1 })
    await save("storage-memory", memory.count)

    const [durable, mutateDurable] = ctx.storage.store("fixture.data.store", { initial: { count: 0 } })
    await mutateDurable((draft) => { draft.count = 1 })
    await save("storage-store", durable.count)

    stage = "router"
    const unregister = ctx.ui.router.register({ name: "fixture.data.page", render: ({ data }) => <text>{data?.k}</text> })
    ctx.ui.router.navigate({ type: "plugin", name: "fixture.data.page", data: { k: "fixture" } })
    await save("router-plugin", ctx.ui.router.current())
    ctx.ui.router.navigate({ type: "home" })
    await save("router-home", ctx.ui.router.current())
    unregister()

    stage = "footer"
    ctx.ui.slot({ append: "home.footer", render: () => <text>DATA OK</text> })
    await save("complete", true)
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      await save("setup-error", { stage, message })
      throw new Error(`TUI data fixture failed during ${stage}`)
    }
  },
})
