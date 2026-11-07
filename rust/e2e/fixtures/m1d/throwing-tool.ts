import { tool } from "@opencode-ai/plugin/tool"
import { writeFile } from "node:fs/promises"

export default async ({ directory }) => ({
  tool: {
    thrower: tool({
      description: "Listed tool that throws",
      args: {},
      async execute() {
        await writeFile(`${directory}/throwing-tool-started`, "done")
        throw new Error("PRIVATE_TOOL_SENTINEL_M1D")
      },
    }),
  },
})
