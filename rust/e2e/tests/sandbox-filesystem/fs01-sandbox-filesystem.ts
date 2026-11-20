import assert from "node:assert/strict"
import { lstat, readFile, writeFile } from "node:fs/promises"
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

const [Document, Info] = [ConfigSchema.Document, ConfigSchema.Info]
const configDocument = new Document({
  type: "document",
  info: new Info({ sandbox: true }),
})
const layer = AppNodeBuilder.AppNodeBuilder.build(
  LayerNode.LayerNode.group([Sandbox.Sandbox.node, Location.Location.node]),
  [
    Location.Location.node.replace(fixture.tempLocationLayer),
    Config.Config.node.replace(Config.Config.testLayer([configDocument])),
  ],
)

const workspace = await Effect.Effect.runPromise(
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
        const filename = path.join(location.directory, "allowed.txt")
        const content = "M057_ALLOWED\n"

        assert.equal(sandbox.policy.enabled, true, "sandbox policy must be enabled")

        yield* sandbox.write(filename)
        yield* Effect.Effect.promise(() => writeFile(filename, content, "utf8"))

        yield* sandbox.read(filename)
        const observedContent = yield* Effect.Effect.promise(() => readFile(filename, "utf8"))
        assert.equal(observedContent, content, "file contents must match exactly")

        return { directory: location.directory, observedContent }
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

const workspaceAbsent = await absent(workspace.directory)
const fileAbsent = await absent(path.join(workspace.directory, "allowed.txt"))
const result = {
  requirementIds: ["FS01", "FS02", "FS03", "FS04"],
  sandboxEnabled: true,
  writeAuthorized: true,
  readAuthorized: true,
  observedContent: workspace.observedContent,
  workspaceAbsent,
  fileAbsent,
}

process.stdout.write(`${JSON.stringify(result)}\n`)
assert.equal(workspaceAbsent, true, "fixture workspace must be removed after scope cleanup")
assert.equal(fileAbsent, true, "fixture file must be removed after scope cleanup")
