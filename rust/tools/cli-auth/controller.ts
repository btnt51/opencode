import { existsSync, lstatSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { derive, hash } from "../cli-lifecycle/configuration"
import { Failure } from "../cli-lifecycle/identity"
import { regular } from "../cli-plugin/fixtures"

const pin = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const cases = [["A", 8], ["S", 16], ["N", 8], ["K", 6], ["F", 20], ["O", 10], ["C", 7], ["I", 7], ["E", 4], ["D", 2]].flatMap(([prefix, count]) => Array.from({ length: Number(count) }, (_, index) => `${prefix}${String(index + 1).padStart(2, "0")}`))

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Failure("configuration_missing")
  return value
}

export async function run() {
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--preflight", "--run"].includes(args[0]!)) {
    process.stderr.write("usage: probe-cli-auth.ts --preflight|--run\n")
    process.exitCode = 2
    return
  }
  const report = { schema_version: 1, task: "M0-R1-CLI-AUTH", contract_version: "1.5", mode: args[0]!.slice(2), status: "blocked", failure_code: null as string | null, identity: null as unknown, isolation: null as unknown, fixture_manifest: null as unknown, cases: [], cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: true } }
  try {
    const baseline = regular(required("OPENCODE_M0L_BASELINE_ROOT"), true)
    const identityPath = regular(required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST"))
    const fixturePath = regular(required("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST"))
    const fixtureSHA = required("OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256")
    const bytes = readFileSync(fixturePath)
    if (!/^[a-f0-9]{64}$/.test(fixtureSHA) || hash(bytes) !== fixtureSHA) throw new Failure("fixture_unverified")
    const manifest = JSON.parse(bytes.toString())
    if (manifest.schema_version !== 1 || manifest.task !== report.task || manifest.contract_version !== "1.5" || manifest.baseline_commit !== pin || JSON.stringify(manifest.fixtures?.map((item: { case_id: string }) => item.case_id)) !== JSON.stringify(cases)) throw new Failure("fixture_unverified")
    const sources = new Set<string>()
    for (const fixture of manifest.fixtures) {
      if (fixture.provenance !== "owned_synthetic" || !Array.isArray(fixture.steps) || !fixture.steps.length || !fixture.environment_overlay || !Array.isArray(fixture.initial_accounts) || fixture.initial_accounts.length || !Array.isArray(fixture.aliases) || !Array.isArray(fixture.observation_paths)) throw new Failure("fixture_unverified")
      const targets = new Set<string>()
      for (const file of fixture.files) {
        regular(file.source_path)
        if (!file.sandbox_path.startsWith("/sandbox/") || resolve(file.sandbox_path) !== file.sandbox_path || targets.has(file.sandbox_path) || sources.has(file.source_path) || file.source_path !== join(dirname(fixturePath), fixture.case_id, file.sandbox_path.slice(9)) || lstatSync(file.source_path).uid !== process.getuid!() || (lstatSync(file.source_path).mode & 0o7777) !== file.mode || hash(readFileSync(file.source_path)) !== file.sha256) throw new Failure("fixture_unverified")
        targets.add(file.sandbox_path)
        sources.add(file.source_path)
      }
      if (Object.keys(fixture.environment_overlay).some((name) => !["BROWSER", "XDG_CURRENT_DESKTOP", "OWNED_AUTH_TOKEN"].includes(name))) throw new Failure("fixture_unverified")
      for (const [index, step] of fixture.steps.entries()) {
        if (step.id !== `${fixture.case_id}-${String(index + 1).padStart(3, "0")}` || !["server_launch", "http", "cli"].includes(step.kind)) throw new Failure("fixture_unverified")
        if (step.kind === "cli" && (!Array.isArray(step.argv) || step.argv[0] !== "auth" || !["pipe", "pty"].includes(step.stream_mode))) throw new Failure("fixture_unverified")
      }
    }
    const derived = derive(baseline, join(baseline, "..", ".opencode-lifecycle-output"))
    const identityBytes = readFileSync(identityPath)
    if (derived.source.baseline_commit !== pin || JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Failure("identity_unverified")
    report.identity = { baseline_commit: derived.source.baseline_commit, baseline_root: baseline, tree: derived.source.tree, source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun, resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs, identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles: [{ id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") }], verified: true }
    report.fixture_manifest = { path: fixturePath, sha256: fixtureSHA }
    const audit = process.env.OPENCODE_M0R1_AUTH_AUDIT_OUTPUT ?? null
    if (audit !== null && (!isAbsolute(audit) || resolve(audit) !== audit || existsSync(audit) || lstatSync(regular(dirname(audit), true)).uid !== process.getuid!())) throw new Failure("configuration_invalid")
    const home = process.env.HOME
    if (!home || !isAbsolute(home) || home === "/") throw new Failure("isolation_unavailable")
    const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./supervisor.py", import.meta.url))], { env: { HOME: home, PATH: "/usr/bin:/bin", LANG: "C.UTF-8", LC_ALL: "C.UTF-8" }, stdin: new Blob([JSON.stringify({ report, records: derived.records, output: null, fixtures: manifest, audit_output: audit })]), stdout: "pipe", stderr: "pipe" })
    const [stdout, stderr, code] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
    if (stderr || ![0, 1].includes(code)) throw new Failure("internal_error")
    process.stdout.write(JSON.stringify(JSON.parse(stdout), null, 2) + "\n")
    process.exitCode = code
    return
  } catch (error) { report.failure_code = error instanceof Failure ? error.code : "internal_error" }
  process.stdout.write(JSON.stringify(report, null, 2) + "\n")
  process.exitCode = 1
}
