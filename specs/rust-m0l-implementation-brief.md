# Implementation brief v1.6 — M0L official source startup

Task M0L01–08. Normative public companion: rust-m0l-public-contract.md, including
v1.3–v1.6 amendments. Supersedes earlier conflicting startup clauses.

M0L01: Execute unchanged pinned packages/cli/src/index.ts at
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a with absolute Bun and --no-env-file.
Verify all 7,908 tracked entries (7,816 regular, 34 executable, 58 symlinks), bytes,
executable modes and symlink target text. Private read-only projection at original
absolute baseline path excludes .git/untracked content. Actual workspace identities
come from verified manifests; reject escapes even under node_modules. Missing own
version permits null only for a matching verified workspace manifest; present
invalid versions fail. External package identity comes from its owning installed
package manifest, not optional subpath metadata; external version is mandatory.

Official startup: follow v1.6 application-only read-only configuration mounts
and dependency alias exactly. Auto-discover official configs from private cwd;
no explicit config/tsconfig overrides or extra preload flags. Record source/effective
paths, config hashes and alias provenance using exact v1.6 build_profile. Required
preload and @tsconfig/bun/tsconfig.json dependency identities remain; never execute
preload while establishing identity. Root harmless profile fixture must pass first.

M0L02: All twelve harmless controls precede every application/preload execution.
Controls have no application config, tsconfig override or preload. Outer unshare
user/map-current-user/net, inner bwrap user/IPC/PID/UTS, die-with-parent, cap-drop ALL;
never bwrap --unshare-net. Missing/unverified identity or failed controls block.
M0L03: Preserve HOME/UID; private fresh home/XDG/config/test-home/tmp/run/cwd for
every case; derived PWD. Exactly sixteen allowed environment names, no credentials
or dotenv. Only verified projection, explicit dependency trees and necessary
runtime inputs accessible; no broad checkout bind. Create approved empty overlay
mountpoints only. mounts.writable reports actual sorted unique bind destinations.
M0L04: Exactly 28 companion help/invalid cases; no valid handlers/service/providers.
M0L05: Exact raw base64 streams and observed termination; every result unproven.
M0L06: Exact companion CLI/schema/canonical JSON/errors and precedence.
M0L07: Closed stdin, 15-second process deadline, 1 MiB per stream; stop/reap owned
PID/start generations including detached descendants. cleanup owns projection and
all case backing paths; external inputs untouched. Cleanup failure overrides.
M0L08: Preserve accepted files; phase-2 paired adjudication remains mandatory.

Own only rust/tools/probe-cli-runtime.ts and rust/tools/cli-runtime/**. You are not
alone; preserve others. No tests/docs/application/native/generated edits. Root owns
all runtime execution; author static/type/lint/syntax only. Required: affected
strict/lint, public independent tests, root reviewed preflight and raw captures,
accepted-file guards and final review. Raw capture does not close M0L/full M0.
