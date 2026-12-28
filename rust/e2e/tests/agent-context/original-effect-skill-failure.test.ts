import { expect } from "bun:test"
import { Effect, Exit, Schema } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"
import { Plugin } from "@opencode/core/plugin"
import { Rpc } from "@opencode/core/rpc"
import { Skill } from "@opencode/schema/skill"
import { Location } from "@opencode/schema/location"

const test = testEffect(PluginTestLayer).live
const goodID = "fixture.agent-context.a56.healthy"
const brokenID = "fixture.agent-context.a56.broken"
const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Schema.decodeUnknownSync(Location.response(Schema.Array(Skill.Info)))
const first = skill({ id: "dc-good", name: "DC Good", path: "/tmp/dc-good/SKILL.md", content: "first" })
const prior = skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" })
const partial = skill({ id: "dc-partial", name: "DC Partial", path: "/tmp/dc-partial/SKILL.md", content: "partial" })

test("Effect skill transform failure removes all skills and RPCs of the failed plugin", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const rpc = yield* Rpc.Service
    const cleanup = { good: 0, broken: 0 }
    let added = 0
    yield* plugins.activate([
      {
        id: brokenID,
        revision: "1",
        effect: (ctx) => Effect.gen(function* () {
          let armed = false
          yield* Effect.addFinalizer(() => Effect.sync(() => {
            cleanup.broken += 1
          }))
          yield* ctx.skill.transform((editor) => {
            editor.add(prior)
          })
          yield* ctx.skill.transform((editor) => {
            if (!armed) return
            editor.add(partial)
            expect(editor.get(partial.id)).toEqual(partial)
            added += 1
            throw new Error("A56 private callback failure")
          })
          const definition = Rpc.define({
            id: brokenID,
            methods: {
              ping: { input: Schema.Unknown, output: Schema.String },
              fail: { input: Schema.Unknown, output: Schema.String },
            },
            events: {},
          })
          yield* ctx.rpc.register(definition, {
            ping: () => Effect.succeed("pong"),
            fail: () => Effect.sync(() => {
              armed = true
              return "armed"
            }),
          })
        }).pipe(Effect.orDie),
      },
      {
        id: goodID,
        revision: "1",
        effect: (ctx) => Effect.gen(function* () {
          let content = "first"
          yield* Effect.addFinalizer(() => Effect.sync(() => {
            cleanup.good += 1
          }))
          yield* ctx.skill.transform((editor) => {
            editor.add({ ...first, content })
          })
          const definition = Rpc.define({
            id: goodID,
            methods: {
              ping: { input: Schema.Unknown, output: Schema.String },
              read: { input: Schema.Unknown, output: Location.response(Schema.Array(Skill.Info)) },
              reload: { input: Schema.Unknown, output: Schema.Boolean },
              refresh: { input: Schema.Unknown, output: Schema.String },
            },
            events: {},
          })
          yield* ctx.rpc.register(definition, {
            ping: () => Effect.succeed("pong"),
            read: () => ctx.skill.list().pipe(Effect.orDie),
            reload: () => ctx.skill.reload().pipe(Effect.map((result) => result === undefined), Effect.orDie),
            refresh: () => Effect.sync(() => {
              content = "second"
              return "ready"
            }),
          })
        }).pipe(Effect.orDie),
      },
    ])
    yield* plugins.awaitActivation
    expect(yield* rpc.call(goodID, "ping", {})).toBe("pong")
    expect(yield* rpc.call(brokenID, "ping", {})).toBe("pong")
    const read = () => rpc.call(goodID, "read", {})
    const initial = catalog(yield* read())
    const ids = [first.id, prior.id, partial.id]
    const entries = initial.data.filter((entry) => ids.includes(entry.id))
    expect(entries).toEqual([prior, first])
    expect(yield* read()).toEqual(initial)
    expect(added).toBe(0)
    expect(cleanup).toEqual({ good: 0, broken: 0 })

    const data = initial.data.filter((entry) => entry.id !== prior.id)
    expect(yield* rpc.call(brokenID, "fail", {})).toBe("armed")
    expect(yield* rpc.call(goodID, "reload", {})).toBe(true)
    expect(yield* read()).toEqual({ location: initial.location, data })
    yield* plugins.awaitActivation
    expect(added).toBe(1)
    const checkStates = () => Effect.gen(function* () {
      const states = yield* plugins.list()
      expect(states.find((entry) => entry.id === brokenID)?.state).toMatchObject({
        status: "failed",
        error: "Plugin disabled after skill.transform failed. Check server logs for details.",
      })
      expect(states.find((entry) => entry.id === goodID)?.state.status).toBe("active")
    })
    yield* checkStates()
    yield* Effect.gen(function* () {
      while (cleanup.broken === 0) yield* Effect.sleep("20 millis")
      expect(cleanup).toEqual({ good: 0, broken: 1 })
      while (true) {
        const ping = yield* Effect.match(rpc.call(brokenID, "ping", {}), {
          onFailure: (error) => ({ error }),
          onSuccess: (value) => ({ value }),
        })
        if ("error" in ping) {
          expect(ping.error.type).toBe("rpc.unavailable")
          return
        }
        expect(ping.value).toBe("pong")
        yield* Effect.sleep("20 millis")
      }
    }).pipe(Effect.timeout("5 seconds"))
    expect(yield* rpc.call(goodID, "ping", {})).toBe("pong")
    expect(yield* read()).toEqual({ location: initial.location, data })
    expect(yield* read()).toEqual({ location: initial.location, data })
    expect(yield* rpc.call(goodID, "refresh", {})).toBe("ready")
    expect(yield* rpc.call(goodID, "reload", {})).toBe(true)
    expect(yield* read()).toEqual({
      location: initial.location,
      data: data.map((entry) => entry.id === first.id ? { ...first, content: "second" } : entry),
    })
    expect(added).toBe(1)
    yield* checkStates()
    expect(yield* rpc.call(goodID, "ping", {})).toBe("pong")
    expect((yield* Effect.flip(rpc.call(brokenID, "ping", {}))).type).toBe("rpc.unavailable")
    expect(cleanup).toEqual({ good: 0, broken: 1 })
    yield* plugins.close(Exit.void)
    expect(cleanup).toEqual({ good: 1, broken: 1 })
  }).pipe(Effect.timeout("10 seconds")),
)
