# Public tester brief v3 Rust migration M0

Deliverable: M0 inventory/CLI foundation, not full migration or plugin proof. Full behavioral corpus/benchmarks and M1 remain pending.

Own only `rust/e2e/**`. Do not read/search production sources, diffs, implementation reports or introspect implementation. Coordinator supplies immutable expected JSON fixture and executable path. Return test plan first, then implement black-box tests. Other writers share workspace: do not revert or edit their files. No strict OS isolation is claimed.

CLI contract:

- `opencode-rust inventory`: exit 0, exact fixture bytes, empty stderr.
- `opencode-rust baseline`: exit 0, exactly `{"commit":"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a","version":"2.0.16","package_manager":"bun@1.4.2"}` plus LF; empty stderr.
- `--help`: exit 0, mentions inventory/baseline.
- `--version`: exit 0, identifies opencode-rust.
- Missing/unknown/surplus arguments: exit 2, empty stdout, exactly one stderr line starting `error: `.
- Run outside repository with PATH excluding Bun/Git: identical output, successful inventory/baseline.

Artifact schema: schema_version=1; baseline above; sorted packages `{path,name,scripts,exports}`; http `{kind:"declaration_inventory",endpoints:[{method,name,path,operation_id,source:{path,line}}],unresolved:[]}`; cli `{commands:[],source:{path,line}}`; release_targets `{os,arch,abi,avx2}`; evidence `{category,path,blob}`; pending_m1 list. operation_id nullable; abi string/null, avx2 false/null. Exports preserve original JSON or null. No timestamp or absolute machine paths.

Fixture includes @opencode/ai, @opencode/core, @opencode/plugin, @opencode/sdk; plugin exports root/effect/host/tui; GET `/api/info` name/identifier server.info; CLI names run/serve/service/plugin; Linux/Darwin/Windows targets. Coverage is source declarations, not assembled API parity. Evidence categories session/storage/plugin/security/checks.

R1–R2: exact baseline, fixture equality/determinism and explicit unresolved coverage. R3–R4: session/storage evidence, no data migration claim. R5–R6: plugin/security evidence and required pending compatibility. R7: offline runtime and error behavior. R8: pending M0 behavioral corpus/benchmarks and M1 gates remain visible.

Generator contract: `bun rust/tools/generate-inventory.ts [--check]`. Check detects drift without writing; coordinator verifies regeneration twice and drift behavior. Tester need not inspect generator/Git tree.

Python standard-library unittest/subprocess is sufficient. Future invocation from `rust/`: `OPENCODE_RUST_BIN=<absolute binary> OPENCODE_RUST_FIXTURE=<absolute supplied fixture> python3 -m unittest discover -s e2e`. No network, credentials or provider needed. Required test plan must describe scenarios before writing tests. If fixture contract is insufficient, ask coordinator for public analyst clarification.
