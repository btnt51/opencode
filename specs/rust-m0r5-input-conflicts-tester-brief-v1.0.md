# Public input-conflict ordering receipt v1.0

Story 1-136 / M0.44.r05. Read-only public audit. Source and test logs opaque. No application/test execution by auditor.

- **IC01** Same ID, another Session or different item type produces rejected request identity in Core public prompt/synthetic conflict. Prompt fields _tag Session.PromptConflictError, sessionID, messageID. Synthetic fields _tag Session.SyntheticConflictError, sessionID, inputID.
- **IC02–03** IC-OWNED covers pending user to different Session and to synthetic, preserves initial inbox. Delivered synthetic to another Session or prompt after enqueue history removal, preserves original messages and empty inbox.
- **IC04** IC-CROSS-SESSION rejects another Session's pending user ID. IC-VISIBLE-TYPE rejects user prompt on already visible synthetic ID without new pending admission.
- **IC05** Exact public binding case titles: `keeps the first admission across handles, including delivered retries and identity conflicts`, `rejects reuse of one globally unique message ID across sessions`, `rejects a prompt ID already used by visible Session history`. One bound call `bun test --timeout 30000 --test-name-pattern FILTER test/session-owned.test.ts test/session-prompt.test.ts` from pinned Core. FILTER is exact titles joined by |. 3 passed, 0 failed, each once. Skips allowed.
- **IC06** Pinned baseline and Bun, input identities unchanged, exact command/cwd, real exit0, no timeout/signal, task scope private loopback only, owned root removed on exit. Preserve scoped observed vs source-derived rule. No restart, parity or parent claim.

Public receipt includes schemaVersion/task/argv/cwd/inputIdentities/cases/counts/process/logs/cleanup. Separate launcher receipt establishes root removal.
