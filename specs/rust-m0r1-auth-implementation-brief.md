# Implementation brief v1.5 — M0-R1-CLI-AUTH

Frozen public contract: [annex v1.5](rust-m0r1-auth-public-contract.md).
Deliverable: whole auth-family reference qualification in the fixed88-case offline
Linux profile. Tooling/capture alone is insufficient. Native Rust parity, full
CLI and M0 remain open. No new M2/M3 functionality.

- AUTH01: verify baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a,
  runtime/dependencies, fixtures and immutable inputs. Preserve actual HOME with
  private empty contents; sanitize env, disable dotenv; exclude host services,
  credentials and external networking.
- AUTH02: bare auth and exact default/JSON inventories: empty/stored/env/mixed.
- AUTH03: integration/account resolution, normalization/ambiguity, switching,
  inactive/active/last-account removal/fallback and unrelated-account preservation.
- AUTH04: terminal key, local command, OAuth auto/code, typed forms/defaults/
  conditions, validation/failures and distinct prompt/polling cancellation.
- AUTH05: standalone and explicit owned-server behavior, authentication/transport/
  conflicting flags and loopback well-known discovery.
- AUTH06: all finite catalog transitions, bounded raw CLI/PTY/HTTP, operation-origin
  aliases, input-derived expectations, immutable provenance and complete cleanup.

Reuse accepted lifecycle containment/execution/provenance/cleanup without edits.
Private technical references: root-owned discovery programs under
rust/target/qualification/auth-discovery-phase{1,2,3}.py, fixtures-v3 and semantic
observations. These are discovery scaffolding, not production APIs. Configure
plugins as directories with package.json/server.js; files are dropped before
admission. Public model-default readiness precedes inventory. Public APIs supply
account state; fixture callback markers witness typed answers. No DB inspection
or application interception. Pending polling cancellation exits0/Canceled;
prompt cancellation130/Cancelled. Code rejection is exit1/UnexpectedStatus:500.
Explicit password variable OPENCODE_PASSWORD; legacy OPENCODE_SERVER_PASSWORD
fallback, primary wins. Never serialize service passwords.

Implementer owns ONLY C/rust/tools/cli-auth/** and C/rust/tools/probe-cli-auth.ts.
Tester owns ONLY C/rust/e2e/tests/cli-auth/**. Root owns fixtures/manifest/oracle,
briefs/evidence/docs, all applications/builds/tests/Git. You are not alone: preserve
others' edits and adapt to them. Accepted helpers/artifacts and untracked
native-instructions observations are immutable. No production application edits.
Agents may execute only read-only file/static inspection, never apps/tests/builds.

Completion: all88 actual cases independently adjudicated, no skip/timeout/limit;
provenance/preservation/cleanup pass; affected accepted regressions and canonical
bun run check pass; reviewer CLEAR against both briefs/final diff. Root freezes
fixture manifest before actual capture. Missing case/gate keeps deliverable open.

N04/N05 use empty-account fixtures and still require the omitted credential
argument. F17 uses explicit options [{value:"a",label:"A"},{value:"b",label:"B"}]
with custom:false, as in the annex. This clarifies existing v1.5 behavior.

Artifact schema v1.5 in the public annex is normative: ordered manifest actions;
report case.steps CLI only/case.operations HTTP/server only, sequence_index joins;
aliases only case.aliases, exact raw manifest-byte SHA, explicit expected-output/
state/file shapes and process mappings/cleanup. No perCLI operations. All88
behavior cases unchanged. Producer flags require independent root physicalaudit.

Authenticated inventories preserve integration display-name ordering. A01 checks
the declared help fragments in order. Successful switch/logout actions require
their stable success diagnostic and Done, alongside account-state assertions.
Empty logical substring arrays are structurally valid; case-specific required
diagnostics remain mandatory. See the shared annex clarification below.

Apply the annex case-specific input exceptions, complete-response alias pointers,
authenticated-inventory projection, declared substitutions and infrastructure
allowance. Validate every frozen expectation against the public catalog before
adjudicating captures. See the consolidated v1.5 clarification in the annex.

PTY input is binary: CR is frozen Enter; LF output formatting is not keyboard
input. Match declared bytes, prompt boundaries and ordering. Public annex has
the complete15-case PTY table.

For v1.5 preserve each auxiliary child generation and establish its owner
reference through verified parentage; equality applies only to the CLI/server
actor itself. Correct controlled-server expected result to130/null.
Preserve failedv1.3/r2; newfrozenv1.5 inputs/full88rerun required. No oldreport
may be rebound to replacement expectations.

Auxiliary ownership uses ancestry, not necessarily immediate parenthood. Follow
parent_host links keyed by complete host generation (pid,start_identity) through
reported mappings until the referenced CLI/server actor. Child/owner generations
need not match, nor must the immediate parent be the owner. Intermediate links
require explicit generation-aware evidence; cycles, conflicts and invented or
missing links reject the association.

Child streams and CLI streams are distinct. Authentication-command progress and
nonzero-exit diagnostics are rendered on CLI stdout. C02 requires Owned
authentication progress before success messages on CLI stdout, with empty CLI
stderr. A child's stderr is not the CLI's stderr. Validate CLI channels against
frozen OutputExpectation and catalog; declared auth-list connection errors and
server/standalone conflict use CLI stderr. Keys/grants never appear in either.

Collect ALL independently assessable case/action failures, not only server
outcomes. Continue independent cases/checks while retaining every failure.
Prerequisite failures remain failures and cannot produce passing dependent
checks. Any mandatory failure keeps the overall result failing. All88cases,
frozen inputs and expected outcomes remain unchanged.

Explicit-server authentication includes a successful credentialed CLI account
read. E01/E02 preserve the pinned generic diagnostic for denied health requests;
E02 additionally proves correct-password access to the same real service.
E02 seeds A then wrong+correct explicit JSON lists, preserving A afterboth.
Version1.5 corpus:88cases,93CLI,86server launches,397HTTP,77aliases,880files.
All prior reports/inputs stayunchanged; newfrozeninputs/full88rerun required.
