# M0B normative public wire schema v1.1

Part of both analyst briefs. Additional metadata cannot replace required fields.
Nullable fields are present with null when unavailable.

```ts
type SourceRef = { path: string; line: number | null; blob: string | null }
type Semantic =
  | { status: "documented"; text: string; refs: SourceRef[] }
  | { status: "unresolved"; reason: string; owner: string; stage: string }
type Qualification = {
  target: "baseline_ts" | "rust_bridge"
  status: "planned" | "referenced_unrun" | "qualified" | "blocked"
  scenario: string
  refs: SourceRef[]
  report: string | null
  reason: string | null
}
type Feature = {
  id: string
  family: string
  path: string
  kind: "method" | "value" | "editor" | "registration" | "declaration" | "opaque"
  signatures: string[]
  type_refs: { name: string; source: SourceRef | null }[]
  source: SourceRef
  owner: { current: string; target: string; stage: string }
  scenario: { id: string; description: string; refs: SourceRef[] }
  semantics: { side_effects: Semantic; errors: Semantic; ordering: Semantic; lifecycle: Semantic }
  qualification: Qualification[]
}
type Baseline = {
  commit: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
  version: "2.0.16"
  package_manager: "bun@1.4.2"
}
type Registry = {
  schema_version: 1
  baseline: Baseline
  features: Feature[]
  unresolved: { feature_id: string; field: string; reason: string; owner: string; stage: string }[]
  summary: {
    features_total: number
    by_family: Record<string, number>
    by_kind: Record<Feature["kind"], number>
    qualification_counts: {
      baseline_ts: Record<Qualification["status"], number>
      rust_bridge: Record<Qualification["status"], number>
    }
    unresolved_total: number
    enumeration_complete: boolean
  }
}
```

Source paths are repository-relative, line positive when known, blob immutable
Git blob when applicable. IDs unique, features sorted by ID; counts match arrays
(qualification counts count records). Identifiers/descriptions/signatures/reasons
nonempty where required. Documented semantics need text and evidence refs.
Qualified needs nonempty report+refs covering exact scenario/target;
referenced_unrun needs refs and is not qualified merely because a test exists.
Enumeration completeness concerns declared boundary, not runtime or M0/M1 parity.

Registry deterministic JSON+LF, no timestamps/absolute checkout paths. Stdout mode
prints only document/no writes. Output generation atomically writes samebytes.
Check writes/prints nothing, success0/drift-or-missing1. Usage2/otherfailure1,
empty failurestdout and concise nonempty stderr.

```ts
type CliSample = { index: number; total_ms: number; exit_code: 0; version_output: string }
type AgentSample = {
  index: number; total_ms: number; exit_code: 0
  open_ms: number; list_ms: number; close_ms: number; agent_count: number
}
type Benchmark = {
  schema_version: 1
  baseline: Baseline
  environment: {
    platform: string; arch: string; bun_version: string; rust_cli_version: string
    bun_lock_sha256: string; cargo_lock_sha256: string
    source_identity: "verified_pinned_workspace"
    clock: "performance.now"
  }
  samples: number
  warmups: number
  lanes: {
    id: "ts_cli_version" | "rust_cli_version" | "ts_sdk_agent_list" | "rust_bridge_agent_list"
    status: "pass"
    samples: (CliSample | AgentSample)[]
    totals: { min_ms: number; median_ms: number; p95_ms: number; max_ms: number }
  }[]
  limitations: string[]
}
```

All four lanes once, exactly samples records indexed0 onward, warmups excluded.
Durations finite/nonnegative, counts nonnegative integers. Totals describe measured
total_ms: ordinary median, nearest-rank p95 ceil(.95*N), min/max. Hashes64hex.
Source CLI may legitimately print local. Success prints JSON+LF, optionaloutput
samebytes atomically only after fullsuccess. Invalidargs2; failedlane/sourceverify/
deadline nonzero, emptystdout, concise stderr, unchanged existingoutput. No partial
successful report. No thresholds, speedup or Session-performance claim.
