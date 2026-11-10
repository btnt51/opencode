import { accessSync, constants, lstatSync, readFileSync, readdirSync, realpathSync, statSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { Failure } from "./identity"
import { configuration, derive, hash, values } from "./configuration"

const limitations = ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "linux_source_local_and_dev_compiled_api_only_lifecycle_profile", "other_channels_platforms_and_legacy_protocol_replacement_unqualified", "web_ui_distribution_and_arbitrary_terminal_workloads_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"]
function required(name: string, directory: boolean) {
  const value = process.env[name]
  if (!value) throw new Failure("configuration_missing")
  if (!isAbsolute(value)) throw new Failure("configuration_invalid")
  try {
    const metadata = statSync(value)
    if (directory ? !metadata.isDirectory() : !metadata.isFile()) throw new Failure("configuration_invalid")
    accessSync(value, constants.R_OK | (directory ? constants.X_OK : 0))
  } catch { throw new Failure("configuration_invalid") }
  return value
}
export async function run() {
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--preflight", "--build", "--run"].includes(args[0]!)) {
    process.stderr.write("usage: probe-cli-lifecycle.ts --preflight|--build|--run\n")
    process.exitCode = 2
    return
  }
  const mode = args[0]!.slice(2)
  const report: {
    schema_version: number; task: string; mode: string; status: string; failure_code: string | null;
    identity: unknown; isolation: unknown; artifact_manifest: unknown; builds: unknown[]; cases: unknown[];
    cleanup: { processes: unknown[]; owned_paths: unknown[]; retained_artifacts: unknown[]; complete: boolean }; limitations: string[];
  } = { schema_version: 1, task: "M0-R1-CLI-LIFECYCLE", mode, status: "blocked", failure_code: null,
    identity: null, isolation: null, artifact_manifest: null, builds: [], cases: [],
    cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: true }, limitations }
  try {
    const baseline = required("OPENCODE_M0L_BASELINE_ROOT", true)
    const identityPath = required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST", false)
    const output = mode === "run" ? null : required("OPENCODE_M0R1_LIFECYCLE_BUILD_OUTPUT_ROOT", true)
    const artifactPath = mode === "run" ? required("OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST", false) : null
    if (output) {
      try {
        for (let path = resolve(output); ; path = dirname(path)) {
          if (lstatSync(path).isSymbolicLink()) throw new Failure("configuration_invalid")
          if (dirname(path) === path) break
        }
        const metadata = statSync(output)
        if (metadata.uid !== process.getuid!() || (metadata.mode & 0o777) !== 0o700 || readdirSync(output).length || realpathSync(output) === realpathSync(baseline) || realpathSync(output).startsWith(realpathSync(baseline) + "/")) throw new Failure("configuration_invalid")
      } catch { throw new Failure("configuration_invalid") }
    }
    const artifactSHA = mode === "run" ? process.env.OPENCODE_M0R1_LIFECYCLE_ARTIFACT_MANIFEST_SHA256 : null
    if (mode === "run" && !artifactSHA) throw new Failure("configuration_missing")
    if (artifactSHA && !/^[0-9a-f]{64}$/.test(artifactSHA)) throw new Failure("configuration_invalid")
    const artifactBytes = artifactPath ? readFileSync(artifactPath) : null
    // Run derives normalized build configuration against the frozen artifact output root.
    const buildRoot = output ?? dirname(artifactPath!)
    const derived = (() => {
      try { return derive(baseline, buildRoot) } catch (error) { throw error instanceof Failure ? error : new Failure("identity_unverified") }
    })()
    const identityBytes = readFileSync(identityPath)
    try {
      if (JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Failure("identity_unverified")
    } catch { throw new Failure("identity_unverified") }
    const profiles = [
      { id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") },
      ...(["a", "b"] as const).map((id) => ({ id, execution: "compiled", cli_name: "opencode", version: id === "a" ? "9.8.7" : "9.8.8", channel: "dev", artifact: "cli", conditions: "bun-default", preload: [], defines: values(id === "a" ? "9.8.7" : "9.8.8"), executable: join(buildRoot, id, "opencode"), executable_sha256: null as string | null, entrypoint: null })),
    ]
    report.identity = { baseline_commit: derived.source.baseline_commit, baseline_root: baseline, tree: derived.source.tree,
      source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun,
      resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs,
      identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles, verified: true }
    if (artifactBytes) {
      if (hash(artifactBytes) !== artifactSHA) throw new Failure("artifact_unverified")
      try {
        const manifest = JSON.parse(artifactBytes.toString())
        if (manifest.schema_version !== 1 || manifest.task !== report.task || manifest.baseline_commit !== derived.source.baseline_commit || manifest.identity_manifest_sha256 !== hash(identityBytes) || manifest.build_configuration_sha256 !== derived.build_configuration_sha256 || manifest.builds.length !== 2) throw new Failure("artifact_unverified")
        for (const [index, id] of ["a", "b"].entries()) {
          const build = manifest.builds[index]
          if (build.id !== `BUILD:${id}` || build.profile_id !== id || build.status !== "complete" || build.artifact.path !== profiles[index + 1]!.executable || !statSync(build.artifact.path).isFile() || (statSync(build.artifact.path).mode & 0o777) !== 0o755 || hash(readFileSync(build.artifact.path)) !== build.artifact.sha256) throw new Failure("artifact_unverified")
          profiles[index + 1]!.executable_sha256 = build.artifact.sha256
        }
        report.artifact_manifest = { path: artifactPath, sha256: artifactSHA }
        report.builds = manifest.builds
      } catch { throw new Failure("artifact_unverified") }
    }
    const home = process.env.HOME
    if (!home || !isAbsolute(home) || home === "/") throw new Failure("isolation_unavailable")
    const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./supervisor.py", import.meta.url))], {
      env: { HOME: home, PATH: "/usr/bin:/bin", LANG: "C.UTF-8", LC_ALL: "C.UTF-8" },
      stdin: new Blob([JSON.stringify({ report, records: derived.records, output, configurations: { a: configuration(baseline, buildRoot, "a"), b: configuration(baseline, buildRoot, "b") }, worker: fileURLToPath(new URL("./build-worker.ts", import.meta.url)) })]), stdout: "pipe", stderr: "pipe",
    })
    const [stdout, stderr, code] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
    if (stderr || ![0, 1].includes(code)) throw new Failure("internal_error")
    const result = JSON.parse(stdout)
    process.stdout.write(JSON.stringify(result, null, 2) + "\n")
    process.exitCode = code
    return
  } catch (error) { report.failure_code = error instanceof Failure ? error.code : "internal_error" }
  process.stdout.write(JSON.stringify(report, null, 2) + "\n")
  process.exitCode = 1
}
