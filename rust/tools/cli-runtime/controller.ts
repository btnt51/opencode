import { readFileSync, statSync } from "node:fs"
import { isAbsolute } from "node:path"
import { fileURLToPath } from "node:url"
import { Failure, identity, verifiedSources } from "./identity"

export const limitations = ["phase1_raw_capture_only", "all_cli_outcomes_unproven_until_phase2_adjudication", "thirdparty_transitive_file_content_not_fully_qualified", "no_handler_or_runtime_parity_claim", "m0l_qualification_remains_open", "full_m0_remains_open"]

export async function run(policy: "runtime" | "coverage" | "state" | "service" = "runtime") {
  const args = process.argv.slice(2)
  if (args.length !== 1 || !["--preflight", "--run"].includes(args[0]!)) {
    process.stderr.write(`usage: probe-cli-${policy}.ts --preflight|--run\n`)
    process.exitCode = 2
    return
  }
  const report = {
    schema_version: 1, task: policy === "service" ? "M0-R1-CLI-SERVICE" : policy === "state" ? "M0-R1-CLI-STATE" : policy === "coverage" ? "M0-R1-CLI" : "M0L", mode: args[0]!.slice(2), status: "blocked", failure_code: null as string | null,
    identity: null as ReturnType<typeof identity> | null, isolation: null, cases: [],
    cleanup: { processes: [], owned_paths: [], complete: true }, limitations: policy === "service" ? ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "selected_channel_migration_and_nonspawning_service_profile_only", "healthy_discovery_and_service_lifecycle_unqualified", "rust_cli_parity_unqualified", "full_m0_remains_open"] : policy === "state" ? ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "selected_local_configuration_and_paths_profile_only", "rust_cli_parity_unqualified", "full_m0_remains_open"] : policy === "coverage" ? ["raw_capture_only", "semantic_adjudication_required", "thirdparty_transitive_file_content_not_fully_qualified", "handler_config_environment_and_positive_boundaries_open", "rust_cli_parity_unqualified", "full_m0_remains_open"] : limitations,
  }
  try {
    const root = process.env.OPENCODE_M0L_BASELINE_ROOT
    if (!root) throw new Failure("configuration_missing")
    if (!isAbsolute(root)) throw new Failure("configuration_invalid")
    try {
      if (!statSync(root).isDirectory()) throw new Failure("configuration_invalid")
    } catch { throw new Failure("configuration_invalid") }
    if (policy !== "runtime") {
      try {
        const declaration = readFileSync(fileURLToPath(new URL("../../baseline.cli.json", import.meta.url)))
        if (new Bun.CryptoHasher("sha256").update(declaration).digest("hex") !== "6f1e5b20ed261b5af5585c876cd4711507300ff04d7700726c47b98530464415") throw new Failure("identity_unverified")
      } catch { throw new Failure("identity_unverified") }
    }
    try { report.identity = identity(root, policy === "service" ? "service" : policy === "state") } catch (error) {
      throw error instanceof Failure ? error : new Failure("identity_unverified")
    }
    if (policy === "service") {
      try {
        const manifest = JSON.parse(readFileSync(process.env.OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST!, "utf8"))
        const selected = report.identity!
        const normalized = selected.resolved_dependencies.map((record) => Object.fromEntries(Object.entries(record).map(([key, value]) => [key, typeof value === "string" ? value.replaceAll(selected.baseline_root, "B") : value])))
        const expected = { schema_version: 1, task: "M0-R1-CLI-SERVICE", baseline_commit: selected.baseline_commit, tree: selected.tree, source_manifest: selected.source_manifest, lockfile_sha256: selected.lockfile_sha256, bun: selected.bun, dependency_count: selected.resolved_dependencies.length, normalized_dependency_sha256: new Bun.CryptoHasher("sha256").update(JSON.stringify(normalized) + "\n").digest("hex") }
        if (JSON.stringify(manifest) !== JSON.stringify(expected)) throw new Failure("identity_unverified")
      } catch { throw new Failure("identity_unverified") }
    }
    const home = process.env.HOME
    if (!home || !isAbsolute(home) || home === "/" || ["/usr", "/bin", "/lib", "/etc", "/proc", "/dev", "/tmp", "/run", "/sandbox"].some((path) => home === path || home.startsWith(path + "/"))) throw new Failure("isolation_unavailable")
    const child = Bun.spawn(["/usr/bin/python3", "-I", "-B", fileURLToPath(new URL("./supervisor.py", import.meta.url))], {
      env: { HOME: home, PATH: "/usr/bin:/bin", LANG: "C.UTF-8", LC_ALL: "C.UTF-8" },
      stdin: new Blob([JSON.stringify({ ...report, projection_entries: verifiedSources.get(report.identity) })]), stdout: "pipe", stderr: "pipe",
    })
    const [stdout, stderr, code] = await Promise.all([new Response(child.stdout).text(), new Response(child.stderr).text(), child.exited])
    if (stderr || ![0, 1].includes(code)) throw new Failure("internal_error")
    const result: unknown = JSON.parse(stdout)
    if (!result || typeof result !== "object" || !("schema_version" in result) || result.schema_version !== 1 || !("status" in result)) throw new Failure("internal_error")
    process.stdout.write(JSON.stringify(result, null, 2) + "\n")
    process.exitCode = code
    return
  } catch (error) {
    report.failure_code = error instanceof Failure ? error.code : "internal_error"
  }
  process.stdout.write(JSON.stringify(report, null, 2) + "\n")
  process.exitCode = 1
}
