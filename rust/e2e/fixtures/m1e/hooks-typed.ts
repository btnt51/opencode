import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin/tool"

const fixture: Plugin = async () => ({
  tool: {
    echo: tool({
      description: "Hooked echo",
      args: { text: tool.schema.string() },
      async execute(args) {
        return args.text
      },
    }),
  },
  async "tool.execute.before"({ tool: _tool, sessionID, callID }, { args: _args }) {
    void sessionID
    void callID
  },
  async "tool.execute.after"({ tool: _tool, sessionID, callID, args: _args }, { title: _title, output: _output, metadata: _metadata }) {
    void sessionID
    void callID
  },
})

export default fixture
