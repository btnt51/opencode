import { tool } from "@opencode-ai/plugin/tool"

export default async () => ({
  tool: {
    echo: tool({
      description: "Duplicate echo",
      args: {},
      async execute() {
        return "duplicate"
      },
    }),
  },
})
