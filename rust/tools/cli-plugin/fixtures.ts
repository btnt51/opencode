import { lstatSync, readFileSync, readdirSync, realpathSync } from "node:fs"
import { dirname, isAbsolute, join, resolve } from "node:path"
import { cases, configs, hash, PIN, task } from "./schema"
import type { Manifest } from "./schema"
import { Failure } from "../cli-lifecycle/identity"

export function regular(path: string, directory = false) {
  if (!isAbsolute(path) || resolve(path) !== path) throw new Failure("configuration_invalid")
  try {
    for (let parent = path; ; parent = dirname(parent)) {
      if (lstatSync(parent).isSymbolicLink()) throw new Error("symlink")
      if (dirname(parent) === parent) break
    }
    const metadata = lstatSync(path)
    if (directory ? !metadata.isDirectory() : !metadata.isFile()) throw new Error("kind")
    if (!directory) readFileSync(path)
  } catch { throw new Failure("configuration_invalid") }
  return path
}

// The frozen manifest is the input boundary. Never derive oracle values from CLI output.
export function fixtures(path: string, sha256: string) {
  try {
    const bytes = readFileSync(path)
    if (hash(bytes) !== sha256) throw new Error("digest")
    const input: unknown = JSON.parse(bytes.toString())
    const object = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value)
    const sha = (value: unknown): value is string => typeof value === "string" && /^[a-f0-9]{64}$/.test(value)
    const oid = (value: unknown): value is string => typeof value === "string" && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(value)
    const absolute = (value: unknown): value is string => typeof value === "string" && isAbsolute(value) && resolve(value) === value
    const sandbox = (value: unknown): value is string => absolute(value) && value.startsWith("/sandbox/")
    const strings = (value: unknown): value is string[] => Array.isArray(value) && value.every((item) => typeof item === "string")
    const nullable = (value: unknown) => value === null || typeof value === "string"
    if (!object(input) || input.schema_version !== 1 || input.task !== task || input.baseline_commit !== PIN || !Array.isArray(input.fixtures) || !Array.isArray(input.preparation_operations)) throw new Error("schema")
    if (JSON.stringify(input.fixtures.map((item: unknown) => object(item) ? item.case_id : null)) !== JSON.stringify(cases)) throw new Error("cases")
    const sources = new Set<string>()
    for (const item of input.fixtures) {
      if (!object(item) || item.provenance !== "owned_synthetic" || !Array.isArray(item.files) || !Array.isArray(item.repositories) || !Array.isArray(item.packages) || !Array.isArray(item.steps) || !strings(item.config_files) || !strings(item.marker_files)) throw new Error("fixture")
      if (JSON.stringify(item.config_files) !== JSON.stringify(configs) || !item.marker_files.every(sandbox) || new Set(item.marker_files).size !== item.marker_files.length) throw new Error("observations")
      const targets = new Set<string>()
      const caseRoot = join(dirname(path), String(item.case_id))
      for (const file of item.files) {
        if (!object(file) || !absolute(file.source_path) || !sandbox(file.sandbox_path) || !Number.isInteger(file.mode) || Number(file.mode) < 0 || Number(file.mode) > 0o777 || !sha(file.sha256) || !["owned_synthetic", "baseline_copy"].includes(String(file.origin))) throw new Error("file")
        if (file.source_path !== join(caseRoot, file.sandbox_path.slice("/sandbox/".length)) || targets.has(file.sandbox_path) || sources.has(file.source_path)) throw new Error("binding")
        regular(file.source_path)
        const metadata = lstatSync(file.source_path)
        if (metadata.uid !== process.getuid!() || (metadata.mode & 0o7777) !== file.mode || hash(readFileSync(file.source_path)) !== file.sha256) throw new Error("bytes")
        targets.add(file.sandbox_path); sources.add(file.source_path)
      }
      const actual: string[] = []
      const walk = (directory: string) => {
        for (const entry of readdirSync(directory, { withFileTypes: true })) {
          const target = join(directory, entry.name)
          if (entry.isDirectory()) walk(target)
          else if (entry.isFile()) actual.push(target)
          else throw new Error("kind")
        }
      }
      regular(caseRoot, true); walk(caseRoot)
      if (actual.some((source) => !sources.has(source))) throw new Error("unbound file")
      const keys = new Set<string>()
      for (const repo of item.repositories) {
        if (!object(repo) || typeof repo.key !== "string" || keys.has(repo.key) || !absolute(repo.source_path) || !sandbox(repo.sandbox_path) || !oid(repo.revision_a) || !oid(repo.revision_b) || repo.initial_moving !== repo.revision_a || !Array.isArray(repo.files_a) || !Array.isArray(repo.files_b)) throw new Error("repository")
        if (repo.source_path !== join(caseRoot, repo.sandbox_path.slice(9)) || !targets.has(repo.sandbox_path + "/.git/HEAD")) throw new Error("repository binding")
        for (const list of [repo.files_a, repo.files_b]) for (const file of list) if (!object(file) || typeof file.path !== "string" || isAbsolute(file.path) || file.path.split("/").includes("..") || !sha(file.sha256)) throw new Error("repository content")
        if (readFileSync(join(repo.source_path, ".git/refs/heads/moving"), "utf8").trim() !== repo.revision_a) throw new Error("initial ref")
        keys.add(repo.key)
      }
      for (const pkg of item.packages) {
        if (!object(pkg) || typeof pkg.key !== "string" || typeof pkg.name !== "string" || !nullable(pkg.id) || !["server", "tui", "dual", "none", "invalid"].includes(String(pkg.runtime)) || typeof pkg.target !== "string" || !["cold", "seeded_installed"].includes(String(pkg.preparation)) || !nullable(pkg.repository_key) || !nullable(pkg.version) || !(pkg.revision === null || oid(pkg.revision)) || !object(pkg.options) || !(pkg.server_path === null || sandbox(pkg.server_path)) || !(pkg.tui_directory === null || sandbox(pkg.tui_directory))) throw new Error("package")
        if (pkg.repository_key !== null && !keys.has(String(pkg.repository_key))) throw new Error("repository key")
      }
      for (const [index, step] of item.steps.entries()) {
        if (!object(step) || step.id !== `${item.case_id}-${String(index + 1).padStart(2, "0")}` || !strings(step.argv) || step.argv[0] !== "plugin") throw new Error("step")
        if (step.advance_before !== null) {
          if (!object(step.advance_before) || !keys.has(String(step.advance_before.repository_key)) || !oid(step.advance_before.from) || !oid(step.advance_before.to)) throw new Error("advance")
          const repo = item.repositories.find((repo: unknown) => object(repo) && repo.key === (step.advance_before as Record<string, unknown>).repository_key)
          if (!object(repo) || repo.revision_a !== step.advance_before.from || repo.revision_b !== step.advance_before.to) throw new Error("advance binding")
        }
      }
    }
    if (input.fixtures.reduce((sum: number, item: Record<string, unknown>) => sum + (item.steps as unknown[]).length, 0) !== 65) throw new Error("commands")
    for (const op of input.preparation_operations) if (!object(op) || op.kind !== "git" || op.phase !== "prepare" || op.namespace_id !== null || !strings(op.argv) || !absolute(op.cwd) || !object(op.process_identity) || !Number.isInteger(op.process_identity.pid) || Number(op.process_identity.pid) <= 0 || typeof op.process_identity.start_identity !== "string" || !op.process_identity.start_identity || op.exit_code !== 0 || typeof op.stdout_base64 !== "string" || typeof op.stderr_base64 !== "string" || !Number.isInteger(op.elapsed_ms) || Number(op.elapsed_ms) < 0) throw new Error("operations")
    if (realpathSync(dirname(path)) !== dirname(path)) throw new Error("manifest root")
    return input as unknown as Manifest
  } catch { throw new Failure("fixture_unverified") }
}
