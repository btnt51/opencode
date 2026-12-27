import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"
import { Agent } from "@opencode/schema/agent"
import { observe } from "./a30-observe"

const definition = Rpc.define({
  id: "fixture.agent-context.a30.broken",
  methods: {
    ping: { input: {}, output: {} },
    register: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a30.broken",
  async setup(ctx) {
    let fail = false
    await ctx.rpc.register(definition, {
      ping: async () => "pong",
      register: async () => {
        await ctx.agent.transform((editor) => {
          const capture = observe(editor, `${ctx.location.directory}/a30-broken.jsonl`)
          capture(fail ? "retry" : "before")
          const id = fail ? "a30-partial" : "a30-previous"
          const added = editor.update(id, (agent) => {
            capture("new", agent)
            agent.description = `contribution ${id}`
          })
          capture("created", added === undefined)
          const failure = new Error("A30 update failed")
          try {
            const result = editor.update("a30-z", (agent) => {
              capture("existing", agent)
              if (!fail) {
                agent.description = "previous z"
                agent.id = Agent.ID.make("a30-false")
                return
              }
              agent.description = "partial z"
              const first = agent.permissions[0]
              if (!first) throw new Error("A30 missing initial permission")
              first.effect = "deny"
              capture("partial", agent)
              throw failure
            })
            capture("updated", result === undefined)
          } catch (error: unknown) {
            appendFileSync(`${ctx.location.directory}/a30-caught.jsonl`, JSON.stringify(error === failure) + "\n")
            throw error
          }
        })
        return ctx.agent.get({ agentID: "a30-previous" })
      },
      fail: async () => {
        fail = true
        return "armed"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a30-broken-marker`, "finalized\n")
    }
  },
})
