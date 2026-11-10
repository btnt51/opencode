# Public evidence annex v1.2 — M0-R1-CLI-PLUGIN

Supplements consolidated v1.1. R1P01–08,36cases/65CLI and behavior unchanged.
Supersedes broad preflight no-Git wording: no applications or fixture Git setup,
construction/mutation/advance. Accepted bounded read-only baseline Git identity
rev-parse/ls-tree is allowed; reuse identity helper. Not fixture ops/CLI captures.

## Inherited public schemas

Use `rust-m0r1-lifecycle-public-contract.md`, named Identity/Dependency/NativeInput/
Profile/source-record definitions in Identity and build; named Isolation/Cleanup
in isolation/cleanup block, with applicable v1.5 public amendments.

Plugin amendments: identity.profiles exactly source s; no compiled profiles/build
records/artifact manifest in plugin report. Source/local version/channel, ordinary
entrypoint, verified Bun/hash, accepted preload and no compiled defines. Retain
build_configuration_sha256 and identity-manifest binding as reused source-config
provenance, not build proof. Verify actual expanded required source/dependency/
native inputs, never assert old dependency count. Isolation controls unchanged
except already declared C05 CLI-content overlay. Cleanup retains all inherited
fields, retained_artifacts=[], adds namespace_id to process/owned-path records.
Fixture originals are protected inputs, not generated artifacts or cleanup targets.
Gen always measured PID/start identity, never bare PID.

## Root bindings

Root writes after capture AND physical cleanup; freezes bytes/SHA in separate
qualification before independent adjudication. Canonical indent2UTF8JSON+LF,
required ordered fields below. Paths absolute; SHA lowercase64hex; git_oid40/64hex;
nonempty strings and positive integers as named. Evidence is data, not audit code.

```text
Bindings={schema_version:1,task:"M0-R1-CLI-PLUGIN",contract_version:"1.2",
 report:FileBinding,fixture_manifest:FileBinding,reference:Reference,
 artifacts:EvidenceArtifact[],git:GitProof[],cases:CaseProof[],complete:boolean}
FileBinding={path:absolute,sha256}
Reference={baseline_commit:git_oid,tree:git_oid,
 source_manifest:{count:positive_integer,sha256},lockfile_sha256,
 bun:{path:absolute,sha256},tools:{name:nonempty,path:absolute,sha256}[],
 evidence_ids:string[]}
EvidenceArtifact={id:nonempty,path:absolute,sha256,
 kind:"source_identity"|"tool_identity"|"git_objects"|"git_operation"|
 "process_mapping"|"cleanup"}
Gen={pid:positive_integer,start_identity:nonempty_string}
GitProof={case_id,repository_key,revision_a:git_oid,revision_b:git_oid,
 initial_moving:git_oid,b_descends_from_a:boolean,preparation_operation_ids:string[],
 advance_operation_ids:string[],evidence_ids:string[]}
CaseProof={case_id,namespace_id:nonempty,controller_host:Gen,namespace_host:Gen,
 processes:ProcessMapping[],cleanup:PhysicalCleanup,evidence_ids:string[]}
ProcessMapping={role:"cli"|"server"|"git"|"control",capture_id:string|null,
 operation_id:string|null,namespace:Gen,host:Gen,parent_host:Gen|null,
 waitable_by_auditor:boolean}
PhysicalCleanup={processes:{host:Gen,gone:boolean,reaped:boolean|null}[],
 paths:{path:absolute,absent:boolean}[],namespace_gone:boolean,complete:boolean,
 evidence_ids:string[]}
```

All evidence_ids reference unique IDs in same artifacts array, paths only public
root-provided evidence. Qualification binds final bindings SHA; file cannot
authenticate its own producer.

- Report path matches test input, hash exact raw bytes. Fixture path/SHA agree
  across input/report/bindings; hash matches frozen manifest bytes.
- Reference commit/tree/source/lock/Bun agree with verified report identity.
  Actual measured tool evidence includes Bun/Git/Python/unshare/bwrap, deduped
  by name/path. Constants copied from expected inputs are not measurement.
- Exactly one ordered CaseProof per report case, matching case/namespace IDs.
- Every CLI capture has exactly one cli mapping/capture_id; namespace generation
  equals Capture.process_identity, mapped to actual host generation.
- Every run Git op has Git mapping/operation_id; include relevant server/control
  descendants for ownership/cleanup. Null capture/op IDs allowed for descendants.
- Parent links measured; null allowed only at documented audited ownership boundary.
- Git proofs cover every declared repo, matching revisions and operation IDs.
  B ancestry true; no proofs for cases without repos. Prep ops namespace null and
  covered by prep evidence, no case mapping required.
- Physical cleanup covers ALL mapped host generations; gone=true. If waitable,
  reaped=true; otherwise may be null. Paths cover reported owned paths, absent=true;
  exclude protected originals. Every case namespace_gone/cleanup.complete=true.
  Top-level complete=true only when all mandatory root audits succeeded.

Root externally proves real Git objects/ancestry, process/namespace mappings,
descendant containment and physical cleanup. Tester checks bound public data and
consistency; that is not independent physical proof or strict source isolation.
Preflight cases=[], needs no case/runtime Git proofs and cannot qualify36-case run.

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
