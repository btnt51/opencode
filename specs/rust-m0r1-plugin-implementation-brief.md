# Implementation brief v1.1 — M0-R1-CLI-PLUGIN

Analyst-approved R1P01–08. Normative public companion:
`rust-m0r1-plugin-public-contract.md`. Supersedes unsaved draft v1.0.

- R1P01: Capture authentic pinned CLI root/add/check/list/remove/update behavior
  at 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. No Rust parity claim.
- R1P02: Real offline local-Git installation and branch updates with explicitly
  synthetic dependency-free V2 packages; distinguish cold from seeded cache.
- R1P03: Config destination/precedence, string/object matching, options, JSONC,
  controlled CLI-content overlay and validation failures.
- R1P04: Real server loading, local JS/TS Promise plugins, unevaluated TUI
  resolution, inventory formatting, built-ins and package selection.
- R1P05: Admission, idempotence, removal, current/outdated transitions, updates.
- R1P06: Rejected targets, missing repositories/entrypoints, invalid definitions,
  unknown selections and missing installations.
- R1P07: Reuse containment/identity/ownership read-only. Freeze fixture inputs
  before any application; preserve exact raw evidence.
- R1P08: Root alone executes preparation/Git/apps/tests. Exactly36cases/65CLI,
  independent adjudication, verified cleanup and final review.

Production ownership: ONLY new `rust/tools/cli-plugin/**` and
`rust/tools/probe-cli-plugin.ts` in continuation-worktree. Preparation entrypoint
is `cli-plugin/prepare.ts`. Existing controllers/source/baseline/evidence remain
immutable. Fixture generators/assets belong to the new directory. No Rust
application changes. Tester owns only `rust/e2e/tests/cli-plugin/**`.

Private context: baseline `packages/cli/src/commands/handlers/plugin/` contains
add/check/list/remove/update/inventory. Exercise genuine Npm/Host/CLI config and
Core/server loading. Locked npm-package-arg/pacote support local Git. Reuse
cli-runtime/cli-lifecycle identity/namespace/capture/cleanup via thin adapters,
not a framework rewrite. Retain accepted source-local startup profile; expand
verified consumed inputs where required.

Preparation constructs owned repositories, genuine A/B objects and labelled
cache seeds. Run copies frozen inputs into fresh cases; it generates no fixture
source/commits/expected output and changes only declared copied refs A→B.

Invalid F definition is admitted by add because entrypoint resolution succeeds.
List prints an ordinary row, without failure diagnostic. Immutable check prints
check failed and exits1 with empty stderr. Do not impose TUI/server symmetry.

Root freezes/verifies Git contents/ancestry and fixture bytes before run. Root
runs appropriate canonical Bun checks and Python tests; writers static only.
All genuine captures, mandatory snapshots, independent checks and physical
cleanup must pass, then read-only final review. Preserve prior517frozen paths.
No networks/models/downloads/live host service/real HOME contents/dotenv/keys.
Remote package behavior, broader Effect/lifecycle/TUI/legacy compatibility,
other channels/platforms, Rust parity and full M0 remain open.

## Analyst addendum v1.2

R1P01–08/ownership/matrix unchanged. Public companion now additionally includes
`rust-m0r1-plugin-evidence-contract.md`. Root supplies independently audited
bindings after capture/physical cleanup, before semantic adjudication: exact
report/manifest/source/tool identity, real Git ancestry/prep/advance, namespace
and host-generation mappings, physical absence. Producer claims are not audit.

Adapter-only loader selection is permitted with real accepted launch path and
immutable accepted modules. Fixture input is never a compiled artifact. Internal
builds=[] must not appear in public plugin output. Identity retains accepted
source provenance/configuration hashes with only profile s; no build occurred.

Preflight has no application or FIXTURE Git setup/construction/mutation/advance.
Accepted bounded read-only BASELINE Git identity commands (rev-parse/ls-tree)
remain permitted. Reuse identity implementation; not fixture ops/CLI captures.

## Analyst channel clarification v1.2

Ordinary success messages are stdout with empty stderr. For validly parsed
handler failures A04/A05/C04-01…05/R05/K04/A06: exit1, empty stdout and stderr
diagnostic. Required substrings: A04 no-server-or-TUI-entrypoint message; A05
unsupported-target message; C04-01…03/R05 Invalid global configuration: PATH;
C04-04…05 Invalid plugins configuration: PATH; K04 Plugin is not configured:
TARGET. A06 requires nonempty installation-failure stderr, wording unfrozen.
Substrings may be inside formatted error reports; do not require exact stacks
or stderr bytes. K03 mixed streams and E01 empty stderr remain unchanged.
Does not generalize to parser errors. Preserve exact captured bytes; no channel
normalization. R1P01–08 and36/65 unchanged.

Analyst v1.2 qualification-binding clarification: Tests validate the four mandatory
public inputs and their specified digests/schemas/artifact relationships. Root
separately freezes evidence-bindings SHA in qualification and verifies it before
and after testing. This is an external root-owned acceptance gate; tests do not
require access to qualification or authenticate the bindings producer. No extra
env/schema/circular acceptance dependency; R1P01–08/36cases65CLI unchanged.

Analyst v1.2 display-name clarification: NAME for server check/update is inventory
plugin ID when present, otherwise exact configured target. TUI NAME is exact
configured target. Package npm name is not display name. K02/U01 server NAME is
fixture.server; U02 TUI NAME is frozen Git target; Q NAME fixture.seeded if
checked/updated; E01 NAME exact target (failed definition has no ID). Selection
operands remain exact frozen targets. Both briefs/R1P01–08/36cases65CLI unchanged.

## Analyst v1.2 test-operation addendum

Production/R1P01–08/36cases65CLI unchanged. Independent test authoring is split
into disjoint responsibilities; no new app executions/scenarios. Root runs all
tests/apps/gates. Full structural/evidence validation, complete semantics,
external audit, cleanup and final review remain mandatory.

## Analyst v1.2 authoring recheck

After two structural correction rounds the root problem is synthetic fixture and
mutation bookkeeping, not application requirements. R1P01–08/36cases65CLI, source
and frozen inputs unchanged. Correct affected structural tests, retain all digest
and semantic guards; semantic ownership remains separate. No app recapture.

## Analyst v1.2 integration recheck

R1P01–08/36cases65CLI unchanged; production stays frozen. Correct disjoint
test-owner defects in authored data/oracle, validate affected families then full
synthetic integration before app capture. Remove no cases/digest/semantic guards.

## Analyst v1.2 document-aliasing recheck

Remaining failure is synthetic data aliasing, not established validator/app
defect. R1P01–08/36/65 unchanged. Structural owner corrects only its examples;
production and semantic files stay frozen.

## Analyst addendum v1.3

Public companion now additionally includes rust-m0r1-plugin-evidence-v13.md.
R1P01–08/36cases65CLI/fixtureinputs/CLIbehavior unchanged. Truthful shared cleanup
namespace_id null is retained, no resource dropping/fakecaseassignment. Root
Bindings.contract_version1.3 adds shared_cleanup AFTERcases; rawreportschema1
unchanged. Add-only neednotactivate; inventoryrequiresdeclared markerobservations.
Root audits ALL case/sharedresources. Productionownershipunchanged; reuse truthful
existingproducerobservations, never manufactureevidence. Fulltests/physicalcleanup
and clearreview remain mandatory.

## Analyst v1.3 namespace-lifetime clarification

Kernel inode IDs recycle (verified previouscaptures), cannotalonekeycaseownership.
Use public CASE_ID+":"+MEASURED_KERNEL_PID_NAMESPACE label once percase; correction
productionownership ONLYnew cli-plugin/capture.py. Preserveacceptedhelpers and
transportself.namespace RAWkernelvalue. Propagate label tocase/ops/cleanup/private
audit; rootbindsactualcontroller/initgenerations/kernelpid+netnamespaces. No FD
retention/forcedinodeuniqueness/reassignment. R1P01–08/36/65/fixtures/CLIunchanged.
