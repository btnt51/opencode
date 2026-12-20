import { ClaudeIO } from "./claude-agent/claude/io.js"
import { Effect, Option, Schema } from "effect"
import type { AccountInfo } from "@anthropic-ai/claude-agent-sdk"
import { ClaudeProbe } from "./claude-agent/claude/probe.js"
import { ClaudeQueryOptions } from "./claude-agent/claude/query-options.js"
import { ClaudeSession } from "./claude-agent/claude/session.js"
import { ClaudeAgentLanguageModel } from "./claude-agent/language-model/claude-agent-language-model.js"
import { ConvertToClaudeMessage } from "./claude-agent/language-model/convert-to-claude-message.js"

const CatalogModel = Schema.Struct({
  id: Schema.String,
  name: Schema.String,
  efforts: Schema.Array(Schema.String),
  contextWindow: Schema.optionalKey(Schema.Number),
  resolvedModel: Schema.optionalKey(Schema.String),
})
const Saved = Schema.Struct({
  connection: Schema.optionalKey(Schema.Struct({ id: Schema.String, label: Schema.String })),
  priceSource: Schema.optionalKey(Schema.String),
  models: Schema.Array(CatalogModel),
})
type ConnectionSettings = {
  settings?: Record<string, unknown>
  headers?: Record<string, string>
  body?: Record<string, unknown>
}
export type ClaudeInput = ConnectionSettings & (
  | { operation: "models" }
  | { operation: "get" }
  | { operation: "connect"; methodID: string; label?: string }
  | { operation: "text"; modelID: string; prompt: string }
)

export async function claudeAgent(
  directory: string,
  storage: { get(key: string): Promise<unknown>; set(key: string, value: Schema.Json): Promise<void> },
  executable: string | undefined,
  configDirectory: string | undefined,
) {
  const saved = Schema.decodeUnknownOption(Saved)(await storage.get("catalog"))
  let current = Option.getOrElse(saved, (): typeof Saved.Type => ({ models: [] }))
  let status: { status: "needs_auth"; message: string; url?: string } | undefined
  let checking = Promise.resolve()
  const abort = new AbortController()
  const operations = new Set<Promise<unknown>>()
  // Only Claude's child environment sees its login directory. Bun and plugins
  // keep their isolated HOME, and this host never reads the saved login.
  const io = { ...ClaudeIO.real, which: () => executable, env: (): Record<string, string | undefined> => ({ ...process.env, ...(configDirectory ? { CLAUDE_CONFIG_DIR: configDirectory } : {}) }) }
  const refresh = (input: ConnectionSettings) => {
    checking = checking.then(async () => {
      if (abort.signal.aborted) return
      const path = executable
      if (!path) {
        status = { status: "needs_auth", message: "Claude Code is not installed. Install it, then run `claude auth login`.", url: "https://code.claude.com/docs/en/setup" }
        return
      }
      const connection = ClaudeQueryOptions.connectionEnv(input)
      const result = await Effect.runPromise(
        ClaudeProbe.run(ClaudeQueryOptions.base({ executable: path, io, connection })).pipe(
          Effect.match({ onSuccess: (probe) => ({ probe }), onFailure: (error) => ({ error: error.cause }) }),
        ),
        { signal: abort.signal },
      )
      if ("error" in result) {
        const message = result.error instanceof Error ? result.error.message : "Claude Code login check failed"
        status = { status: "needs_auth", message: publicMessage(message) }
        return
      }
      status = ClaudeProbe.isLoggedIn(result.probe.account) ? undefined : {
        status: "needs_auth", message: "Claude Code is not logged in. Run `claude auth login` in a terminal.",
      }
      const known = new Map(current.models.map((model) => [model.id, model.contextWindow]))
      current = {
        connection: current.connection,
        priceSource: priceSource(result.probe.account, connection.ANTHROPIC_BASE_URL ?? io.env().ANTHROPIC_BASE_URL),
        models: result.probe.models.filter((model) => model.value !== "default").map((model) => ({
          id: model.value, name: model.displayName, efforts: model.supportedEffortLevels ?? [],
          contextWindow: model.contextWindow ?? known.get(model.value), resolvedModel: model.resolvedModel,
        })),
      }
      await storage.set("catalog", JSON.parse(JSON.stringify(current)))
      await storage.set("public-models", JSON.parse(JSON.stringify(models())))
    }).catch(() => {
      if (!abort.signal.aborted) status = { status: "needs_auth", message: "Claude Code login check failed" }
    })
  }
  if (current.connection && current.models.length === 0) refresh({})
  const models = () => current.models.map((model) => ({
    id: model.id, modelID: model.id, providerID: "claude-agent", package: "aisdk:@opencode/claude-agent", name: model.name,
    ...(model.id.includes("haiku") ? { family: "claude-haiku" } : {}),
    limit: { context: model.contextWindow ?? 200000, output: 0 },
    capabilities: { tools: true, input: ["text", "image", "pdf"], output: ["text"] },
    variants: model.efforts.map((effort) => ({ id: effort, settings: { effort } })),
    priceSource: current.priceSource, resolvedModel: model.resolvedModel,
    cost: [], time: { released: 0 }, status: "active", enabled: true,
  }))
  await storage.set("public-models", JSON.parse(JSON.stringify(models())))
  const integration = () => ({
    id: "claude-agent", name: "Claude Agent",
    methods: [{ id: "claude-login", type: "external", label: "Claude Code login (claude auth login)" }],
    connections: current.connection ? [{ type: "credential", ...current.connection, method: "external", ...(status ? { status } : {}) }] : [],
  })
  return {
    async close() {
      abort.abort()
      await Promise.allSettled([checking, ...operations])
    },
    async call(input: ClaudeInput, signal: AbortSignal): Promise<unknown> {
      if (input.operation === "get") return integration()
      if (input.operation === "models") {
        return models()
      }
      if (input.operation === "connect") {
        if (input.methodID !== "claude-login") throw new Error("Unknown Claude Agent connection method")
        current = { ...current, connection: { id: current.connection?.id ?? `cred_${crypto.randomUUID()}`, label: input.label ?? "Claude Code" } }
        await storage.set("catalog", JSON.parse(JSON.stringify(current)))
        refresh(input)
        return null
      }
      const path = executable
      if (!path) throw new Error("Claude Code is not installed. Install it, then run `claude auth login`.")
      const connection = ClaudeQueryOptions.connectionEnv(input)
      // Supply the internal adapter directly; @opencode/claude-agent is a hook
      // identity, never an npm package to resolve through a generic loader.
      const sdk = {
        languageModel: (modelID: string) => new ClaudeAgentLanguageModel.Model(modelID, {
          async run(request, signal) {
            const session = await ClaudeSession.start({
              ...ClaudeQueryOptions.base({ executable: path, io, connection: request.connection }),
              cwd: directory, model: request.model, effort: request.effort, systemPrompt: request.system,
              includePartialMessages: true, persistSession: false, sessionId: crypto.randomUUID(),
            })
            const stop = () => { void session.stop().catch(() => {}) }
            signal.addEventListener("abort", stop, { once: true })
            try {
              signal.throwIfAborted()
              await session.ready
              session.begin(ConvertToClaudeMessage.content(request.prompt))
              await session.readStep(request.emit, [])
            } finally {
              signal.removeEventListener("abort", stop)
              await session.stop()
            }
          },
        }, connection),
      }
      const operation = (async () => {
        const response = await sdk.languageModel(input.modelID).doStream({
          prompt: [{ role: "user", content: [{ type: "text", text: input.prompt }] }],
          providerOptions: typeof input.settings?.effort === "string" ? { "claude-agent": { effort: input.settings.effort } } : undefined,
          abortSignal: AbortSignal.any([signal, abort.signal]),
        })
        let text = ""
        for await (const part of response.stream) {
          if (part.type === "text-delta") text += part.delta
          if (part.type === "error") throw new Error("Claude Code generation failed")
        }
        return { text }
      })()
      operations.add(operation)
      try { return await operation } finally { operations.delete(operation) }
    },
  }
}

function priceSource(account: AccountInfo, baseURL: string | undefined) {
  if (baseURL || account.apiProvider === undefined || account.apiProvider === "firstParty" && account.apiKeySource === undefined) return
  return ({ firstParty: "anthropic", anthropicAws: "anthropic", anthropicGoogleCloud: "anthropic", mantle: "anthropic", bedrock: "amazon-bedrock", vertex: "google-vertex", foundry: "azure" } as Partial<Record<NonNullable<AccountInfo["apiProvider"]>, string>>)[account.apiProvider]
}

function publicMessage(message: string) {
  return /\bbearer\s+\S+|\b(?:token|secret|password|api[ _-]?key|authorization)\b["']?\s*[:=]\s*\S/i.test(message) ? "Claude Code login check failed" : message
}
