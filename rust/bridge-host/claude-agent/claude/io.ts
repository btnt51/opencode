export * as ClaudeIO from "./io.js"

import type { Options } from "@anthropic-ai/claude-agent-sdk"

export interface Interface {
  readonly spawn?: Options["spawnClaudeCodeProcess"]
  readonly env: () => Record<string, string | undefined>
}
