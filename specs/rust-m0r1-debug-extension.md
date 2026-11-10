# Debug CLI discovery extension — 10 November 2026

Discovery v0.3 complete. Final21-case debug reference qualification, native Rust
parity and full M0 stay OPEN. No application behavior was changed.
Baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Seven fresh cases captured14CLI calls,7real servers and28HTTP responses in207.389s,
with49actions complete and no timeout/truncation. Tooling/evidence reviews CLEAR.
All14CLI calls exited0, had empty stderr and two-space JSON plus trailing LF.
Six Python AST checks, source TypeScript strict/lint and canonical root
`bun run check`35/35 passed. Discovery requires no new unit-test writer.

Observed:

- E01 loads custom global configuration and inline content, but omits its relative
  explicit file. Its environment/file substitution inputs therefore remain
  unexercised; no successful-substitution claim follows from this case.
- New and legacy project-disable variables each leave5configuration entries;
  new=0 with legacy=true leaves15. Copied P03 input bytes/modes and environment
  provenance are verified against the previous manifest.
- Mixed configuration retains valid username data, drops shell/unknown fields,
  omits invalid document inputs, and normalizes snapshot:false to snapshots:false.
- E04's FIRST agent HTTP response has7defaults. The CLI and subsequent HTTP have
  8agents: alpha/zeta are included and build is absent. E05 similarly changes from
  7defaults to10agents, adding nested/leaf, owned and primary. Every CLI agent
  array matches the subsequent HTTP data in ID order. Configuration HTTP bytes
  before/after are unchanged in all seven cases.

The early-to-later sequence is preserved. An initial manual interpretation looked
only at the first HTTP responses; corrected full-sequence data is archived. The
capture itself and public summary were never changed. The sequence alone does
not establish its timing cause. A further observation boundary is required before
freezing a repeatable settled profile.

Independent audit verifies55union process generations and7355owned paths absent,
all28mandatory mappings (7control/7server/14CLI) externally matched, with no audit
errors. Observation sampling is not exhaustive. All1460protected C/R paths,
7908baseline records and1485resolved/native inputs remained unchanged; original
pilot inputs and67extension files retained their hashes. Preflight passed with
zero source application cases,13union generations and1019paths cleaned.

Raw report SHA256:
`22b3dce1b35ee216853c288b48209948465bc7cfc187608fc7a6e678a4727d74`.
Input manifest SHA256:
`5aaeaaeb0f5e148c2647c5b180d4f4b8d298e14fb883fea3079b28fb20a3bcd3`.
The [delta archive](evidence/rust-m0r1-debug-extension/manifest.json) binds115new/
changed files and the [v0.2 base](evidence/rust-m0r1-debug-discovery/manifest.json).
Restore the base first, then overlay this delta; historical source snapshots stay
separate. All members passed decompression/SHA/length/mode verification. Delta
archive SHA256:
`e55d656215308afa520737114280e0683c7e0c75f52a1fb6191b6465684a7418`.

Replay preserves original absolute paths and immutable reports. New runtime or
paths require new frozen inputs/guards and physical audit; the old preservation
map cannot be reused on a modified checkout. Default pilot0.2 support is retained;
extension uses explicit profile selector and prior-input path/hash parameters.
See the paired extension briefs and exact public input annex.

Next: reuse E01 with an absolute explicit path; reuse E04/E05 after public
integration/plugin observations to assess a settled boundary. Then revise both
final v1.0 briefs and run independent final tests/full capture. Remain in M0-R1
debug; broader startup behavior, native parity and all other M0 obligations stay
open. User native-instructions observations remain untouched.
