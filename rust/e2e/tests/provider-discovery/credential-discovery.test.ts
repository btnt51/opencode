import { Integration } from "@opencode/core/integration"
import { Credential } from "@opencode/core/credential"
import { Bus } from "@opencode/core/bus"
import { LayerNode } from "@opencode/util/effect/layer-node"
import { Global } from "@opencode/util/global"
import { Effect } from "effect"
import { expect, test } from "bun:test"
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs"
import { join, resolve } from "node:path"

const root = resolve("owned/attempt2")
const resultPath = resolve("results/attempt2/observations.json")
const id = Integration.ID.make("alibaba")
const observations: unknown[] = []

function record(phase: string, value: unknown) {
  observations.push({ phase, actual: value })
  writeFileSync(resultPath, JSON.stringify(observations, null, 2) + "\n")
}

function normalize(value: unknown): unknown {
  if (value === undefined) return { kind: "undefined" }
  if (Array.isArray(value)) return value.map(normalize)
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, normalize(item)]))
  }
  return value
}

test("Alibaba credential discovery follows configured env names", async () => {
  const paths = Object.fromEntries(
    ["home", "data", "cache", "config", "state", "tmp", "bin", "log", "repos"].map((field) => [field, join(root, field)]),
  ) as Record<"home" | "data" | "cache" | "config" | "state" | "tmp" | "bin" | "log" | "repos", string>
  try {
    for (const value of Object.values(paths)) mkdirSync(value, { recursive: true })

    const layer = LayerNode.compile(
      LayerNode.group([Integration.node, Credential.node, Bus.node]),
      { replacements: [Global.node.replace(Global.layerWith(paths))] },
    )

    await Effect.runPromise(
      Effect.gen(function* () {
        const service = yield* Integration.Service
        yield* service.transform((editor) => {
          editor.update(id, (entry) => {
            entry.name = "Alibaba"
          })
          editor.method.update({ integrationID: id, method: { type: "env", names: ["CD_ALIBABA_A"] } })
        })

        delete process.env.CD_ALIBABA_A
        delete process.env.CD_ALIBABA_B
        const noA = yield* service.get(id)
        const noAActive = yield* service.connection.active(id)
        record("a-absent", normalize({ connections: noA?.connections, active: noAActive }))
        expect(noA?.connections).toEqual([])
        expect(noAActive).toBeUndefined()

        process.env.CD_ALIBABA_A = "ENV_A"
        const withA = yield* service.get(id)
        const activeA = yield* service.connection.active(id)
        const resolvedA = activeA ? yield* service.connection.resolve(activeA) : undefined
        record("a-present", normalize({ connections: withA?.connections, active: activeA, resolved: resolvedA }))
        const expectedA = { type: "env", name: "CD_ALIBABA_A" }
        expect(withA?.connections).toEqual([expectedA])
        expect(activeA).toEqual(expectedA)
        expect(resolvedA).toEqual({ type: "key", key: "ENV_A" })

        delete process.env.CD_ALIBABA_A
        const removedA = activeA ? yield* service.connection.resolve(activeA) : undefined
        record("a-removed", normalize(removedA))
        expect(removedA).toBeUndefined()

        process.env.CD_ALIBABA_A = "ENV_A"
        process.env.CD_ALIBABA_B = "ENV_B"
        yield* service.transform((editor) => {
          editor.method.update({ integrationID: id, method: { type: "env", names: [] } })
        })
        const empty = yield* service.get(id)
        const emptyActive = yield* service.connection.active(id)
        record("names-empty", normalize({ connections: empty?.connections, active: emptyActive }))
        expect(empty?.connections).toEqual([])
        expect(emptyActive).toBeUndefined()

        yield* service.transform((editor) => {
          editor.method.update({ integrationID: id, method: { type: "env", names: ["CD_ALIBABA_B", "CD_ALIBABA_A"] } })
        })
        const ordered = yield* service.get(id)
        const activeB = yield* service.connection.active(id)
        const resolvedB = activeB ? yield* service.connection.resolve(activeB) : undefined
        record("names-b-a", normalize({ connections: ordered?.connections, active: activeB, resolved: resolvedB }))
        const expectedB = { type: "env", name: "CD_ALIBABA_B" }
        expect(ordered?.connections).toEqual([expectedB, expectedA])
        expect(activeB).toEqual(expectedB)
        expect(resolvedB).toEqual({ type: "key", key: "ENV_B" })
      }).pipe(Effect.provide(layer), Effect.scoped),
    )
  } finally {
    delete process.env.CD_ALIBABA_A
    delete process.env.CD_ALIBABA_B
    rmSync(root, { recursive: true, force: true })
    writeFileSync(
      resolve("results/attempt2/cleanup.json"),
      JSON.stringify({ ownedRootRemoved: !existsSync(root), scopedEffectPromiseSettled: true }) + "\n",
    )
  }
})
