import type { Plugin } from "@opencode/plugin/promise/plugin"
import type { Context } from "@opencode/plugin/effect/plugin"
import { Effect, Schema } from "effect"

const id = "opencode.bridge.echo"
const input = Schema.Struct({ text: Schema.String })

export const promiseEcho: Plugin = {
  id,
  async setup(ctx) {
    await ctx.tool.transform((editor) => editor.add({
      name: "echo",
      description: "Echo transformed text",
      input,
      options: { codemode: false },
      async execute(args) { return { content: args.text } },
    }))
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.tool !== "echo") return
      const args = Schema.decodeUnknownSync(input)(event.input)
      event.input = { text: `JS:${args.text}` }
    })
  },
}

export const effectEcho = {
  id,
  effect: (ctx: Context) => Effect.gen(function* () {
    yield* ctx.tool.transform((editor) => editor.add({
      name: "echo",
      description: "Echo transformed text",
      input,
      options: { codemode: false },
      execute: (args) => Effect.succeed({ content: args.text }),
    }))
    yield* ctx.tool.hook("execute.before", (event) => Effect.sync(() => {
      if (event.tool !== "echo") return
      const args = Schema.decodeUnknownSync(input)(event.input)
      event.input = { text: `JS:${args.text}` }
    }))
  }),
}
