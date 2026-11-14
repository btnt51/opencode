# M0.29.r04 — public tester brief v1.1

Current attempt 3/14. Give a validation plan before checking.
Allowed only `specs/rust-m0r1-option-def-inventory.json` and
`specs/evidence/rust-m0r1-option-def-inventory/public-anchors.json`, plus a later
explicitly authorized public check manifest. Do not follow source/qualification/
report/operator/fixture paths; they are opaque identities. No application execution,
source inspection or test writing.

- **INV01:** Exactly76 pending parameters/250 original variants: d24/76,
  e35/117, f17/57. Compare IDs/text/declarations/aliases/defaults/choices/cardinality
  with public anchors. No silent merges or omissions.
- **INV02:** Every variant has concrete argv or typed substitutions, valid
  controlled siblings, fixture/preconditions, public operation and five observable
  dimensions or explicit unresolved expectations. “Test the parameter” is
  insufficient. Separate parser, configuration access/write, service lifecycle,
  session and interactive scenarios. Setup/readback/cleanup are named as applicable;
  do not fabricate cross-products or finite upper bounds for unbounded arguments.
  Service get/set/unset distinguishes scalar/env paths and conditional effects.
- **INV03:** Every scenario links a specific evidence candidate or concrete
  missing fact. K contracts, accepted observations, unreconciled candidates and
  runtime gaps remain distinct. Resolve evidence IDs through supplied public
  metadata; candidate presence is not acceptance. Source rejection does not become
  a new preservation/cleanup observation.
- **INV04:** One concrete next qualification has exact record/variant/input IDs,
  candidate evidence and remaining questions. New Original execution requires a
  concrete residual unknown after existing evidence is assessed. This inventory
  promotes no parameter, profile, command or parent.

Verify matrix890/79/969, M028/65 and parent partial remain unchanged. Safe checks:
JSON parsing, independently computed sets/counts, binding/reference resolution,
public metadata hashes and substantive scenario review. Keep non-authorized
artifact identities opaque; reviewer checks their private contents and provenance.

INV02 clarification v1.1: valid baseline siblings and typed bindings must satisfy the public operation except the exact condition intentionally varied. Healthy raw API siblings use `/api/info`; named session retrieval needs its selected-dataset ID. Fork selects a seeded session and replay resumes nonempty history. Body/transfer/install/stdin/PTY preconditions are explicit. Preserve trailing nonvariadic siblings; intentional omission/domain-error outcomes may remain unresolved.
