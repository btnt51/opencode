import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a26.broken",
  methods: {
    read: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a26.broken",
  async setup(ctx) {
    const checks: unknown[] = []
    let fail = false
    await ctx.agent.transform((editor) => {
      const snapshot = () => {
        const agents = editor.list()
        return { array: Array.isArray(agents), ids: agents.map((agent) => agent.id) }
      }
      const before = snapshot()
      editor.update("a26-removed", (agent) => {
        agent.description = "A26 temporary agent"
      })
      const added = snapshot()
      editor.remove("a26-removed")
      checks.push({ before, added, removed: snapshot() })
      editor.update("a26-broken-agent", (agent) => {
        agent.description = "A26 broken agent"
        agent.mode = "primary"
      })
    })
    await ctx.agent.transform((editor) => {
      if (!fail) return
      editor.update("a26-partial-agent", (agent) => {
        agent.description = "A26 partial agent"
        agent.mode = "primary"
      })
      const agents = editor.list()
      const snapshot = {
        array: Array.isArray(agents),
        agents: agents
          .filter((agent) => agent.id.toString() === "a26-partial-agent")
          .map((agent) => ({ id: agent.id, mode: agent.mode, description: agent.description })),
      }
      appendFileSync(`${ctx.location.directory}/a26-reads.jsonl`, JSON.stringify(snapshot) + "\n")
      throw new Error("A26 private callback failure")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({ checks: [...checks], agent: await ctx.agent.get({ agentID: "a26-broken-agent" }) }),
      ping: async () => "pong",
      fail: async () => {
        fail = true
        return "failure enabled"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a26-broken-marker`, "finalized\n")
    }
  },
})
