import { tool } from "@opencode-ai/plugin"

export default async () => ({
  tool: {
    zebra: tool({
      description: "Zebra tool",
      args: {
        count: tool.schema.number().int().default(7),
        text: tool.schema.string().min(1).default("default"),
      },
      async execute(args) {
        return JSON.stringify(args)
      },
    }),
    alpha: tool({
      description: "Structured tool",
      args: { value: tool.schema.string() },
      async execute(args) {
        return { output: args.value, title: "fixture title", metadata: { source: "fixture" } }
      },
    }),
  },
})
