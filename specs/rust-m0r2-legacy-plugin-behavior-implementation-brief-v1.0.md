# Implementation brief v1.0 — 1-078 / M0.54.r02

- **LH01**. Prior dev e51fc3232e41bfaa73e7d324f0d40112337b04a0, app/plugin1.18.31, exact Bun1.3.14. Keep pinned archive and lock unchanged.
- **LH02**. Separate manifest-reconciled dependency profile. Original manifest has undici-real alias8.3.0. Original lock records stale7.26.0. Only that alias and integrity match the exact manifest in the restored copy. Record exact lock diff and package resolution. This is not a frozen reproduction of the original lock.
- **LH03**. Exact unchanged Original test/plugin/trigger.test.ts sync and async hook cases return systems [sync] and [async] after controlled file plugin load.
- **LH04**. Exact tuple option case from test/plugin/loader-shared.test.ts passes {source: tuple, enabled: true} to the server plugin and observes the owned marker.
- **LH05**. Exact test/tool/registry.test.ts selected schema/validation and structured result cases preserve required string query and image/png attachment.
- **LH06**. Select five exact names in prior dev packages/opencode with bound Bun, 30s each/180s outer, no public model or npm requests inside isolated run. Bind aliases, preload, source, raw artifacts hashes and owned cleanup, canonical and review. Preserve separate results for uncovered callable hooks, workspace and ToolContext.

Evidence cycle covers the listed fixtures. Do not accept full story solely on these five cases.
