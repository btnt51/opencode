# M0.45.r05 single full-context fallback v1.0

Story 1-149. M0.45.r03 accepted. Three unchanged pinned Core cases cover runner recovery and its transport boundary.

- **CR01** Explicit pre-output continuation rejection permits one immediate full-context fallback without generic retry schedule.
- **CR02** Runner retry-full case two calls, no retry scheduled, final completed stop/Recovered.
- **CR03** Repeated rotate-and-retry-full terminal at two requests, no third fallback or generic retry schedule.
- **CR04** Controlled transport rejection clears the active continuation checkpoint before new connection, observed args absent/candidate/absent, two connections and first closed once. Separate transport checkpoint from durable compaction.
- **CR05** One pinned packages/core Bun1.4.2 invocation, two exact files and three cases. 3 pass 0 fail, private owned loopback, controlled service/connector.
- **CR06** Bind exact logs/inputs/argv/cwd/natural exit/reap/root cleanup and canonical35/35. Independent review. No test or product edits, live remote WebSocket, compaction or full wire claim.
