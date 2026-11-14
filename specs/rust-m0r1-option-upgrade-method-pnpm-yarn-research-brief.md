# Genuine pnpm/Yarn — implementation brief v1

Analyst `original_plan_contract`. Task `M0.29.r04.upgrade-method-parameters`.
Explicit continuation of active attempt4, same budgetID/14limit. Accepted npm/Bun
subresult and failed history remain unchanged; whole-method=false, matrix965/4/969,
M0 partial28/65. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

**UPGM01 — ownership/output.** Coordinator owns docs/data and private
`rust/target/qualification/m0r1-option-upgrade-method-parameters-r1/capture-pnpm-yarn4.py`.
Public outputs in `specs/evidence/rust-m0r1-option-upgrade-method-parameters/`:
`pnpm-yarn-preparation4.json`, `pnpm-yarn-observations4.json`. Preparation and two
captures are one bounded operation, no separate preparation acceptance gate.
No production/tests/framework changes. Preserve frozen 5variants/11inputs/55dimensions,
full input IDs/frozen/resolved argv, direct method_contract and archive reuse facts.

**UPGM02 — genuine tools/layout.** Before execution verify official metadata
SHA512-integrity of pnpm10.32.1/YarnClassic1.22.22 tarballs, extracted tree/bin/package
identities. Genuine bin/pnpm.cjs and bin/yarn.js use pinned Node24.21.0 through PATH
symlinks; no host-global installation/corepack enable/fake scripts. Supporting
version/config probes <=30s, records separate from targets.

Fresh owned HOME/XDG/tmp per method. pnpm owned .npmrc sets global-dir,
global-bin-dir, store-dir, controlled registry/CA/proxy; PNPM_HOME=owned bin on PATH.
Global package root is <global-dir>/5; seed node_modules/@opencode/cli there and
global dependencies9.8.7. Verify root -g/bin -g/store path within owned roots.
Yarn owned .yarnrc sets global-folder, prefix, cache-folder, registry/cafile/strict-ssl;
isolate npm user/global config. Seed <global-folder>/node_modules/@opencode/cli,
bin=<prefix>/bin; verify global dir/bin and cache dir.

Seed is prepared layout, not observed manager install. Package owner @opencode/cli,
exact A/hash/version9.8.7. pnpm virtual-store realpath is permitted. References:
https://raw.githubusercontent.com/pnpm/pnpm/v10.32.1/config/config/src/index.ts
and https://classic.yarnpkg.com/en/docs/cli/global .

**UPGM03 — operations.** Exactly one `upgrade 9.8.8 --method pnpm` and one
`upgrade 9.8.8 --method yarn`, corresponding to frozen choice-pnpm/choice-yarn.
Reuse exact synthetic B archive80298092bytes/hash/tree. Valid TLS/SAN/key preflight
inside operation before dependent CLI, verification enabled. Reuse bounded30s
confirmed-write transport/no forwarding. Target120s, A/B probes30s; separate pipes,
owned PGID; cleanup2s/action and fixture stop10s.

**UPGM04 — actual result.** Observe genuine manager child/command, natural success,
installed owner/version9.8.8/underlying executable exact B/hash. Probe version through
the manager-created bin entry. pnpm generated shell shim is valid: pinned bundled
cmd-shim invokes native ELF directly. Yarn Linux bin is a symlink. These are К,
not observed PASS. Do not manually edit generated entries or require flat realpath.
Record entry type/hash/target separately from B; preservation/network/cleanup
readbacks after target before next CLI, supporting probe phase separately.

**UPGM05 — validation.** Public cases object keys pnpm/yarn; records object keys
version_before/target/version_after; supporting probes separate. First failed
setup/check/outcome stops attempt and remaining target, no retry. Manual public QA
and reviewer source comparison after result. vp/brew/full11qualification stay open.
Never read protected native-instructions baseline-observations fixture.
