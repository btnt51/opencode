import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a18.fallback",
  methods: {
    read: { input: {}, output: {} },
    missing: { input: {}, output: {} },
    hidden: { input: {}, output: {} },
    subagent: { input: {}, output: {} },
    selectNonBuild: { input: {}, output: {} },
    clear: { input: {}, output: {} },
    removeBuild: { input: {}, output: {} },
    unsuitable: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a18.fallback",
  async setup(ctx) {
    let step = "build"
    let defaultUndefined = true

    const registration = await ctx.agent.transform((editor) => {
      const ensureBuildCatalog = () => {
        const keep = ["build", "a18-primary-agent", "a18-all-agent", "a18-hidden-agent", "a18-subagent-agent"]
        for (const agent of editor.list()) {
          if (!keep.includes(agent.id)) editor.remove(agent.id)
        }
        editor.update("build", (agent) => {
          agent.description = "A18 build agent"
          agent.mode = "primary"
          agent.hidden = false
        })
        editor.update("a18-primary-agent", (agent) => {
          agent.description = "A18 primary agent"
          agent.mode = "primary"
          agent.hidden = false
        })
        editor.update("a18-all-agent", (agent) => {
          agent.description = "A18 all agent"
          agent.mode = "all"
          agent.hidden = false
        })
        editor.update("a18-hidden-agent", (agent) => {
          agent.description = "A18 hidden agent"
          agent.mode = "primary"
          agent.hidden = true
        })
        editor.update("a18-subagent-agent", (agent) => {
          agent.description = "A18 subagent"
          agent.mode = "subagent"
          agent.hidden = false
        })
      }

      const ensureNoBuildCatalog = () => {
        const keep = [
          "a18-0-hidden-agent",
          "a18-1-subagent-agent",
          "a18-2-primary-agent",
          "a18-3-all-agent",
        ]
        for (const agent of editor.list()) {
          if (!keep.includes(agent.id)) editor.remove(agent.id)
        }
        editor.update("a18-0-hidden-agent", (agent) => {
          agent.description = "A18 hidden fallback candidate"
          agent.mode = "primary"
          agent.hidden = true
        })
        editor.update("a18-1-subagent-agent", (agent) => {
          agent.description = "A18 subagent fallback candidate"
          agent.mode = "subagent"
          agent.hidden = false
        })
        editor.update("a18-2-primary-agent", (agent) => {
          agent.description = "A18 first eligible primary"
          agent.mode = "primary"
          agent.hidden = false
        })
        editor.update("a18-3-all-agent", (agent) => {
          agent.description = "A18 eligible all agent"
          agent.mode = "all"
          agent.hidden = false
        })
      }

      if (step === "withoutBuild") {
        ensureNoBuildCatalog()
        defaultUndefined = editor.default(undefined) === undefined
        return
      }
      if (step === "unsuitable") {
        ensureNoBuildCatalog()
        for (const agent of editor.list()) {
          editor.update(agent.id, (current) => {
            current.mode = "subagent"
            current.hidden = true
          })
        }
        defaultUndefined = editor.default("a18-missing-agent") === undefined
        return
      }

      ensureBuildCatalog()
      if (step === "missing") {
        defaultUndefined = editor.default("a18-missing-agent") === undefined
        return
      }
      if (step === "hidden") {
        defaultUndefined = editor.default("a18-hidden-agent") === undefined
        return
      }
      if (step === "subagent") {
        defaultUndefined = editor.default("a18-subagent-agent") === undefined
        return
      }
      if (step === "selectNonBuild") {
        defaultUndefined = editor.default("a18-primary-agent") === undefined
        return
      }
      if (step === "clear") {
        const selected = editor.default("a18-primary-agent")
        const cleared = editor.default(undefined)
        defaultUndefined = selected === undefined && cleared === undefined
        return
      }
      defaultUndefined = editor.default("build") === undefined
    })

    const observe = async () => ({
      defaultUndefined,
      list: await ctx.agent.list(),
    })

    await ctx.rpc.register(definition, {
      read: observe,
      missing: async () => {
        step = "missing"
        await ctx.agent.reload()
        return observe()
      },
      hidden: async () => {
        step = "hidden"
        await ctx.agent.reload()
        return observe()
      },
      subagent: async () => {
        step = "subagent"
        await ctx.agent.reload()
        return observe()
      },
      selectNonBuild: async () => {
        step = "selectNonBuild"
        await ctx.agent.reload()
        return observe()
      },
      clear: async () => {
        step = "clear"
        await ctx.agent.reload()
        return observe()
      },
      removeBuild: async () => {
        step = "withoutBuild"
        await ctx.agent.reload()
        return observe()
      },
      unsuitable: async () => {
        step = "unsuitable"
        await ctx.agent.reload()
        return observe()
      },
    })
  },
})
