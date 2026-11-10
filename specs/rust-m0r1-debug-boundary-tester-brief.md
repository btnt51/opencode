# Public tester brief v0.4.1 — debug discovery boundary

Task M0-R1-CLI-DEBUG-DISCOVERY. Input/report contract0.4.
No unit-test writer in this phase; ROOT checks provenance, fidelity, public
boundary observations and physical cleanup. Final expectations await v1.0.

Corrected public sequence: E04's first HTTP list7defaults, later CLI/HTTP8
(alpha/zeta included, build absent); E05 first7, later10 (nested/leaf, owned,
primary added). Config HTTP unchanged. V02/V03 observe after an explicit
integration request, not whether configuration ever affects agents.

- DBGDISC01: Exactly V01–V03 in the public annex. Immutable prior manifest/file
  references. Only V01's explicit-config env path changes. Contract remains0.4.
- DBGDISC02: Isolated pinned source/local execution, Bun --no-env-file, HOME
  string preserved with contents private; owned inputs only. No host services,
  credentials/models/dotenv or external requests.
- DBGDISC03: Capture every ordered public action in annex; complete HTTP status/
  body, separate CLI stdout/stderr, exit/signal/bounds, source/config hashes
  before/after. Do not omit unsuccessful integration responses.
- DBGDISC04: Version/source/input identity, literal inputs, ordered observations
  and cleanup. Missing capture, unverified identity, timeout/truncation or failed
  cleanup prevents completion. Failed integration cannot be a settled boundary.
- DBGDISC05: Independent ownership and physical process/path cleanup evidence;
  protected inputs and user work unchanged.

Unknown: V01's resolved env/file strings; V02/V03 complete records after the
integration boundary and public plugin states. E01's relative explicit file was
omitted, leaving substitutions unexercised. Unknown results remain observations.

ROOT runs all apps/audits; no test files here. Later tests own only
C/rust/e2e/tests/cli-debug/** and receive revised public expectations/sanitized
observations. Public content has no source diagnosis or internal symbols.
