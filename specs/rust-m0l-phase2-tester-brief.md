# Public tester brief v1.3 — M0L phase 2

Task M0L-P2, M0L09–13. Plan first. Read ONLY this brief, normative
rust-m0l-phase2-public-contract.md (including v1.1–v1.3), phase1 public contract
and owned tests/fixtures. No production/source/history investigation/introspection.

Own ONLY rust/e2e/test_m0l_cli_adjudication.py and
rust/e2e/fixtures/m0l-phase2-expectations.json. Fixture rows contain exact existing
28 ID/argv, declaration owner, expected status/help/diagnostic criteria. Author
from public contract, never captured-output snapshots. You are not alone;
preserve others. No edits to other tests, phase1 controller, artifacts or docs.

All28 stdout documents require actual standalone DESCRIPTION/USAGE/FLAGS/GLOBAL
FLAGS headings with nonempty content. Allow ARGUMENTS/SUBCOMMANDS between them.
Apply exact canonical USAGE syntax table to ALL28; preserve ordered command path,
[flags], optional/required positional brackets and ellipses. All multiword help
criteria tolerate repeated/wrapped layout whitespace, including every occurrence
of session list; headings permit horizontal spacing between words. Upgrade/update
whole help documents must be equivalent after whitespace normalization, plus pass
individual criteria. One-sided extra option fails. Headings embedded in prose fail.

Seven help exit0/empty stderr; 21 invalids exit1 with separate ERROR(S) stderr
heading and related diagnostic statement: correct error class, option/argument,
exact supplied value and reason. Public matrix specifies choices, numeric bounds,
finite-number representation, positional arguments and URL restrictions. Days -1
requires BOTH missing days/integer and unrecognized -1; no days-schema claim.
No signals, timeouts, limits or ANSI; UTF-8 required. Hidden option exclusions are
actual option spellings; error log-level vocabulary is valid help content.

Named options/short aliases require token boundaries (--completions is not -c);
choice values are distinct whole tokens (pnpm is not npm). Add isolated mutations
for sections/content (including invalid help), usage order/extra commands/argument
markers, option/alias/choice removal, numeric/URL relationship, one-sided alias
content and either days error. Valid whitespace cases change EVERY phrase occurrence.
Root may mutate public observations as INPUT, never as expected-output oracle.

Root supplies OPENCODE_M0L_PHASE2_REPORT with required SHA256
6b7f91014ddae6002d325b317de1661f3925568963337d0c089d316029323faf.
Missing/wrong input fails, no skips. Preserve original unproven flags. Root audited
streams as public help/validation without private traces. Do not read capture while
authoring expectations. Root supplies it only at runtime.

Python stdlib only; author static/syntax only. Root runs from rust/:
PYTHONPATH=e2e python3 -m unittest -v test_m0l_cli_adjudication.
Never invoke controller/application. Coordinator owns durable evidence and bindings.
Passing qualifies selected reference profile only; full CLI, handlers, Rust and M0
remain open. Ask essential public-contract questions through coordinator.
