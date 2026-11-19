import { describe, expect } from "bun:test"
import fs from "fs/promises"
import path from "path"
import { Effect } from "effect"
import { LayerNode } from "@opencode-ai/core/effect/layer-node"
import { ToolRegistry } from "@/tool/registry"
import { Tool } from "@/tool/tool"
import { TestInstance } from "../fixture/fixture"
import { testEffect } from "../lib/effect"
import { TestConfig } from "../fixture/config"
import { Config } from "@/config/config"
import { Agent } from "@/agent/agent"
import { InstanceState } from "@/effect/instance-state"
import { MessageID, SessionID } from "@/session/schema"
import { RuntimeFlags } from "@/effect/runtime-flags"

const configLayer = TestConfig.layer({
  directories: () => InstanceState.directory.pipe(Effect.map((directory) => [path.join(directory, ".opencode")])),
})
const root = LayerNode.group([ToolRegistry.node, Agent.node])
const it = testEffect(
  LayerNode.compile(root, [
    [Config.node, configLayer],
    [RuntimeFlags.node, RuntimeFlags.layer({ disableDefaultPlugins: true })],
  ]),
)

describe("legacy plugin ToolContext metadata and ask", () => {
  it.instance(
    "keeps plugin tool context across allow, deny, and allow again",
    () =>
      Effect.gen(function* () {
        const test = yield* TestInstance
        const tools = path.join(test.directory, ".opencode", "tools")
        const helperPath = Bun.env.LC_PLUGIN_TOOL_HELPER
        if (!helperPath) throw new Error("Missing pinned plugin tool helper path")
        yield* Effect.promise(() => fs.mkdir(tools, { recursive: true }))
        const source = [
          `import { tool } from ${JSON.stringify(helperPath)}`,
          "const contexts = []",
          "export default tool({",
          "  description: 'ToolContext evidence',",
          "  args: { phase: tool.schema.enum(['allow', 'deny', 'allow-again']) },",
          "  execute: async ({ phase }, context) => {",
          "    const observed = { phase, sessionID: context.sessionID, messageID: context.messageID, agent: context.agent, directory: context.directory, worktree: context.worktree, aborted: context.abort.aborted }",
          "    context.metadata({ title: `LC:${phase}`, metadata: { phase } })",
          "    try {",
          "      await context.ask({ permission: 'lc.probe', patterns: ['owned/*'], always: ['owned/*'], metadata: { phase } })",
          "      observed.ask = 'fulfilled'",
          "      contexts.push(observed)",
          "      await Bun.write(Bun.env.LC_TOOL_CONTEXT, JSON.stringify(contexts))",
          "      return `LC_OK:${phase}`",
          "    } catch (error) {",
          "      observed.ask = error instanceof Error ? error.message : String(error)",
          "      contexts.push(observed)",
          "      await Bun.write(Bun.env.LC_TOOL_CONTEXT, JSON.stringify(contexts))",
          "      if (phase !== 'deny' || observed.ask !== 'LC_DENIED:deny') throw error",
          "      return 'LC_DENIED:deny'",
          "    }",
          "  },",
          "})",
          "",
        ].join("\n")
        yield* Effect.promise(() => Bun.write(path.join(tools, "context.ts"), source))

        const registry = yield* ToolRegistry.Service
        const loaded = (yield* registry.all()).find((tool) => tool.id === "context")
        if (!loaded) throw new Error("custom context tool was not registered")
        const agents = yield* Agent.Service
        const agent = yield* agents.defaultInfo()
        const phases = ["allow", "deny", "allow-again"] as const
        const metadataCalls: Array<{ title?: string; metadata?: Record<string, unknown> }> = []
        const metadataEffects: string[] = []
        const asks: Array<{ permission: string; patterns: string[]; always: string[]; metadata: Record<string, unknown> }> = []
        const outputs: string[] = []
        for (const phase of phases) {
          const messageID = MessageID.make(`msg_lc_${phase}`)
          const result = yield* loaded.execute(
            { phase },
            {
              sessionID: SessionID.make("ses_lc_tool_context"),
              messageID,
              agent: agent.name,
              abort: new AbortController().signal,
              messages: [],
              metadata(input) {
                metadataCalls.push(input)
                return Effect.sync(() => {
                  metadataEffects.push(JSON.stringify(input))
                })
              },
              ask(input) {
                asks.push(input)
                if (phase === "deny") return Effect.fail(new Error("LC_DENIED:deny"))
                return Effect.void
              },
            } satisfies Tool.Context,
          )
          outputs.push(result.output)
        }
        const contexts = yield* Effect.promise(() => Bun.file(Bun.env.LC_TOOL_CONTEXT).json())
        const observed = {
          directory: test.directory,
          worktree: contexts[0]?.worktree,
          contexts,
          metadataCalls,
          metadataEffects,
          asks,
          outputs,
        }
        yield* Effect.promise(() => Bun.write(Bun.env.LC_RESULT, JSON.stringify(observed)))
        expect(contexts).toHaveLength(3)
        expect(metadataCalls).toHaveLength(3)
        expect(metadataEffects).toHaveLength(0)
        expect(asks).toHaveLength(3)
        expect(outputs).toEqual(["LC_OK:allow", "LC_DENIED:deny", "LC_OK:allow-again"])
      }),
    { git: true, config: { plugin: [] } },
  )
})
