# Implementation supplement v1.4 — 1-078 / M0.54.r02

- **LS01**. Exact historical legacy lock-authoritative profile, Bun1.3.14, content-identified runtime inputs and prior approved sources.
- **LS02**. Run the unchanged “applies plugin shell environment before forced PTY values” test in test/server/httpapi-v2-pty.test.ts. The actual file plugin shell.env hook runs on the real HTTP PTY startup path.
- **LS03**. Original plugin receives exact owned cwd. Actual WebSocket terminal output shows caller retained, shared and plugin values overridden and forced xterm-256color after plugin env, with the selected cwd.
- **LS04**. One selected unchanged case, physical PTY and local WebSocket in private network and owned directories, scoped disposal, natural exit and root cleanup. Canonical and independent review.
- **LS05**. Leaf legacy-plugin:hook:shell.env only. Other hooks, shell tag, unrelated process and external auth remain distinct. Partial qualification.
