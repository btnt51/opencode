import { existsSync, lstatSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { derive, hash } from "../cli-lifecycle/configuration"
import { Failure } from "../cli-lifecycle/identity"
import { regular } from "../cli-plugin/fixtures"

const pin = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const ids = ["P01", "P02", "P03", "P04", "P05", "P06-malformed-jsonc", "P06-missing-file", "P07"]

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Failure("configuration_missing")
  return value
}

function fresh(name: string) {
  const value = required(name)
  if (!isAbsolute(value) || resolve(value) !== value || existsSync(value) || lstatSync(regular(dirname(value), true)).uid !== process.getuid!()) throw new Failure("configuration_invalid")
  return value
}

export async function run() {
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--prepare", "--preflight", "--discover"].includes(args[0]!)) {
    process.stderr.write("usage: probe-cli-debug.ts --prepare|--preflight|--discover\n")
    process.exitCode = 2
    return
  }
  const report = { schema_version: 1, task: "M0-R1-CLI-DEBUG-DISCOVERY", contract_version: "0.2", mode: args[0]!.slice(2), status: "blocked", failure_code: null as string | null, identity: null as unknown, isolation: null as unknown, fixture_manifest: null as unknown, cases: [], cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: true } }
  try {
    const baseline = regular(required("OPENCODE_M0L_BASELINE_ROOT"), true)
    const identityPath = regular(required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST"))
    const payloadPath = regular(required("OPENCODE_M0R1_DEBUG_REDACTION_INPUT"))
    const payloadSHA = required("OPENCODE_M0R1_DEBUG_REDACTION_SHA256")
    if (!/^[a-f0-9]{64}$/.test(payloadSHA) || hash(readFileSync(payloadPath)) !== payloadSHA) throw new Failure("fixture_unverified")
    const derived = derive(baseline, join(baseline, "..", ".opencode-lifecycle-output"))
    const identityBytes = readFileSync(identityPath)
    if (derived.source.baseline_commit !== pin || JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Failure("identity_unverified")
    report.identity = { baseline_commit: pin, baseline_root: baseline, tree: derived.source.tree, source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun, resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs, identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles: [{ id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") }], verified: true }
    if (report.mode === "prepare") {
      const output = fresh("OPENCODE_M0R1_DEBUG_PREPARE_OUTPUT")
      const home = required("HOME")
      if (!isAbsolute(home) || home === "/") throw new Failure("isolation_unavailable")
      const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./prepare.py", import.meta.url)), output, payloadPath, payloadSHA], { env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" }, stdin: new Blob([JSON.stringify({ identity: report.identity, home })]), stdout: "pipe", stderr: "pipe" })
      const [stdout, stderr, code] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
      if (code !== 0 || stderr) throw new Failure("preparation_failed")
      process.stdout.write(stdout)
      return
    }
    const fixturePath = regular(required("OPENCODE_M0R1_DEBUG_FIXTURE_MANIFEST"))
    const fixtureSHA = required("OPENCODE_M0R1_DEBUG_FIXTURE_MANIFEST_SHA256")
    const bytes = readFileSync(fixturePath)
    if (!/^[a-f0-9]{64}$/.test(fixtureSHA) || hash(bytes) !== fixtureSHA) throw new Failure("fixture_unverified")
    const manifest = JSON.parse(bytes.toString())
    if (manifest.schema_version !== 1 || manifest.task !== report.task || manifest.contract_version !== "0.2" || manifest.baseline_commit !== pin || JSON.stringify(manifest.fixtures?.map((item: { case_id: string }) => item.case_id)) !== JSON.stringify(ids) || manifest.redaction_input.path !== payloadPath || manifest.redaction_input.sha256 !== payloadSHA) throw new Failure("fixture_unverified")
    if (manifest.home !== process.env.HOME || JSON.stringify(manifest.identity) !== JSON.stringify(report.identity)) throw new Failure("identity_unverified")
    for (const fixture of manifest.fixtures) {
      for (const file of fixture.files) {
        regular(file.source_path)
        if (!file.sandbox_path.startsWith("/sandbox/") || resolve(file.sandbox_path) !== file.sandbox_path || file.source_path !== join(dirname(fixturePath), fixture.case_id, file.sandbox_path.slice(9)) || lstatSync(file.source_path).uid !== process.getuid!() || (lstatSync(file.source_path).mode & 0o7777) !== file.mode || hash(readFileSync(file.source_path)) !== file.sha256) throw new Failure("fixture_unverified")
      }
    }
    const redaction = manifest.fixtures.find((fixture: { case_id: string }) => fixture.case_id === "P04").files.find((file: { sandbox_path: string }) => file.sandbox_path === "/sandbox/config/opencode.json")
    if (redaction.sha256 !== payloadSHA) throw new Failure("fixture_unverified")
    report.fixture_manifest = { path: fixturePath, sha256: fixtureSHA }
    const audit = fresh("OPENCODE_M0R1_DEBUG_AUDIT_OUTPUT")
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
