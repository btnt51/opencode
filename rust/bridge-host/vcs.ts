import type { VcsDefinition, VcsEditor } from "@opencode/plugin/effect/vcs"

export type VcsInput = {
  directory: string
  worktree: string
  canonical: string
  store: string
  mode?: "working" | "branch" | "committed"
  base?: string
  untracked?: "files" | "folders"
  context?: number
  maxOutputBytes?: number
}

// Keep SDK registration and scopes. The embedding owner supplies repository
// identity and newer diff options that the retained runtime cannot express.
export async function nativeVcs(onSelection?: (selected: boolean) => Promise<unknown>) {
  const { Effect, Layer, Schema } = await import("effect")
  const { Vcs } = await import("../../packages/core/src/vcs")
  const { FileDiff } = await import("@opencode/schema/file-diff")
  const changes = new Set<(editor: VcsEditor) => void>()
  const selected = () => {
    const providers = new Map<string, VcsDefinition>()
    let selection: string | undefined
    const editor: VcsEditor = {
      add: (provider) => { providers.set(provider.id, provider) },
      default: { get: () => selection, set: (value) => { selection = value } },
    }
    for (const change of changes) change(editor)
    return selection === undefined ? undefined : providers.get(selection)
  }
  const publish = () => onSelection ? Effect.promise(() => onSelection(selected() !== undefined)) : Effect.void

  const replacement = Vcs.node.replace(Vcs.node.mapLayer((original) =>
    Layer.effect(Vcs.Service, Effect.gen(function* () {
      const service = yield* Vcs.Service
      return Vcs.Service.of({
        ...service,
        transform: (change) => Effect.gen(function* () {
          const registration = yield* service.transform(change)
          changes.add(change)
          const remove = Effect.sync(() => { changes.delete(change) }).pipe(Effect.andThen(publish()))
          yield* Effect.addFinalizer(() => remove)
          yield* publish()
          return { dispose: remove.pipe(Effect.andThen(registration.dispose)) }
        }),
      })
    })).pipe(Layer.provide(original)),
  ))
  return {
    replacement,
    call(operation: "info" | "diff", input: VcsInput, signal: AbortSignal) {
      const provider = selected()
      if (!provider) return Promise.resolve({ handled: false })
      if (operation === "info") return Effect.runPromise(provider.info(input).pipe(
        Effect.flatMap(Schema.decodeUnknownEffect(Schema.toType(Vcs.Info))),
        Effect.map((value) => ({ handled: true, value: { ...value, provider: provider.id } })),
      ), { signal })
      if (input.mode === undefined || input.context === undefined || input.maxOutputBytes === undefined) return Promise.reject(new Error("Invalid VCS input"))
      return Effect.runPromise(provider.diff({ ...input, mode: input.mode, context: input.context, maxOutputBytes: input.maxOutputBytes }).pipe(
        Effect.flatMap(Schema.decodeUnknownEffect(Schema.Array(FileDiff.Info))),
        Effect.map((value) => ({ handled: true, value })),
      ), { signal })
    },
  }
}
