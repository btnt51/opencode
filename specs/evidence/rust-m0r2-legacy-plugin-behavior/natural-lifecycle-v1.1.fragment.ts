import { describe, expect } from "bun:test"
import { createHash } from "crypto"
import fs from "fs/promises"
import path from "path"
import { pathToFileURL } from "url"
import { Effect, Layer, Schema } from "effect"
import { CrossSpawnSpawner } from "@opencode-ai/core/cross-spawn-spawner"
import { EventV2 } from "@opencode-ai/core/event"
import { AbsolutePath } from "@opencode-ai/core/schema"
import { Npm } from "@opencode-ai/core/npm"
import { AppNodeBuilder } from "@opencode-ai/core/effect/app-node-builder"
import { LayerNode } from "@opencode-ai/core/effect/layer-node"
import { Account } from "../../src/account/account"
import { Auth } from "../../src/auth"
import { InstanceRef } from "../../src/effect/instance-ref"
import { RuntimeFlags } from "../../src/effect/runtime-flags"
import { InstanceBootstrap } from "../../src/project/bootstrap-service"
import { InstanceStore } from "../../src/project/instance-store"
import { Plugin } from "../../src/plugin/index"
import { tmpdirScoped } from "../fixture/fixture"
import { testEffect } from "../lib/effect"
import { AccountTest } from "../fake/account"
import { AuthTest } from "../fake/auth"
import { NpmTest } from "../fake/npm"

const event = EventV2.define({ type: "test.legacy.lifecycle", schema: { text: Schema.String } })
const noopBootstrap = Layer.succeed(InstanceBootstrap.Service, InstanceBootstrap.Service.of({ run: Effect.void }))
const it = testEffect(
  AppNodeBuilder.build(LayerNode.group([Plugin.node, InstanceStore.node, EventV2.node, CrossSpawnSpawner.node]), [
    [Auth.node, AuthTest.empty],
    [Account.node, AccountTest.empty],
    [Npm.node, NpmTest.noop],
    [RuntimeFlags.node, RuntimeFlags.layer({ disableDefaultPlugins: true })],
    [InstanceStore.bootstrapNode, noopBootstrap],
  ]),
)

function pluginSource() {
  return [
    "import { appendFileSync } from 'fs'",
    "const trace = globalThis.__NL_TRACE ||= []",
    "const record = (entry) => { trace.push(entry); appendFileSync(Bun.env.NL_TRACE_FILE, JSON.stringify(entry) + '\\n') }",
    "export default async () => ({",
    "  config: (config) => { record({ hook: 'config', model: config.model }); return Promise.resolve() },",
    "  event: ({ event }) => {",
    "    if (event.type !== 'test.legacy.lifecycle') return Promise.resolve()",
    "    record({ hook: 'event', id: event.id, type: event.type, properties: event.properties })",
    "    return Promise.resolve()",
    "  },",
    "  dispose: async () => { await Bun.sleep(1); record({ hook: 'dispose', marker: 'complete' }) },",
    "})",
    "",
  ].join("\n")
}

describe("legacy plugin lifecycle", () => {
  it.live("observes loaded legacy plugin config event scoping and disposal", () =>
    Effect.gen(function* () {
      const directory = yield* tmpdirScoped({ git: true })
      const pluginPath = path.join(directory, "plugin.ts")
      const source = pluginSource()
      const traceFile = Bun.env.NL_TRACE_FILE
      if (!traceFile || !Bun.env.NL_RESULT) throw new Error("Missing owned lifecycle evidence paths")
      ;(globalThis as typeof globalThis & { __NL_TRACE?: unknown[] }).__NL_TRACE = []
      yield* Effect.all(
        [
          Effect.promise(() => Bun.write(pluginPath, source)),
          Effect.promise(() => Bun.write(path.join(directory, "opencode.json"), JSON.stringify({
            $schema: "https://opencode.ai/config.json",
            model: "fixture/model",
            plugin: [pathToFileURL(pluginPath).href],
          }, null, 2))),
        ],
        { discard: true, concurrency: 2 },
      )
      const pluginBytes = new Uint8Array(yield* Effect.promise(() => Bun.file(pluginPath).arrayBuffer()))
      const pluginSourceIdentity = {
        path: pluginPath,
        bytes: pluginBytes.byteLength,
        sha256: createHash("sha256").update(pluginBytes).digest("hex"),
      }
      const store = yield* InstanceStore.Service
      const context = yield* store.load({ directory })
      const events = yield* EventV2.Service
      const plugin = yield* Plugin.Service
      yield* plugin.init().pipe(Effect.provideService(InstanceRef, context))
      yield* plugin.init().pipe(Effect.provideService(InstanceRef, context))

      const otherDirectory = path.join(directory, "other-owned")
      yield* Effect.promise(() => fs.mkdir(otherDirectory, { recursive: true }))
      const match = yield* events.publish(
        event,
        { text: "MATCH" },
        { location: { directory: AbsolutePath.make(context.directory) } },
      )
      const other = yield* events.publish(
        event,
        { text: "OTHER" },
        { location: { directory: AbsolutePath.make(otherDirectory) } },
      )
      const global = yield* events.publish(event, { text: "GLOBAL" })
      const publications = [match, other, global]
      const afterContext = yield* store.dispose(context)
      const afterFirstDispose = structuredClone((globalThis as typeof globalThis & { __NL_TRACE?: unknown[] }).__NL_TRACE ?? [])
      yield* store.dispose(context)
      const afterRepeatedDispose = structuredClone((globalThis as typeof globalThis & { __NL_TRACE?: unknown[] }).__NL_TRACE ?? [])
      const after = yield* events.publish(
        event,
        { text: "AFTER" },
        { location: { directory: AbsolutePath.make(context.directory) } },
      )
      publications.push(after)
      const trace = (globalThis as typeof globalThis & { __NL_TRACE?: unknown[] }).__NL_TRACE ?? []
      const traceJSONL = yield* Effect.promise(() => Bun.file(traceFile).text())
      const observed = {
        directory,
        worktree: context.worktree,
        otherDirectory,
        pluginInitCalls: 2,
        pluginSource: pluginSourceIdentity,
        pluginSourceText: source,
        traceFile,
        publications: publications.map((item) => ({ id: item.id, type: item.type, data: item.data, location: item.location })),
        afterFirstDispose,
        afterRepeatedDispose,
        trace,
        traceJSONL,
      }
      yield* Effect.promise(() => Bun.write(Bun.env.NL_RESULT, JSON.stringify(observed)))

      const expectedTrace = [
        { hook: "config", model: "fixture/model" },
        { hook: "event", id: match.id, type: event.type, properties: { text: "MATCH" } },
        { hook: "dispose", marker: "complete" },
      ]
      expect(afterContext).toBeUndefined()
      expect(trace).toEqual(expectedTrace)
      expect(afterFirstDispose).toEqual(expectedTrace)
      expect(afterRepeatedDispose).toEqual(expectedTrace)
      expect(traceJSONL.split("\n").filter(Boolean).map((line) => JSON.parse(line))).toEqual(expectedTrace)
      expect(publications).toHaveLength(4)
      expect(new Set(publications.map((item) => item.id)).size).toBe(4)
    }),
  )
})
