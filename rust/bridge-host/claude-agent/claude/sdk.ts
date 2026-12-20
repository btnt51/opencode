export * as ClaudeSDK from "./sdk.js"

import type { query, getSessionInfo, forkSession, deleteSession, getSessionMessages } from "@anthropic-ai/claude-agent-sdk"

// Loaded on first use, so opencode starts without loading the SDK.
let sdk: Promise<{ query: typeof query; getSessionInfo: typeof getSessionInfo; forkSession: typeof forkSession; deleteSession: typeof deleteSession; getSessionMessages: typeof getSessionMessages }> | undefined

export function load() {
  sdk ??= import("@anthropic-ai/claude-agent-sdk").catch((cause) => {
    // Let the next request try again, for example after the SDK is installed.
    sdk = undefined
    throw new Error("Claude Agent SDK isn't installed. Install @anthropic-ai/claude-agent-sdk to use Claude Agent.", {
      cause,
    })
  })
  return sdk
}
