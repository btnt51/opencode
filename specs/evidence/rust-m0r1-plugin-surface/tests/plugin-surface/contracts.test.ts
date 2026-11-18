import { describe, expect, test } from "bun:test"
import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { join } from "node:path"

const root = join(import.meta.dir, "../../public")
const manifestHash = "2635c2650e14d513164d648b526843dfb168ac1d277f7d2745947717bd2b34dd"
const artifactHashes = {
  "expected-inventory.json": "0c3787ddb2f87616f2ec4e8a03096a2d87c1863f13987731602415eb4a7158b8",
  "candidate-inventory.json": "0c3787ddb2f87616f2ec4e8a03096a2d87c1863f13987731602415eb4a7158b8",
  "expected-signature-bindings.json": "c1b704b9fe22ef76a700a3aaafac8dd916871b4d649031246eefcc5a24580a9a",
  "candidate-signature-bindings.json": "c1b704b9fe22ef76a700a3aaafac8dd916871b4d649031246eefcc5a24580a9a",
  "expected-proof-metadata.json": "28d3f597d39c4cad76e79b835125dacdebbf4eedd2ed7a1f9e7001e0d9bb696d",
  "candidate-proof-metadata.json": "28d3f597d39c4cad76e79b835125dacdebbf4eedd2ed7a1f9e7001e0d9bb696d",
}

const digest = (value: Uint8Array) => createHash("sha256").update(value).digest("hex")
const readJson = async (name: string) => JSON.parse(await readFile(join(root, name), "utf8"))
const clone = <T>(value: T): T => structuredClone(value)

function expectSame(actual: unknown, expected: unknown) {
  expect(actual).toEqual(expected)
}

function normalizeInventory(value: any) {
  const result = clone(value)
  result.modules.sort((a: any, b: any) => a.specifier.localeCompare(b.specifier))
  result.entities.sort((a: any, b: any) => a.id.localeCompare(b.id))
  result.boundaries.sort((a: any, b: any) => a.id.localeCompare(b.id))
  result.logical_groups.sort((a: any, b: any) => a.id.localeCompare(b.id))
  result.residuals.sort((a: any, b: any) => a.id.localeCompare(b.id))
  const relationshipKey = (row: Record<string, unknown>) => JSON.stringify(Object.entries(row).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0))
  result.relationships.sort((a: any, b: any) => relationshipKey(a) < relationshipKey(b) ? -1 : relationshipKey(a) > relationshipKey(b) ? 1 : 0)
  result.signature_bindings.sort((a: any, b: any) => a.id.localeCompare(b.id))
  return result
}

function validateInventory(candidate: any, expected: any, bindings: any, expectedBindings: any, proofs: any, expectedProofs: any) {
  expectSame(normalizeInventory(candidate), normalizeInventory(expected))
  expectSame(bindings, expectedBindings)
  expectSame(proofs, expectedProofs)

  const unique = (values: string[]) => expect(new Set(values).size).toBe(values.length)
  unique(candidate.modules.map((item: any) => item.specifier))
  for (const collection of [candidate.entities, candidate.boundaries, candidate.logical_groups, candidate.residuals]) {
    unique(collection.map((item: any) => item.id))
  }
  const entityIds = new Set(candidate.entities.map((item: any) => item.id))
  const moduleNames = new Set(candidate.modules.map((item: any) => item.specifier))
  for (const entity of candidate.entities) {
    if (entity.owner !== null) expect(entityIds.has(entity.owner)).toBe(true)
    for (const occurrence of entity.export_occurrences) expect(moduleNames.has(occurrence)).toBe(true)
  }
  for (const module of candidate.modules) {
    for (const id of module.exported_identities) expect(entityIds.has(id)).toBe(true)
    for (const item of module.disposition) expect(entityIds.has(item.entity)).toBe(true)
  }
  for (const relationship of candidate.relationships) {
    if (relationship.kind === "parent/member") {
      expect(entityIds.has(relationship.parent)).toBe(true)
      expect(entityIds.has(relationship.member)).toBe(true)
    }
    if (relationship.kind === "foreign-type-boundary") {
      expect(entityIds.has(relationship.entity)).toBe(true)
      expect(new Set(candidate.boundaries.map((item: any) => item.id)).has(relationship.boundary)).toBe(true)
    }
    if (relationship.kind === "reexport-or-public-occurrence") {
      expect(entityIds.has(relationship.entity)).toBe(true)
      expect(moduleNames.has(relationship.module)).toBe(true)
    }
    if (relationship.kind === "logical-grouping") {
      expect(new Set(candidate.logical_groups.map((item: any) => item.id)).has(relationship.group)).toBe(true)
      for (const member of relationship.members) expect(entityIds.has(member)).toBe(true)
    }
  }
  for (const group of candidate.logical_groups) for (const id of group.members) expect(entityIds.has(id)).toBe(true)
  const dependencyBoundaries = new Set(["workspace dependency", "external dependency", "external peer"])
  for (const boundary of candidate.boundaries) {
    if (dependencyBoundaries.has(boundary.classification)) expect(boundary.exact_value_or_export).toBe(boundary.dependency_identity)
    else expect(entityIds.has(boundary.exact_value_or_export)).toBe(true)
  }

  const counts = candidate.counts
  expect(candidate.modules.length).toBe(counts.modules)
  expect(candidate.entities.length).toBe(counts.entities)
  expect(candidate.boundaries.length).toBe(counts.boundaries)
  expect(candidate.logical_groups.length).toBe(counts.logical_groups)
  expect(candidate.residuals.length).toBe(counts.residuals)
  expect(candidate.entities.filter((item: any) => item.kind === "callable").length).toBe(counts.callables)
  expect(candidate.entities.filter((item: any) => item.kind === "callable-object").length).toBe(counts.callable_objects)
  const bySurfaceKind = Object.fromEntries(Object.entries(candidate.entities.reduce((result: any, item: any) => {
    const key = `${item.surface}/${item.kind}`
    result[key] = (result[key] ?? 0) + 1
    return result
  }, {})).sort(([a], [b]) => String(a).localeCompare(String(b))))
  expectSame(bySurfaceKind, counts.facade_by_surface_kind)

  const proofIds = new Set(proofs.proofs.map((proof: any) => proof.id))
  const references: string[] = []
  const collect = (value: unknown) => {
    if (Array.isArray(value)) return value.forEach(collect)
    if (!value || typeof value !== "object") return
    for (const [key, child] of Object.entries(value)) {
      if (["evidence_refs", "declaration_refs", "caller_scope_refs"].includes(key) && Array.isArray(child)) references.push(...child)
      else collect(child)
    }
  }
  collect(candidate)
  collect(bindings)
  expect(new Set(proofs.proofs.map((proof: any) => proof.id)).size).toBe(proofs.proofs.length)
  for (const proof of proofs.proofs) {
    expect(proof.evidence_kind).toBe("K")
    expect(proof.verification_status).toBe("verified")
  }
  for (const reference of references) expect(proofIds.has(reference)).toBe(true)
}

function expectCandidateRejected(candidate: any, expected: any, bindings: any, expectedBindings: any, proofs: any, expectedProofs: any) {
  expect(() => validateInventory(candidate, expected, bindings, expectedBindings, proofs, expectedProofs)).toThrow()
}

describe("M0.53.r01 public plugin inventory", () => {
  test("matches frozen manifest and artifact hashes", async () => {
    expect(digest(await readFile(join(root, "manifest.json")))).toBe(manifestHash)
    for (const [name, expected] of Object.entries(artifactHashes)) {
      expect(digest(await readFile(join(root, name)))).toBe(expected)
    }
  })

  test("expected and candidate public artifacts reconcile exactly", async () => {
    const expected = await readJson("expected-inventory.json")
    const candidate = await readJson("candidate-inventory.json")
    const expectedBindings = await readJson("expected-signature-bindings.json")
    const bindings = await readJson("candidate-signature-bindings.json")
    const expectedProofs = await readJson("expected-proof-metadata.json")
    const proofs = await readJson("candidate-proof-metadata.json")
    validateInventory(candidate, expected, bindings, expectedBindings, proofs, expectedProofs)
    const permuted = clone(candidate)
    permuted.modules.reverse()
    permuted.entities.reverse()
    permuted.boundaries.reverse()
    permuted.logical_groups.reverse()
    permuted.residuals.reverse()
    permuted.relationships.reverse()
    permuted.signature_bindings.reverse()
    validateInventory(permuted, expected, bindings, expectedBindings, proofs, expectedProofs)
  })

  test("reconciles documented public count cardinalities and role distinctions", async () => {
    const inventory = await readJson("expected-inventory.json")
    expect(inventory.modules).toHaveLength(inventory.counts.modules)
    expect(inventory.entities).toHaveLength(inventory.counts.entities)
    expect(inventory.logical_groups).toHaveLength(inventory.counts.logical_groups)
    expect(inventory.boundaries).toHaveLength(inventory.counts.boundaries)
    expect(inventory.residuals).toHaveLength(inventory.counts.residuals)
    expect(inventory.modules).toHaveLength(63)
    expect(inventory.counts.export_occurrences).toBe(355)
    expect(inventory.counts.direct_export_occurrences).toBe(329)
    expect(inventory.counts.expanded_export_occurrences).toBe(355)
    expect(inventory.counts.callables).toBe(2069)
    expect(inventory.counts.logical_groups).toBe(24)
    expect(inventory.counts.boundaries).toBe(4104)
  })

  test("keeps stable identifiers unique and evidence references within verified K metadata", async () => {
    const inventory = await readJson("expected-inventory.json")
    const modules = inventory.modules.map((item: any) => item.specifier)
    expect(new Set(modules).size).toBe(modules.length)
    for (const collection of [inventory.entities, inventory.boundaries, inventory.logical_groups, inventory.residuals]) {
      const ids = collection.map((item: any) => item.id)
      expect(new Set(ids).size).toBe(ids.length)
    }
  })

  test("rejects omission and addition mutants", async () => {
    const expected = await readJson("expected-inventory.json")
    const bindings = await readJson("expected-signature-bindings.json")
    const proofs = await readJson("expected-proof-metadata.json")
    const omitted = clone(expected)
    omitted.modules.pop()
    expectCandidateRejected(omitted, expected, bindings, bindings, proofs, proofs)

    const added = clone(expected)
    added.modules.push(clone(added.modules[0]))
    expectCandidateRejected(added, expected, bindings, bindings, proofs, proofs)
  })

  test("rejects targeted callable signature and hook-key mutants", async () => {
    const expected = await readJson("expected-inventory.json")
    const bindings = await readJson("expected-signature-bindings.json")
    const proofs = await readJson("expected-proof-metadata.json")
    const signatureChanged = clone(expected)
    const callable = signatureChanged.entities.find((entity: any) => entity.kind === "callable" && entity.surface === "promise")
    callable.declared_type += "!"
    expectCandidateRejected(signatureChanged, expected, bindings, bindings, proofs, proofs)

    const hookChanged = clone(expected)
    const hook = hookChanged.entities.find((entity: { kind: string }) => entity.kind === "hook")
    expect(hook).toBeDefined()
    hook.hook_data.bound_hook_name += "!"
    expectCandidateRejected(hookChanged, expected, bindings, bindings, proofs, proofs)
  })

  test("rejects Promise/Effect facade collapse, classification, dangling-reference, and count mutants", async () => {
    const expected = await readJson("expected-inventory.json")
    const bindings = await readJson("expected-signature-bindings.json")
    const proofs = await readJson("expected-proof-metadata.json")
    const collapsed = clone(expected)
    const promise = collapsed.entities.find((item: any) => item.surface === "promise" && item.kind === "callable" && item.literal_path.slice(-3).join("/") === "Context/session/prompt" && item.export_occurrences.includes("@opencode/plugin"))
    const effect = collapsed.entities.find((item: any) => item.surface === "effect" && item.kind === "callable" && item.literal_path.slice(-3).join("/") === "Context/session/prompt" && item.export_occurrences.includes("@opencode/plugin/effect"))
    expect(effect).toBeDefined()
    effect.id = promise.id
    expectCandidateRejected(collapsed, expected, bindings, bindings, proofs, proofs)

    const misclassified = clone(expected)
    misclassified.modules[0].classification += "!"
    expectCandidateRejected(misclassified, expected, bindings, bindings, proofs, proofs)

    const dangling = clone(expected)
    dangling.entities[0].evidence_refs[0] = "K-missing"
    expectCandidateRejected(dangling, expected, bindings, bindings, proofs, proofs)

    const wrongCount = clone(expected)
    wrongCount.counts.modules += 1
    expectCandidateRejected(wrongCount, expected, bindings, bindings, proofs, proofs)
  })

  test("rejects runtime-claim mutants outside the source-derived K scope", async () => {
    const expected = await readJson("expected-inventory.json")
    const bindings = await readJson("expected-signature-bindings.json")
    const proofs = await readJson("expected-proof-metadata.json")
    const runtimeClaim = clone(expected)
    runtimeClaim.evidence_kind = "runtime"
    expectCandidateRejected(runtimeClaim, expected, bindings, bindings, proofs, proofs)
  })
})
