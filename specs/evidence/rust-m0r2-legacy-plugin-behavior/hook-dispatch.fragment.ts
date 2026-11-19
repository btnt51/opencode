import { describe, expect } from "bun:test"
import { createHash } from "crypto"
import { Effect } from "effect"
import { CrossSpawnSpawner } from "@opencode-ai/core/cross-spawn-spawner"
import { Npm } from "@opencode-ai/core/npm"
import path from "path"
import { pathToFileURL } from "url"
import { Account } from "../../src/account/account"
import { Auth } from "../../src/auth"
import { RuntimeFlags } from "../../src/effect/runtime-flags"
import { Plugin } from "../../src/plugin/index"
import { TestInstance } from "../fixture/fixture"
import { testEffect } from "../lib/effect"
import { AccountTest } from "../fake/account"
import { AuthTest } from "../fake/auth"
import { NpmTest } from "../fake/npm"
import { AppNodeBuilder } from "@opencode-ai/core/effect/app-node-builder"
import { LayerNode } from "@opencode-ai/core/effect/layer-node"

const it = testEffect(
  AppNodeBuilder.build(LayerNode.group([Plugin.node, CrossSpawnSpawner.node]), [
    [Auth.node, AuthTest.empty],
    [Account.node, AccountTest.empty],
    [Npm.node, NpmTest.noop],
    [RuntimeFlags.node, RuntimeFlags.layer({ disableDefaultPlugins: true })],
  ]),
)

const user = {
  id: "msg_hd",
  sessionID: "ses_hd",
  role: "user",
  time: { created: 1 },
  agent: "build",
  model: { providerID: "fixture", modelID: "fixture" },
}

function part(label: string) {
  return { id: `prt_hd_${label}`, sessionID: "ses_hd", messageID: "msg_hd", type: "text", text: label }
}

function pluginSource(label: "A" | "B") {
  return [
    `const label = ${JSON.stringify(label)}`,
    "const clone = (value) => JSON.parse(JSON.stringify(value))",
    "const part = (suffix) => ({ id: `prt_hd_${suffix}`, sessionID: 'ses_hd', messageID: 'msg_hd', type: 'text', text: suffix })",
    "async function visit(hook, input, output, mutate) {",
    "  const trace = globalThis.__HD_TRACE ||= []",
    "  trace.push({ hook, marker: `${label}:start`, input: clone(input), output: clone(output) })",
    "  await Promise.resolve()",
    "  mutate()",
    "  trace.push({ hook, marker: `${label}:end`, input: clone(input), output: clone(output) })",
    "}",
    "export default async () => ({",
    '  "chat.message": (input, output) => visit("chat.message", input, output, () => output.parts.push(part(label))),',
    '  "command.execute.before": (input, output) => visit("command.execute.before", input, output, () => output.parts.push(part(label))),',
    '  "tool.execute.before": (input, output) => visit("tool.execute.before", input, output, () => { output.args.order += label }),',
    '  "tool.execute.after": (input, output) => visit("tool.execute.after", input, output, () => { output.output += label }),',
    '  "experimental.chat.messages.transform": (input, output) => visit("experimental.chat.messages.transform", input, output, () => output.messages.push({ info: USER_MESSAGE_PLACEHOLDER, parts: [part(label)] })),',
    '  "experimental.session.compacting": (input, output) => visit("experimental.session.compacting", input, output, () => output.context.push(label)),',
    '  "experimental.text.complete": (input, output) => visit("experimental.text.complete", input, output, () => { output.text += label }),',
    '  "tool.definition": (input, output) => visit("tool.definition", input, output, () => { output.description += label }),',
    "})",
    "",
  ].join("\n").replace("USER_MESSAGE_PLACEHOLDER", JSON.stringify(user))
}

function withProject<A, E, R>(sourceA: string, sourceB: string, self: Effect.Effect<A, E, R>) {
  return Effect.gen(function* () {
    const test = yield* TestInstance
    const fileA = path.join(test.directory, "plugin-a.ts")
    const fileB = path.join(test.directory, "plugin-b.ts")
    yield* Effect.all(
      [
        Effect.promise(() => Bun.write(fileA, sourceA)),
        Effect.promise(() => Bun.write(fileB, sourceB)),
        Effect.promise(() => Bun.write(path.join(test.directory, "opencode.json"), JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          plugin: [pathToFileURL(fileA).href, pathToFileURL(fileB).href],
        }, null, 2))),
      ],
      { discard: true, concurrency: 3 },
    )
    return yield* self
  })
}

describe("plugin.trigger", () => {
  it.instance(
    "dispatches eight legacy hooks through two loaded plugins in order",
    () =>
      withProject(pluginSource("A"), pluginSource("B"), Effect.gen(function* () {
        const test = yield* TestInstance
        const pluginSources = yield* Effect.promise(async () =>
          Promise.all(["plugin-a.ts", "plugin-b.ts"].map(async (name) => {
            const file = path.join(test.directory, name)
            const bytes = new Uint8Array(await Bun.file(file).arrayBuffer())
            return {
              path: file,
              bytes: bytes.byteLength,
              sha256: createHash("sha256").update(bytes).digest("hex"),
            }
          })),
        )
        const plugin = yield* Plugin.Service
        const chatInput = { sessionID: "ses_hd", messageID: "msg_hd", agent: "build" }
        const chatOutput = { message: user, parts: [] }
        yield* plugin.trigger("chat.message", chatInput, chatOutput)

        const commandInput = { command: "hd", sessionID: "ses_hd", arguments: "" }
        const commandOutput = { parts: [] }
        yield* plugin.trigger("command.execute.before", commandInput, commandOutput)

        const beforeInput = { tool: "hd", sessionID: "ses_hd", callID: "call_hd" }
        const beforeOutput = { args: { order: "" } }
        yield* plugin.trigger("tool.execute.before", beforeInput, beforeOutput)

        const afterInput = { ...beforeInput, args: { trusted: true } }
        const afterOutput = { title: "hd", output: "", metadata: { trusted: true } }
        yield* plugin.trigger("tool.execute.after", afterInput, afterOutput)

        const messagesOutput = { messages: [] }
        yield* plugin.trigger("experimental.chat.messages.transform", {}, messagesOutput)

        const compactInput = { sessionID: "ses_hd" }
        const compactOutput = { context: [] }
        yield* plugin.trigger("experimental.session.compacting", compactInput, compactOutput)

        const completeInput = { sessionID: "ses_hd", messageID: "msg_hd", partID: "prt_hd" }
        const completeOutput = { text: "" }
        yield* plugin.trigger("experimental.text.complete", completeInput, completeOutput)

        const definitionInput = { toolID: "hd" }
        const definitionOutput = { description: "", parameters: {} }
        yield* plugin.trigger("tool.definition", definitionInput, definitionOutput)

        const trace = (globalThis as typeof globalThis & {
          __HD_TRACE?: Array<{ hook: string; marker: string; input: unknown; output: unknown }>
        }).__HD_TRACE ?? []
        const outputs = {
          chat: { message: chatOutput.message, parts: chatOutput.parts },
          command: commandOutput,
          before: beforeOutput,
          after: afterOutput,
          messages: messagesOutput,
          compact: compactOutput,
          complete: completeOutput,
          definition: definitionOutput,
        }
        const observation = { pluginSources, trace, outputs }
        yield* Effect.promise(() => Bun.write(Bun.env.HD_RESULT, JSON.stringify(observation)))

        const hookNames = [
          "chat.message",
          "command.execute.before",
          "tool.execute.before",
          "tool.execute.after",
          "experimental.chat.messages.transform",
          "experimental.session.compacting",
          "experimental.text.complete",
          "tool.definition",
        ]
        const expectedInputs = {
          "chat.message": chatInput,
          "command.execute.before": commandInput,
          "tool.execute.before": beforeInput,
          "tool.execute.after": afterInput,
          "experimental.chat.messages.transform": {},
          "experimental.session.compacting": compactInput,
          "experimental.text.complete": completeInput,
          "tool.definition": definitionInput,
        }
        expect(trace).toHaveLength(32)
        for (const hook of hookNames) {
          const rows = trace.filter((row) => row.hook === hook)
          expect(rows.map((row) => row.marker)).toEqual(["A:start", "A:end", "B:start", "B:end"])
          expect(rows.map((row) => row.input)).toEqual([expectedInputs[hook], expectedInputs[hook], expectedInputs[hook], expectedInputs[hook]])
          expect(rows[1].output).toEqual(rows[2].output)
        }
        expect(chatOutput.parts).toEqual([part("A"), part("B")])
        expect(commandOutput.parts).toEqual([part("A"), part("B")])
        expect(beforeOutput.args.order).toBe("AB")
        expect(afterOutput).toEqual({ title: "hd", output: "AB", metadata: { trusted: true } })
        expect(messagesOutput.messages).toEqual([
          { info: user, parts: [part("A")] },
          { info: user, parts: [part("B")] },
        ])
        expect(compactOutput.context).toEqual(["A", "B"])
        expect(completeOutput.text).toBe("AB")
        expect(definitionOutput).toEqual({ description: "AB", parameters: {} })
      })),
    { git: true },
  )
})
