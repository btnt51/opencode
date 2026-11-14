# M0.29.r04 — implementation brief v1.1

Current attempt 3/14. Contract by analyst `prompt_resolution_contract`.
Coordinator owns documentation/data only, no production or test writer.

- **INV01:** Exact 76 pending parameter records/250 original variants: d24/76,
  e35/117, f17/57. Preserve IDs/text, declarations, aliases, defaults, choices,
  cardinality. Bind current ledger/matrix identities.
- **INV02:** Every variant has bounded actual argv or typed substitutions,
  controlled siblings, fixture/preconditions, public operation, expected stdout,
  stderr, exit, selected value/effects or explicit unresolved expectation, effect
  owner and evidence question. Trace declarations to consumers. Distinguish
  parser rejection, configuration access, service lifecycle, writes, sessions and
  interactive execution. Service scalar/env paths are separate; get may migrate
  config or create a password, set/unset may stop a running service before write.
  No implicit restart or universal read-only getter claim. No speculative cross-product.
- **INV03:** Link specific candidate paths/pointers and applicability limits;
  distinguish K, applicable accepted N, candidate-unreconciled and real gaps.
  Extend empty ledger candidates through service state/lifecycle and plugin acts.
  Existing expectations are not execution results. A whole qualification link
  alone is insufficient; individual recorded case/readback candidates are needed.
- **INV04:** End with one immediately actionable parameter-qualification task,
  exact IDs/variants, bounded inputs, candidate evidence and remaining questions.
  Prefer first ledger record unless a better-supported choice is explained. No
  parameter/profile/command/parent promotion by this inventory.

Paths: `specs/rust-m0r1-option-def-inventory.json`, `.md`, these paired briefs,
and `specs/evidence/rust-m0r1-option-def-inventory/`; ephemeral private operations
under `rust/target/qualification/m0r1-option-def-inventory-r1/`.
No application execution, production/tests/checker infrastructure or protected
baseline-observations access. Preserve matrix890/79/969, M028/65, parent/profile
states, all budgets and dirty M4 work. No reverts of other work.

Acceptance: exact-set/count checks, substantive scenario/evidence fields for all
250 variants, source-free public projection, independent validation and review CLEAR.

INV02 clarification v1.1: valid baseline siblings and typed bindings must satisfy the public operation except the exact condition intentionally varied. Healthy raw API siblings use `/api/info`; named session retrieval needs its selected-dataset ID. Fork selects a seeded session and replay resumes nonempty history. Body/transfer/install/stdin/PTY preconditions are explicit. Preserve trailing nonvariadic siblings; intentional omission/domain-error outcomes may remain unresolved.
