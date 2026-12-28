import { deepStrictEqual } from "node:assert"
import { appendFileSync } from "node:fs"
import { appendFile } from "node:fs/promises"
import { Plugin, Rpc } from "@opencode/plugin/effect"
import { Skill } from "@opencode/schema/skill"
import { Effect, Schema } from "effect"

const skill = Schema.decodeUnknownSync(Skill.Info)

const definition = Rpc.define({
  id: "fixture.agent-context.a56.broken",
  methods: {
    ping: { input: Schema.Unknown, output: Schema.String },
    calls: { input: Schema.Unknown, output: Schema.Number },
    fail: { input: Schema.Unknown, output: Schema.String },
  },
  events: {},
})

export default Plugin.define({
  id: "fixture.agent-context.a56.broken",
  effect: (ctx) => Effect.gen(function* () {
    let armed = false
    let secondCalls = 0
    const trace = `${ctx.location.directory}/a56-failure-trace`
    yield* Effect.addFinalizer(() => Effect.promise(() =>
      appendFile(`${ctx.location.directory}/a56-broken-marker`, "finalized\n")
    ))
    yield* ctx.skill.transform((editor) => {
      editor.add(skill({ id: "dc-broken", name: "DC Broken", path: "/tmp/dc-broken/SKILL.md", content: "broken" }))
    })
    yield* ctx.skill.transform((editor) => {
      secondCalls += 1
      if (!armed) return
      appendFileSync(trace, "entered\n")
      const partial = skill({ id: "dc-partial", name: "DC Partial", path: "/tmp/dc-partial/SKILL.md", content: "partial" })
      editor.add(partial)
      deepStrictEqual(editor.get(partial.id), partial)
      appendFileSync(trace, "added\n")
      throw new Error("A56 private callback failure")
    })
    yield* ctx.rpc.register(definition, {
      ping: () => Effect.succeed("pong"),
      calls: () => Effect.succeed(secondCalls),
      fail: () => Effect.sync(() => {
        armed = true
        return "armed"
      }),
    })
  }).pipe(Effect.orDie),
})
