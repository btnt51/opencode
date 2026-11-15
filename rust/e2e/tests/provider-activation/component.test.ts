import { test } from "bun:test"
import { writeFileSync } from "node:fs"
import { Provider } from "@opencode/core/provider"
import { Integration } from "@opencode/core/integration"
import { Credential } from "@opencode/core/credential"
import { Bus } from "@opencode/core/bus"
import { Location } from "@opencode/core/location"
import { Database } from "@opencode/core/database/database"
import { AbsolutePath } from "@opencode/schema/schema"
import { Global } from "@opencode/util/global"
import { LayerNode } from "@opencode/util/effect/layer-node"
import { Effect } from "effect"

test("provider eligibility follows activation and integration methods", async () => {
  const root = process.env.OPENCODE_TEST_HOME
  const artifacts = process.env.OPENCODE_TEST_ARTIFACTS
  const markers = process.env.OPENCODE_MARKER_DIR
  if (!root || !artifacts || !markers) throw new Error("component setup failed")
  const paths = {
    home: `${root}/home`,
    data: `${root}/data`,
    cache: `${root}/cache`,
    config: `${root}/config`,
    state: `${root}/state`,
    tmp: `${root}/tmp`,
    bin: `${root}/bin`,
    log: `${root}/log`,
    repos: `${root}/repos`,
  }
  await Promise.all(Object.values(paths).map((item) => Bun.$`mkdir -p ${item}`.quiet()))
  const layer = LayerNode.compile(
    LayerNode.group([Provider.node, Integration.node, Credential.node, Bus.node]),
    {
      replacements: [
        Global.node.replace(Global.layerWith(paths)),
        Database.node.replace(Database.configured({ path: ":memory:" })),
        Location.node.replace(
          Location.boundNode(Location.Ref.make({ directory: AbsolutePath.make(process.cwd()) }), {
            discovery: false,
          }),
        ),
      ],
    },
  )
  const phases = [
    { id: "none0", env: {}, available: ["av-e", "av-i"] },
    { id: "A", env: { AV_A: "A" }, available: ["av-a", "av-b", "av-e", "av-i"] },
    { id: "B", env: { AV_B: "B" }, available: ["av-a", "av-e", "av-i"] },
    { id: "none1", env: {}, available: ["av-e", "av-i"] },
  ] as const
  const expectedIDs = ["av-a", "av-b", "av-d", "av-e", "av-i", "av-m"]
  let checkIndex = 0
  const check = (label: string, actual: unknown, expected: unknown) => {
    checkIndex += 1
    writeFileSync(`${artifacts}/component-check-${checkIndex}.json`, JSON.stringify({ label, actual, expected }))
    if (JSON.stringify(actual) !== JSON.stringify(expected)) {
      writeFileSync(`${artifacts}/first-failure.json`, JSON.stringify({ phase: label.split("/")[0], check: label, actual, expected, category: "mismatch" }))
      throw new Error("component public check failed")
    }
  }
  const mark = (event: string) =>
    writeFileSync(`${markers}/${event}.json`, JSON.stringify({ event, at: performance.timeOrigin + performance.now() }))
  let settled = false
  let failed = false
  try {
    try {
      await Effect.runPromise(
        Effect.gen(function* () {
          const integrations = yield* Integration.Service
          const providers = yield* Provider.Service
          const integrationID = Integration.ID.make("av-int")
          yield* integrations.transform((editor) => {
            editor.update(integrationID, (entry) => {
              entry.name = "AV Integration"
            })
            editor.method.update({ integrationID, method: { type: "env", names: ["AV_A", "AV_B"] } })
          })
          yield* providers.transform((editor) => {
            for (const [suffix, activation, id] of [
              ["d", "disabled", "av-int"],
              ["e", "enabled", "av-int"],
              ["a", "auto", "av-int"],
              ["i", "auto", undefined],
              ["m", "auto", "av-missing"],
            ] as const) {
              editor.add({
                info: {
                  ...Provider.Info.empty(Provider.ID.make(`av-${suffix}`)),
                  ...(id ? { integrationID: Integration.ID.make(id) } : {}),
                  activation,
                },
                models: [],
              })
            }
            editor.add({
              info: {
                ...Provider.Info.empty(Provider.ID.make("av-b")),
                integrationID,
                activation: "enabled",
              },
              models: [],
              sourceConnection: { type: "env", name: "AV_A" },
            })
          })
          const definition = yield* providers.get(Provider.ID.make("av-d"))
          const definitions = yield* providers.all()
          const eligible = yield* providers.available()
          const actual = {
            definition: definition && { id: definition.id, name: definition.name, activation: definition.activation, package: definition.package },
            definitions: definitions.map((item) => ({ id: item.id, name: item.name, activation: item.activation, package: item.package })).sort((a, b) => a.id.localeCompare(b.id)),
            eligible: eligible.map((item) => item.id).sort(),
          }
          writeFileSync(`${artifacts}/component-initial.json`, JSON.stringify(actual))
          check("initial/get", actual.definition && { id: actual.definition.id, activation: actual.definition.activation }, { id: "av-d", activation: "disabled" })
          check("initial/get-schema", Boolean(actual.definition && typeof actual.definition.name === "string" && typeof actual.definition.package === "string"), true)
          check("initial/all-schema", actual.definitions.every((item) => typeof item.id === "string" && typeof item.name === "string" && typeof item.package === "string" && ["auto", "enabled", "disabled"].includes(item.activation)), true)
          check("initial/all-ids", actual.definitions.map((item) => item.id), expectedIDs)
          check("initial/available", actual.eligible, ["av-e", "av-i"])
          for (const phase of phases) {
            for (const key of ["AV_A", "AV_B"]) delete process.env[key]
            Object.assign(process.env, phase.env)
            const freshGet = yield* providers.get(Provider.ID.make("av-d"))
            const freshAll = yield* providers.all()
            const freshAvailable = yield* providers.available()
            const phaseActual = {
              get: freshGet && { id: freshGet.id, name: freshGet.name, activation: freshGet.activation, package: freshGet.package },
              all: freshAll.map((item) => ({ id: item.id, name: item.name, activation: item.activation, package: item.package })).sort((a, b) => a.id.localeCompare(b.id)),
              availableInfo: freshAvailable.map((item) => ({ id: item.id, name: item.name, activation: item.activation, package: item.package })).sort((a, b) => a.id.localeCompare(b.id)),
              available: freshAvailable.map((item) => item.id).sort(),
            }
            writeFileSync(`${artifacts}/component-${phase.id}.json`, JSON.stringify({ phase: phase.id, actual: phaseActual }))
            check(`${phase.id}/get`, phaseActual.get && { id: phaseActual.get.id, activation: phaseActual.get.activation }, { id: "av-d", activation: "disabled" })
            check(`${phase.id}/get-schema`, Boolean(phaseActual.get && typeof phaseActual.get.name === "string" && typeof phaseActual.get.package === "string"), true)
            check(`${phase.id}/all-schema`, phaseActual.all.every((item) => typeof item.id === "string" && typeof item.name === "string" && typeof item.package === "string" && ["auto", "enabled", "disabled"].includes(item.activation)), true)
            check(`${phase.id}/all-ids`, phaseActual.all.map((item) => item.id), expectedIDs)
            check(`${phase.id}/available-schema`, phaseActual.availableInfo.every((item) => typeof item.id === "string" && typeof item.name === "string" && typeof item.package === "string" && ["auto", "enabled", "disabled"].includes(item.activation)), true)
            check(`${phase.id}/available`, phaseActual.available, phase.available)
          }
        }).pipe(
          Effect.ensuring(Effect.sync(() => mark("close-start"))),
          Effect.scoped,
          Effect.provide(layer),
        ),
      )
    } catch {
      failed = true
      if (!Bun.file(`${artifacts}/first-failure.json`).size) {
        writeFileSync(`${artifacts}/first-failure.json`, JSON.stringify({ phase: "component", check: "operation", category: "operation_error" }))
      }
    }
  } finally {
    settled = true
    mark("close-end")
  }
  writeFileSync(`${artifacts}/component-settlement.json`, JSON.stringify({ settled, failed }))
  if (failed || !settled) throw new Error("component operation failed")
})
