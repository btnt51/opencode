# Implementation brief v1.2 — M0-R1-CLI-AUTH

Frozen public contract: [annex v1.2](rust-m0r1-auth-public-contract.md).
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
with custom:false, as in the annex. This clarifies existing v1.2 behavior.
