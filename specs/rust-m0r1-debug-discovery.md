# Debug CLI discovery checkpoint — 10 November 2026

Discovery v0.2 complete; final debug reference qualification, native Rust parity
and full M0 remain OPEN. This is source behavior evidence, not Rust functionality.
Pinned baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Seven probes/eight fresh subcases captured11CLI calls,8controlled real servers
and17HTTP operations in201.056s, without timeout or truncation. Tooling and
evidence reviews CLEAR under DBGDISC01–05; no functional pass is claimed.
Source strict/lint, five Python AST checks and canonical root bun run check35/35
passed. No unit-test writer was required for this one-time discovery phase.

Observed through real public CLI/HTTP:

- Bare debug exits0 with help on stdout, empty stderr, no server requested or
  observed in its case. Process sampling is not exhaustive.
- Debug config emits separate ordered document/directory entries. Global files,
  explicit file, direct project files, .opencode files/directories and pathless
  inline content retain their declared ordering. Default agent output includes
  build, compaction, explore, general, plan, summary and title in ID order.
- Fourteen explicit redaction pointers match presentation rules. Non-string
  values, primitive array strings, ordinary/FTP/embedded URLs retain baseline
  behavior. Config HTTP bytes and source SHA before/after debug are unchanged.
- Missing explicit file and malformed JSONC are omitted with CLI0/empty stderr.
  Missing file substitution produces HTTP500/empty body and CLI1/empty stdout,
  with public diagnostic `ClientError: UnexpectedStatus: 500`. The raw stack is
  preserved in evidence; sanitized observations omit implementation frames.
- Debug config --server and debug agents --standalone reject those flags during
  parsing, exit1, with help on stdout and Unrecognized flag on stderr. P07's
  secondary real endpoint returned503 service_starting; this does not establish
  healthy explicit-endpoint routing.

Independent audit found all56union process generations and8682owned paths absent.
All27mandatory mappings (8control/11CLI/8server) matched external observations.
1438protected C/R paths,7908baseline records and1485resolved/native inputs were
unchanged. Preflight independently passed13controls with zero source application
cases,13union generations and1019paths cleaned.

Raw report SHA256:
`707b8ecdfdf074eb0581fb51b73364877494b1cee0e18f944c1b2060543abcd0`.
Frozen input manifest SHA256:
`80117f166f4750f874710243154c4aa635a4a4d953463e4e84587f9839cf911d`.

The [archive manifest](evidence/rust-m0r1-debug-discovery/manifest.json) binds90
files, including exact source snapshot, owned inputs, reports/observer/audits,
sanitized observations, root recipes, checks and review bindings. Every member
passed decompression/hash/length/mode verification. Archive SHA256:
`f47fb2cc9eefd3979ba0cd10f69eba0412727ec65f845d518641637c760ae673`.
Root probe corrections are retained: absolute versus relative ownership-path
comparison, and generation/case association instead of namespace-inode-only
association. Raw capture and input criteria were not changed.

Replay requires restoring original absolute input paths and matching pinned
runtime/dependency identity. Do not rebase old reports or reuse the original
preservation map on a modified checkout. A new execution needs fresh frozen
inputs/guards and independent physical audit. Archived source uses --prepare,
--preflight and --discover through rust/tools/probe-cli-debug.ts with explicit
baseline, identity, redaction input/hash, output and audit paths as documented by
the paired discovery briefs. Always use pinned Bun with --no-env-file.

Next: discovery extension for custom JSON/Markdown agents, substitutions,
project-disable precedence and mixed invalid fields; then paired final v1.0
briefs, independent tests and full reference capture. Remain within M0-R1 CLI;
no new native M2/M3 functionality or macro-stage promotion. User's untracked
native-instructions observations remain untouched.
