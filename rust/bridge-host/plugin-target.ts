import { isAbsolute, join } from "node:path"

// Only explicit registry versions cross this boundary. Paths keep their
// established handling; URLs, ranges, tags and package subpaths are excluded.
const exactPackage =
  /^(?:@[a-z0-9][a-z0-9._-]*\/)?[a-z0-9][a-z0-9._-]*@(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$/

export function validPluginTarget(target: unknown): target is string {
  if (typeof target !== "string") return false
  if (isAbsolute(target)) return true
  const version = exactPackage.exec(target)
  return version !== null && version.slice(1, 4).every((part) => Number.isSafeInteger(Number(part)))
}

export async function loadPlugin(
  target: string,
  signal: AbortSignal,
  temporary: string,
  registry?: string,
): Promise<unknown> {
  signal.throwIfAborted()
  if (!validPluginTarget(target)) throw new Error("Invalid plugin target")
  if (isAbsolute(target)) {
    const { stat } = await import("node:fs/promises")
    if ((await stat(target)).isFile()) {
      const { pathToFileURL } = await import("node:url")
      return (await import(pathToFileURL(target).href)).default
    }
    const { Host } = await import("@opencode/plugin/host")
    const manifest: unknown = await Bun.file(join(target, "package.json"))
      .json()
      .catch(() => undefined)
    // Host.resolve in the retained runtime predates named local packages.
    // Match 2.3.2: exports use the package's own name; otherwise resolve the
    // conventional server file before the root entrypoint.
    const name =
      manifest &&
      typeof manifest === "object" &&
      !Array.isArray(manifest) &&
      "exports" in manifest &&
      "name" in manifest &&
      typeof manifest.name === "string"
        ? manifest.name
        : undefined
    const entrypoint = Host.resolve({ directory: target, ...(name === undefined ? {} : { name }) }).server
    if (!entrypoint) throw new Error("Plugin server entrypoint not found")
    const loaded = await Host.load(entrypoint)
    if (!loaded || typeof loaded !== "object" || !("default" in loaded))
      throw new Error("Plugin default export not found")
    return loaded.default
  }
  if (registry !== undefined) {
    const url = new URL(registry)
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password || url.search || url.hash)
      throw new Error("Plugin registry requires an HTTP URL without credentials")
    // NpmConfig reads the private HOME's userconfig. Nothing from the caller's
    // npm configuration or environment is restored for plugin execution.
    await Bun.write(join(temporary, ".npmrc"), `registry=${url.href}\n`)
  }
  const { Effect } = await import("effect")
  const { Npm } = await import("../../packages/util/src/npm")
  if (!(await Npm.isRegistryPackage(target))) throw new Error("Invalid registry package target")
  const { LayerNode } = await import("../../packages/util/src/effect/layer-node")
  const { Host } = await import("@opencode/plugin/host")
  const installed = await Effect.runPromise(
    Effect.scoped(
      Effect.gen(function* () {
        const npm = yield* Npm.Service
        return yield* npm.add(target)
      }).pipe(Effect.provide(LayerNode.compile(Npm.node))),
    ),
    { signal },
  )
  signal.throwIfAborted()
  const entrypoint = Host.resolve(installed).server
  if (!entrypoint) throw new Error("Plugin server entrypoint not found")
  const loaded = await Host.load(entrypoint)
  if (!loaded || typeof loaded !== "object" || !("default" in loaded))
    throw new Error("Plugin default export not found")
  return loaded.default
}
