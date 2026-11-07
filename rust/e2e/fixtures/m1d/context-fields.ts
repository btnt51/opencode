import { tool } from "@opencode-ai/plugin/tool"

export default async () => ({
  tool: {
    contextFields: tool({
      description: "Checks documented legacy context fields",
      args: {},
      async execute(_args, context) {
        const legacyContext = context as unknown as { id?: unknown; callID?: unknown }
        return JSON.stringify({ idAbsent: legacyContext.id === undefined, callIDAbsent: legacyContext.callID === undefined })
      },
    }),
  },
})
