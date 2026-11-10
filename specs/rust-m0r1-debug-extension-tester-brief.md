# Public tester brief v0.3 — debug discovery extension

Task M0-R1-CLI-DEBUG-DISCOVERY. No functional test writer in discovery; ROOT
checks prepared inputs, fidelity and physical cleanup. Final output expectations
await sanitized observations and paired v1.0 briefs.

Modes: --prepare/--preflight/--discover. Public commands: opencode serve --service,
debug config, debug agents. Authenticated GET /api/config and /api/agent use
location[directory]=/sandbox/cwd.

- DBGDISC01: Exactly seven fresh cases: E01, E02-new/E02-legacy/E02-precedence,
  E03, E04, E05. Prepared inputs/env/paths/hashes match public annex. Outputs
  cannot derive their own expected behavior.
- DBGDISC02: Pinned source/local Linux, Bun --no-env-file, preserved HOME string
  with private contents, owned config/credentials/models only; no host services
  or external network.
- DBGDISC03: Each case records server, config/agent HTTP before commands, both
  debug CLI calls, both HTTP reads afterward, and config-file hashes before/
  after. Complete independent streams/exits/signals/status/body include errors.
- DBGDISC04: Versioned source/input identity, ordered case/action IDs, literal
  inputs, observations, bounds and cleanup. Missing capture, timeout/truncation,
  unverified identity or incomplete cleanup prevents completion.
- DBGDISC05: Independently account for owned processes/paths and cleanup;
  protected inputs and user artifacts remain unchanged.

Pilot known behavior: successful JSON uses two-space indentation plus LF; config
retains entries; agents are ID-sorted. Config redaction is presentation-only and
does not apply to agent output. Missing explicit files/malformed JSONC are omitted
successfully; missing file substitution gives HTTP500/empty body and CLI1/empty
stdout/public diagnostic ClientError: UnexpectedStatus: 500. Tested --server and
--standalone debug flags are parser errors.

Observe unknown custom-agent full records/overlays, Markdown, config-directory/
relative-file handling, substitutions, disable precedence and mixed invalid/
unknown/security/legacy fields. Supply only sanitized public observations to
future testers. Later tests own C/rust/e2e/tests/cli-debug/** only; no production
inspection, accepted-test changes or application runs. ROOT runs all checks.
Role limits are behavioral, not strict OS isolation.
