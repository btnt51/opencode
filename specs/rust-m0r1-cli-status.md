# M0-R1 CLI coverage — in progress

Contract v1.3, R1C01–06. This checkpoint remains **unaccepted**; full M0 remains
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

## Remaining acceptance

The v1.2 new oracle passed six report-independent checks, but review rejected it:
its accepted-report selection was wrong, table parsing confused declarations and
prose, diagnostic relationships were too weak, and some transport assertions
contradicted incomplete-report semantics. Replaying the seven accepted help
observations confirmed that the new parser incorrectly rejected all seven.
Those six checks therefore do not establish the required semantic gate.

Analyst rechecked the contract and supplied the paired v1.3 briefs plus public
clarification. Corrected expectations must be frozen, pass existing-help
compatibility and meaningful isolated mutations, and receive affected review
before the new 62-case application capture. Root then executes the capture,
independent adjudication and final checks/review, and records durable evidence.
No new capture has started. No handler/config/environment/default/positive-boundary,
platform, Rust parity, full CLI or full M0 qualification is claimed.

Operational logs and hashes: `rust/target/qualification/m0r1-cli-*`. These local
logs supplement, and do not replace, the pending durable qualification artifact.
