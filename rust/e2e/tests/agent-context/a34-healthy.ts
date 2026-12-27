import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { ids, observe, primary } from "./a34-observe"

const definition = Rpc.define({
  id: "fixture.agent-context.a34.healthy",
  methods: {
    read: { input: {}, output: {} },
    reload: { input: {}, output: {} },
    plugins: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a34.healthy",
  async setup(ctx) {
    let calls = 0
    await ctx.agent.transform((editor) => {
      calls += 1
      const capture = observe(editor, `${ctx.location.directory}/a34-healthy.jsonl`)
      capture("before")
      const cleared = editor.remove("build")
      capture("cleared", cleared === undefined)
      for (const id of primary) {
        const result = editor.update(id, (agent) => {
          agent.mode = "primary"
          agent.hidden = false
          agent.description = `healthy ${id}`
        })
        capture(`created ${id}`, result === undefined)
      }
      editor.default("a34-m")
      capture("default")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({
        list: await ctx.agent.list(),
        gets: await Promise.all(ids.map((agentID) => ctx.agent.get({ agentID }).then(
          (response) => ({ response }),
          (error: unknown) => ({ error: error instanceof Error ? error.message : String(error) }),
        ))),
      }),
      reload: async () => {
        const before = calls
        const voidResult = (await ctx.agent.reload()) === undefined
        return { before, after: calls, voidResult }
      },
      plugins: async () => {
        const plugins = await ctx.plugin.list()
        return plugins.data
          .filter((plugin) => plugin.id === "fixture.agent-context.a34.broken")
          .map((plugin) => ({
            id: plugin.id,
            status: plugin.state.status,
            error: plugin.state.status === "failed" ? plugin.state.error : null,
            ref: plugin.state.status === "failed" ? plugin.state.ref : null,
          }))
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a34-healthy-marker`, "finalized\n")
    }
  },
})
