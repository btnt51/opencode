import { Effect, Exit, Scope } from "effect"
import type { LanguageModelV3CallOptions } from "@ai-sdk/provider"
import type { SessionRecord } from "./claude-agent/sync/record.js"
import { ClaudeIO } from "./claude-agent/claude/io.js"
import { ClaudeSessions } from "./claude-agent/claude/sessions.js"
import { ClaudeStatus } from "./claude-agent/claude/status.js"
import { ClaudeQueryOptions } from "./claude-agent/claude/query-options.js"
import { ClaudeAgentLanguageModel } from "./claude-agent/language-model/claude-agent-language-model.js"
import { RequestKind } from "./claude-agent/language-model/request-kind.js"

export async function claudeStream(input: {
  directory: string
  modelID: string
  settings: Record<string, unknown>
  executable?: string
  configDirectory?: string
}) {
  const io = {
    ...ClaudeIO.real,
    which: () => input.executable,
    env: (): Record<string, string | undefined> => ({
      ...process.env,
      ...(input.configDirectory ? { CLAUDE_CONFIG_DIR: input.configDirectory } : {}),
    }),
  }
  const connection = ClaudeQueryOptions.connectionEnv({
    settings: input.settings,
    headers: input.settings.headers as Record<string, string> | undefined,
    body: input.settings.body as Record<string, unknown> | undefined,
  })
  const scope = await Effect.runPromise(Scope.make())
  const registry = ClaudeSessions.registry()
  const records = new Map<string, SessionRecord.Record>()
  const sessions = await Effect.runPromise(Effect.gen(function* () {
    const status = yield* ClaudeStatus.make(io, () => Effect.succeed(connection))
    return yield* registry.attach({
      io, status, directory: input.directory,
      storage: {
        get: (key) => Effect.sync(() => records.get(key)),
        set: (key, value) => Effect.sync(() => { records.set(key, value) }),
      },
    })
  }).pipe(Scope.provide(scope)))
  const model = new ClaudeAgentLanguageModel.Model(input.modelID, {
    run: (request, signal) => Effect.runPromise(sessions.run(request), { signal }),
  }, connection)
  const sessionID = crypto.randomUUID()
  let closing: Promise<void> | undefined
  return {
    provider: "claude-agent" as const,
    stream(options: LanguageModelV3CallOptions) {
      return model.doStream({
        ...options,
        headers: { [RequestKind.HEADER]: "primary", [RequestKind.SESSION_HEADER]: sessionID },
        providerOptions: { "claude-agent": {
          ...(typeof input.settings.effort === "string" ? { effort: input.settings.effort } : {}),
        } },
      })
    },
    close() {
      closing ??= Effect.runPromise(registry.close().pipe(
        Effect.ensuring(Scope.close(scope, Exit.void)),
        Effect.ensuring(Effect.sync(() => records.clear())),
      ))
      return closing
    },
  }
}
