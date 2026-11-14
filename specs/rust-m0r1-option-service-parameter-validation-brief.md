# Service acceptance — public tester brief v1.1

Task `M0.29.r04.service-parameters`, attempt1/14. Provide a plan before checks.

- **SVC01:** Seven records/21 original variants/28 input mappings exactly match
  public anchors. Repeated argv may support different obligations.
- **SVC02:** Each input has stdout/stderr/exit/value/effect expectations and
  applicable evidence. Distinguish parser rejection, configuration-domain errors
  and success. Get without key returns config with password omitted; get hostname
  its value; get env without name its map, with name its value or empty text.
  Empty key is unknown-key failure. Required set/unset omissions reject; set env
  NAME without nested value is usage failure. Empty hostname/env values are supplied.
- **SVC03:** Mutations need applicable persisted readbacks, unrelated-field
  preservation and lifecycle evidence where claimed. Set/unset may stop a service;
  no implicit restart. Pure-read get expectation applies to initialized current
  config/preset password/no legacy files. Migration/password generation remain
  conditional. Source-derived rejection does not become a new cleanup snapshot.
- **SVC04:** Every record needs all five dimensions for every variant. Final
  references/review receipts resolve. Only seven eligible records may promote;
  full promotion897/72/969,69remaining parameters/two profiles. ParentM0partial28/65.

Fixture env for get/name and unset/name is `{OPENCODE_R04:"alpha", B:"beta"}`.
Valid get returns alpha; valid unset removes OPENCODE_R04, retains B. Empty name
is absent: get empty text, unset preserves entries. Omitted name returns env map
for get, usage failure for unset. Historical `{A:"alpha", B:"beta"}` may support
this through explicit collision-free A→OPENCODE_R04 correspondence, labelled
related rather than a new literal capture. Nested set starts with OPENCODE_R04
absent and A/B present; adds specified value, including empty, retaining A/B.

Read only `specs/rust-m0r1-option-service-parameter-public-coverage.json` and
`specs/evidence/rust-m0r1-option-service-parameters/{public-anchors.json,historical-public.json}`,
plus an explicitly authorized public projection manifest. All source, original
qualification/capture/operator/archive paths inside metadata are opaque; do not
open them. Safe diagnostics omit raw tracebacks, and process metadata omits source
command contents. No app execution, source inspection or test writing.

Actually compare IDs/text/input mappings, public hashes/pointers, five-dimension
coverage and actual supplied before/after readbacks against correspondence and
expected state. Do not merely repeat self-reported PASS/counts. Reviewer verifies
private evidence/source correctness; public checks do not constitute a new run.
