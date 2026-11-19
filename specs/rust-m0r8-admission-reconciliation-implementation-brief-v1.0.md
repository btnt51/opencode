# M0.44.r08 reconcile durable Session admission v1.0

Story 1-137. Documentary reconciliation of all seven accepted supplemental references and the prior ten-case 34-clause accepted M0E Original corpus. Zero new Original executions.

- **AR01** Verify same baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. M0.44.r01 through r07 accepted with exact ledger attempts and qualification hashes. Prior M0E closure/contract and local bound report preserved.
- **AR02** Preserve ten prior distinct case IDs and all 34 exact clause IDs in their original order, with recorded Original pass and accepted historical report hash. Preserve Rust comparison scope (20 observed, 14 blocked), without adding target parity.
- **AR03** Map the supplemental claims to exact accepted artifacts and attempt IDs. Include durable commit before wake, atomic rollback/delivery, explicit no wake, first admission, ID conflicts, cancellation/update, safe/idle order and move barrier.
- **AR04** Reconcile relationships and boundaries. Default and explicit wake are advisory. Delivered retry reflects retry mode in its returned envelope while leaving durable state unchanged. Core and HTTP error behaviors remain separately scoped. Earlier move constrains compaction priority.
- **AR05** Keep restart/claims/Step/Attempt (M0.45), broader move/compaction/jobs (M0.48), real Rust parity (M2) and all unrelated scopes separately tracked. Source-derived general identity contract versus actual selected executions explicit.
- **AR06** Independent reviewer verifies exact mapping and receipt/qualification links; canonical repository check. No production/test edits. Baseline M0.44 reference closure only, no full epic acceptance.

Coordinator owns reconciliation data and attempt ledger.
