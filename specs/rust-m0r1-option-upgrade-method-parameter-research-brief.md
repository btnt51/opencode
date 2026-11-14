# Upgrade method — implementation brief v1.5

Analyst: `original_plan_contract`. Task `M0.29.r04.upgrade-method-parameters`,
shared attempt 4/14. Coordinator owns these docs, data and private qualification
operators; no production/test/framework changes. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

- **UPGM01:** preserve the frozen 5 variants / 11 inputs / 55 dimensions.
  Resolved prefix is `upgrade 9.8.8`: omitted; valid curl; separate choices
  curl/npm/pnpm/bun/yarn/vp/brew; invalid `__invalid__`; alias `-m curl`.
  Duplicate curl inputs retain distinct IDs. Optional choice, alias m, no declared
  default; keep the `offeredVersion` binding. No same-version substitution.
- **UPGM02:** docs → pinned source/dependency → existing tests → applicable
  accepted observations → named new runtime gap. Declaration/dispatcher and
  injected-manager tests are contract evidence (К), not observed installation (Н).
  Curl observations can be reused with explicit equivalence; `update` command
  alias does not observe the `-m` option alias. Six non-curl Н gaps remain.
- **UPGM03:** prepare genuine npm 11.19.0 / Node 24.21.0 and Bun 1.4.2 fixtures.
  Synthetic owned catalog package `@opencode/cli`, versions 9.8.7/A and 9.8.8/B,
  has `bin.opencode=bin/opencode`, exact accepted compiled binary bytes, no
  dependencies/scripts/wrapper. Pin archive hashes, integrity, tree and modes.
  Seed A as a prepared layout, never claim it was manager-installed. npm prefix,
  cache/user/global config; Bun globalDir/globalBinDir/cache/global bunfig; all
  HOME/XDG/tmp destinations must be owned. Tool symlinks target genuine tools.
  See installed npm folders documentation and official Bun configuration.
- **UPGM04:** reuse accepted TLS fixture with only named metadata, synthetic
  packument/version and tarball routes. Unknown resources/authorities reject;
  no upstream forwarding. Record package/manager/Node identities, layout/env/config
  destinations, route payload hashes and remaining gaps. After mechanical preflight
  in the same operation, run one target each: `upgrade 9.8.8 --method npm` and
  `upgrade 9.8.8 --method bun`. No separate preparation acceptance gate.
- **UPGM05:** partial npm/Bun acceptance is not full method acceptance.
  Genuine observations must prove before A,
  frozen target 9.8.8, actual manager, installed B bytes/version/bin resolution,
  unrelated preservation and cleanup. First failed check stops the attempt;
  no silent correction/retry. pnpm/yarn/vp/brew and full 11/55 remain mandatory.

Manual independent public QA receives only sanitized artifacts and absolute
allowlist; reviewer also receives private inputs/operator/source mappings.
Never read the protected native-instructions baseline-observations fixture.

Private operator: `rust/target/qualification/m0r1-option-upgrade-method-parameters-r1/capture-npm-bun3.py`.
Public outputs under `specs/evidence/rust-m0r1-option-upgrade-method-parameters/`:
`npm-bun-preparation3.json`, `npm-bun-observations3.json`. Fresh per-case roots
`/tmp/m0r1-upgrade-method-<method>-*/home`; own PGID and three separate pipes.
Target bound 120s, supporting version probes 30s; save actual lifecycle/streams
before assertions. Snapshot after target before next CLI, then record probe phase.
Cleanup only owned groups, 2s per action, fixture stop 10s. First failed check stops
all remaining targets; keep partial evidence and clean up independently. Cases are
an object keyed npm/bun; records object keyed version_before/target/version_after;
missing executions are `not_run`. Do not fabricate manager-dependent stream bytes.
No whole-record promotion until all 11 cases are qualified.

## v1.5 correction contract

Attempt1 remains failed and immutable. During the same operation, before the first dependent CLI, verify fresh owned TLS
certificate validity at capture time, SAN opencode.ai/registry.npmjs.org and
certificate/key match; retain public certificate identity and match witness without
key contents. Never replace the historical certificate or disable TLS verification.
Preparation3 includes all 11 exact frozen input IDs/argv, separate resolved argv
with offeredVersion9.8.8, and duplicate curl cases. Archive1 reuse requires exact
hash/tree/B verification. Old TLS failure does not qualify any manager. All other
v1.2 requirements and first-failure stop rule remain unchanged.

## v1.5 transfer correction

Attempts1/2 remain failed and immutable. Response delivery has a deadline no
later than start+30s or target deadline120s; handshake/read bounds stay unchanged.
Record resource identity, intended hash/length, confirmed header/body write counts,
start/end/deadline, completion and any error phase/class/message. Planned HTTP200
is not completed delivery; local writes are not client-received bytes. Unknown
progress on a failing write stays unknown. Complete transfer does not replace
installed B/hash/version readbacks. No smaller payload, disabled TLS or retry
inside attempt3. Public method_contract states optional:true, aliases:[m], seven
choices and declared_default:{kind:none}; retain sourceK provenance separately.
Expose archive reuse identity, verified tree and B witness directly.

## v1.5 phase clarification and reuse

observations.started_at denotes the whole operation including preparation; it is
not the first CLI start. TLS preflight must precede the first dependent version
probe or target within that operation. Certificate validity covers CLI execution.
Do not compare UTC verification time with monotonic process clocks. Capture3
remains immutable and is reused without new application executions in attempt4.
The previous stopped validation interpretation is retained as failed publication,
not converted into runtime failure. Source-derived ordering is K provenance, not
a newly observed timestamp. In addition to the two exact package3 JSON paths,
the public allowlist includes only:
/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-upgrade-method-parameters/source-sequence4.json
Manual standard readers/hash only; no private source or embedded path following.
