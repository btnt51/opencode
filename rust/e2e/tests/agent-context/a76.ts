import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Deferred, Effect, Fiber, Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Location.response(Schema.Array(Skill.Info))
const counts = Schema.Struct({ primary: Schema.Number, error: Schema.Number, interrupt: Schema.Number, probe: Schema.Number })
const observed = Schema.Struct({ before: Schema.Number, after: Schema.Number, result: catalog })
const definition = Rpc.define({
  id: "fixture.agent-context.a76",
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    status: { input: Schema.Unknown, output: Schema.String },
    probeError: { input: Schema.Unknown, output: observed },
    probeInterrupt: { input: Schema.Unknown, output: observed },
    failScope: {
      input: Schema.Unknown,
      output: Schema.Struct({ inside: catalog, message: Schema.String }),
    },
    interruptScope: { input: Schema.Unknown, output: catalog },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ isUndefined: Schema.Boolean, before: counts, after: counts }),
    },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a76",
  effect: (ctx) => Effect.gen(function* () {
    const marker = (name: string) => Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a76-${name}-marker`, "finalized\n")
    ))
    yield* marker("owner")
    const baseline = yield* ctx.skill.list()
    const calls = { primary: 0, error: 0, interrupt: 0, probe: 0 }
    const x = { id: "zz-x", name: "X", path: "/tmp/zz-x/SKILL.md" }
    const first = skill({ ...x, content: "first", description: "initial", autoinvoke: false })
    const other = skill({ id: "aa-y", name: "Y", path: "/tmp/aa-y/SKILL.md", content: "other" })
    const second = skill({ ...x, content: "second" })

    yield* ctx.skill.transform((editor) => {
      strictEqual(editor.get(first.id), undefined)
      strictEqual(editor.get(other.id), undefined)
      strictEqual(editor.add(first), undefined)
      const current = editor.get(first.id)
      notStrictEqual(current, first)
      deepStrictEqual(current, first)
      strictEqual(editor.add(other), undefined)
      notStrictEqual(editor.get(other.id), other)
      const entries = editor.list()
      deepStrictEqual(entries, [...baseline.data, first, other])
      strictEqual(entries.at(-2), current)
      strictEqual(entries.at(-1), editor.get(other.id))
      const again = editor.list()
      notStrictEqual(again, entries)
      entries.forEach((entry, index) => strictEqual(again[index], entry))
      calls.primary += 1
    })

    const temporary = (scope: "error" | "interrupt") => Effect.gen(function* () {
      yield* marker(scope)
      yield* ctx.skill.transform((editor) => {
        const before = editor.list()
        deepStrictEqual(before, [...baseline.data, first, other])
        const previous = editor.get(first.id)
        const y = editor.get(other.id)
        deepStrictEqual(previous, first)
        deepStrictEqual(y, other)
        strictEqual(editor.add(second), undefined)
        const current = editor.get(second.id)
        notStrictEqual(current, second)
        notStrictEqual(current, previous)
        deepStrictEqual(current, second)
        const entries = editor.list()
        notStrictEqual(entries, before)
        deepStrictEqual(before, [...baseline.data, first, other])
        strictEqual(before.at(-2), previous)
        strictEqual(before.at(-1), y)
        deepStrictEqual(entries, [...baseline.data, second, other])
        const again = editor.list()
        notStrictEqual(again, entries)
        deepStrictEqual(again, entries)
        entries.forEach((entry, index) => strictEqual(again[index], entry))
        strictEqual(entries.at(-2), current)
        strictEqual(entries.at(-1), y)
        strictEqual(editor.get(other.id), y)
        calls[scope] += 1
      })

      const inside = yield* ctx.skill.list()
      deepStrictEqual(inside.data, [...baseline.data, second, other])
      strictEqual(existsSync(`${ctx.location.directory}/a76-${scope}-marker`), false)
      strictEqual(existsSync(`${ctx.location.directory}/a76-owner-marker`), false)
      return inside
    }).pipe(Effect.orDie)

    const probe = (scope: "error" | "interrupt") => Effect.scoped(Effect.gen(function* () {
      const before = calls.probe
      yield* marker(`probe-${scope}`)
      yield* ctx.skill.transform((editor) => {
        const restored = editor.get(first.id)
        const y = editor.get(other.id)
        deepStrictEqual(restored, first)
        deepStrictEqual(y, other)
        strictEqual(editor.get(skill({ ...first, id: "missing" }).id), undefined)
        const entries = editor.list()
        deepStrictEqual(entries, [...baseline.data, first, other])
        const again = editor.list()
        notStrictEqual(again, entries)
        deepStrictEqual(again, entries)
        entries.forEach((entry, index) => strictEqual(again[index], entry))
        strictEqual(entries.at(-2), restored)
        strictEqual(entries.at(-1), y)
        calls.probe += 1
      })
      const result = yield* ctx.skill.list()
      strictEqual(existsSync(`${ctx.location.directory}/a76-probe-${scope}-marker`), false)
      strictEqual(existsSync(`${ctx.location.directory}/a76-owner-marker`), false)
      return { before, after: calls.probe, result }
    })).pipe(Effect.orDie)

    yield* ctx.rpc.register(definition, {
      probeError: () => probe("error"),
      probeInterrupt: () => probe("interrupt"),
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(Effect.orDie),
      status: () => Effect.gen(function* () {
        const result = yield* ctx.plugin.list()
        return result.data.find((plugin) => plugin.id === "fixture.agent-context.a76")?.state.status ?? "missing"
      }).pipe(Effect.orDie),
      failScope: () => Effect.gen(function* () {
        let inside = baseline
        const error = yield* Effect.flip(Effect.scoped(Effect.gen(function* () {
          inside = yield* temporary("error")
          return yield* Effect.fail(new Error("A76 scope failure"))
        })))
        return { inside, message: error.message }
      }),
      interruptScope: () => Effect.gen(function* () {
        const ready = yield* Deferred.make<typeof baseline>()
        const fiber = yield* Effect.forkChild(Effect.scoped(Effect.gen(function* () {
          yield* Deferred.complete(ready, temporary("interrupt"))
          yield* Effect.never
        })))
        const inside = yield* Deferred.await(ready)
        deepStrictEqual(inside.data, [...baseline.data, second, other])
        yield* Fiber.interrupt(fiber)
        return inside
      }),
      reload: () => Effect.gen(function* () {
        const before = { ...calls }
        const result = yield* ctx.skill.reload()
        return { isUndefined: result === undefined, before, after: { ...calls } }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
