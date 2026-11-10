# M0-R1 CLI lifecycle — implementation in progress

The preceding service reference block is accepted in68ea4595c8 (continuation)
and2c2f482f14 (root docs). Next work stays in M0-R1 and tests real owned service
lifecycle, not another domain or new native M3 feature.

Settled paired v1.4 contract requires32scenarios/130CLIchildren, genuine source-local and two
offline dev9.8.7/dev9.8.8 compiled profiles, active configuration, election,
failure/recovery, owned persistent-PTY cleanup and version-aware restart.
Exact public stage/schema contract is settled. Root first executes preflight and
nonexecuting BUILD; independently verified/frozen artifacts are required before
any of the32scenarios. Source and compiled profiles have distinct preload rules.
Preflight-r3 passed all13 isolation controls (report SHA256
beb5a4c9da7f08e8493926f2de434cbfc24badc3a2ed1eb105d6169d2d7946a6).
Independent same-host PID-namespace audit checked1019 disposable paths and11
process generations: all absent, no audit errors. Two earlier preflights failed
before application/build execution; analyst rechecked capability handoff and the
owner corrected it. No compilation or OpenCode execution has occurred yet.

Frozen static identity covers7908 source records,3350 resolved dependency
records and5 native inputs. Build configuration SHA256 is
b379e6023de5215a6987ca205a7b331b1f3cb0fa0f1c725625e6fed5541ebbea.
Strict/lint and canonical checks passed before the latest affected correction.
Independent saved identity/preflight checks passed2/2; four CLI argument/config
guards passed. BUILD-prefix review found a production graph-verification gap and
three public oracle issues. Corrections passed affected review; the independent
BUILD/preflight prefix passed8/8 without skips. Actual binary byte hashing remains
a separate coordinator post-build check. First BUILD attempt failed before compilation: Bun rejected a present undefined
executablePath option. No artifacts were published; same-namespace cleanup audit
confirmed1051 paths/14 generations absent. Owner omitted the optional argument,
matching the pinned official build invocation. Strict/lint/canonical and affected
review passed again. Retry succeeded: two builds, no cases,13 controls passed,
117.422 seconds. Each binary is186960168 bytes. Root verified actual binary hashes
against manifest/profile/retained records and3888 unique consumed inputs against
actual bytes, including1350 Git-bound workspace records per build. The required
simulation graph is present and the prohibited PNG input absent. Independent
BUILD suite passed9/9, no skips. Same-namespace cleanup audit confirmed1082 paths
and17 process generations absent. All45 preserved accepted artifacts unchanged.
Generated binaries have not been run.

Durable summary: rust-m0r1-lifecycle-build-preparation.json. Artifact manifest
SHA256:1f9ff8fdc3c998dabe06f8ff1e47ff884f5abfaf724ffdd3e75f26e6a4ec9b87.
This closes the isolated build preparation gate only; it does not accept runtime
lifecycle, CLI parity or M0. Next remains this same CLI deliverable: persistent
scenario execution, strict run artifact validation, independent runtime oracle,
and the real32scenario/130child matrix.
The full32/130 runtime validator and persistent scenario implementation remain
unfinished. This is preparatory evidence, not lifecycle-profile acceptance.

Source startup does not propagate Bun define flags; using source9.8.7/dev as
though the child retained them would misrepresent the baseline. Source uses
genuine local fallbacks. Compiled binaries must genuinely preserve definitions
through self-reexec; successful offline builds are mandatory, not optional.
The official API-only skip-web-UI profile provides an empty archive without a
web build; installed native inputs appear statically available.

45 previous accepted artifacts are frozen before any production writers. New
runner paths are separate; old controller/identity/supervisor must stay unchanged.
Private loopback/PID namespace persists across each scenario's CLI children.
No real user service, credentials, dotenv or external network/model requests.

Full CLI/M0 and the original Rust+JS-plugin migration remain open.
