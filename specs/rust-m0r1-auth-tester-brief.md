# Public tester brief v1.5 — M0-R1-CLI-AUTH

Normative: [public annex v1.5](rust-m0r1-auth-public-contract.md). Start with a test
plan. Whole fixed88-case offline Linux auth-family reference, requirements
AUTH01–AUTH06; no production imports, source/search/introspection or launches.
Read only this brief, annex, owned fixture inputs and supplied evidence.

- AUTH01: pinned baseline/runtime/fixture identity; isolated execution; complete
  owned process-generation/path cleanup. No host credentials/dotenv/services or
  external network.
- AUTH02: bare auth0/help stdout/empty stderr. Empty list exactly
  No authenticated integrations+LF; empty JSON []+LF. JSON authenticated entries
  have id/name/connections; stored connection type credential,id,label,method
  key|oauth; env connection type env,name. Exact table/JSON formatting in annex.
  Key/grant values never leak.
- AUTH03: IDs/names/labels resolve as declared. Missing/ambiguous fails. Switch
  changes active-first order, preserves membership. Logout removes only selected,
  applies fallback, preserves unrelated accounts.
- AUTH04: key/code require terminal; command/auto can succeed without one. Exact
  typed answer marker witnesses. Invalid forms never authorize/add accounts.
  Prompt cancel130/Cancelled; pending OAuth/command cancel0/Canceled; no account.
  Code rejection1/Authentication failed/UnexpectedStatus: 500, empty stderr.
- AUTH05: correct owned endpoint credentials work; absent/wrong/unreachable/
  conflicting flags fail. Standalone persistence and loopback discovery positive.
- AUTH06: every88case/declared transition. Missing evidence/alias inconsistency/
  timeout/truncation/skip/cleanup failure rejects qualification. Raw capture
  status alone insufficient. Stable logical output separate from raw animations;
  exact JSON/table bytes independently checked. Inputs freeze expected labels,
  keys/answers/membership/order; generated IDs are identity references only.

Own ONLY C/rust/e2e/tests/cli-auth/**. You are not alone; preserve others' edits.
No application launches; root executes all checks. Return plan first, then write
independent validators/tests, including synthetic evidence rejection examples.
Role/source restrictions are behavioral, not strict OS isolation.

Root test invocation from C/rust/e2e:
/usr/bin/python3 -I -B -m unittest discover -s tests/cli-auth -p 'test_*.py'
Inputs OPENCODE_M0R1_AUTH_REPORT, OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST,
OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256. Missing required actual evidence must
not silently skip/accept. Agents may execute only read-only/static inspection;
root runs Python tests/apps/builds. No production source inspection.

Acceptance requires full88case evidence, preservation/cleanup, required checks
and final review; native Rust parity/full CLI/M0 remain open.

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

Validate auxiliary ownership through generation-aware parentage and child
cleanup, allowing child generation to differ from its owner; apply prospectively
to v1.5. Require controlled-server outcome130/null and aggregate independent
failures without weakening rejection.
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
