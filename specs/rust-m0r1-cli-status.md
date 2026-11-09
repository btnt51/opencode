# M0-R1 CLI coverage — accepted reference profile

Contract v1.4, R1C01–06. This scoped reference checkpoint is **accepted** after final review CLEAR; full M0 remains
open. It targets 39 additional help documents and 23 invalid invocations, combined
with seven accepted help documents to cover 45 canonical commands and the update
alias. The declaration accounting remains 121 local parameters plus print-logs.

## Verified before new capture

- Current production policy passed strict/lint/AST and canonical Bun checks.
- Harmless coverage preflight passed all 12 isolation controls; no application
  cases were captured.
- Fresh original-controller regression captured its exact 28 cases. Unchanged
  accepted expectations adjudicated all 28 with no errors. Report SHA256:
  `789aeda53a801a772d7a8c2e0b41e4a5e1f949cce51861ce76914833820e710e`.
- Original controller suite: 8/8 passed; historical adjudication replay: 11/11.
- Independent cleanup audit found all 148 owned paths absent and no live process
  generation among the 95 recorded identities. Twenty accepted inputs are
  byte-preserved, including the historical observation and expectation fixture.

## Current capture and remaining acceptance

The corrected v1.3 oracle passed 7/7 pre-capture tests, seven accepted-help
compatibility cases and preflight validation, then received affected review
CLEAR for capture. The frozen pre-capture oracle SHA256 was
`96fb7f2be5aa2f39bd520a5ed91db227c3dfe2a8fbf58ea06ee1c0e05c3bdcf5`.
Earlier rejected oracle revisions and their failures remain retained evidence.

The 62-case capture completed in 362.850 seconds: 39 help exits0 and23 invalid
exits1, no signal, timeout or output limit, all12 controls passed. All318 owned
paths were removed and no recorded generation among197 remained alive. Capture
SHA256: `2552a0381feec2aab79a805228d0a2be616f2b7d1b8f2cd985c0fef39a298523`.
All raw cases remain unproven.

Independent final run r1 checked13 tests: all46 help documents and20/23 additional
invalid diagnostics passed. Three subcases exposed overly literal expectation
wording, rather than capture failures. Analyst independently source-verified the
format choice alternatives, cors length-at-least1 schema and auto boolean lexemes;
paired v1.4 briefs preserve semantic criteria and refine their public rendering.
The original oracle and failed adjudication remain archived. The same raw capture was reused; no application change or repeat capture was
needed for these fixes.

A fresh canonical `bun run check` succeeded:35/35 tasks, all35 cache hits.
Corrected v1.4 final adjudication passed13/13 tests without skips, including all46
help documents and23/23 new invalid diagnostics. Durable evidence is accepted in rust-m0r1-cli-qualification.json after final
review CLEAR for R1C01–06. Replay of the embedded observations also passed13/13
without application capture. The accepted profile is Linux/aarch64, uid1000,
Bun1.4.2. No handler/config/environment/default/positive-boundary,
platform, Rust parity, full CLI or full M0 qualification is claimed.

Operational logs/hashes: `rust/target/qualification/m0r1-cli-*`. Local logs supplement
and do not replace the accepted durable qualification artifact.
