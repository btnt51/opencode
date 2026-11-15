import { Integration } from "@opencode/core/integration"
import { Credential } from "@opencode/core/credential"
import { Bus } from "@opencode/core/bus"
import { LayerNode } from "@opencode/util/effect/layer-node"
import { Global } from "@opencode/util/global"
import { Effect } from "effect"
import { expect, test } from "bun:test"
import * as fs from "node:fs"
import * as path from "node:path"

const root = path.resolve("owned")
const resultPath = path.resolve("results/attempt1/observations.json")
const id = Integration.ID.make("alibaba")
const observations: unknown[] = []

function record(phase: string, value: unknown) {
  observations.push({ phase, actual: value })
  fs.writeFileSync(resultPath, JSON.stringify(observations, null, 2) + "\n")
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
    ["home", "data", "cache", "config", "state", "tmp", "bin", "log", "repos"].map((field) => [field, path.join(root, field)]),
  ) as Record<"home" | "data" | "cache" | "config" | "state" | "tmp" | "bin" | "log" | "repos", string>
  for (const value of Object.values(paths)) fs.mkdirSync(value, { recursive: true })

  const layer = LayerNode.compile(
    LayerNode.group([Integration.node, Credential.node, Bus.node]),
    { replacements: [Global.node.replace(Global.layerWith(paths))] },
  )

  try {
    await Effect.runPromise(
    Effect.gen(function* () {
      const service = yield* Integration.Service
      const info = yield* service.get(id)
      const standardNames = info?.connections.filter((item) => item.type === "env").map((item) => item.name) ?? []
      record("registered-standard", normalize(info ? { name: info.name, connections: info.connections } : undefined))
      expect(info).toBeDefined()
      expect(standardNames).toEqual(["DASHSCOPE_API_KEY"])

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
      expect(withA?.connections).toEqual([{ type: "env", name: "CD_ALIBABA_A" }])
      expect(activeA).toBeDefined()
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
      expect(ordered?.connections).toEqual([
        { type: "env", name: "CD_ALIBABA_B" },
        { type: "env", name: "CD_ALIBABA_A" },
      ])
      expect(activeB).toBeDefined()
      expect(resolvedB).toEqual({ type: "key", key: "ENV_B" })
    }).pipe(Effect.provide(layer), Effect.scoped),
    )
  } finally {
    delete process.env.CD_ALIBABA_A
    delete process.env.CD_ALIBABA_B
    fs.rmSync(root, { recursive: true, force: true })
    fs.writeFileSync(path.resolve("results/attempt1/cleanup.json"), JSON.stringify({ ownedRootRemoved: !fs.existsSync(root) }) + "\n")
  }
})
