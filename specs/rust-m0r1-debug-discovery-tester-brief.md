# Public tester brief v0.2 — M0-R1-CLI-DEBUG-DISCOVERY

This phase freezes input provenance/isolation/observation fidelity, not unknown
CLI outputs. No unit-test writer is required for this one-time probe. ROOT's
independent capture checks, physical audits and review suffice. Final functional
testing requires paired v1.0 briefs. Return plan first if later assigned tests.

Public modes: --prepare, --preflight, --discover. ROOT supplies documented paths
for pinned baseline identity, fresh output and owned redaction fixture/hash.
Preflight must not launch the source application.

- DBGDISC01: Exactly P01–P07 with named subcases, literal argv, server-launch
  environment and owned file paths/modes/hashes. Inputs match declared meanings;
  candidate observations cannot supply their own expected behavior.
- DBGDISC02: Source/local Linux, pinned Bun --no-env-file, unchanged HOME string
  with private contents, owned credentials/config/models only. No host services
  or external network.
- DBGDISC03: Independent CLI stdout/stderr bytes, exit/signal, timeout/truncation.
  HTTP request identity and status/body; source/config hashes before/after debug.
- DBGDISC04: Schema/task/version/mode, source identity, fixture hashes, ordered
  probes/actions and cleanup. Command errors are observations. Missing cases/
  streams, timeout, truncation, unverified identity or incomplete cleanup prevents
  complete discovery. Never claim functional pass.
- DBGDISC05: Independently account for owned processes/paths and verify cleanup;
  identify retained artifacts and preserve existing user artifacts.

Required probes:

1. P01 opencode debug without existing server; observe streams/exit/startup.
2. P02 owned opencode serve --service, authenticated config/agent GETs for
   /sandbox/cwd, opencode debug config, opencode debug agents.
3. P03 distinct username markers: global JSON/JSONC, explicit file, ancestor/CWD
   direct JSON/JSONC, ancestor/CWD .opencode JSON/JSONC, inline content. Launch
   environment carries config directory/file/content. Capture complete HTTP,
   config and agent outputs.
4. P04 ROOT hash-frozen redaction matrix: raw config HTTP before/after debug config,
   source hashes unchanged. Sentinels cover string/numeric/null/boolean, nested
   objects, primitive/object arrays, nested headers, safe/credential/query/invalid
   HTTP URLs, FTP and embedded URL text. No blanket sentinel-removal assertion.
5. P05 absent explicit file: observe config HTTP/CLI.
6. P06 fresh malformed-JSONC and missing-file-substitution subcases: HTTP/CLI.
7. P07 debug config --server URL and debug agents --standalone; owned endpoints/
   processes reveal actual routing/startup.

Config HTTP is an entry array; agent HTTP includes location/data. Exact default
records/order/format/errors/flags await sanitized ROOT observations. Existing auth
qualification supplies broader authentication boundaries without duplication.

ROOT alone runs apps/audits. No tests in this phase. Later tests own only
C/rust/e2e/tests/cli-debug/** and receive revised public brief in fresh context;
no production browsing/introspection or accepted-test edits. Role limits are
behavioral, not strict OS isolation. This brief contains only public inputs,
observable results and operation constraints.
