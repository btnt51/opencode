# Upgrade method — public tester brief v1.5

Task `M0.29.r04.upgrade-method-parameters`, shared attempt 4/14. First return a
test plan. Current deliverable combines preparation and two genuine npm/Bun
observations, not full method qualification. Inspect only the absolute public allowlist,
with standard readers/hash/archive-list tools; no new checker programs, application
execution, private operators or production source inspection.

Public allowlist after creation (both JSON objects):
`/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-preparation3.json`
and `/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-option-upgrade-method-parameters/npm-bun-observations3.json`.
Observations cases is an object keyed npm/bun; records is an object keyed
version_before/target/version_after. Missing executions are `not_run`.

- **UPGM01:** overall scope remains 5 variants / 11 inputs / 55 dimensions.
  Frozen `offeredVersion` resolves to 9.8.8; prefix `upgrade 9.8.8`, suffixes:
  omitted; valid `--method curl`; distinct choices curl/npm/pnpm/bun/yarn/vp/brew;
  `--method __invalid__`; `-m curl`. Duplicate argv keep their separate IDs.
  Method optional, alias m, no declared default. No replacement with installed
  9.8.7 or skip. Current preparation does not promote any method input.
- **UPGM02:** public artifacts identify a synthetic owned package, not the
  published upstream distribution: `@opencode/cli`, versions 9.8.7/A and 9.8.8/B,
  `bin.opencode=bin/opencode`, executable exact accepted A/B content hashes.
  No dependencies, lifecycle scripts or binary wrapper. Metadata selects 9.8.8;
  packument/version/tarball identities and integrity agree. Archive tree/modes
  and package manifests are included in the preparation manifest.
- **UPGM03:** manager entries identify genuine npm/Bun and Node. Seed A is explicitly
  prepared, not an observed manager installation. npm package/bin destinations
  are under owned prefix; Bun package/bin/cache destinations are explicitly owned.
  HOME/XDG/tmp/config/cache never target the host installation. Standard layout
  references: https://docs.npmjs.com/cli/v11/configuring-npm/folders/ and
  https://bun.com/docs/runtime/bunfig . Their effectiveness remains unobserved.
- **UPGM04:** controlled metadata/packument/version/tarball resources have pinned
  payloads; TLS fixture never forwards upstream and rejects unknown requests.
  Manifest/configuration claims alone are not observed network isolation.
- **UPGM05:** combined evidence must show actual manager, A before, frozen upgrade
  target, installed B/bin/hash/version, preservation and cleanup; exit 0 alone
  is insufficient. Omitted/curl reuse requires stated applicability; command
  alias `update` must not stand in for option alias `-m`.

Exactly one target per method: `upgrade 9.8.8 --method npm|bun`. Probes are separate.
Target bound 120s/probes 30s; own PGID/three separate streams. Lifecycle/partials
retained; natural completion requires reap without timeout/fallback. Cleanup only
owned processes, 2s per action; fixture stop 10s. Before/after target file facts
precede the next supporting CLI; version-after phase is distinct. Verify actual
package/bin resolution/mode/hash/version and config/sentinel/shell witnesses,
not only summary booleans. Actual stdout/stderr have no invented byte oracle.

First failed setup/check: stop/report, no silent correction or retry. No separate
preparation PASS required. pnpm/yarn/vp/brew and the whole 11/55 record remain open
even if both observed npm/Bun cases pass; no budget reset or whole-record promotion.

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
