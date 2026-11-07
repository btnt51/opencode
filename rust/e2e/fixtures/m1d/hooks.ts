import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin"
import { writeFile } from "node:fs/promises"

const fixture: Plugin = async ({ directory }) => ({
  tool: {
    metadata: tool({
      description: "Metadata ordering",
      args: {},
      async execute(_args, context) {
        context.metadata({ title: "early", metadata: { a: 1, shared: "first" } })
        context.metadata({ metadata: { b: 2, shared: "later" } })
        return {
          output: "ok",
          metadata: { c: 3, shared: "final", title: "returned-metadata" },
          title: "final-title",
        }
      },
    }),
    stringMetadata: tool({
      description: "String result with metadata updates",
      args: {},
      async execute(_args, context) {
        context.metadata({ title: "string-title", metadata: { retained: true, shared: "update" } })
        return "plain result"
      },
    }),
    ask: tool({
      description: "Unsupported permission request",
      args: {},
      async execute(_args, context) {
        await context.ask({ permission: "read", patterns: ["*"], always: [], metadata: {} })
        return "must not succeed"
      },
    }),
    wait: tool({
      description: "Cooperative cancellation",
      args: { delay: tool.schema.number().default(10000) },
      async execute(args, context) {
        await writeFile(`${directory}/legacy-execute-started`, "done")
        await new Promise<void>((resolve) => {
          if (context.abort.aborted) return resolve()
          const finish = () => {
            clearTimeout(timer)
            context.abort.removeEventListener("abort", finish)
            resolve()
          }
          const timer = setTimeout(finish, args.delay)
          context.abort.addEventListener("abort", finish, { once: true })
        })
        if (context.abort.aborted) await writeFile(`${directory}/legacy-aborted`, "done")
        return "settled"
      },
    }),
  },
})
export default fixture
