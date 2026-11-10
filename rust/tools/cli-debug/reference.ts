import { existsSync, lstatSync, readFileSync, writeFileSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { derive, hash } from "../cli-lifecycle/configuration"
import { regular } from "../cli-plugin/fixtures"

const pin = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"

function required(name: string) {
  const value = process.env[name]
  if (!value) throw new Error("configuration_missing")
  return value
}

function fresh(name: string) {
  const value = required(name)
  if (!isAbsolute(value) || resolve(value) !== value || existsSync(value) || lstatSync(regular(dirname(value), true)).uid !== process.getuid!()) throw new Error("configuration_invalid")
  return value
}

function frozen(name: string, digest?: string) {
  const path = regular(required(name))
  const sha256 = required(name + "_SHA256")
  const bytes = readFileSync(path)
  if (!/^[a-f0-9]{64}$/.test(sha256) || hash(bytes) !== sha256 || (digest && sha256 !== digest)) throw new Error("fixture_unverified")
  return { path, sha256, data: JSON.parse(bytes.toString()) }
}

export async function reference() {
  const mode = process.argv.slice(2)
  const report = { schema_version: "1.1", contract_version: "1.1", task: "M0-R1-CLI-DEBUG-REFERENCE", profile: "reference", mode: mode[0]?.slice(2), status: "incomplete", failure_code: null as string | null, reference_only: true, native_parity: false, external_audit_pending: true, final_accepted: false, infrastructure_complete: false, functional_pass: null, identity: null as unknown, inputs: null as unknown, raw_capture: null as unknown, groups: [], assertions: [], cleanup: { processes: [], owned_paths: [], retained_artifacts: [], complete: false }, preservation: null as unknown }
  try {
    if (mode.length !== 1 || !["--prepare", "--preflight", "--qualify"].includes(mode[0]!)) throw new Error("configuration_invalid")
    const inputs = frozen("OPENCODE_M0R1_DEBUG_REFERENCE_INPUTS", "968f014f47fe544888777d2ab25ed6014a179a8978dcdf0cfcda96b7d467b1a3")
    const expected = frozen("OPENCODE_M0R1_DEBUG_REFERENCE_EXPECTED", "c1c3172fe1b20a2b5817a40bea6c4d900451499b601f59650a032f02a8f26594")
    report.inputs = { input_manifest_path: inputs.path, input_manifest_sha256: inputs.sha256, expected_fixture_path: expected.path, expected_fixture_sha256: expected.sha256, prepared_manifest_path: null, prepared_manifest_sha256: null }
    const baseline = regular(required("OPENCODE_M0L_BASELINE_ROOT"), true)
    const identityPath = regular(required("OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST"))
    const derived = derive(baseline, join(baseline, "..", ".opencode-lifecycle-output"))
    const identityBytes = readFileSync(identityPath)
    if (derived.source.baseline_commit !== pin || JSON.stringify(JSON.parse(identityBytes.toString())) !== JSON.stringify(derived.frozen)) throw new Error("identity_unverified")
    report.identity = { baseline_commit: pin, baseline_root: baseline, tree: derived.source.tree, source_manifest: derived.source.source_manifest, lockfile_sha256: derived.source.lockfile_sha256, bun: derived.source.bun, resolved_dependencies: derived.source.resolved_dependencies, native_inputs: derived.native_inputs, identity_manifest: { path: identityPath, sha256: hash(identityBytes) }, build_configuration_sha256: derived.build_configuration_sha256, profiles: [{ id: "s", execution: "source", cli_name: "opencode", version: "local", channel: "local", artifact: "cli", conditions: "bun-default", preload: ["@opentui/solid/preload"], defines: [], executable: derived.source.bun.path, executable_sha256: derived.source.bun.sha256, entrypoint: join(baseline, "packages/cli/src/index.ts") }], verified: true }
    if (!expected.data.identity || Object.entries(expected.data.identity).some(([key, value]) => JSON.stringify((report.identity as Record<string, unknown>)[key]) !== JSON.stringify(value))) throw new Error("identity_unverified")
    const home = required("HOME")
    if (!isAbsolute(home) || home === "/") throw new Error("isolation_unavailable")
    const preparation = report.mode === "prepare"
    const fixture = preparation ? null : frozen("OPENCODE_M0R1_DEBUG_FIXTURE_MANIFEST")
    const request = { report, records: derived.records, home, inputs, expected, preparation_output: preparation ? fresh("OPENCODE_M0R1_DEBUG_PREPARE_OUTPUT") : null, fixture, audit_output: preparation ? null : fresh("OPENCODE_M0R1_DEBUG_AUDIT_OUTPUT") }
    const raw = fresh("OPENCODE_M0R1_DEBUG_RAW_OUTPUT")
    const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./reference.py", import.meta.url))], { env: { HOME: home, PATH: "/usr/bin:/bin", LANG: "C.UTF-8", LC_ALL: "C.UTF-8" }, stdin: new Blob([JSON.stringify(request)]), stdout: "pipe", stderr: "pipe" })
    const [stdout, stderr, code] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
    if (stderr || ![0, 1].includes(code)) throw new Error("internal_error")
    const result = JSON.parse(stdout)
    writeFileSync(raw, JSON.stringify(result.raw, null, 2) + "\n", { flag: "wx", mode: 0o600 })
    result.public.raw_capture = { path: raw, sha256: hash(readFileSync(raw)) }
    result.public.cleanup.retained_artifacts.push({ path: raw, sha256: result.public.raw_capture.sha256, reason: "ROOT-only raw capture" })
    process.stdout.write(JSON.stringify(result.public, null, 2) + "\n")
    process.exitCode = code
    return
  } catch (error) {
    report.failure_code = error instanceof Error ? error.message : "internal_error"
  }
  process.stdout.write(JSON.stringify(report, null, 2) + "\n")
  process.exitCode = 1
}
