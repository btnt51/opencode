import { existsSync, lstatSync, readFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { derive, hash } from "../cli-lifecycle/configuration"
import { Failure } from "../cli-lifecycle/identity"
import { regular } from "../cli-plugin/fixtures"

const pin = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
const ids = ["P01", "P02", "P03", "P04", "P05", "P06-malformed-jsonc", "P06-missing-file", "P07"]
const extensionIds = ["E01", "E02-new", "E02-legacy", "E02-precedence", "E03", "E04", "E05"]
const boundaryIds = ["V01", "V02", "V03"]
const priorManifestSHA = "80117f166f4750f874710243154c4aa635a4a4d953463e4e84587f9839cf911d"
const priorDiscovery = { contract_version: "0.2", sha256: "707b8ecdfdf074eb0581fb51b73364877494b1cee0e18f944c1b2060543abcd0", purpose: "metadata_only" }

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
  if (process.env.OPENCODE_M0R1_DEBUG_DISCOVERY_PROFILE === "startup") {
    const { startup } = await import("./startup")
    await startup()
    return
  }
  if (process.env.OPENCODE_M0R1_DEBUG_DISCOVERY_PROFILE === "reference") {
    const { reference } = await import("./reference")
    await reference()
    return
  }
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--prepare", "--preflight", "--discover"].includes(args[0]!)) {
    process.stderr.write("usage: probe-cli-debug.ts --prepare|--preflight|--discover\n")
    process.exitCode = 2
    return
  }
  const profile = process.env.OPENCODE_M0R1_DEBUG_DISCOVERY_PROFILE ?? "pilot"
  const extension = profile === "extension"
  const boundary = profile === "boundary"
  const copied = extension || boundary
  const priorReference = boundary ? { contract_version: "0.3", sha256: "22b3dce1b35ee216853c288b48209948465bc7cfc187608fc7a6e678a4727d74", purpose: "metadata_only" } : priorDiscovery
  const report = { schema_version: 1, task: "M0-R1-CLI-DEBUG-DISCOVERY", contract_version: boundary ? "0.4" : extension ? "0.3" : "0.2", ...(copied ? { discovery_profile: profile, prior_discovery: priorReference } : {}), mode: args[0]!.slice(2), status: "blocked", failure_code: null as string | null, identity: null as unknown, isolation: null as unknown, fixture_manifest: null as unknown, cases: [], cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: true } }
  try {
    if (!["pilot", "extension", "boundary"].includes(profile)) throw new Failure("configuration_invalid")
    const baseline = regular(required("OPENCODE_M0L_BASELINE_ROOT"), true)
    const identityPath = regular(required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST"))
    const payloadPath = regular(required(copied ? "OPENCODE_M0R1_DEBUG_PRIOR_FIXTURE_MANIFEST" : "OPENCODE_M0R1_DEBUG_REDACTION_INPUT"))
    const payloadSHA = required(copied ? "OPENCODE_M0R1_DEBUG_PRIOR_FIXTURE_MANIFEST_SHA256" : "OPENCODE_M0R1_DEBUG_REDACTION_SHA256")
    if (!/^[a-f0-9]{64}$/.test(payloadSHA) || hash(readFileSync(payloadPath)) !== payloadSHA) throw new Failure("fixture_unverified")
    if (extension && payloadSHA !== priorManifestSHA) throw new Failure("fixture_unverified")
    if (boundary && payloadSHA !== "5aaeaaeb0f5e148c2647c5b180d4f4b8d298e14fb883fea3079b28fb20a3bcd3") throw new Failure("fixture_unverified")
    const derived = derive(baseline, join(baseline, "..", ".opencode-lifecycle-output"))
    const identityBytes = readFileSync(identityPath)
    if (derived.source.baseline_commit !== pin || JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Failure("identity_unverified")
    report.identity = { baseline_commit: pin, baseline_root: baseline, tree: derived.source.tree, source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun, resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs, identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles: [{ id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") }], verified: true }
    if (report.mode === "prepare") {
      const output = fresh("OPENCODE_M0R1_DEBUG_PREPARE_OUTPUT")
      const home = required("HOME")
      if (!isAbsolute(home) || home === "/") throw new Failure("isolation_unavailable")
      const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./prepare.py", import.meta.url)), output, payloadPath, payloadSHA], { env: { PATH: "/usr/bin:/bin", LANG: "C.UTF-8" }, stdin: new Blob([JSON.stringify({ identity: report.identity, home, profile, prior_discovery: priorReference })]), stdout: "pipe", stderr: "pipe" })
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
    const input = copied ? manifest.prior_input_manifest : manifest.redaction_input
    if (manifest.schema_version !== 1 || manifest.task !== report.task || manifest.contract_version !== report.contract_version || manifest.baseline_commit !== pin || JSON.stringify(manifest.fixtures?.map((item: { case_id: string }) => item.case_id)) !== JSON.stringify(boundary ? boundaryIds : extension ? extensionIds : ids) || input.path !== payloadPath || input.sha256 !== payloadSHA) throw new Failure("fixture_unverified")
    if (copied && (manifest.discovery_profile !== profile || JSON.stringify(manifest.prior_discovery) !== JSON.stringify(priorReference))) throw new Failure("fixture_unverified")
    if (manifest.home !== process.env.HOME || JSON.stringify(manifest.identity) !== JSON.stringify(report.identity)) throw new Failure("identity_unverified")
    const priorFixtures = copied ? JSON.parse(readFileSync(payloadPath).toString()).fixtures : null
    for (const fixture of manifest.fixtures) {
      const prior = copied ? priorFixtures.find((item: { case_id: string }) => item.case_id === (boundary ? { V01: "E01", V02: "E04", V03: "E05" }[fixture.case_id as "V01" | "V02" | "V03"] : "P03")) : null
      for (const file of fixture.files) {
        regular(file.source_path)
        if (!file.sandbox_path.startsWith("/sandbox/") || resolve(file.sandbox_path) !== file.sandbox_path || file.source_path !== join(dirname(fixturePath), fixture.case_id, file.sandbox_path.slice(9)) || lstatSync(file.source_path).uid !== process.getuid!() || (lstatSync(file.source_path).mode & 0o7777) !== file.mode || hash(readFileSync(file.source_path)) !== file.sha256) throw new Failure("fixture_unverified")
        if (boundary || (extension && fixture.case_id.startsWith("E02-"))) {
          const source = prior.files.find((item: { sandbox_path: string }) => item.sandbox_path === file.sandbox_path)
          if (!source || file.sha256 !== source.sha256 || file.mode !== source.mode || file.source_reference?.source_path !== source.source_path || file.source_reference.sha256 !== source.sha256 || file.source_reference.mode !== source.mode || file.source_reference.manifest_path !== payloadPath || file.source_reference.manifest_sha256 !== payloadSHA) throw new Failure("fixture_unverified")
          regular(source.source_path)
          if (source.source_path !== join(dirname(payloadPath), prior.case_id, source.sandbox_path.slice(9)) || (lstatSync(source.source_path).mode & 0o7777) !== source.mode || hash(readFileSync(source.source_path)) !== source.sha256) throw new Failure("fixture_unverified")
        }
      }
      if ((boundary || (extension && fixture.case_id.startsWith("E02-"))) && (fixture.files.length !== prior.files.length || JSON.stringify(fixture.prior_environment_reference?.environment_overlay) !== JSON.stringify(prior.environment_overlay) || JSON.stringify(fixture.prior_environment_reference?.server_launch_environment) !== JSON.stringify(prior.server_launch_environment))) throw new Failure("fixture_unverified")
      if (boundary) {
        const overlay = fixture.case_id === "V01" ? { ...prior.environment_overlay, OPENCODE_CONFIG: "/sandbox/cwd/relative/explicit.json" } : prior.environment_overlay
        const launch = fixture.case_id === "V01" ? { ...prior.server_launch_environment, OPENCODE_CONFIG: "/sandbox/cwd/relative/explicit.json" } : prior.server_launch_environment
        if (JSON.stringify(fixture.environment_overlay) !== JSON.stringify(overlay) || JSON.stringify(fixture.server_launch_environment) !== JSON.stringify(launch)) throw new Failure("fixture_unverified")
      }
    }
    if (!copied) {
      const redaction = manifest.fixtures.find((fixture: { case_id: string }) => fixture.case_id === "P04").files.find((file: { sandbox_path: string }) => file.sandbox_path === "/sandbox/config/opencode.json")
      if (redaction.sha256 !== payloadSHA) throw new Failure("fixture_unverified")
    }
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
