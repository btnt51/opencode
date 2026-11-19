# Implementation supplement v1.3 — 1-078 / M0.54.r02

- **LC01**. Exact legacy e51fc3232e41bfaa73e7d324f0d40112337b04a0 with Bun1.3.14 and the accepted historical-lock undici7.26.0 profile. Prior tool cases used no-op callbacks and do not cover meaningful context behavior.
- **LC02**. One owned derived custom-tool fixture follows the actual Original .opencode/tools loading and real registry execution. Production and Original unchanged.
- **LC03**. Tool phase allow, deny, allow-again calls metadata with title LC:<phase> and phase payload, then awaits ask for lc.probe with patterns and always set to owned/* and same phase metadata. Distinct honest message IDs, owned directory/worktree, actual agent and non-aborted signal. Record sanitized context.
- **LC04**. Record actual metadata callback invocation and execution of the returned Effect independently. Expected bridge observation may show invocation3 and effect0; preserve actual effect outcome. Controlled ask fulfills first and third. Second rejects LC_DENIED, caught by the plugin. No real permissions or models.
- **LC05**. Three exact outputs LC_OK:allow, LC_DENIED:deny and LC_OK:allow-again. Verify three exact ask and metadata callback invocations, context and resulting behavior. Bind only ToolContext.metadata and ToolContext.ask.
- **LC06**. Fresh owned state, exact Bun/fixtures/inputs and natural cleanup. Test30s, outer180s. Canonical and independently reviewed scoped receipt. Manifest-aligned profile remains a separate diagnostic.
