# Public tester brief v1.2 — M0-R1-CLI-AUTH

Normative: [public annex v1.2](rust-m0r1-auth-public-contract.md). Start with a test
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
with custom:false, as in the annex. This clarifies existing v1.2 behavior.
