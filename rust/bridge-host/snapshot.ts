import { realpath } from "node:fs/promises"
import { isAbsolute, relative, sep } from "node:path"
import { Context, Effect, Exit, Layer, Scope } from "effect"
import { OpenCode } from "@opencode/sdk/effect"
import type { Location } from "@opencode/schema/location"
import { Snapshot } from "../../packages/core/src/snapshot"
import { Global } from "../../packages/util/src/global"

export async function capture(directory: string, database: string, temporary: string, signal: AbortSignal) {
  const project = Bun.spawn(["git", "-C", directory, "rev-parse", "--show-toplevel"], { stdout: "pipe", stderr: "ignore" })
  const root = (await new Response(project.stdout).text()).trim()
  if (await project.exited !== 0 || !root) return { id: null }
  const data = `${await realpath(database)}.snapshots`
  const within = relative(await realpath(root), data)
  // Refuse storage in the source project before creating any directories.
  if (!within || (!isAbsolute(within) && within !== ".." && !within.startsWith(`..${sep}`)))
    return { id: null }
  const scope = await Effect.runPromise(Scope.make())
  let snapshot: Snapshot.Interface | undefined
  const snapshots = Snapshot.node.mapLayer((layer) => Layer.effectContext(Effect.gen(function* () {
    const context = yield* Layer.build(layer)
    snapshot = Context.get(context, Snapshot.Service)
    return context
  })))
  try {
    const sdk = await Effect.runPromise(OpenCode.create({
      database: { path: ":memory:" },
      config: { directory: temporary, project: false, content: "{}" },
      models: { fetch: false },
      fs: { filewatcher: false, fff: false },
    }, { overrides: [Snapshot.node.replace(snapshots), Global.node.replace(Global.layerWith({ data }))] }).pipe(Scope.provide(scope)), { signal })
    await Effect.runPromise(sdk.agent.list({ location: { directory } as Location.Ref }), { signal })
    if (!snapshot) throw new Error("Snapshot service unavailable")
    return { id: await Effect.runPromise(snapshot.capture(), { signal }) ?? null }
  } finally {
    await Effect.runPromise(Scope.close(scope, Exit.void))
  }
}
