import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin"

const definition = Rpc.define({
  id: "fixture.agent-context.a22.broken",
  methods: {
    read: { input: {}, output: {} },
    ping: { input: {}, output: {} },
    fail: { input: {}, output: {} },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a22.broken",
  async setup(ctx) {
    const checks: unknown[] = []
    let fail = false
    await ctx.agent.transform((editor) => {
      const missing = editor.get("a22-missing") === undefined
      editor.update("a22-removed", (agent) => {
        agent.description = "A22 temporary agent"
      })
      const before = editor.get("a22-removed")?.id
      editor.remove("a22-removed")
      checks.push({ missing, before, removed: editor.get("a22-removed") === undefined })
      editor.update("a22-broken-agent", (agent) => {
        agent.description = "A22 broken agent"
        agent.mode = "primary"
      })
    })
    await ctx.agent.transform((editor) => {
      if (!fail) return
      editor.update("a22-partial-agent", (agent) => {
        agent.description = "A22 partial agent"
        agent.mode = "primary"
      })
      const agent = editor.get("a22-partial-agent")
      const snapshot = { id: agent?.id, mode: agent?.mode, description: agent?.description }
      appendFileSync(`${ctx.location.directory}/a22-reads.jsonl`, JSON.stringify(snapshot) + "\n")
      throw new Error("A22 private callback failure")
    })
    await ctx.rpc.register(definition, {
      read: async () => ({ checks: [...checks], agent: await ctx.agent.get({ agentID: "a22-broken-agent" }) }),
      ping: async () => "pong",
      fail: async () => {
        fail = true
        return "failure enabled"
      },
    })
    return async () => {
      await appendFile(`${ctx.location.directory}/a22-broken-marker`, "finalized\n")
    }
  },
})
