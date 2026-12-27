import { chmod, lstat, realpath } from "node:fs/promises"
import { isAbsolute, join, relative, sep } from "node:path"
import { Context, Effect, Exit, Layer, Scope } from "effect"
import { OpenCode } from "@opencode/sdk/effect"
import type { Location } from "@opencode/schema/location"
import { RelativePath } from "../../packages/core/src/schema"
import { Snapshot } from "../../packages/core/src/snapshot"
import { PATCH_CONTEXT_LINES } from "../../packages/core/src/vcs/patch"
import { Global } from "../../packages/util/src/global"

async function scoped<T>(
  directory: string,
  database: string,
  temporary: string,
  signal: AbortSignal,
  operation: (snapshot: Snapshot.Interface, worktree: string) => Promise<T>,
) {
  const project = Bun.spawn(["git", "-C", directory, "rev-parse", "--show-toplevel"], { stdout: "pipe", stderr: "ignore" })
  const root = (await new Response(project.stdout).text()).trim()
  if (await project.exited !== 0 || !root) return undefined
  const data = `${await realpath(database)}.snapshots`
  const worktree = await realpath(root)
  const within = relative(worktree, data)
  // Refuse storage in the source project before creating any directories.
  if (!within || (!isAbsolute(within) && within !== ".." && !within.startsWith(`..${sep}`)))
    return undefined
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
    return await operation(snapshot, worktree)
  } finally {
    await Effect.runPromise(Scope.close(scope, Exit.void))
  }
}

export async function capture(directory: string, database: string, temporary: string, signal: AbortSignal) {
  const id = await scoped(directory, database, temporary, signal, (snapshot) => Effect.runPromise(snapshot.capture(), { signal }))
  return { id: id ?? null }
}

export async function diff(directory: string, database: string, temporary: string, signal: AbortSignal, from: string, to: string) {
  const data = await scoped(directory, database, temporary, signal, async (snapshot) => {
    const files = await Effect.runPromise(snapshot.diff({ from: Snapshot.ID.make(from), to: Snapshot.ID.make(to), context: PATCH_CONTEXT_LINES }), { signal })
    return files.map((file) => ({ file: file.file, patch: file.patch, additions: file.additions, deletions: file.deletions, status: file.status }))
  })
  if (!data) throw new Error("Snapshot storage unavailable")
  return { data }
}

type FileTree = { path: string; tree: string }
type TreePair = { from: string; to: string }
const treeID = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{40,64}$/.test(value)
const filePath = (value: unknown): value is string => typeof value === "string" && value.length > 0 && !isAbsolute(value) && !value.includes("\\") && !value.includes("\0") && value.split("/").every((part) => part.length > 0 && ![".", "..", ".git"].includes(part))
export function validFiles(value: unknown): value is FileTree[] {
  return Array.isArray(value) && value.every((entry) => entry !== null && typeof entry === "object" && Object.keys(entry).length === 2 && filePath(entry.path) && treeID(entry.tree))
}
export function validPairs(value: unknown): value is TreePair[] {
  return Array.isArray(value) && value.every((entry) => entry !== null && typeof entry === "object" && Object.keys(entry).length === 2 && treeID(entry.from) && treeID(entry.to))
}

async function requireParents(worktree: string, paths: string[]) {
  for (const path of paths) {
    const parents = path.split("/").slice(0, -1)
    for (const index of parents.keys()) {
      const parent = await lstat(join(worktree, ...parents.slice(0, index + 1))).catch((error: unknown) => {
        if (error instanceof Error && "code" in error && error.code === "ENOENT") return undefined
        throw error
      })
      if (!parent) break
      if (parent.isSymbolicLink() || !parent.isDirectory()) throw new Error("Invalid snapshot parent")
    }
  }
}

async function regularMode(worktree: string, path: string) {
  const info = await lstat(join(worktree, path)).catch((error: unknown) => {
    if (error instanceof Error && "code" in error && error.code === "ENOENT") return undefined
    throw error
  })
  return info?.isFile() ? info.mode & 0o777 : undefined
}

async function captureModes(worktree: string, paths: string[]) {
  return new Map(await Promise.all(paths.map(async (path) => [path, await regularMode(worktree, path)] as const)))
}

async function restoreModes(worktree: string, paths: string[], modes: Map<string, number | undefined>) {
  await requireParents(worktree, paths)
  for (const path of paths) {
    const mode = modes.get(path)
    if (mode === undefined || await regularMode(worktree, path) === undefined) continue
    await chmod(join(worktree, path), mode)
  }
}

export async function restore(directory: string, database: string, temporary: string, signal: AbortSignal, files: FileTree[]) {
  const result = await scoped(directory, database, temporary, signal, async (snapshot, worktree) => {
    await requireParents(worktree, files.map((file) => file.path))
    const modes = await captureModes(worktree, files.map((file) => file.path))
    await Effect.runPromise(snapshot.restore({ files: new Map(files.map((file) => [RelativePath.make(file.path), Snapshot.ID.make(file.tree)])) }), { signal })
    await restoreModes(worktree, files.map((file) => file.path), modes)
    return true
  })
  if (!result) throw new Error("Snapshot storage unavailable")
  return null
}

export async function project(directory: string, database: string, temporary: string, signal: AbortSignal, pairs: TreePair[], previous: FileTree[]) {
  const result = await scoped(directory, database, temporary, signal, async (snapshot, worktree) => {
    const targets = new Map<string, string>()
    for (const pair of pairs) {
      const files = await Effect.runPromise(snapshot.files({ from: Snapshot.ID.make(pair.from), to: Snapshot.ID.make(pair.to) }), { signal })
      for (const file of files) {
        if (!filePath(file)) throw new Error("Invalid snapshot path")
        if (!targets.has(file)) targets.set(file, pair.from)
      }
    }
    const paths = [...new Set([...previous.map((file) => file.path), ...targets.keys()])]
    await requireParents(worktree, paths)
    const modes = await captureModes(worktree, paths)
    const backup = await Effect.runPromise(snapshot.capture(), { signal })
    if (!backup) throw new Error("Snapshot capture unavailable")
    const apply = async (files: FileTree[], original?: Map<string, number | undefined>) => {
      const paths = files.map((file) => file.path)
      await requireParents(worktree, paths)
      const modes = original ?? await captureModes(worktree, paths)
      await Effect.runPromise(snapshot.restore({ files: new Map(files.map((file) => [RelativePath.make(file.path), Snapshot.ID.make(file.tree)])) }))
      await restoreModes(worktree, paths, modes)
    }
    const rollback = paths.map((path) => ({ path, tree: backup }))
    try {
      if (previous.length) await apply(previous)
      const before = previous.length ? await Effect.runPromise(snapshot.capture(), { signal }) : backup
      if (!before) throw new Error("Snapshot capture unavailable")
      await apply([...targets].map(([path, tree]) => ({ path, tree })))
      const after = await Effect.runPromise(snapshot.capture(), { signal })
      if (!after) throw new Error("Snapshot capture unavailable")
      const diff = await Effect.runPromise(snapshot.diff({ from: Snapshot.ID.make(before), to: Snapshot.ID.make(after), context: PATCH_CONTEXT_LINES }), { signal })
      return {
        files: [...targets.keys()].map((path) => ({ path, tree: before })),
        rollback,
        diff: diff.filter((file) => targets.has(file.file)).map((file) => ({
          file: file.file,
          patch: file.patch,
          additions: file.additions,
          deletions: file.deletions,
          status: file.status,
        })),
      }
    } catch (error) {
      await apply(rollback, modes)
      throw error
    }
  })
  if (!result) throw new Error("Snapshot storage unavailable")
  return result
}
