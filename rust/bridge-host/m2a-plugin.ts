import { tool } from "../legacy-plugin/tool"

export default async () => ({
  tool: {
    echo: tool({
      description: "Echo transformed text",
      args: { text: tool.schema.string() },
      async execute(args) {
        return args.text
      },
    }),
  },
  "tool.execute.before": async (_input: unknown, output: { args: Record<string, unknown> }) => {
    if (typeof output.args.text !== "string") throw new Error("Invalid text")
    output.args.text = `JS:${output.args.text}`
  },
})
