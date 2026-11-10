import { lstatSync, readFileSync, realpathSync } from "node:fs"
import { dirname, isAbsolute, join } from "node:path"
import { configuration, digest, hash } from "./configuration"
import { Failure } from "./identity"

function object(value: unknown, keys: string[]) {
  if (!value || typeof value !== "object" || Array.isArray(value) || JSON.stringify(Object.keys(value)) !== JSON.stringify(keys)) throw new Failure("artifact_unverified")
  return value as Record<string, unknown>
}
function integer(value: unknown, positive = false): asserts value is number {
  if (!Number.isSafeInteger(value) || typeof value !== "number" || value < (positive ? 1 : 0)) throw new Failure("artifact_unverified")
}
function sha(value: unknown): asserts value is string {
  if (typeof value !== "string" || !/^[0-9a-f]{64}$/.test(value)) throw new Failure("artifact_unverified")
}
function bytes(value: unknown): asserts value is string {
  if (typeof value !== "string" || Buffer.from(value, "base64").toString("base64") !== value || Buffer.from(value, "base64").length > 1048576) throw new Failure("artifact_unverified")
}
type Input = { path: string; kind: "workspace" | "dependency" | "native" | "virtual"; sha256: string; size: number; git_blob: string | null }
type Build = { id: string; profile_id: string; status: "complete"; configuration: ReturnType<typeof configuration>; plugins: { role: string; name: string; entrypoint: string; sha256: string }[]; inputs: Input[]; input_manifest_sha256: string; stdout_base64: string; stderr_base64: string; exit_code: 0; signal: null; timed_out: false; output_limited: false; elapsed_ms: number; artifact: { path: string; sha256: string; size: number; mode: 493 } }
export function artifactOutput(raw: Uint8Array) {
  try {
    const manifest = object(JSON.parse(Buffer.from(raw).toString()), ["schema_version", "task", "baseline_commit", "identity_manifest_sha256", "build_configuration_sha256", "builds"])
    if (!Array.isArray(manifest.builds) || manifest.builds.length !== 2) throw new Failure("artifact_unverified")
    const paths = manifest.builds.map((value, index) => {
      const build = object(value, ["id", "profile_id", "status", "configuration", "plugins", "inputs", "input_manifest_sha256", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "artifact"])
      const artifact = object(build.artifact, ["path", "sha256", "size", "mode"])
      if (build.id !== `BUILD:${index === 0 ? "a" : "b"}` || typeof artifact.path !== "string" || !isAbsolute(artifact.path)) throw new Failure("artifact_unverified")
      return artifact.path
    })
    const output = dirname(dirname(paths[0]!))
    if (paths[0] !== join(output, "a", "opencode") || paths[1] !== join(output, "b", "opencode")) throw new Failure("artifact_unverified")
    return output
  } catch { throw new Failure("artifact_unverified") }
}
export async function artifacts(raw: Uint8Array, root: string, identitySHA: string, configSHA: string, records: { path: string; git_blob: string; sha256: string }[]) {
  try {
    const output = artifactOutput(raw)
    const manifest = object(JSON.parse(Buffer.from(raw).toString()), ["schema_version", "task", "baseline_commit", "identity_manifest_sha256", "build_configuration_sha256", "builds"])
    if (manifest.schema_version !== 1 || manifest.task !== "M0-R1-CLI-LIFECYCLE" || manifest.baseline_commit !== "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a" || manifest.identity_manifest_sha256 !== identitySHA || manifest.build_configuration_sha256 !== configSHA || !Array.isArray(manifest.builds) || manifest.builds.length !== 2) throw new Failure("artifact_unverified")
    if (Buffer.from(raw).toString() !== JSON.stringify(manifest, null, 2) + "\n") throw new Failure("artifact_unverified")
    const pinned = new Map(records.map((item) => [join(root, item.path), item]))
    const verifier: { verifyArtifact(path: string): Promise<void>; verifySimulationGraph(inputs: Iterable<string>): void } = await import(join(root, "packages/cli/script/verify-artifact.ts"))
    const builds = [] as Build[]
    for (const [index, id] of (["a", "b"] as const).entries()) {
      const build = object(manifest.builds[index], ["id", "profile_id", "status", "configuration", "plugins", "inputs", "input_manifest_sha256", "stdout_base64", "stderr_base64", "exit_code", "signal", "timed_out", "output_limited", "elapsed_ms", "artifact"])
      if (build.id !== `BUILD:${id}` || build.profile_id !== id || build.status !== "complete" || JSON.stringify(build.configuration) !== JSON.stringify(configuration(root, output, id)) || build.exit_code !== 0 || build.signal !== null || build.timed_out !== false || build.output_limited !== false) throw new Failure("artifact_unverified")
      integer(build.elapsed_ms)
      if (build.elapsed_ms > 600000) throw new Failure("artifact_unverified")
      bytes(build.stdout_base64); bytes(build.stderr_base64)
      const expectedPlugins = [
        ["app-assets", "opencode-app-assets", join(root, "packages/cli/script/app-assets.ts")],
        ["solid-transform", "bun-plugin-solid", Bun.resolveSync("@opentui/solid/bun-plugin", join(root, "packages/cli"))],
        ["parcel-binding", "parcel-watcher-binding", join(root, "packages/cli/script/build.ts")],
        ["pty-embedding", "opencode-pty-binary", join(root, "packages/cli/script/opencode-pty.ts")],
        ["simulation-graph", "opencode-simulation-graph", join(root, "packages/cli/script/verify-artifact.ts")],
      ].map(([role, name, entrypoint]) => ({ role, name, entrypoint, sha256: hash(readFileSync(entrypoint!)) }))
      if (JSON.stringify(build.plugins) !== JSON.stringify(expectedPlugins) || !Array.isArray(build.inputs) || !build.inputs.length) throw new Failure("artifact_unverified")
      const seen = new Set<string>()
      const inputs: Input[] = []
      for (const value of build.inputs) {
        const input = object(value, ["path", "kind", "sha256", "size", "git_blob"])
        if (typeof input.path !== "string" || !input.path || !["workspace", "dependency", "native", "virtual"].includes(String(input.kind))) throw new Failure("artifact_unverified")
        integer(input.size); sha(input.sha256)
        const key = input.path + "\0" + input.kind
        if (seen.has(key) || (inputs.length && key <= inputs[inputs.length - 1]!.path + "\0" + inputs[inputs.length - 1]!.kind)) throw new Failure("artifact_unverified")
        seen.add(key)
        if (input.kind === "virtual") {
          if (JSON.stringify(input) !== JSON.stringify({ path: "virtual:opencode-app-assets", kind: "virtual", sha256: hash("export default {}"), size: 17, git_blob: null })) throw new Failure("artifact_unverified")
        } else {
          if (!isAbsolute(input.path) || realpathSync(input.path) !== input.path || !lstatSync(input.path).isFile()) throw new Failure("artifact_unverified")
          const data = readFileSync(input.path)
          if (data.length !== input.size || hash(data) !== input.sha256) throw new Failure("artifact_unverified")
          if (input.kind === "workspace") {
            const source = pinned.get(input.path)
            if (!source || source.git_blob !== input.git_blob || source.sha256 !== input.sha256) throw new Failure("artifact_unverified")
          } else if (input.git_blob !== null || pinned.has(input.path)) throw new Failure("artifact_unverified")
        }
        inputs.push(input as Input)
      }
      sha(build.input_manifest_sha256)
      if (digest(inputs) !== build.input_manifest_sha256 || !seen.has("virtual:opencode-app-assets\0virtual")) throw new Failure("artifact_unverified")
      verifier.verifySimulationGraph(inputs.filter((item) => item.kind !== "virtual").map((item) => item.path))
      for (const path of configuration(root, output, id).entrypoints) if (!inputs.some((item) => item.path === path && item.kind === "workspace")) throw new Failure("artifact_unverified")
      const artifact = object(build.artifact, ["path", "sha256", "size", "mode"])
      sha(artifact.sha256); integer(artifact.size, true)
      if (typeof artifact.path !== "string") throw new Failure("artifact_unverified")
      if (artifact.path !== join(output, id, "opencode") || artifact.mode !== 493 || !lstatSync(artifact.path).isFile() || (lstatSync(artifact.path).mode & 0o7777) !== 493 || lstatSync(artifact.path).size !== artifact.size || hash(readFileSync(artifact.path)) !== artifact.sha256) throw new Failure("artifact_unverified")
      for (let path = artifact.path; ; path = dirname(path)) {
        if (lstatSync(path).isSymbolicLink()) throw new Failure("artifact_unverified")
        if (dirname(path) === path) break
      }
      await verifier.verifyArtifact(artifact.path)
      builds.push(build as Build)
    }
    return builds
  } catch { throw new Failure("artifact_unverified") }
}
