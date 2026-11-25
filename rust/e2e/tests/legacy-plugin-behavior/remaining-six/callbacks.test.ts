import { describe, expect } from "bun:test"
import { Cause, Effect, Exit } from "effect"
import path from "path"
import { pathToFileURL } from "url"
import { Auth } from "../../src/auth"
import { Account } from "../../src/account/account"
import { RuntimeFlags } from "../../src/effect/runtime-flags"
import { InstanceState } from "../../src/effect/instance-state"
import { Plugin } from "../../src/plugin/index"
import { WorkspaceAdapterRuntime } from "../../src/control-plane/workspace-adapter-runtime"
import { TestInstance } from "../fixture/fixture"
import { testEffect } from "../lib/effect"
import { AccountTest } from "../fake/account"
import { AuthTest } from "../fake/auth"
import { NpmTest } from "../fake/npm"
import { CrossSpawnSpawner } from "@opencode-ai/core/cross-spawn-spawner"
import { Npm } from "@opencode-ai/core/npm"
import { AppNodeBuilder } from "@opencode-ai/core/effect/app-node-builder"
import { LayerNode } from "@opencode-ai/core/effect/layer-node"

const it = testEffect(
  AppNodeBuilder.build(LayerNode.group([Plugin.node, CrossSpawnSpawner.node]), [
    [Auth.node, AuthTest.empty],
    [Account.node, AccountTest.empty],
    [Npm.node, NpmTest.noop],
    [RuntimeFlags.node, RuntimeFlags.layer({ disableDefaultPlugins: true, experimentalWorkspaces: true })],
  ]),
)

function pluginSetup(sources: string[]) {
  return Effect.gen(function* () {
    const test = yield* TestInstance
    const files = sources.map((_, index) => path.join(test.directory, `plugin-${index}.ts`))
    yield* Effect.all(
      [
        ...files.map((file, index) => Effect.promise(() => Bun.write(file, sources[index]))),
        Effect.promise(() => Bun.write(path.join(test.directory, "opencode.json"), JSON.stringify({
          $schema: "https://opencode.ai/config.json",
          plugin: files.map((file) => pathToFileURL(file).href),
        }, null, 2))),
      ],
      { discard: true, concurrency: "unbounded" },
    )
    const plugin = yield* Plugin.Service
    yield* plugin.init()
    return { test, plugin }
  })
}

function rows(directory: string, filename = "callbacks.jsonl") {
  return Effect.promise(async () => {
    const file = Bun.file(path.join(directory, filename))
    if (!(await file.exists())) return []
    return (await file.text()).trim().split("\n").filter(Boolean).map((line) => JSON.parse(line))
  })
}

function sourceMark(directory: string) {
  return [
    `const marker = ${JSON.stringify(path.join(directory, "callbacks.jsonl"))}`,
    'const mark = async (label, hook, phase, input, output) => { const f = Bun.file(marker); await Bun.write(marker, (await f.exists() ? await f.text() : "") + JSON.stringify({ label, hook, phase, input, output: structuredClone(output) }) + "\\n") }',
  ].join("\n")
}

function sourceFailure(directory: string, label: string) {
  return `const fail = async (hook) => { const f = Bun.file(${JSON.stringify(path.join(directory, "failure.json"))}); if (label === "A" && await f.exists() && (await f.json()).hook === hook) throw new Error("controlled callback failure") }`
}

describe("legacy plugin callbacks", () => {
  it.instance("dispatches remaining legacy hooks with ordered mutations and fail-fast errors", () =>
    Effect.gen(function* () {
      const directory = (yield* TestInstance).directory
      const hooks = ["permission.ask", "experimental.provider.small_model", "experimental.compaction.autocontinue"]
      const source = (label: string) => [
        `const label = ${JSON.stringify(label)}`,
        sourceMark(directory),
        sourceFailure(directory, label),
        "export default async () => ({",
        '  "permission.ask": async (input, output) => { await mark(label, "permission.ask", "start", input, output); await fail("permission.ask"); if (label === "A") output.status = "deny"; else output.status = "allow"; await mark(label, "permission.ask", "end", input, output) },',
        '  "experimental.provider.small_model": async (input, output) => { await mark(label, "experimental.provider.small_model", "start", input, output); await fail("experimental.provider.small_model"); await mark(label, "experimental.provider.small_model", "end", input, output) },',
        '  "experimental.compaction.autocontinue": async (input, output) => { await mark(label, "experimental.compaction.autocontinue", "start", input, output); await fail("experimental.compaction.autocontinue"); output.enabled = label === "B"; await mark(label, "experimental.compaction.autocontinue", "end", input, output) },',
        "})",
      ].join("\n")
      const { plugin } = yield* pluginSetup([source("A"), source("B")])
      const permission = { id: "perm_fixture", type: "read", pattern: "fixture", sessionID: "ses_fixture", messageID: "msg_fixture", callID: "call_fixture", title: "Fixture permission", metadata: {}, time: { created: 1 } }
      const model = { id: "fixture-model", providerID: "fixture-provider", name: "Fixture model", api: { id: "fixture-api", url: "https://fixture.invalid", npm: "fixture" }, capabilities: { temperature: false, reasoning: false, attachment: false, toolcall: false, input: { text: true, audio: false, image: false, video: false, pdf: false }, output: { text: true, audio: false, image: false, video: false, pdf: false } }, cost: { input: 0, output: 0, cache: { read: 0, write: 0 } }, limit: { context: 100, output: 10 }, status: "active", options: {}, headers: {} }
      const provider = { source: "custom", info: { id: "fixture-provider", name: "Fixture", source: "custom", env: [], options: {}, models: {} }, options: {} }
      const smallModelInput = { provider: provider.info }
      const continuation = { sessionID: "ses_fixture", agent: "build", model, provider, message: { id: "msg_fixture", sessionID: "ses_fixture", role: "user", time: { created: 1 }, agent: "build", model: { providerID: "fixture-provider", modelID: "fixture-model" } }, overflow: false }
      const permissionOutput = { status: "ask" }
      const smallModelOutput = {}
      const continuationOutput = { enabled: true }
      yield* plugin.trigger("permission.ask", permission, permissionOutput)
      yield* plugin.trigger("experimental.provider.small_model", smallModelInput, smallModelOutput)
      yield* plugin.trigger("experimental.compaction.autocontinue", continuation, continuationOutput)
      expect(permissionOutput.status).toBe("allow")
      expect(smallModelOutput).toEqual({})
      expect(continuationOutput.enabled).toBe(true)
      const successful = yield* rows(directory)
      expect(successful).toHaveLength(12)
      for (const hook of hooks) {
        const calls = successful.filter((row) => row.hook === hook)
        expect(calls.map((row) => [row.label, row.phase])).toEqual([
          ["A", "start"], ["A", "end"], ["B", "start"], ["B", "end"],
        ])
        expect(calls.map((row) => row.input)).toEqual(hook === "permission.ask"
          ? [permission, permission, permission, permission]
          : hook === "experimental.provider.small_model"
            ? [smallModelInput, smallModelInput, smallModelInput, smallModelInput]
            : [continuation, continuation, continuation, continuation])
      }
      expect(successful.filter((row) => row.hook === "permission.ask").map((row) => row.output.status)).toEqual(["ask", "deny", "deny", "allow"])
      expect(successful.filter((row) => row.hook === "experimental.provider.small_model").every((row) => Object.keys(row.output).length === 0)).toBe(true)
      expect(successful.filter((row) => row.hook === "experimental.compaction.autocontinue").map((row) => row.output.enabled)).toEqual([true, false, false, true])

      for (const hook of hooks) {
        yield* Effect.promise(() => Bun.write(path.join(directory, "failure.json"), JSON.stringify({ hook })))
        const input = hook === "permission.ask" ? permission : hook === "experimental.provider.small_model" ? smallModelInput : continuation
        const output = hook === "permission.ask" ? { status: "ask" } : hook === "experimental.provider.small_model" ? {} : { enabled: true }
        const before = (yield* rows(directory)).length
        const failed = yield* Effect.exit(plugin.trigger(hook, input, output))
        expect(Exit.isFailure(failed)).toBe(true)
        if (Exit.isFailure(failed)) expect(Cause.pretty(failed.cause)).toContain("controlled callback failure")
        expect((yield* rows(directory)).slice(before).map((row) => [row.label, row.phase])).toEqual([["A", "start"]])
        yield* Effect.promise(() => Bun.write(path.join(directory, "failure.json"), JSON.stringify({ hook: "disabled" })))
        yield* plugin.trigger(hook, input, output)
        expect((yield* rows(directory)).slice(before + 1).map((row) => [row.label, row.phase])).toEqual([
          ["A", "start"], ["A", "end"], ["B", "start"], ["B", "end"],
        ])
      }
    }),
  )

  it.instance("calls models on an actually loaded legacy provider hook", () =>
    Effect.gen(function* () {
      const directory = (yield* TestInstance).directory
      const models = {}
      const marker = path.join(directory, "provider.jsonl")
      const source = [
        `const marker = ${JSON.stringify(marker)}`,
        "export default async () => ({",
        '  provider: { id: "fixture-provider", models: async (provider, context) => { const f = Bun.file(marker); await Bun.write(marker, (await f.exists() ? await f.text() : "") + JSON.stringify({ provider, authPresent: context.auth !== undefined }) + "\\n"); if (provider.options.fail) throw new Error("controlled provider models failure"); return provider.models } },',
        "})",
      ].join("\n")
      const { plugin } = yield* pluginSetup([source])
      const loaded = yield* plugin.list()
      const providerHook = loaded.find((hook) => hook.provider?.id === "fixture-provider")?.provider
      expect(providerHook).toBeDefined()
      const provider = { id: "fixture-provider", name: "Fixture", source: "custom", env: [], options: {}, models }
      expect(yield* Effect.promise(() => providerHook!.models(provider, { auth: undefined }))).toBe(models)
      expect(yield* Effect.promise(() => Bun.file(marker).text())).toContain(JSON.stringify({ provider, authPresent: false }))
      const failed = yield* Effect.exit(Effect.promise(() => providerHook!.models({ ...provider, options: { fail: true } }, { auth: undefined })))
      expect(Exit.isFailure(failed)).toBe(true)
      if (Exit.isFailure(failed)) expect(Cause.pretty(failed.cause)).toContain("controlled provider models failure")
      expect(yield* Effect.promise(() => providerHook!.models(provider, { auth: undefined }))).toBe(models)
      const calls = yield* rows(directory, "provider.jsonl")
      expect(calls).toHaveLength(3)
      expect(calls.every((row) => row.authPresent === false)).toBe(true)
      expect(calls.map((row) => row.provider.options.fail ?? false)).toEqual([false, true, false])
    }),
  )

  it.instance("dispatches registered legacy workspace target and remove callbacks", () =>
    Effect.gen(function* () {
      const directory = (yield* TestInstance).directory
      const marker = path.join(directory, "workspace.jsonl")
      const type = "fixture-workspace"
      const source = [
        `const marker = ${JSON.stringify(marker)}`,
        "export default async ({ experimental_workspace }) => {",
        `  experimental_workspace.register(${JSON.stringify(type)}, { name: "Fixture", description: "Fixture adapter", configure: (input) => input, create: async () => {},`,
        '    target(input) { if (input.extra?.failTarget) throw new Error("controlled target failure"); return { type: "local", directory: input.directory } },',
        '    async remove(input) { const f = Bun.file(marker); await Bun.write(marker, (await f.exists() ? await f.text() : "") + JSON.stringify(input) + "\\n"); if (input.extra?.failRemove) throw new Error("controlled remove failure") },',
        "  })",
        "  return {}",
        "}",
      ].join("\n")
      yield* pluginSetup([source])
      const ctx = yield* InstanceState.context
      const info = { id: "ws_fixture", type, name: "Fixture", projectID: ctx.project.id, branch: null, extra: null, directory }
      expect(yield* WorkspaceAdapterRuntime.target(info)).toEqual({ type: "local", directory })
      expect(yield* WorkspaceAdapterRuntime.remove(info)).toBeUndefined()
      expect(JSON.parse((yield* Effect.promise(() => Bun.file(marker).text())).trim())).toEqual(info)
      const failedTarget = yield* Effect.exit(WorkspaceAdapterRuntime.target({ ...info, extra: { failTarget: true } }))
      expect(Exit.isFailure(failedTarget)).toBe(true)
      if (Exit.isFailure(failedTarget)) expect(Cause.pretty(failedTarget.cause)).toContain("controlled target failure")
      expect(yield* WorkspaceAdapterRuntime.target(info)).toEqual({ type: "local", directory })
      const failedRemove = yield* Effect.exit(WorkspaceAdapterRuntime.remove({ ...info, extra: { failRemove: true } }))
      expect(Exit.isFailure(failedRemove)).toBe(true)
      if (Exit.isFailure(failedRemove)) expect(Cause.pretty(failedRemove.cause)).toContain("controlled remove failure")
      expect(yield* WorkspaceAdapterRuntime.remove(info)).toBeUndefined()
      const calls = yield* rows(directory, "workspace.jsonl")
      expect(calls).toHaveLength(3)
      expect(calls).toEqual([info, { ...info, extra: { failRemove: true } }, info])
    }),
  )
})
