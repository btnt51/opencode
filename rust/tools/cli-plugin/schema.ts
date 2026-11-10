export const PIN = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
export const task = "M0-R1-CLI-PLUGIN"
export const hash = (data: string | Uint8Array) => new Bun.CryptoHasher("sha256").update(data).digest("hex")
export const json = (value: unknown) => JSON.stringify(value, null, 2) + "\n"
export type FileInput = { source_path: string; sandbox_path: string; mode: number; sha256: string; origin: "owned_synthetic" | "baseline_copy" }
export type Repository = { key: string; source_path: string; sandbox_path: string; revision_a: string; revision_b: string; initial_moving: string; files_a: { path: string; sha256: string }[]; files_b: { path: string; sha256: string }[] }
export type Package = { key: string; name: string; id: string | null; runtime: string; target: string; preparation: "cold" | "seeded_installed"; repository_key: string | null; version: string | null; revision: string | null; options: Record<string, string>; server_path: string | null; tui_directory: string | null }
export type Step = { id: string; argv: string[]; advance_before: { repository_key: string; from: string; to: string } | null }
export type Fixture = { case_id: string; provenance: "owned_synthetic"; files: FileInput[]; repositories: Repository[]; packages: Package[]; config_files: string[]; marker_files: string[]; steps: Step[] }
export type GitOperation = { id: string; case_id: string; phase: "prepare" | "run"; namespace_id: string | null; kind: "git"; argv: string[]; cwd: string; process_identity: { pid: number; start_identity: string }; exit_code: number; stdout_base64: string; stderr_base64: string; elapsed_ms: number; repository_key: string; before_revision: string | null; after_revision: string | null }
export type Manifest = { schema_version: 1; task: typeof task; baseline_commit: typeof PIN; fixtures: Fixture[]; preparation_operations: GitOperation[] }
export const cases = ["P01", "A01", "A02", "A03", "A04", "A05", "A06", "A07", "C01-01", "C01-02", "C01-03", "C01-04", "C02", "C03", "C04-01", "C04-02", "C04-03", "C04-04", "C04-05", "C05", "R01", "R02", "R03", "R04", "R05", "L01", "L02", "L03", "L04", "K01", "K02", "K03", "K04", "U01", "U02", "E01"]
export const configs = ["/sandbox/config/opencode.json", "/sandbox/config/opencode.jsonc", "/sandbox/config/.opencode/opencode.json", "/sandbox/config/.opencode/opencode.jsonc", "/sandbox/config/cli.json"]
export const definitions: Record<string, { name: string; id: string | null; runtime: string }> = {
  S: { name: "fixture-server", id: "fixture.server", runtime: "server" }, T: { name: "fixture-tui", id: null, runtime: "tui" },
  D: { name: "fixture-dual", id: "fixture.dual", runtime: "dual" }, N: { name: "fixture-no-entrypoint", id: null, runtime: "none" },
  F: { name: "fixture-invalid", id: null, runtime: "invalid" }, Q: { name: "fixture-seeded", id: "fixture.seeded", runtime: "server" },
  J: { name: "fixture-javascript", id: "fixture.javascript", runtime: "server" }, TS: { name: "fixture-typescript", id: "fixture.typescript", runtime: "server" },
}
export function packageFiles(key: string, revision = "a"): Record<string, string> {
  const item = definitions[key]!
  const server = key === "TS" ? "server.ts" : "server.js"
  const exports = item.runtime === "none" ? { "./rpc": "./rpc.js" } : {
    ...(item.runtime !== "tui" ? { "./server": "./" + server } : {}),
    ...(["tui", "dual"].includes(item.runtime) ? { "./tui": "./tui.js" } : {}),
  }
  return {
    "package.json": json({ name: item.name, version: "1.0.0", type: "module", exports }),
    ...(item.runtime === "none" ? { "rpc.js": "export default {}\n" } : {}),
    ...(item.runtime !== "tui" && item.runtime !== "none" ? { [server]: item.runtime === "invalid" ? "export default {}\n" :
      `export default { id: ${JSON.stringify(item.id)}, async setup(context) { await Bun.write(${JSON.stringify(`/sandbox/markers/${key.toLowerCase()}.json`)}, JSON.stringify({ id: ${JSON.stringify(item.id)}, revision: ${JSON.stringify(revision)}, options: context.options }, null, 2) + "\\n") } }\n` } : {}),
    ...(["tui", "dual"].includes(item.runtime) ? { "tui.js": `await Bun.write(${JSON.stringify(`/sandbox/markers/${key.toLowerCase()}-tui.json`)}, JSON.stringify({ evaluated: true }, null, 2) + "\\n"); export default {}\n` } : {}),
  }
}
