import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"
import { writeFile } from "node:fs/promises"

const fixture: Plugin = async ({ directory, worktree }, options) => ({
  tool: {
    echo: tool({
      description: "Legacy echo",
      args: { text: tool.schema.string().min(1) },
      async execute(args, context) {
        return JSON.stringify({
          text: args.text,
          directory,
          worktree,
          contextDirectory: context.directory,
          contextWorktree: context.worktree,
          sessionID: context.sessionID,
          messageID: context.messageID,
          agent: context.agent,
          aborted: context.abort.aborted,
          options,
        })
      },
    }),
  },
  async dispose() {
    await new Promise((resolve) => setTimeout(resolve, 50))
    await writeFile(`${directory}/legacy-disposed`, "done")
  },
})
export default fixture
