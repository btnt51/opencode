# TUI-HISTORY-REPAIR — implementation brief v1.2

Separate deliverable after accepted TUI MVP (67c61bc25b).
Authoritative C=/home/btnt51/ai/opencode/rust/target/continuation-worktree.

- **HR-1 Complete transcript:** recover committed users omitted by old UI projections.
- **HR-2 Preserve data/identity:** retain every previously visible assistant ID/content
  and native committed message. No reset, replay, provider call or repair write on reads.
- **HR-3 Safe reconciliation:** use native committed sequence and validated projected
  identities; missing, contradictory or ambiguous assistant mapping returns sanitized
  HTTP503, not guessed IDs or destructive rewriting. Preserve auth401/unknown404.
- **HR-4 Compatibility proof:** old executable seeds profile through public interfaces;
  current reopens it, repairs returned chronology and keeps identities over reads/restarts.

Ownership: C/rust/cli/src/tui_api.rs only; agent.rs only if a demonstrated necessary
native-history boundary adjustment is first reported to coordinator. No launcher,
TUI, client, tests, briefs, settings or documentation edits. You are not alone:
preserve others' work, especially pending startup changes and user fixture
native-instructions/baseline-observations.json. Do not read that fixture.

Native session.history has ordered user itemID/content and assistant content.
Sidecar has projected assistant identities and admission metadata. Prefer a read-model
reconciliation from native history with validated sequence mapping; repeated identical
assistant text must not swap IDs. Inserting recovered users last cannot fix order.
Do not hold sidecar locks across native RPC. Keep asc/desc/default-desc/invalid400.
Limit20 corpus; no cursor/pagination expansion, tool conversion, general crash recovery
or data import. Historical assistant without preserved ID is unrepresentable.

Recovered user time.created precedence: valid existing projected user time; otherwise
matching valid admission time; otherwise first following validated assistant.created;
otherwise preserved session.created. Values finite/nonnegative, stable, never now().
Last two are explicitly derived display time, not exact historical admission facts.
No valid preserved source =>503. Missing admission metadata alone must not reject an
otherwise safely representable profile. Preserve previously exposed valid timestamps.

HR-3 fixture: old serve creates session and first prompt; stop; old binary public
agent JSONL completes second prompt on same DB without HTTP projector; stop; current
serve message read503 because second assistant has no preserved identity. Native
history remains available/unchanged. Direct experimental HTTP prompt alone is NOT
this failure fixture: old serve still observes native events and projects assistants.

Coordinator runs apps/tests/build/Git. Required: focused old→new tests, existing history/
reopen regressions, relevant build/fmt/Clippy/Bun checks and affected read-only review.
No production writes until coordinator release. Report changed paths/limits concisely.

Public runtime details: [operations](rust-tui-history-repair-public-operations.md).
