import assert from "node:assert/strict"
import { lstat, realpath } from "node:fs/promises"
import path from "node:path"

const load = (specifier: string) => import(Bun.resolveSync(specifier, process.cwd()))

const [Effect, Sandbox, Location, Config, AppNodeBuilder, LayerNode, ConfigSchema, ChildProcess, fixture] =
  await Promise.all([
    load("effect"),
    load("@opencode/core/sandbox"),
    load("@opencode/core/location"),
    load("@opencode/core/config"),
    load("@opencode/core/effect/app-node-builder"),
    load("@opencode/util/effect/layer-node"),
    load("@opencode/schema/config"),
    load("effect/unstable/process"),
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

        const canonicalShell = yield* Effect.Effect.promise(() => realpath("/bin/sh"))
        const shellProbe = 'if [ "${LANG-}" = "C.UTF-8" ]; then echo safe-lang=yes; else echo safe-lang=no; fi; if [ -z "${OPENCODE_TEST_SECRET+x}" ]; then echo secret-absent=yes; else echo secret-absent=no; fi'
        const child = ChildProcess.ChildProcess.make(canonicalShell, ["-c", shellProbe], {
          cwd: location.directory,
          env: {
            PATH: "/usr/bin:/bin",
            LANG: "C.UTF-8",
            OPENCODE_TEST_SECRET: "owned-synthetic-secret",
          },
          extendEnv: true,
        })
        const command = yield* sandbox.command(child)
        const commandIsBwrap = command.command === "bwrap"
        const pathAllowed = command.options.env.PATH === "/usr/bin:/bin"
        const langAllowed = command.options.env.LANG === "C.UTF-8"
        const secretOmitted = !Object.hasOwn(command.options.env, "OPENCODE_TEST_SECRET")
        const extendEnvDisabled = command.options.extendEnv === false
        assert.equal(commandIsBwrap, true, "sandbox must produce a bwrap command")
        assert.equal(pathAllowed, true, "PATH must be allowed")
        assert.equal(langAllowed, true, "LANG must be allowed")
        assert.equal(secretOmitted, true, "synthetic secret must be omitted")
        assert.equal(extendEnvDisabled, true, "wrapped command must disable environment extension")

        const childResult = Bun.spawnSync([command.command, ...command.args], {
          env: command.options.env,
          stdout: "pipe",
          stderr: "pipe",
          timeout: 15_000,
        })
        const output = childResult.stdout.toString()
        const childExitCode = childResult.exitCode
        const safeProbePassed = output === "safe-lang=yes\nsecret-absent=yes\n"
        const childFailureDiagnosis = childExitCode !== 0 ? "child-exit-nonzero" : !safeProbePassed ? "marker-mismatch" : undefined
        assert.equal(childFailureDiagnosis, undefined, childFailureDiagnosis ?? "wrapped child process must pass")

        return {
          workspace: location.directory,
          canonicalShellUsed: true,
          commandIsBwrap,
          pathAllowed,
          langAllowed,
          secretOmitted,
          extendEnvDisabled,
          childExitCode,
          safeProbePassed,
        }
      }),
      layer,
    ),
  ),
)

const workspaceAbsent = await (async () => {
  try {
    await lstat(observation.workspace)
    return false
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return true
    throw error
  }
})()
const result = {
  requirementIds: ["EN01", "EN02", "EN03", "EN04"],
  canonicalShellUsed: observation.canonicalShellUsed,
  commandIsBwrap: observation.commandIsBwrap,
  pathAllowed: observation.pathAllowed,
  langAllowed: observation.langAllowed,
  secretOmitted: observation.secretOmitted,
  extendEnvDisabled: observation.extendEnvDisabled,
  childExitCode: observation.childExitCode,
  safeProbePassed: observation.safeProbePassed,
  workspaceAbsent,
}

process.stdout.write(`${JSON.stringify(result)}\n`)
assert.equal(workspaceAbsent, true, "fixture workspace must be removed after scope cleanup")
