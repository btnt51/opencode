export * as ClaudeSessions from "./sessions.js"

import type { LanguageModelV3FunctionTool, LanguageModelV3Prompt } from "@ai-sdk/provider"
import type { Options, SDKMessage } from "@anthropic-ai/claude-agent-sdk"

// The models deliverable uses standalone utility calls. Durable conversations
// remain owned by Rust and are admitted separately from this adapter.
export interface Request {
  readonly sessionID?: string
  readonly sourceID?: string
  readonly model: string
  readonly effort?: Options["effort"]
  readonly maxOutputTokens?: number
  readonly connection?: Readonly<Record<string, string>>
  readonly system: NonNullable<Options["systemPrompt"]>
  readonly prompt: LanguageModelV3Prompt
  readonly tools: readonly LanguageModelV3FunctionTool[]
  readonly emit: (message: SDKMessage) => void
}
