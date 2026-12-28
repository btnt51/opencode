import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const id = "fixture.agent-context.a75"
const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Location.response(Schema.Array(Skill.Info))
const counts = Schema.Struct({ primary: Schema.Number, temporary: Schema.Number, probe: Schema.Number })

function checkLists<T>(entries: readonly T[], again: readonly T[]) {
  notStrictEqual(again, entries)
  strictEqual(again.length, entries.length)
  deepStrictEqual(again, entries)
  entries.forEach((entry, index) => strictEqual(again[index], entry))
  return entries
}

const definition = Rpc.define({
  id,
  methods: {
    baseline: { input: Schema.Unknown, output: catalog },
    read: { input: Schema.Unknown, output: catalog },
    probe: { input: Schema.Unknown, output: Schema.Struct({ calls: Schema.Number, result: catalog }) },
    scoped: { input: Schema.Unknown, output: catalog },
    reload: {
      input: Schema.Unknown,
      output: Schema.Struct({ isUndefined: Schema.Boolean, before: counts, after: counts }),
    },
  },
  events: {},
})

export default Plugin.define({
  id,
  effect: (ctx) => Effect.gen(function* () {
    const owner = `${ctx.location.directory}/a75-owner-marker`
    const temporary = `${ctx.location.directory}/a75-scope-marker`
    const marker = (path: string) => Effect.addFinalizer(() => Effect.promise(() => appendFile(path, "finalized\n")))
    yield* marker(owner)
    const baseline = yield* ctx.skill.list()
    const calls = { primary: 0, temporary: 0, probe: 0 }
    const x = { id: "zz-x", name: "X", path: "/tmp/zz-x/SKILL.md" }
    const first = skill({ ...x, content: "first", description: "initial", autoinvoke: false })
    const other = skill({ id: "aa-y", name: "Y", path: "/tmp/aa-y/SKILL.md", content: "other" })
    const second = skill({ ...x, content: "second" })

    yield* ctx.skill.transform((editor) => {
      const initial = checkLists(editor.list(), editor.list())
      deepStrictEqual(initial, baseline.data)
      strictEqual(editor.get(first.id), undefined)
      strictEqual(editor.get(other.id), undefined)
      strictEqual(editor.add(first), undefined)
      const current = editor.get(first.id)
      notStrictEqual(current, first)
      deepStrictEqual(current, first)
      const withX = checkLists(editor.list(), editor.list())
      notStrictEqual(withX, initial)
      deepStrictEqual(initial, baseline.data)
      deepStrictEqual(withX, [...baseline.data, first])
      strictEqual(withX.at(-1), current)
      strictEqual(editor.add(other), undefined)
      notStrictEqual(editor.get(other.id), other)
      const entries = checkLists(editor.list(), editor.list())
      notStrictEqual(entries, initial)
      notStrictEqual(entries, withX)
      deepStrictEqual(initial, baseline.data)
      deepStrictEqual(withX, [...baseline.data, first])
      deepStrictEqual(entries, [...baseline.data, first, other])
      strictEqual(entries.at(-2), current)
      strictEqual(entries.at(-1), editor.get(other.id))
      calls.primary += 1
    })

    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(Effect.orDie),
      scoped: () => Effect.scoped(Effect.gen(function* () {
        yield* marker(temporary)
        yield* ctx.skill.transform((editor) => {
          const before = checkLists(editor.list(), editor.list())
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
          const entries = checkLists(editor.list(), editor.list())
          notStrictEqual(entries, before)
          deepStrictEqual(before, [...baseline.data, first, other])
          strictEqual(before.at(-2), previous)
          strictEqual(before.at(-1), y)
          deepStrictEqual(entries, [...baseline.data, second, other])
          strictEqual(entries.at(-2), current)
          strictEqual(entries.at(-1), y)
          strictEqual(editor.get(other.id), y)
          calls.temporary += 1
        })

        const inside = yield* ctx.skill.list()
        strictEqual(existsSync(temporary), false)
        strictEqual(existsSync(owner), false)
        return inside
      })).pipe(Effect.orDie),
      probe: () => Effect.scoped(Effect.gen(function* () {
        const path = `${ctx.location.directory}/a75-probe-marker`
        yield* marker(path)
        yield* ctx.skill.transform((editor) => {
          const restored = editor.get(first.id)
          const y = editor.get(other.id)
          deepStrictEqual(restored, first)
          deepStrictEqual(y, other)
          strictEqual(editor.get(skill({ ...first, id: "missing" }).id), undefined)
          const entries = checkLists(editor.list(), editor.list())
          deepStrictEqual(entries, [...baseline.data, first, other])
          strictEqual(entries.at(-2), restored)
          strictEqual(entries.at(-1), y)
          calls.probe += 1
        })
        const result = yield* ctx.skill.list()
        strictEqual(existsSync(path), false)
        strictEqual(existsSync(owner), false)
        return { calls: calls.probe, result }
      })).pipe(Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = { ...calls }
        const result = yield* ctx.skill.reload()
        return { isUndefined: result === undefined, before, after: { ...calls } }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
