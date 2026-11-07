export { tool } from "./tool"
export type { ToolContext, ToolDefinition, ToolResult, ToolAttachment } from "./tool"
import type { ToolDefinition } from "./tool"

/** Supported legacy subset: custom tools, execution hooks and asynchronous disposal. */
export type PluginInput = {
  directory: string
  worktree: string
  client: unknown
  project: unknown
  experimental_workspace: unknown
  serverUrl: unknown
  $: unknown
}
export type Hooks = {
  tool?: Record<string, ToolDefinition>
  "tool.execute.before"?: (
    input: { tool: string; sessionID: string; callID: string },
    output: { args: Record<string, unknown> },
  ) => Promise<void>
  "tool.execute.after"?: (
    input: { tool: string; sessionID: string; callID: string; args: Record<string, unknown> },
    output: { title: string; output: string; metadata: Record<string, unknown> },
  ) => Promise<void>
  dispose?: () => Promise<void>
}
export type Plugin = (input: PluginInput, options?: Record<string, unknown>) => Promise<Hooks>
