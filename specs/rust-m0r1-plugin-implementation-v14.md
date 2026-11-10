# Implementation brief v1.4 — M0-R1-CLI-PLUGIN

Supersedes earlier briefs only where `rust-m0r1-plugin-public-v14.md` changes them.

Stable requirements: R1P01 authentic pinned identity and CLI behavior; R1P02 genuine
offline Git with unchanged frozen fixtures; R1P03 configuration selection,
preservation and validation; R1P04 settled inventory, JS/TS activation, formatting
and unevaluated TUI resolution; R1P05 mutations and transitions; R1P06 failures;
R1P07 immutable evidence, ownership, mappings and cleanup; R1P08 bounded 36 cases,
65 plugin captures and explicitly enumerated auxiliary operations.

Production owner writes only the existing seven plugin files:
`rust/tools/probe-cli-plugin.ts` and `rust/tools/cli-plugin/**`.
Root owns documentation and qualification tooling. Tester owns the existing
three files in `rust/e2e/tests/cli-plugin/`. Accepted lifecycle helpers, pinned
application baseline, frozen fixture bytes and historical evidence are immutable.
Writers perform static work only; root runs all commands, apps, checks and tests.

1. Associate ownership throughout each actual case lifetime, including launch
   and teardown. Current `scenario.seen` omits some descendants discovered by
   accepted supervisor observation during stop. Retain measured generation and
   namespace details; do not classify unknown case descendants as shared.
2. Implement the public v1.4 settled profile: 17 recorded managed server launches
   and recorded public HTTP preparation before all 33 inventory captures.
   Activation in the pinned supervisor is asynchronous; a post-command marker
   wait cannot repair previously captured empty inventory. Never replace or
   retry a captured plugin command.
3. Mandatory CLI, run-Git and actual server/control mappings require independent
   proof. Auxiliary reported generations require exact physical cleanup coverage,
   without invented namespace mappings. Separate all-discovered physical evidence
   includes supplemental resources and discloses sampler gaps.
4. Test owner corrects new CLI configuration schema handling, padded table parsing
   and missing-version failed-definition behavior from the public annex. Keep
   strict preservation, formatting, mutation and failure checks.

Acceptance requires unchanged frozen manifest; exact 36/65 matrix; complete
recorded preparation; truthful lifetime ownership; independent mandatory
mappings; exact physical joins and all-discovered audit; full independent suite;
read-only final review. Preserve the first actual run as `not_accepted`.
Cold-start inventory remains open. This deliverable qualifies only the explicit
settled reference profile, not native Rust, full CLI, M0 or broad plugin parity.

Paired v1.4 amendment: the public annex specifies the bound all-discovered
physical artifact. Implementation/root emits it; tester checks its schema,
digests, references and set relationships with meaningful negatives. Root
independently attests actual observation and physical absence.

HTTP identity clarification v1.4: each HttpPreparation belongs to its actual case
controller. In CaseProof.processes require exactly one role:control mapping whose
host equals CaseProof.controller_host by full PID/start identity. Operation
process_identity equals that mapping's namespace generation. Other control
mappings are permitted. HTTP preparation creates no extra process mapping.

Boundary clarification v1.4, R1P04/R1P07: preparation can activate setup before an
inventory before-snapshot. No production change is indicated. Structural tester
applies only the narrow absent-to-canonical server-marker exception in the public
annex; exact configuration/unaffected-file continuity and every other guard stay.

Initial-boundary clarification v1.4, R1P04/R1P07: treat frozen initial state as
predecessor of first before-snapshot. Apply the public annex's SAME narrow marker
activation exception only with successful matching first-inventory preparation.
Every frozen input/config mode and byte stays protected. Preserve all adjacent
boundary, integrity, command-effect and observation guards. No production change.

Full-record continuity clarification v1.4, R1P04/R1P07: identical files means equal
snapshot records (path, mode, bytes and SHA). Reject mode-only adjacent changes
to configuration and present markers, with or without legitimate marker activation.
During allowed absent-to-canonical activation every unaffected record stays equal.
No fixed creation mode is introduced for a new marker. Keep the valid activation
positive and add mode-only negatives; all other guards and schemas stay unchanged.
