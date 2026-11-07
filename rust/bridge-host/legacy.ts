import type { Plugin } from "@opencode/plugin/promise/plugin"
import type { ToolContext } from "@opencode/plugin/promise/tool"
import type { Hooks, PluginInput, ToolDefinition } from "../legacy-plugin"
import { tool } from "../legacy-plugin/tool"

const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value)
const unsupported = () => {
  throw new Error("Unsupported legacy feature")
}

export function legacy(factories: unknown[], directory: string, invocations: ReadonlyMap<string, AbortSignal>): Plugin {
  return {
    id: "opencode.bridge.legacyTools",
    async setup(ctx) {
      const cleanups: (() => unknown)[] = []
      const definitions = new Map<string, ToolDefinition>()
      const before: NonNullable<Hooks["tool.execute.before"]>[] = []
      const after: NonNullable<Hooks["tool.execute.after"]>[] = []
      const namespace = `legacy_${crypto.randomUUID().replaceAll("-", "")}`
      let closing: Promise<void> | undefined
      const close = () =>
        (closing ??= (async () => {
          // Mark ownership consumed before invoking plugin code, including rejecting disposers.
          const disposes = cleanups.splice(0).toReversed()
          const results = await Promise.allSettled(disposes.map((dispose) => Promise.resolve().then(dispose)))
          if (results.some((result) => result.status === "rejected")) throw new Error("Legacy cleanup failed")
        })())
      try {
        const input = Object.defineProperties(
          { directory, worktree: directory },
          Object.fromEntries(
            ["client", "project", "experimental_workspace", "serverUrl", "$"].map((name) => [
              name,
              { get: unsupported },
            ]),
          ),
        ) as PluginInput
        for (const factory of factories) {
          if (typeof factory !== "function") throw new Error("Invalid legacy factory")
          const hooks: unknown = await factory(input, {})
          if (!object(hooks)) throw new Error("Invalid legacy hooks")
          if (hooks.dispose !== undefined) {
            if (typeof hooks.dispose !== "function") throw new Error("Invalid legacy dispose")
            cleanups.push(hooks.dispose as () => unknown)
          }
          if (
            Object.keys(hooks).some(
              (key) => !["tool", "dispose", "tool.execute.before", "tool.execute.after"].includes(key),
            )
          )
            unsupported()
          for (const key of ["tool.execute.before", "tool.execute.after"] as const) {
            if (hooks[key] === undefined) continue
            if (typeof hooks[key] !== "function") throw new Error("Invalid legacy execution hook")
          }
          if (hooks["tool.execute.before"])
            before.push(hooks["tool.execute.before"] as NonNullable<Hooks["tool.execute.before"]>)
          if (hooks["tool.execute.after"])
            after.push(hooks["tool.execute.after"] as NonNullable<Hooks["tool.execute.after"]>)
          if (hooks.tool === undefined) continue
          if (!object(hooks.tool)) throw new Error("Invalid legacy tools")
          for (const [name, definition] of Object.entries(hooks.tool)) {
            if (
              !name.length ||
              definitions.has(name) ||
              !object(definition) ||
              typeof definition.description !== "string" ||
              !object(definition.args) ||
              !Object.values(definition.args).every((schema) => schema instanceof tool.schema.ZodType) ||
              typeof definition.execute !== "function"
            )
              throw new Error("Invalid legacy definition")
            definitions.set(name, definition as ToolDefinition)
          }
        }
        const registeredNames = new Map([...definitions.keys()].map((name, index) => [name, `tool_${index}`]))
        const publicNames = new Map([...registeredNames].map(([name, registered]) => [registered, name]))
        await ctx.tool.transform((editor) => {
          for (const [name, definition] of definitions) {
            const schema = tool.schema.object(definition.args)
            editor.add({
              name: registeredNames.get(name)!,
              description: definition.description,
              input: schema,
              options: { codemode: false, namespace },
              async execute(args, context) {
                context.signal.throwIfAborted()
                if (!object(args)) throw new Error("Invalid legacy args")
                const input = { tool: name, sessionID: context.sessionID, callID: context.id }
                const pending = { args }
                for (const hook of before) {
                  context.signal.throwIfAborted()
                  await hook(input, pending)
                  context.signal.throwIfAborted()
                }
                const metadata: Record<string, unknown> = {}
                const update = (value: unknown) => {
                  if (!object(value)) throw new Error("Invalid legacy metadata")
                  if (value.metadata !== undefined) {
                    if (!object(value.metadata)) throw new Error("Invalid legacy metadata")
                    Object.assign(metadata, value.metadata)
                  }
                  if (value.title !== undefined) {
                    if (typeof value.title !== "string") throw new Error("Invalid legacy title")
                    metadata.title = value.title
                  }
                }
                const result = await definition.execute(schema.parse(args), {
                  sessionID: context.sessionID,
                  messageID: context.messageID,
                  agent: context.agent,
                  directory,
                  worktree: directory,
                  abort: context.signal,
                  metadata: update,
                  ask: async () => unsupported(),
                })
                context.signal.throwIfAborted()
                if (typeof result !== "string") {
                  if (!object(result) || typeof result.output !== "string") throw new Error("Invalid legacy result")
                  if (result.attachments !== undefined) unsupported()
                  update(result)
                }
                const content = typeof result === "string" ? result : result.output
                if (!after.length) return { content, metadata }
                const output = {
                  title: typeof metadata.title === "string" ? metadata.title : "",
                  output: content,
                  metadata,
                }
                for (const hook of after) {
                  context.signal.throwIfAborted()
                  await hook({ ...input, args }, output)
                  context.signal.throwIfAborted()
                  if (
                    typeof output.title !== "string" ||
                    typeof output.output !== "string" ||
                    !object(output.metadata) ||
                    (output as Record<string, unknown>).attachments !== undefined
                  )
                    throw new Error("Invalid legacy after output")
                }
                return { content: output.output, metadata: { ...output.metadata, title: output.title } }
              },
            })
          }
        })
        await ctx.rpc.register(
          {
            id: "opencode.bridge.legacyTools",
            methods: { list: { input: {}, output: {} }, execute: { input: {}, output: {} } },
            events: {},
          },
          {
            async list(input) {
              if (!object(input) || Object.keys(input).length) throw new Error("Invalid legacy list input")
              return (await ctx.tool.list())
                .filter((entry) => entry.options?.namespace === namespace && publicNames.has(entry.name))
                .map((entry) => ({ name: publicNames.get(entry.name)!, description: entry.description }))
                .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
            },
            async execute(input, context) {
              if (!object(input) || typeof input.name !== "string" || !object(input.args) || !object(input.context))
                throw new Error("Invalid legacy execute input")
              const identifiers = input.context
              if (
                !["sessionID", "messageID", "agent", "callID"].every(
                  (key) => typeof identifiers[key] === "string" && identifiers[key].length,
                )
              )
                throw new Error("Invalid legacy context")
              const registered = registeredNames.get(input.name)
              const selected = (await ctx.tool.list()).find(
                (entry) => entry.options?.namespace === namespace && entry.name === registered,
              )
              if (!selected) throw new Error("Unknown legacy tool")
              // The SDK transport can cancel its response without aborting the server-side handler.
              const signal =
                typeof input.bridgeInvocation === "string" ? invocations.get(input.bridgeInvocation) : undefined
              if (!signal) throw new Error("Unknown legacy invocation")
              return selected.execute(input.args, {
                sessionID: identifiers.sessionID as ToolContext["sessionID"],
                messageID: identifiers.messageID as ToolContext["messageID"],
                agent: identifiers.agent as ToolContext["agent"],
                id: identifiers.callID as ToolContext["id"],
                signal: AbortSignal.any([context.signal, signal]),
                progress: async () => {},
              })
            },
          },
        )
        return close
      } catch (error) {
        await close()
        throw error
      }
    },
  }
}
