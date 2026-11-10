# Public contract v1.1 — M0-R1-CLI-PLUGIN

Consolidated analyst v1.0 observable rules and v1.1 transport/fixtures. R1P01–08.
Pinned baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Accepted Linux
source/local execution and containment from lifecycle v1.5 apply: private HOME
contents with original HOME string/UID, private loopback, real owned server,
source startup preload, bounded streams, generation-owned cleanup. No compiled
build required. No host service/credentials/dotenv/network/models.

## Preparation and freeze

Root executes `<BUN> --no-env-file ABS/cli-plugin/prepare.ts --output ABS_DIRECTORY`.
Directory must already exist, be empty, owned,0700, without symlink components,
outside baseline/protected inputs. No application invocation. Preparation creates
owned files, real Git repositories/A/B objects and declared synthetic cache seeds;
records actual Git operations; writes canonical manifest.json LAST; prints
indent-two JSON plus LF: `{fixture_manifest:{path:ABS_DIRECTORY/manifest.json,
sha256:LOWERCASE_SHA256}}` (ordinary JSON quoted keys).

Invalid arguments: exit2, empty stdout, exact stderr
`usage: prepare.ts --output <absolute-directory>` plus LF. Preparation/config
failure: exit1, empty stdout, concise diagnostic, no successful publication.
Root preserves logs and freezes manifest path/digest, preparation source and
fixture bytes BEFORE any app. Run cannot replace freeze or infer expectations.

## Controller

`<BUN> --no-env-file ABS/probe-cli-plugin.ts --preflight|--run`

Exactly one mode. Missing/duplicate/combined/unknown args: exit2, empty stdout,
stderr `usage: probe-cli-plugin.ts --preflight|--run` plus LF.
Required env, validated in order before identity/content adjudication:

1. OPENCODE_M0L_BASELINE_ROOT
2. OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST
3. OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST
4. OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256

Manifest absolute/readable/regular/non-symlink; SHA lowercase64hex. Missing/empty
values: configuration_missing. Invalid paths/SHA syntax: configuration_invalid.
Digest/schema/fixture-binding/byte mismatch: fixture_unverified. Existing accepted
baseline/identity failure rules/precedence apply. Do not invent verified identity.

Preflight verifies frozen inputs and accepted containment controls, no Git,
fixture construction or app, cases=[]. Run copies each frozen fixture into fresh
independent namespace/state; originals unchanged. Only repository mutation is
declared copied moving ref A→frozenB. No new commits/source/expected values,
network or unreported app invocations.

Canonical indent-two UTF8 JSON+LF, stderr empty. Ordered top-level fields:
`schema_version,task,mode,status,failure_code,identity,isolation,fixture_manifest,
cases,cleanup,limitations`. schema_version1, task M0-R1-CLI-PLUGIN,
mode preflight|run, status complete|blocked|incomplete. Exit0 means capture AND
cleanup complete; exit1 blocked/incomplete, not semantic acceptance.
fixture_manifest null until verified, then `{path,sha256}`. Accepted identity,
isolation, capture/cleanup failure contracts and limits apply; fixture_unverified
is an additional pre-capture failure. Ordered limitations:

```text
raw_capture_only
semantic_adjudication_required
thirdparty_transitive_file_content_not_fully_qualified
linux_source_local_owned_fixture_profile_only
seeded_registry_hit_is_not_registry_installation
remote_registry_and_remote_git_resolution_unqualified
legacy_plugin_api_effect_lifecycle_and_tui_rendering_unqualified
rust_cli_parity_unqualified
full_m0_remains_open
```

## Frozen fixture schema

Required ordered fields; arrays preserve declared order; digests lowercase SHA256;
git_oid genuine40/64hex Git commit ID. Absolute paths are private owned paths.

```text
Manifest={schema_version:1,task:"M0-R1-CLI-PLUGIN",baseline_commit:PIN,
 fixtures:Fixture[],preparation_operations:GitOperation[]}
Fixture={case_id,provenance:"owned_synthetic",files:FileInput[],
 repositories:Repository[],packages:Package[],config_files:string[],
 marker_files:string[],steps:StepInput[]}
FileInput={source_path:absolute,sandbox_path:absolute,mode:integer,
 sha256,origin:"owned_synthetic"|"baseline_copy"}
Repository={key,source_path:absolute,sandbox_path:absolute,revision_a:git_oid,
 revision_b:git_oid,initial_moving:git_oid,files_a:{path,sha256}[],
 files_b:{path,sha256}[]}
Package={key,name,id:string|null,runtime:"server"|"tui"|"dual"|"none"|"invalid",
 target,preparation:"cold"|"seeded_installed",repository_key:string|null,
 version:string|null,revision:git_oid|null,options:object,
 server_path:absolute|null,tui_directory:absolute|null}
StepInput={id,argv:string[],
 advance_before:{repository_key,from:git_oid,to:git_oid}|null}
```

config_files/marker_files enumerate every observed path including absent ones;
omitted input files are absent. files binds all consumed immutable inputs,
including repositories/cache seeds. Source paths are preparation data, never
production access for tester. For baseline_copy root supplies original path/blob/
digest provenance. Seeds are explicitly synthetic installed fixtures, never
published bytes or installation coverage. Declared identity matches contents.
Root verifies A/B objects/content, B descends from A, initial moving=A.
Tester checks declarations and evidence consistency, not independent Git proof.

## Package layout and markers

Dependency-free owned manifests have name below, version1.0.0, type module,
exports as below; no dependencies/scripts/hooks/external URLs. Genuine Promise
V2 default definition: `{id:string,setup(context):void|cleanup|Promise<void|cleanup>}`.

| Key | Name | Exports | ID |
| --- | --- | --- | --- |
| S | fixture-server | ./server→./server.js | fixture.server |
| T | fixture-tui | ./tui→./tui.js | null |
| D | fixture-dual | both above | fixture.dual |
| N | fixture-no-entrypoint | ./rpc→./rpc.js | null |
| F | fixture-invalid | ./server→./server.js; default={} | null |
| Q | fixture-seeded | ./server→./server.js | fixture.seeded |
| J | fixture-javascript | ./server→./server.js | fixture.javascript |
| TS | fixture-typescript | ./server→./server.ts | fixture.typescript |

S/T/D/N/F repos: /sandbox/git/<lowercase-key>. Targets exactly
git+file:///sandbox/git/<key>#<revision_a> or #moving as declared.
Q target fixture-seeded@1.0.0. U target fixture-uninstalled@latest, only CLI config,
no installation. J/TS dirs /sandbox/fixtures/j and /sandbox/fixtures/ts.
Server setup writes /sandbox/markers/<key>.json, canonical indent-two JSON+LF,
ordered `{id:DECLARED_ID,revision:"a",options:{}}`; B revision b. J/TS revision a.
No cleanup marker required. TUI evaluation would write <key>-tui.json canonical
`{evaluated:true}`; MUST remain absent. Default options{}; C03 tag kept; L02
J tag js/TS tag ts. Expected targets/options never inferred from captured output.

## Observable rules

Every message form ends LF. Ordinary successes exit0/empty stderr; declared
failures exit1. Do not freeze framework/private stack formatting unless specified.

- plugin alone prints group help, zero, no mutation.
- Add rejects ./local, file:/sandbox/local and tarball URL with
  `Plugin target must be an npm registry package or Git package specifier`.
- Real registry/Git specs accepted. Server entrypoint wins over TUI. Neither:
  `Plugin package has no server or TUI entrypoint: TARGET`.
- Server config first existing regular file in G/opencode.json,
  G/opencode.jsonc, G/.opencode/opencode.json, G/.opencode/opencode.jsonc;
  default G/opencode.json. G=/sandbox/config, W=/sandbox/cwd, M=/sandbox/markers.
- Server add: `Plugin "TARGET" installed and added to PATH`. Exact string/object
  package duplicate: `Plugin "TARGET" is already configured in PATH`;
  preserve original bytes/options. TUI add, including repeats:
  `TUI plugin "TARGET" installed and added to G/cli.json`; only one matching entry.
- Server add/remove preserve unrelated values/JSONC comments. Bad JSON/root:
  `Invalid global configuration: PATH`. Nonarray plugins:
  `Invalid plugins configuration: PATH`. Failed validation preserves bytes.
- Remove ALL exact string/object matches in both server/CLI arrays, unrelated
  values/comments retained. `Plugin "TARGET" removed from PATHS`, server then CLI;
  otherwise `Plugin "TARGET" is not configured`. Do not create absent server config.
- List empty: `No plugins found`. Otherwise ID, VERSION, SOURCE columns separated
  by two spaces, first two padded to max header/data width, rows ID then source.
  Missing ID/version -, local version local,40/64hex abbreviated7chars.
  Local server source=manifest.server_path; TUI-only source=tui_directory;
  package source=exact target. Git version=frozen installed revision[:7]; Q1.0.0.
- Builtins excluded unless --builtin; builtin version -, source builtin, at least
  opencode.plan. TUI-only ID -. Duplicate TUI collapse; dual package one row.
  Configured/discovered local TUI directories show dir paths, standalone TUI
  files are not directory discovery entries. Never evaluate TUI entrypoints.
- Check package rows under Server then TUI, each `  NAME VERSION (current)` or
  `(update available)` or `(check failed)`; absent version omits its token.
  Local/builtin excluded. Empty: `No package plugins found`. Unknown selected
  check/update: `Plugin is not configured: TARGET`.
- No outdated update: `No plugin updates available`. Success:
  `Updated Server plugin "NAME"` or `Updated TUI plugin "NAME"`.
- Missing mutable TUI installation: check failed, exit1. Update stderr contains
  `Failed to check TUI plugin "TARGET":` and cause
  `Package is not installed: TARGET`; stdout `No plugin updates available`,exit1.
- Failed F immutable server definition: add ordinary success; list ordinary row,
  ID -, A[:7], F target, exit0/empty stderr, no failure annotation. Check F:
  stdout `Server\n  TARGET AAAAAAA (check failed)\n`,exit1/empty stderr.

## Captures and operations

```text
Case={id,fixture,namespace_id,steps:Capture[],operations:Operation[]}
Capture={id,argv:string[],qualification:"unproven",stdout_base64,stderr_base64,
 exit_code:integer|null,signal:string|null,timed_out:boolean,output_limited:boolean,
 elapsed_ms:nonnegative_integer,process_identity:{pid:positive,start_identity:nonempty},
 before:Snapshot,after:Snapshot}
Snapshot={files:{path:absolute,mode:integer|null,bytes_base64:string|null,
 sha256:lowercase_sha256|null}[]}
GitOperation={id,case_id,phase:"prepare"|"run",namespace_id:string|null,kind:"git",
 argv:string[],cwd:absolute,process_identity:{pid:positive,start_identity:nonempty},
 exit_code:integer,stdout_base64,stderr_base64,elapsed_ms:nonnegative_integer,
 repository_key,before_revision:git_oid|null,after_revision:git_oid|null}
MarkerObservation={id,case_id,phase:"run",namespace_id,kind:"marker_wait",path:absolute,
 expected_sha256,observed_sha256:lowercase_sha256|null,elapsed_ms:nonnegative_integer}
Operation=GitOperation|MarkerObservation
```

Every capture has both snapshots with exactly sorted union(config_files,marker_files).
Absent file: mode/bytes/sha all null. Hash exact bytes. IDs CASE-NN starting01.
Wait up to5s for declared async activation marker before after-snapshot; record
observation and truthful result even if absent. No invented success/extra CLI poll.
Prepare Git records namespace null; run records match case namespace. A→B uses
genuine ref change and records actual before/after revisions; B already frozen.
Cleanup accepted fields plus namespace_id on process/owned-path records. Captured
process/run operations and server/Git descendants belong to case cleanup. Inputs
readonly; only per-run copies removed. Root attests ownership/physical absence.

## Ordered matrix:36cases,65CLI

Each scenario starts fresh. Semicolons are captured CLI invocations; Git advance
is a separate operation. All unrelated configuration absent. C01/C04 expanded
cases entirely replace former groups; indices follow table order.

| ID | Captures | Inputs/actions and expected result |
| --- | ---: | --- |
| P01 | 1 | plugin group help; no config change |
| A01 | 3 | Cold add S#A; repeat; list. Server admission, duplicate, one row, marker a |
| A02 | 3 | Cold add T#A; repeat; list. TUI messages, one entry/row, no TUI marker |
| A03 | 2 | Cold add D#A; list. Server chosen, CLI config absent, one row, setup marker |
| A04 | 1 | Cold add N#A. No-entrypoint error, no config admission |
| A05 | 3 | Add ./local; file:/sandbox/local; https://example.invalid/plugin.tgz. Rejected before admission |
| A06 | 1 | Add absent owned local-Git repo. Install failure/no admission, no network; stack not oracle |
| A07 | 2 | Add Q@1.0.0; list. Seed hit and real setup, labelled seeded provenance |
| C01-01 | 1 | Only G/opencode.json exists; add S#A selects it |
| C01-02 | 1 | Only G/opencode.jsonc exists; add selects it |
| C01-03 | 1 | Only G/.opencode/opencode.json exists; add selects it |
| C01-04 | 1 | Only G/.opencode/opencode.jsonc exists; add selects it |
| C02 | 1 | All4 exist; add S#A changes only G/opencode.json, preserves comments/unrelated values |
| C03 | 2 | Existing object S#A/options tag kept; add; list. Duplicate, bytes/options unchanged, marker tag kept |
| C04-01 | 1 | Selected config `{`+LF; add fails global validation, bytes unchanged |
| C04-02 | 1 | Selected config []; same |
| C04-03 | 1 | Selected config null; same |
| C04-04 | 1 | Selected config plugins={}; add fails plugins validation |
| C04-05 | 1 | Selected config plugins="x"; same |
| C05 | 1 | cli.json contains T#A; OPENCODE_CLI_CONFIG_CONTENT={plugins:[]}; list excludes T/disk unchanged; explicit child allowlist extension |
| R01 | 1 | Remove fixture-absent@1.0.0, no config; not-configured, config absent |
| R02 | 1 | Server/CLI JSONC arrays duplicate string/object fixture-remove@1.0.0 plus unrelated; remove all matches, both paths, comments preserved |
| R03 | 2 | Server-only fixture-remove match; remove; repeat. Removed then not-configured |
| R04 | 1 | TUI-only fixture-remove match; remove; only CLI path |
| R05 | 1 | Malformed selected server config; remove fixture-remove; validation failure, CLI unchanged |
| L01 | 1 | Empty; list No plugins found |
| L02 | 1 | Local J/TS dirs configured with tags js/ts; list IDs/local/server paths, real markers/options |
| L03 | 1 | Owned global/project plugins dirs: TUI-only directory and unrelated standalone file; list one directory row/file ignored/no evaluation |
| L04 | 2 | Empty external config; list; list --builtin. Empty then builtin rows incl opencode.plan |
| K01 | 2 | Only local J; check; update. No package/no updates |
| K02 | 4 | S#A/T#A configured+installed; check all; check S; check T; update all. Current, A[:7], no updates |
| K03 | 2 | Only U in CLI config, absent install; check U; update U. Missing-installation failures |
| K04 | 2 | Empty; check fixture-absent@1.0.0; update same. Unknown selections |
| U01 | 6 | Cold add S#moving; check current; advance A→B; check outdated; update selected; check current; list. Installed B/marker b, target unchanged |
| U02 | 6 | Same T#moving; installed B, no TUI evaluation |
| E01 | 3 | Add F#A; list; check F. Admission success, ordinary failed row, check failed1 |

Fixtures with existing installations declare seeded_installed; only explicit cold
adds establish installation. Removal needs no installed package. Root separately
binds actual Git prep/advance, source identity, namespace/process and cleanup proof.

Remote registry cold install/metadata/ranges, remote Git/auth, network update
failure/rollback, broad config inheritance, other platforms/channels, Effect
callbacks/finalizers, TUI execution/rendering, legacy APIs and Rust remain open.
