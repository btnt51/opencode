# Public tester brief v1.1 — M0-R1-CLI-PLUGIN

R1P01–08; normative companion `rust-m0r1-plugin-public-contract.md`.
Write ONLY `rust/e2e/tests/cli-plugin/**`. Return plan first. Do not execute
commands/tests/Git/apps or inspect production/application internals. Root runs
everything. Python standard-library data processing against public evidence only.

Public CLI: `opencode plugin`; `plugin add <package>`;
`plugin list [--builtin]`; `plugin check [<target>]`;
`plugin update [<target>]`; `plugin remove <package>`.

R1P01 authentic pinned reference identity; R1P02 labelled synthetic fixtures and
frozen revisions; R1P03 config semantics; R1P04 inventory/loading/formatting;
R1P05 admission/removal/updates; R1P06 public failures; R1P07 complete evidence and
cleanup; R1P08 bounded delivery. Both briefs use these same IDs and companion.

Consume only public contract, root-frozen fixture manifest/digest, capture report
and root evidence bindings. Expected messages come from contract. Paths/options/
versions/revision abbreviations come from frozen inputs, never captured output.
Require exactly36ordered cases/65ordered CLI captures. Every capture has both
snapshots, process identity and namespace linkage. Reject missing/duplicate/extra
cases/steps, timeout/signal/truncation, invented qualification, failed cleanup or
unfrozen fixture revisions. Preflight cases must be empty.

Check documented stream bytes/statuses and filesystem changes. Distinguish cold
local-Git installation from seeded cache resolution. Setup markers establish
actual JS/TS/options/revision. TUI markers stay absent. Failed-definition list
succeeds with an ordinary row; immutable check prints check failed, exits1,
empty stderr. A→B is frozen input ancestry, never inferred from runtime results.

Author independent positive fixtures and meaningful negative mutations for
identity, case/step cardinality, stream/status results, config/options/comments,
marker/revision and TUI non-evaluation, updates, missing evidence and cleanup.
The same validator adjudicates synthetic examples and genuine saved reports.
No skips for missing mandatory qualification inputs.

Tester can verify Git OID syntax, manifest hashes and declared operation
consistency. Root separately attests genuine Git objects/ancestry, actual
execution, namespace ownership and physical cleanup. Data-only tests cannot
independently prove those facts. Shared workspace restrictions are not strict
OS isolation. No app imports needed. Root runs from `rust/e2e`:

`python3 -m unittest discover -s tests/cli-plugin -p 'test_*.py'`

Route missing public requirements to coordinator. Remote registry/Git, broader
plugin compatibility, other platforms/channels and native Rust remain open.

## Analyst addendum v1.2

Same R1P01–08/ownership/static-only/matrix. Public companion additionally includes
`rust-m0r1-plugin-evidence-contract.md`; inherited lifecycle PUBLIC contract is
allowed schema input. Required test env paths (absolute/readable/regular):
OPENCODE_M0R1_PLUGIN_CAPTURE_REPORT, OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST,
OPENCODE_M0R1_PLUGIN_EVIDENCE_BINDINGS; frozen manifest digest from
OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256. Missing inputs fail, never skip.
Check manifest/report byte digests and agreement with bindings; referenced
root-provided public evidence bytes/digests/relationships. No audit code/source
access. Root's qualification record binds the final bindings SHA.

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

Structural tester exclusively owns test_public_report.py; semantic tester owns
semantics.py and test_semantics.py, all under rust/e2e/tests/cli-plugin/. Neither
edits the other's files. Both receive public contract/operation details only;
no application source/private findings; root executes all commands.

Semantic module exports validate_semantics(manifest:dict,report:dict)->None,
raising AssertionError on semantic mismatch. Pure data: no filesystem/process
access/introspection. Covers ALL36/65 streams/status, config preservation/mutation,
options/setup markers, TUI non-evaluation, list/check formatting/selection,
current/outdated/update/removal. Structural validator calls it AFTER structural
validation; complete positive fixture satisfies both. Semantic tests independently
author family examples/mutants from public contract, no circular imports or
expectations derived from another validator's output.

Root may select authored synthetic tests during iteration, excluding mandatory
saved-evidence test. Final qualification runs FULL suite with all4inputs; missing
saved evidence fails, never skip. Incomplete coverage/invalid synthetic data are
test defects, not acceptance. R1P01–08/36cases65CLI unchanged.

## Analyst v1.2 fixture/mutant clarification

Exact ordered package keys per case:

| Cases | Keys |
| --- | --- |
| P01 | [] |
| A01 / A02 / A03 / A04 | [S] / [T] / [D] / [N] |
| A05,A06 | [] |
| A07 | [Q] |
| C01-01…04,C02,C03,C04-01…05 | [S] |
| C05 | [T] |
| R01…R05,L01 | [] |
| L02 | [J,TS] |
| L03 | [T] |
| L04 | [] |
| K01 / K02 / K03 / K04 | [J] / [S,T] / [U] / [] |
| U01 / U02 / E01 | [S] / [T] / [F] |

C04 declares S despite failed config validation/admission. L03 is local TUI
directory discovery, no repository: keyT,namefixture-tui,idnull,runtimetui,
target and tui_directory=/sandbox/config/plugins/owned-tui,preparationcold,
repository_key/revision/server_path=null,versionlocal,options{}. Expected row
ID-,VERSIONlocal,SOURCE that directory; never Git URL/version.

Deeper-constraint mutants start from a complete valid example, introduce target
contradiction, then recompute enclosing serialization/digests/bookkeeping so
unrelated outer guards pass. For changed report identity, update canonical
report bytes and bindings.report.sha256, retain contradictory reference value.
Keep intended contradiction/rejection; never remove digest guards/weaken checks
or change frozen genuine evidence. No app outputs informed this clarification.

## Analyst v1.2 integration observable clarifications

Existing public rules restated, no app outcomes used:

- A02: registry/Git TUI package list SOURCE is exact configured target. Only
  local directory plugins such as L03 use filesystem directory SOURCE.
- A03: dual package has server setup behavior. Valid d.json may appear on actual
  activation, is required after successful inventory/loading. TUI marker absent.
  Add itself need not activate server; permit marker side effects independently
  of unchanged configuration, but enforce ID/options/revision/canonical payload.
- A04: stderr no-entrypoint diagnostic includes COMPLETE frozen N target.
- C03: duplicate object is {package:TARGET,options:...}, preserves config bytes
  and options; compare config separately from activation-marker side effects.
- R02: remove strings/exact object.package matches, never object.name matches.
  Keep all nonmatching entries, unrelated values and comments.
- K02: first check performs real server inventory/loading; after has valid S
  revision-a setup marker, TUI evaluation marker absent.
- U02: after update step05 stdout is TUI+LF then two spaces+TARGET+space+B[:7]
  +space+(current)+LF. Target unchanged, final list B as well.

Both owners retain exclusive paths. Correctness follows public behavior/frozen
inputs, never agreement between authored generator and validator.

## Analyst v1.2 document isolation for test data

Report and Bindings are separate JSON documents; synthetic examples must not
share mutable objects across document boundaries. Construct/JSON-roundtrip/deep
copy them independently before mutations. Namespace negative changes ONLY report
capture generation, keeps corresponding Binding namespace generation fixed, then
recomputes canonical report/enclosing digest bookkeeping. Assert the two values
actually differ before validation, then retain the same generation guard/diagnostic
rejection. Never weaken assertions for a mutant that accidentally changed both
sides. No schema/behavior/scenario/app execution change.

## Analyst addendum v1.3

Read additional PUBLIC rust-m0r1-plugin-evidence-v13.md, normative amendments.
Bindings.contract_version1.3 adds shared_cleanup AFTERcases; rawreport/tasks/
R1P01–08/36cases65CLI unchanged. Structuralowner handlesnullable sharedscope/proof
joins and requiredobservationcoverage/digests; semanticowner handlesmarkerpayload/
revision, add-onlyabsence andexactLF/builtin-onlylisting. Add specifiedpositive/
negativeexamples, keepallguards andexclusivepaths. Rootexecutesall. Earlier
synthetic15/15isnotacceptanceofv1.3, no production/appread authorized.

## Analyst v1.3 case-lifetime ownership labels

namespace_id is a CASE-LIFETIMEownershiplabel, notgloballyunique kernelinodeID:

`CASE_ID + ":" + MEASURED_KERNEL_PID_NAMESPACE`

Suffix exactly pid:[DIGITS], e.g. A01:pid:[4026533000]. Complete labels unique
across36cases; kernel suffixes MAYrepeat acrossdifferentcases. Case-owned capture
association, ops/cleanup/Bindings use complete label; sharedscope staysnull. No
newCapturefield is added. Rootexternallybindseachlabel toexactlyoneactualcase
namespace lifetime anddistinctcontroller/initgenerations, measuredpid_namespace
andnetwork_namespace, processmappings/cleanup. Suffix agreeswithmeasuredevidence.
Secondnamespace lifetimewithinonecase isoutsidefixedprofile, cannotreuseitslabel.
Acceptedtransport self.namespace staysrawkernelvalue; only pluginownershiplabel
changes. No schemafields,CLIbehavior,fixtures or36/65countschange.
