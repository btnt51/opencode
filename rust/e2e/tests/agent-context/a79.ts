import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert"
import { existsSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Location } from "@opencode/schema/location"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const id = "fixture.agent-context.a79"
const skill = Schema.decodeUnknownSync(Skill.Info)
const catalog = Location.response(Schema.Array(Skill.Info))
const counts = Schema.Struct({ primary: Schema.Number, temporary: Schema.Number })
const snapshot = Schema.Struct({ result: catalog, calls: counts })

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
    read: { input: Schema.Unknown, output: snapshot },
    scoped: { input: Schema.Unknown, output: snapshot },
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
    const owner = `${ctx.location.directory}/a79-owner-marker`
    const temporary = `${ctx.location.directory}/a79-scope-marker`
    const marker = (path: string) => Effect.addFinalizer(() => Effect.promise(() => appendFile(path, "finalized\n")))
    yield* marker(owner)
    const baseline = yield* ctx.skill.list()
    const calls = { primary: 0, temporary: 0 }
    const x = { id: "zz-x", name: "X", path: "/tmp/zz-x/SKILL.md" }
    const first = skill({ ...x, content: "first", description: "initial", autoinvoke: false })
    const other = skill({ id: "aa-y", name: "Y", path: "/tmp/aa-y/SKILL.md", content: "other" })
    const second = skill({ ...first, content: "second", description: "changed" })
    const changed = skill({ ...first, id: "new-id" }).id
    const missing = skill({ ...first, id: "missing" }).id

    yield* ctx.skill.transform((editor) => {
      const initial = checkLists(editor.list(), editor.list())
      deepStrictEqual(initial, baseline.data)
      strictEqual(editor.get(first.id), undefined)
      strictEqual(editor.get(other.id), undefined)
      strictEqual(editor.add(first), undefined)
      strictEqual(editor.add(other), undefined)
      const entries = checkLists(editor.list(), editor.list())
      deepStrictEqual(entries, [...baseline.data, first, other])
      entries.forEach((entry) => strictEqual(editor.get(entry.id), entry))
      calls.primary += 1
    })

    const observe = Effect.map((result: typeof baseline) => ({ result, calls: { ...calls } }))
    yield* ctx.rpc.register(definition, {
      baseline: () => Effect.succeed(baseline),
      read: () => ctx.skill.list().pipe(observe, Effect.orDie),
      scoped: () => Effect.scoped(Effect.gen(function* () {
        yield* marker(temporary)
        yield* ctx.skill.transform((editor) => {
          const before = checkLists(editor.list(), editor.list())
          deepStrictEqual(before, [...baseline.data, first, other])
          const current = editor.get(first.id)
          const y = editor.get(other.id)
          strictEqual(before.at(-2), current)
          strictEqual(before.at(-1), y)
          strictEqual(editor.get(changed), undefined)
          strictEqual(editor.get(missing), undefined)
          let updates = 0
          const result = editor.update(first.id, (entry) => {
            updates += 1
            strictEqual(entry, current)
            strictEqual(editor.get(first.id), entry)
            entry.content = "second"
            entry.description = "changed"
            entry.id = changed
            strictEqual(entry.id, changed)
          })
          strictEqual(result, undefined)
          strictEqual(updates, 1)
          strictEqual(editor.get(first.id), current)
          strictEqual(editor.get(changed), undefined)
          deepStrictEqual(before, [...baseline.data, second, other])
          strictEqual(before.at(-2), current)
          strictEqual(editor.update(missing, () => {
            updates += 1
          }), undefined)
          strictEqual(updates, 1)
          strictEqual(editor.get(missing), undefined)
          strictEqual(before.length, baseline.data.length + 2)
          deepStrictEqual(before, [...baseline.data, second, other])
          strictEqual(before.at(-2), editor.get(first.id))
          strictEqual(before.at(-1), editor.get(other.id))
          const entries = checkLists(editor.list(), editor.list())
          deepStrictEqual(entries, [...baseline.data, second, other])
          entries.forEach((entry) => strictEqual(editor.get(entry.id), entry))
          strictEqual(entries.at(-2), current)
          strictEqual(entries.at(-1), y)
          calls.temporary += 1
        })

        const inside = yield* ctx.skill.list()
        strictEqual(existsSync(temporary), false)
        strictEqual(existsSync(owner), false)
        return inside
      })).pipe(observe, Effect.orDie),
      reload: () => Effect.gen(function* () {
        const before = { ...calls }
        const result = yield* ctx.skill.reload()
        return { isUndefined: result === undefined, before, after: { ...calls } }
      }).pipe(Effect.orDie),
    })
  }).pipe(Effect.orDie),
})
