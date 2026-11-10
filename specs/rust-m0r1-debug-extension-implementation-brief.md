# Implementation brief v0.3 — debug discovery extension

Task M0-R1-CLI-DEBUG-DISCOVERY. Final21-case expectations and functional-test
writers remain gated until sanitized observations and paired v1.0 briefs.

Pilot v0.2 settles defaults/layering/redaction/missing files/flag rejection, but
not custom JSON/Markdown agents, substitutions, project-disable precedence or
mixed normalization. Full output records must not be guessed.

Own only C/rust/tools/cli-debug/** and C/rust/tools/probe-cli-debug.ts. Preserve
previous discovery support. Accepted lifecycle/plugin/auth helpers read-only.
No tests, application-source changes, apps or builds; ROOT executes everything.

- DBGDISC01: Extend --prepare for exactly E01–E05 in the paired public input
  annex; three E02 subcases yield seven fresh cases. Freeze task/version, IDs,
  literal argv, launch environments, file paths/modes/SHA. No expected outputs.
- DBGDISC02: Retain strict accepted sandbox; pinned source/local Bun
  --no-env-file; private HOME contents with unchanged HOME string; owned
  credentials/models and disabled fetching. No host dotenv/services/credentials/
  models or external requests.
- DBGDISC03: Each fresh case starts ["serve","--service"], authenticated config
  and agent HTTP, ["debug","config"], ["debug","agents"], then both HTTP reads
  again. Preserve complete streams/exit/signal/status/body. Functional failures
  are observations. Server-launch environment owns configuration resolution.
- DBGDISC04: Keep v0.2 report shape; version0.3/extension IDs and separate prior
  discovery reference. Include source/fixture identities, launch environment,
  before/after file hashes, bounds and cleanup. Missing capture, timeout,
  truncation or failed cleanup prevents completion. No functional acceptance.
- DBGDISC05: Physical ownership/generation/path cleanup evidence; retain declared
  artifacts only and preserve existing user work, including native observations.

Technical context: requests in debug agents are unredacted; config presentation
must not mutate those requests. Avoid legacy-only native Markdown frontmatter;
the annex's legacy modes fixture is intentional. Disable-variable subcases use
fresh server state. Preserve P01–P07 support without rerunning their discovery.
P07 parser rejection establishes no healthy explicit-endpoint routing claim.

ROOT verifies inputs against annex, runs preflight/discovery/physical audits and
requests review. Explicitly document any profile selector and prior-input path/
SHA parameters; no implicit host paths. Prior P03 files/environment are immutable
input references, copied with hash links into fresh extension inputs.

Excluded: final qualification, Rust changes, generic artifact validators,
accepted-helper edits, remote config/watching/arbitrary combinations, additional
platforms/channels, full CLI/M0 acceptance and new native M2/M3.
