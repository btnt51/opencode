# M1 closure checklist

M1 is a readiness/proof milestone. Full plugin, embedded and Workerd runtime
parity remains required before M5/M6 acceptance and deletion of the TS host.

- M1f: crash/lifetime qualification, bounded failure and direct owned-child cleanup.
- TUI: unchanged public plugin, retained production renderer, command/keybinding/
  render/unload evidence, native prerequisites recorded.
- Host domains: audit existing Promise/Effect, options, synchronous editors,
  cleanup, reentry, resources; assign Session-selected contexts to M3 and broader
  domains to M5, without claiming their execution is already qualified.
- Embedded/Workerd ADR: same-process/native callbacks and Workerd artifact strategy;
  retain TS host pending runtime qualification, no implicit HTTP substitution.
- Foundation: MSRV/dependencies/Bun/naming, reproducible CI, baseline inventory
  and benchmark evidence reconciled against M0 prerequisites.
- Final report: each criterion has evidence or named downstream blocker; no claim
  that unavailable user-specific plugin corpus has been tested.

Arbitrary plugin-spawned/detached descendants are not supervisor-owned; process
tree/security parity remains M4/M6. Linux direct-child forced-parent-death behavior
is separately tested; no non-Linux forced-death guarantee is inferred.

Status: **M1 bridge feasibility/readiness accepted, 2026-11-07.** Final M0B seven
public tests and the affected reviews passed. This accepts the scoped bridge
proof, not full project/plugin parity or the full M0 baseline.

## Explicit sequencing refinement

The accepted M0 declaration foundation supports M1 bridge investigation. Full
M0 behavioral/performance baseline work remains open and mandatory before M2
acceptance. M2 implementation may begin after bridge readiness; beginning it is
not accepting it. The original unqualified M1→M0 dependency is refined openly
here, rather than presenting the full M0 prerequisite as already satisfied.

Rationale: M1's exit gate is an unchanged-sample feasibility proof, bounded
lifecycle/crash behavior and registered unknown boundaries. Those proofs have
independent evidence. Completing every product baseline scenario is a separate
obligation and cannot be inferred from the bridge tests or generated registry.
No plugin, SDK, platform, data or security requirement is removed.

## Evidence collected

| Criterion | Evidence | Status |
| --- | --- | --- |
| Promise/Effect, transforms, reentry, model handles, instances, legacy tools/hooks | M1a–M1e reports; 110-test retained corpus | Scoped proofs passed |
| Crash/lifetime | M1F v1.1; logs/m1f-e2e-report.json, 124 tests | Passed; final full regression and affected review passed |
| Linux direct child | SIGINT/TERM reaping, SIGKILL parent-death, PID identity, blocked pipes | Passed in M1f; no detached descendants claim |
| TUI unchanged plugin | Valid frozen fixture SHA 3515dcc6b28823cf9f1199518f472d6ba6465d5218fbb618c06c4a6687ce0659; logs/m1g-report.json | 2 proofs and all 69 retained checks passed |
| Node test capture | logs/m1h-report.json; 6 new tests, preserved graph probes/assertions | Passed, reviewed, strict Node-only typecheck and bounded spawn failure verified |
| Bootstrap and CI | rust/tools/bootstrap.ts, rust/rust-toolchain.toml, .github/workflows/rust.yml | 5 public tests and review passed; remote CI unrun |
| Runtime architecture | specs/rust-runtime-adr.md | Decisions recorded; named M3–M8 blockers retained |
| M0B traceability/basic measurement tools | logs/m0b-report.json; seven public CLI tests and independent statistics review | Passed for this scope; no full M0 acceptance |
| M0 full behavioral/performance prerequisite | M0 v3 declaration foundation; 954 indexed features, 4,779 explicit unresolved entries, zero qualified registry rows | Open and mandatory before M2 acceptance |

Evidence groups are reported separately: 124 bridge tests, five bootstrap tests,
two TUI plugin tests, six capture tests with 69 retained TUI checks, and seven M0B
tests. The repeated three-case Node selection is part of the 69 and is not added
again. Canonical checks passed all 35 tasks. Remote CI has not been executed.

## Outstanding obligations

- Full M0 behavior corpus, semantic/error/ordering/lifecycle specification,
  assembled OpenAPI reconciliation and wider performance baselines before M2
  acceptance. The registry and four startup/basic-operation measurements do not
  replace this work.
- Session-selected placement and durable state/recovery: M3.
- Broader domains, old client/auth/shell/import families and real user plugin
  corpus: M5, with security-dependent execution after M4.
- Arbitrary plugin descendants, CPU resource isolation and sandbox parity: M4/M6.
- Native embedding, Workerd execution and Rust-server TUI integration: M6, using
  the retained TS hosts until the named prototype gates pass.
- Installable packaging, platform artifacts, upgrades and cutover: M8 after data
  migration/rollback qualification. No Rust Session Core or product switch is
  claimed by M1 acceptance.

The earlier invalid named-export TUI fixture is archived unchanged as
packages/tui/test/fixture/m1g/tui.tsx.invalid (SHA616015d06db27170364f4e69a4ec12b5e4284f1ed96b43aff50e7951e09418d5).
It is not counted as a qualified plugin. The valid source matches the public
fixture contract byte-for-byte and was frozen before qualification.
