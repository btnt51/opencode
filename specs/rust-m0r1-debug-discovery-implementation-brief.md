# Implementation brief v0.2 — M0-R1-CLI-DEBUG-DISCOVERY

Supersedes v0.1's writer gate only for discovery tooling. Implementer may write
this adapter now. Final functional capture, expected-output fixtures and tests
remain gated until ROOT observations and paired v1.0 briefs.

Own only C/rust/tools/cli-debug/** and C/rust/tools/probe-cli-debug.ts. No tests,
accepted-helper or application-source edits, builds or application execution.
ROOT runs everything. Reuse accepted strict sandbox helpers read-only.

Modes: --prepare, --preflight, --discover. Document explicit environment variables
for baseline root, lifecycle identity manifest, new owned output and ROOT-saved
redaction payload/SHA. No implicit host paths.

- DBGDISC01: Prepare exactly seven probes below. Freeze manifest version, baseline
  3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, case/subcase IDs, literal argv,
  server-launch environment, file paths/modes/SHA and input meanings. Exclusively
  create preparation outputs. Never derive expected CLI bytes from observations.
- DBGDISC02: HOME string preserved, contents hidden. Pinned source/local Bun with
  --no-env-file, accepted preload and entrypoint. Fresh owned config/data/CWD;
  model fetching disabled with owned model data. No host dotenv/credentials/
  services/models or external requests.
- DBGDISC03: Preserve CLI stdout/stderr bytes, exit/signal, timeout/truncation;
  HTTP method/URL/status/body; server launches/environment; input/config hashes
  before/after. Preflight verifies identity/fixtures/isolation without source CLI.
- DBGDISC04: JSON report has schema/task/version/mode/status/failure_code,
  identity/manifest hashes, isolation, ordered probes/actions and cleanup. Stable
  action ID/kind, literal inputs and observations. Separate infrastructure success
  from command outcomes. Unknown command errors are data; missing capture,
  timeout/truncation or failed cleanup makes discovery incomplete.
- DBGDISC05: Record owned generations and all generated physical paths, cleanup
  and declared retained artifacts through accepted audit boundaries. Preserve all
  existing work, especially untracked native-instructions/baseline-observations.json.

Seven-probe catalog:

1. P01 fresh: ["debug"], streams/exit and startup effects.
2. P02 ["serve","--service"], authenticated config/agent GET for /sandbox/cwd,
   ["debug","config"], ["debug","agents"]. Complete defaults/wrappers/order.
3. P03 layered configuration: distinct username markers in global JSON/JSONC,
   explicit file, /sandbox and /sandbox/cwd direct JSON/JSONC, their .opencode
   JSON/JSONC, and inline content. Set OPENCODE_CONFIG, OPENCODE_CONFIG_CONTENT
   and config directory BEFORE server launch. Capture config HTTP/CLI and agents.
4. P04 hash-frozen ROOT provider-body redaction matrix verbatim. Config GET before/
   after debug config; input/config hashes unchanged.
5. P05 absent explicit config file in server-launch OPENCODE_CONFIG; HTTP/CLI.
6. P06 fresh separate malformed-JSONC and missing-{file:...} subcases; HTTP/CLI.
7. P07 owned managed server plus distinct owned explicit endpoint:
   ["debug","config","--server",URL], separately ["debug","agents","--standalone"].
   Observe routing/startup; do not assume Auth handler flag semantics.

Config HTTP returns entry array; agent HTTP includes location/data. Configuration
environment belongs to server launch. Presentation redaction has numeric/array/
non-HTTP limits; only owned sentinels. ROOT runs probes, independent physical
audits, canonical checks and review before v1.0 revision. No qualification claim.
