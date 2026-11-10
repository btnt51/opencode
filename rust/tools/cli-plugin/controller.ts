import { existsSync, lstatSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { derive, hash } from "../cli-lifecycle/configuration"
import { Failure } from "../cli-lifecycle/identity"
import { fixtures, regular } from "./fixtures"
import { task } from "./schema"

const limitations = ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "linux_source_local_owned_fixture_profile_only", "seeded_registry_hit_is_not_registry_installation", "remote_registry_and_remote_git_resolution_unqualified", "legacy_plugin_api_effect_lifecycle_and_tui_rendering_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"]

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Failure("configuration_missing")
  return value
}

export async function run() {
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--preflight", "--run"].includes(args[0]!)) {
    process.stderr.write("usage: probe-cli-plugin.ts --preflight|--run\n")
    process.exitCode = 2
    return
  }
  const mode = args[0]!.slice(2)
  const report: {
    schema_version: number; task: string; mode: string; status: string; failure_code: string | null;
    identity: unknown; isolation: unknown; fixture_manifest: unknown; cases: unknown[];
    cleanup: { processes: unknown[]; owned_paths: unknown[]; retained_artifacts: unknown[]; complete: boolean }; limitations: string[];
  } = { schema_version: 1, task, mode, status: "blocked", failure_code: null, identity: null, isolation: null,
    fixture_manifest: null, cases: [], cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: true }, limitations }
  try {
    const baseline = regular(required("OPENCODE_M0L_BASELINE_ROOT"), true)
    const identityPath = regular(required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST"))
    const fixturePath = regular(required("OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST"))
    const fixtureSHA = required("OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256")
    if (!/^[a-f0-9]{64}$/.test(fixtureSHA)) throw new Failure("configuration_invalid")
    const derived = (() => {
      try { return derive(baseline, join(baseline, "..", ".opencode-lifecycle-output")) }
      catch (error) { throw error instanceof Failure ? error : new Failure("identity_unverified") }
    })()
    const identityBytes = readFileSync(identityPath)
    try {
      if (JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Error("identity")
    } catch { throw new Failure("identity_unverified") }
    const profiles = [{ id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") }]
    report.identity = { baseline_commit: derived.source.baseline_commit, baseline_root: baseline, tree: derived.source.tree,
      source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun,
      resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs,
      identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles, verified: true }
    const manifest = fixtures(fixturePath, fixtureSHA)
    report.fixture_manifest = { path: fixturePath, sha256: fixtureSHA }
    const audit = process.env.OPENCODE_M0R1_PLUGIN_AUDIT_OUTPUT ?? null
    if (audit !== null && (!isAbsolute(audit) || resolve(audit) !== audit || existsSync(audit) || lstatSync(regular(dirname(audit), true)).uid !== process.getuid!())) throw new Failure("configuration_invalid")
    const home = process.env.HOME
    if (!home || !isAbsolute(home) || home === "/") throw new Failure("isolation_unavailable")
    const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./supervisor.py", import.meta.url))], {
      env: { HOME: home, PATH: "/usr/bin:/bin", LANG: "C.UTF-8", LC_ALL: "C.UTF-8" },
      stdin: new Blob([JSON.stringify({ report, records: derived.records, output: null, fixtures: manifest, audit_output: audit })]), stdout: "pipe", stderr: "pipe",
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
