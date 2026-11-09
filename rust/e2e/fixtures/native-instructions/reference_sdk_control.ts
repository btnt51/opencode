import { createInterface } from "node:readline"

const { OpenCode } = await import(process.env.OPENCODE_NI_SDK_ENTRY!)
const profile = {
  database: { path: process.env.OPENCODE_NI_DATABASE! },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
  events: { persist: true },
  config: {
    directory: process.env.OPENCODE_NI_CONFIG!,
    project: true,
    content: JSON.stringify({
      model: "fixture/fixture-model",
      compaction: { auto: false },
      plugins: [process.env.OPENCODE_NI_OBSERVER_DIR!],
      providers: {
        fixture: {
          package: "@opencode/ai/providers/openai",
          settings: { apiKey: "fixture", baseURL: process.env.OPENCODE_NI_LOOPBACK!, transport: "http" },
          models: { "fixture-model": { capabilities: { tools: true, input: ["text"], output: ["text"] }, limit: { context: 200000, output: 32000 } } },
        },
      },
    }),
  },
}

const sdk = await OpenCode.create(profile)
const reply = (id: unknown, result?: unknown, error?: unknown) => process.stdout.write(JSON.stringify({ control_reply: id, ...(error ? { error } : { result }) }) + "\n")
process.stdout.write(JSON.stringify({ control_ready: true }) + "\n")
const input = createInterface({ input: process.stdin })
for await (const line of input) {
  let command: any
  try {
    command = JSON.parse(line)
    if (command.op === "session.create") {
      reply(command.id, await sdk.session.create({ id: command.sessionID, location: { directory: process.env.OPENCODE_NI_PROJECT! }, model: { providerID: "fixture", id: "fixture-model" } }))
      continue
    }
    if (command.op === "entry.put") {
      reply(command.id, await sdk.session.instructions.entry.put({ sessionID: command.sessionID, key: command.key, value: command.value }))
      continue
    }
    if (command.op === "entry.list") {
      reply(command.id, await sdk.session.instructions.entry.list({ sessionID: command.sessionID }))
      continue
    }
    if (command.op === "prompt") {
      reply(command.id, await sdk.session.prompt({ sessionID: command.sessionID, id: command.itemID, text: command.text, resume: command.resume }))
      continue
    }
    if (command.op === "wait") {
      reply(command.id, await sdk.session.wait({ sessionID: command.sessionID }))
      continue
    }
    if (command.op === "log") {
      const events = []
      for await (const event of sdk.session.log({ sessionID: command.sessionID, follow: false })) events.push(event)
      reply(command.id, events)
      continue
    }
    if (command.op === "inbox") {
      reply(command.id, await sdk.session.inbox.list({ sessionID: command.sessionID }))
      continue
    }
    if (command.op === "messages") {
      reply(command.id, await sdk.message.list({ sessionID: command.sessionID, type: "user", order: "asc" }))
      continue
    }
    if (command.op === "context") {
      reply(command.id, await sdk.session.context({ sessionID: command.sessionID }))
      continue
    }
    if (command.op === "close") {
      await sdk.close()
      reply(command.id, null)
      input.close()
      process.stdin.pause()
      process.stdin.destroy()
      break
    }
    reply(command.id, undefined, { code: "FIXTURE_INVALID_COMMAND", message: "unsupported fixture command" })
  } catch (cause) {
    reply(command?.id, undefined, { message: cause instanceof Error ? cause.message : String(cause) })
  }
}
input.close()
