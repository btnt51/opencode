# Genuine VP — implementation brief v1.2

Analyst `original_plan_contract`. Task `M0.29.r04.upgrade-method-parameters`;
UPGM01–05/11inputs/55dimensions unchanged. Explicit current attempt6,
same budgetID/14limit; accepted npm/Bun and pnpm/Yarn remain immutable.
Whole-method=false; matrix965/4/969, M0 partial28/65.

**UPGM01 — ownership/output.** Coordinator owns docs/data/private operations,
no production/tests/framework changes. Private Q=
`/home/btnt51/ai/opencode/rust/target/qualification/m0r1-option-upgrade-method-parameters-r1`,
operator `capture-vp6.py`. Public E=`specs/evidence/rust-m0r1-option-upgrade-method-parameters/`,
outputs `vp-preparation6.json`, `vp-observations6.json`. Preparation/bootstrap/target
are one bounded deliverable, without separate preparation acceptance.

**UPGM02 — genuine native setup.** Verify official v1.6.0 release/checksums/source
identities. Execute fresh owned COPY of Q/vp-release-v1.6.0; acquisition inputs
immutable. Supported self-setup is copied `vp` with NO ARGUMENTS and env:
`VP_SELF_SETUP_SHELL=sh`, `VP_SELF_SETUP_NO_MODIFY_PATH=1`, `VP_SKIP_DEPS_INSTALL=1`,
`VP_VERSION=1.6.0`, `CI=1`, absolute owned VP_HOME/HOME/XDG,
`VP_NODE_VERSION=24.21.0`, `VP_NO_UPDATE_CHECK=1`.
Pinned fd6edb8 `self_setup.rs:21–96,245,324–367,418` confirms entrypoint/native-only
bootstrap and no shell modification. Preserve output as data; never eval/source.
After setup remove VP_SELF_SETUP_SHELL; inspect actual VP_HOME/bin/vp/current/native
links. Never manually create setup success marker.

**UPGM03 — runtime/real seed.** After self-setup prepare owned
VP_HOME/js_runtime/node/24.21.0 with exact genuine Node binary, full npm package
tree, authentic relative npm/npx links. Pin hashes/tree and run Node/npm version
probes. This is prepared runtime subset, not full upstream Node installation.
Pinned runtime.rs:197–222 accepts cached node; never set VP_ENV_FORBIDDEN.
Owned npm user/global config/cache, no inherited prefix overrides/credentials.
NODE_EXTRA_CA_CERTS is supported by vp_shared/http.rs; proxy/no-forwarding unchanged.

Add synthetic A9.8.7 package archive with exact A/no deps/scripts; B archive unchanged.
Genuine supporting seed: `VP_HOME/bin/vp install -g @opencode/cli@9.8.7`.
Retain actual package metadata/installId/ownership/underlying A/hash/version through
VP_HOME/bin/opencode. Preservation baseline follows bootstrap.

**UPGM04 — target/readbacks.** Exactly one manager entry command:
`VP_HOME/bin/opencode upgrade 9.8.8 --method vp`.
Pinned global/install.rs:185–199,528–545 uses managed npm and owned unique prefix;
metadata.manager=npm is expected, not method substitution. Actual metadata path
VP_HOME/packages/@opencode/cli.json determines installId and prefix; do not guess UUID.
Check actual A→VP→managed npm chain, natural success, metadata version9.8.7→9.8.8,
manifest/owner/exact B hash and version through manager entry. Wrapper hash is
distinct from B. After-target snapshots precede next CLI; postprobe phase separate.

**UPGM05 — bounds/public gate.** Self-setup/seed120s each; target120s; probes30s;
response write<=30s/remaining deadline; cleanup2s/action/fixture stop10s. Separate
pipes/PGID, save every result before assertions. TLS preflight inside operation
before dependent CLI; first failure stops all remaining operations, no retry.
Public full11manifest/method_contract/archive reuse/runtime/setup/actual metadata
and phase facts required; cases.vp.records object, supporting calls separate.
Manual public QA/reviewer after result. Brew/full-method remain open; no promotion.

## v1.2 correction

Attempt4 ended in setup failure before VP application execution; its record and
prior accepted npm/Bun and pnpm/Yarn receipts remain immutable. Attempt6 uses new
outputs only; all UPGM01–05 behavioral requirements and 14limit remain unchanged.
Initialize Fixture inside the main try immediately after pinned helper exec_module,
with empty resource map until payloads exist; initialize delivery context/deadline
before listener start. No accepted inputs or old operators are overwritten.

## v1.2 process observation correction

Attempt5 remains failed: its target returned0/installed B, but required manager
execution observation and post-upgrade entry probe were incomplete. Raw5 remains
immutable. Fresh6 completes the same contract. Process observations may include
multiple executable/argv images for one PID, each with actual monotonic timestamp.
Samples are not an exhaustive exec history; missing evidence is not proof that
a process never executed. All previous bounds/first-failure STOP remain unchanged.
Read executable/argv before deduplication; key=(pid, executable, tuple(argv)).
Retain the existing descendant walk and source-derived startup order.
