# Implementation brief v3 Rust migration M0

Deliverable: reproducible baseline inventory and offline Rust workspace/CLI foundation. This is M0 foundation only; full behavioral corpus/benchmarks and M1 compatibility-host feasibility remain pending. No plugin emulator or Rust Session implementation.

- R1: pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; inventory exclusively from that Git tree, independent of checkout modifications. Include version/package manager, sorted workspace package names/paths/scripts/exports, plugin exports, CLI declarations, HTTP declarations and release targets.
- R2: HTTP method/name/path/explicit operation identifier/source. Distinguish declaration inventory from assembled OpenAPI; enumerate unresolved syntax, never silently omit it.
- R3: inventory session/inbox/execution/restart/instructions evidence; no parity claims.
- R4: inventory migration/schema evidence, no database access.
- R5: current plugin and SDK exports, mandatory pending old-plugin restoration. M1 must prove unchanged Promise/Effect samples, sync transforms/order/snapshots/reload/disposal/cleanup, callback reentry, model handles/stream/cancel, failures and instance lifetime.
- R6: sandbox/network/notification/goal source/test evidence; no tools/providers/user configs/credentials accessed.
- R7: Rust 1.85 std-only workspace/CLI, deterministic output/errors, black-box tests; no Bun workspace changes.
- R8: record actual checks, completed foundation and outstanding M0/M1 work honestly.

Implementer owns `rust/Cargo.toml`, `rust/Cargo.lock`, `rust/cli/**` excluding tests, `rust/tools/generate-inventory.ts`, `rust/baseline.inventory.json`, `rust/README.md`, and narrowly scoped progress corrections to `specs/rust-migration.md`. Tester exclusively owns `rust/e2e/**`. Coordinator owns briefs. No baseline package edits. You are not alone in this workspace: do not revert others' edits; accommodate disjoint changes.

Generator from repository root: `bun rust/tools/generate-inventory.ts [--check]`. Normal writes artifact; check compares expected bytes without writes. Stable UTF-8 JSON keys/arrays, final LF, no timestamp/absolute paths. Unknown flag, missing baseline or unparseable required evidence: nonzero, concise stderr, no partial replacement.

Artifact v1 fields: `schema_version`, `baseline:{commit,version,package_manager}`, `packages:[{path,name,scripts,exports}]`, `http:{kind:"declaration_inventory",endpoints:[{method,name,path,operation_id,source}],unresolved:[]}`, `cli:{commands:[],source}`, `release_targets:[{os,arch,abi,avx2}]`, `evidence:[{category,path,blob}]`, `pending_m1:[]`. Source is `{path,line}`; operation_id nullable when explicit annotation absent. Commands are declared names, not inferred hierarchy. abi nullable string; avx2 false or null. Evidence categories session/storage/plugin/security/checks. Exports preserve JSON structure or null. HTTP example GET `/api/info`, name/identifier `server.info`. Include current package names and plugin root/effect/host/tui.

Binary `opencode-rust`: `inventory` prints embedded artifact bytes; `baseline` prints exactly `{"commit":"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a","version":"2.0.16","package_manager":"bun@1.4.2"}` and LF. `--help` identifies inventory/baseline; `--version` identifies opencode-rust. No/unknown/surplus args: exit 2, empty stdout, one `error: …` stderr line. No Git/Bun needed at runtime.

Checks: deterministic generator runs/check/drift check; Cargo offline fmt/check/clippy/build/test; independent black-box tests and review. Tests never run from repository root. Public tester fixture supplied independently from pinned baseline; never pass production findings or diff to tester.
