import { tool } from "@opencode-ai/plugin/tool"

export default async () => ({
  tool: {
    attachment: tool({
      description: "Returns an unsupported attachment",
      args: {},
      async execute() {
        return {
          output: "attachment",
          attachments: [{
            type: "file",
            mime: "text/plain",
            url: "data:text/plain,hello",
            filename: "x.txt",
          }],
        }
      },
    }),
  },
})
