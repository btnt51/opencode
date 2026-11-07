# M0D assembled HTTP baseline

2026-11-08. Contract: [implementation v1.1](rust-m0d-implementation-brief.md), [public tests v1.1](rust-m0d-tester-brief.md).

`bun --no-env-file rust/tools/probe-http-runtime.ts --run` builds the real TypeScript fetch application in an isolated subprocess, with in-memory SQLite, temporary config/data/cache/state and no provider calls. Runtime-served OpenAPI has 136 operations on 113 paths, exactly matching pinned baseline tuples. All 136 requests without credentials returned 401, while unknown-route controls returned 404. Authenticated info returned the expected version; event SSE returned server.connected, then its reader was cancelled. Scope and temporary files were cleaned.

Independent CLI suite passed two tests in 12.094s, including complete runs from two working directories and argument errors. Strict tool typecheck passed with the dedicated Effect mapping; root Bun check passed 35/35 cached tasks; workflow YAML parsed. CI now includes the probe and typecheck; remote CI has not run. Final frozen-code combined M0C/M0D suite passed seven tests in 13.150s. Final affected review passed after correcting incomplete SSE and malformed JSON handling. Those negative response branches received static review, not injected runtime tests.

This qualifies the observed route/auth boundary and selected info/SSE behavior, not full domain semantics or every handler outcome. Runtime-served declarations alone are not treated as behavior proof. Real websocket upgrades, consumers, Rust parity and full M0 remain open. No generated client or application runtime APIs changed. Cleanup success was observed on normal runs; deadline/fatal cleanup paths receive static review only.

Final worker SHA256: `732fb4f2261c95cb9dc6e8e9afec750b524574df397ff916d4452500b39bae7a`. Supervisor SHA256: `ee36e0106952b390bf81785698b3bc4f4f071f95286c94ad6b0231a709fd0e95`.
