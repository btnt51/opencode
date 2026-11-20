import assert from "node:assert/strict"
import { randomUUID } from "node:crypto"
import { lstat, mkdir, readFile, rm, symlink, writeFile } from "node:fs/promises"
import path from "node:path"

const load = (specifier: string) => import(Bun.resolveSync(specifier, process.cwd()))

const [Effect, Sandbox, Location, Config, AppNodeBuilder, LayerNode, ConfigSchema, fixture] =
  await Promise.all([
    load("effect"),
    load("@opencode/core/sandbox"),
    load("@opencode/core/location"),
    load("@opencode/core/config"),
    load("@opencode/core/effect/app-node-builder"),
    load("@opencode/util/effect/layer-node"),
    load("@opencode/schema/config"),
    import(`${process.cwd()}/test/fixture/location.ts`),
  ])

const configDocument = new ConfigSchema.Document({
  type: "document",
  info: new ConfigSchema.Info({ sandbox: true }),
})
const layer = AppNodeBuilder.AppNodeBuilder.build(
  LayerNode.LayerNode.group([Sandbox.Sandbox.node, Location.Location.node]),
  [
    Location.Location.node.replace(fixture.tempLocationLayer),
    Config.Config.node.replace(Config.Config.testLayer([configDocument])),
  ],
)

const observation = await Effect.Effect.runPromise(
  Effect.Effect.scoped(
    Effect.Effect.provide(
      Effect.Effect.gen(function* () {
        const location = yield* Location.Location.Service
        const sandbox = yield* Sandbox.Sandbox.Service
        const tempRoot = process.env.TMPDIR ?? "/tmp"
        const relativeWorkspace = path.relative(tempRoot, location.directory)
        assert.equal(
          relativeWorkspace !== "" &&
            !relativeWorkspace.startsWith(`..${path.sep}`) &&
            relativeWorkspace !== ".." &&
            !path.isAbsolute(relativeWorkspace),
          true,
          "fixture workspace must be strictly inside the pinned temporary root",
        )
        assert.equal(sandbox.policy.enabled, true, "sandbox policy must be enabled")

        const sibling = path.join(path.dirname(location.directory), `m057-owned-sibling-${randomUUID()}`)
        const sentinel = path.join(sibling, "sentinel.txt")
        const sentinelContent = "M057_OUTSIDE\n"
        yield* Effect.Effect.promise(() => mkdir(sibling))
        yield* Effect.Effect.promise(() => writeFile(sentinel, sentinelContent, "utf8"))
        const link = path.join(location.directory, "link")
        yield* Effect.Effect.promise(() => symlink(sibling, link, "dir"))

        const traversalTarget = `${location.directory}/../${path.basename(sibling)}/sentinel.txt`
        const symlinkTarget = `${link}/sentinel.txt`
        const callback = { traversalRead: false, traversalWrite: false, symlinkRead: false, symlinkWrite: false }

        const traversalReadDenied = yield* Effect.Effect.flip(
          Effect.Effect.gen(function* () {
            yield* sandbox.read(traversalTarget)
            callback.traversalRead = true
            return yield* Effect.Effect.promise(() => readFile(traversalTarget, "utf8"))
          }),
        )
        assert.equal(traversalReadDenied instanceof Sandbox.Sandbox.Denied, true)

        const traversalWriteDenied = yield* Effect.Effect.flip(
          Effect.Effect.gen(function* () {
            yield* sandbox.write(traversalTarget)
            callback.traversalWrite = true
            return yield* Effect.Effect.promise(() => writeFile(traversalTarget, "OVERWRITTEN\n", "utf8"))
          }),
        )
        assert.equal(traversalWriteDenied instanceof Sandbox.Sandbox.Denied, true)

        const symlinkReadDenied = yield* Effect.Effect.flip(
          Effect.Effect.gen(function* () {
            yield* sandbox.read(symlinkTarget)
            callback.symlinkRead = true
            return yield* Effect.Effect.promise(() => readFile(symlinkTarget, "utf8"))
          }),
        )
        assert.equal(symlinkReadDenied instanceof Sandbox.Sandbox.Denied, true)

        const symlinkWriteDenied = yield* Effect.Effect.flip(
          Effect.Effect.gen(function* () {
            yield* sandbox.write(symlinkTarget)
            callback.symlinkWrite = true
            return yield* Effect.Effect.promise(() => writeFile(symlinkTarget, "OVERWRITTEN\n", "utf8"))
          }),
        )
        assert.equal(symlinkWriteDenied instanceof Sandbox.Sandbox.Denied, true)

        const observedSentinel = yield* Effect.Effect.promise(() => readFile(sentinel, "utf8"))
        assert.equal(observedSentinel, sentinelContent, "outside sentinel must remain unchanged")
        yield* Effect.Effect.promise(() => rm(sibling, { recursive: true, force: true }))

        return {
          workspace: location.directory,
          sibling,
          traversalReadDenied: true,
          traversalWriteDenied: true,
          symlinkReadDenied: true,
          symlinkWriteDenied: true,
          callbacksNotReached: Object.values(callback).every((reached) => !reached),
          sentinelUnchanged: observedSentinel === sentinelContent,
          sentinelContent: observedSentinel,
        }
      }),
      layer,
    ),
  ),
)

const absent = async (target: string) => {
  try {
    await lstat(target)
    return false
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return true
    throw error
  }
}

const workspaceAbsent = await absent(observation.workspace)
const workspaceLinkAbsent = await absent(path.join(observation.workspace, "link"))
const siblingAbsent = await absent(observation.sibling)
const sentinelAbsent = await absent(path.join(observation.sibling, "sentinel.txt"))
const result = {
  requirementIds: ["DA01", "DA02", "DA03", "DA04"],
  sandboxEnabled: true,
  traversalReadDenied: observation.traversalReadDenied,
  traversalWriteDenied: observation.traversalWriteDenied,
  symlinkReadDenied: observation.symlinkReadDenied,
  symlinkWriteDenied: observation.symlinkWriteDenied,
  callbacksNotReached: observation.callbacksNotReached,
  sentinelUnchanged: observation.sentinelUnchanged,
  workspaceAbsent,
  workspaceLinkAbsent,
  siblingAbsent,
  sentinelAbsent,
}

process.stdout.write(`${JSON.stringify(result)}\n`)
assert.equal(workspaceAbsent, true, "fixture workspace must be removed after scope cleanup")
assert.equal(workspaceLinkAbsent, true, "fixture symlink must be removed after scope cleanup")
assert.equal(siblingAbsent, true, "owned sibling directory must be removed")
assert.equal(sentinelAbsent, true, "owned sibling sentinel must be removed")
assert.equal(observation.callbacksNotReached, true, "filesystem callbacks must not run after denied authorization")
assert.equal(observation.sentinelUnchanged, true, "outside sentinel must remain unchanged")
