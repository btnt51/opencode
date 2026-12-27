import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { observe } from "./a34-observe"

const definition = Rpc.define({
  id: "fixture.agent-context.a34.broken",
  methods: {
    ping: { input: {}, output: {} },
    register: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a34.broken",
  async setup(ctx) {
    let fail = false
    await ctx.rpc.register(definition, {
      ping: async () => "pong",
      register: async () => {
        await ctx.agent.transform((editor) => {
          const capture = observe(editor, `${ctx.location.directory}/a34-broken.jsonl`)
          capture(fail ? "retry" : "before")
          const id = fail ? "a34-partial" : "a34-previous"
          const added = editor.update(id, (agent) => {
            agent.mode = "primary"
            agent.hidden = false
            agent.description = `contribution ${id}`
          })
          capture("contribution", added === undefined)
          for (const key of ["a34-m", "a34-m", "a34-missing"]) {
            const result = editor.remove(key)
            capture(`removed ${key}`, result === undefined)
          }
          if (fail) throw new Error("A34 removal failure")
        })
        return ctx.agent.get({ agentID: "a34-previous" })
      },
      fail: async () => {
        fail = true
        return "armed"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a34-broken-marker`, "finalized\n")
    }
  },
})
