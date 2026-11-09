# Public tester brief v1.6 — M0L official startup profile

Task M0L01–08. Read only this brief, normative rust-m0l-public-contract.md including
v1.3–v1.6 amendments, and owned test material. Plan first. Production paths are
opaque; no source search/introspection or implementation-derived oracle.

CLI: <BUN> --no-env-file <absolute-controller> --preflight|--run. Exactly one mode.
Missing/duplicate/combined/unknown arguments: exit 2, empty stdout, exact stderr
usage: probe-cli-runtime.ts --preflight|--run\n
Valid modes emit canonical report/empty stderr, exit 0 complete or 1 blocked/incomplete.
OPENCODE_M0L_BASELINE_ROOT is an absolute existing baseline directory; controller-only.

M0L01: Report pinned identity and 7,908 verified tracked entries. Application sees
only verified source projection plus approved dependencies/runtime. Workspace
entries remain within baseline, including canonical paths. External entries require
owning-package/version identity. Null version only for a verified workspace with
absent manifest version, including pinned @opencode/script/posts/storybook.
Present invalid versions fail; null alone does not establish workspace identity.

Exact v1.6 build_profile ordered keys: cli_name,version,channel,artifact,conditions,
preload,define,bun_config,tsconfig,node_modules. Scalar values opencode/local/local/
cli/bun-default, ["@opentui/solid/preload"], false. Config objects source,effective,
sha256 identify pinned CLI source files and /sandbox/cwd/{bunfig.toml,tsconfig.json}.
Alias object source,effective,readonly identifies baseline CLI node_modules,
/sandbox/cwd/node_modules,true. See companion v1.6 for full path/type rules.
Application-only mounts reproduce official auto-configuration; no explicit config/
tsconfig flags. Dependency records include @opentui/solid/preload and
@tsconfig/bun/tsconfig.json from baseline CLI directory. Do not guess versions/hashes.
Root harmless profile fixture is separate evidence, not a thirteenth report control.

M0L02: Verified identity/all twelve controls required before app/preload. Harmless
controls have no app configuration/preload. Failed/unavailable gates block captures.
M0L03: Preserved HOME/UID; private derived PWD; sixteen allowed environment names.
Host secrets/sockets/network inaccessible. Fresh mutable state per case; source RO.
Mount writable entries are actual absolute sorted unique bind destinations.
M0L04: Completed run exactly 28 ordered companion cases. Preflight no captures.
M0L05: All qualifications unproven; exact reversible stream/termination observations.
No guessed output, exit status or JSX diagnostic assertions before phase 2.
M0L06: Validate exact schema/order/canonical bytes and semantic success gates,
including dependency records, profile, backend and ordered tool identities.
M0L07: Bounds, descendant cleanup and owned projection/case path removal required.
M0L08: Accepted inputs unchanged; no complete M0L/parity claim.

Own only rust/e2e/test_m0l_cli_runtime.py and fixtures/m0l-*. You are not alone;
preserve others. Python standard library. Author syntax/static only; root runs all
runtime from rust/: PYTHONPATH=e2e python3 -m unittest -v test_m0l_cli_runtime.
Root inputs OPENCODE_REPO, OPENCODE_BUN, OPENCODE_M0L_BASELINE_ROOT and saved report
paths OPENCODE_M0L_PREFLIGHT_REPORT/OPENCODE_M0L_RUN_REPORT. Never invoke --run;
positive preflight only with explicit OPENCODE_M0L_ALLOW_PREFLIGHT=1. Missing reports
are unavailable. Preserve HOME. Failures public observations only, no decoded private
tracebacks. Shared workspace does not establish strict OS source isolation.
