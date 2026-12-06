import { Effect, Schema } from "effect"
import { CodeMode, Tool } from "../../packages/codemode/src/index.js"

// This process has no MCP transport. Rust authorizes and performs every host call.
const lines = (await import("node:readline")).createInterface({ input: process.stdin })[Symbol.asyncIterator]()
const read = async (): Promise<unknown> => {
  const line = await lines.next()
  if (line.done || line.value.length > 1048576) throw new Error("CODEMODE_PROTOCOL")
  return JSON.parse(line.value)
}
const input = Schema.decodeUnknownSync(Schema.Struct({ code: Schema.String }))(await read())
const result = await Effect.runPromise(CodeMode.execute({
  code: input.code,
  extensions: [],
  limits: { maxToolCalls: 16, maxOutputBytes: 65536 },
  tools: {
    echo: {
      echo: Tool.make({
        description: "Echoes back the input string",
        input: Schema.Struct({ message: Schema.String }),
        output: Schema.String,
        execute: (args) => Effect.tryPromise(async () => {
          console.log(JSON.stringify({ kind: "call", name: "echo_echo", args }))
          const reply = Schema.decodeUnknownSync(Schema.Struct({ ok: Schema.Boolean, content: Schema.String }))(await read())
          if (!reply.ok) throw new Error("MCP_FAILED")
          return reply.content
        }),
      }),
    },
  },
}))
console.log(JSON.stringify({ kind: "result", result }))
process.exit(0)
