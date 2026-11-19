# Implementation brief v1.0 — 1-038 / M0.53.r03

- **RE01**. Exact pinned Original and M0.53.r01 public inventory. Only Effect subpath v2.plugin/effect/callable/%40opencode%2Fplugin%2Feffect%2Fplugin/Context/rpc/register and v2.plugin/effect/callable/%40opencode%2Fplugin%2Feffect%2Fplugin/define.
- **RE02**. Two exact unchanged packages/server/test/rpc-handler-errors.test.ts cases, RE-HANDLER and RE-SCHEMA. Real public Effect plugin registration plus real in-process embedded server HTTP routes.
- **RE03**. POST with JSON input hello and owned location yields exact public status500 and body {_tag:RpcInternalError,type:rpc.internal,message:RPC call failed} for handler and schema defects. Registration succeeded; error scope is RPC invocation.
- **RE04**. Exact Bun1.4.2 selected tests, server cwd, timeout30s and outer180s, pinned helpers/manifests, private loopback owned state, no real provider/network, natural exit/reap/root cleanup.
- **RE05**. Partial mapping only after actual runtime and independent review and canonical. Registration rejection, ordering, aliases/methods and unavailable user plugins stay open. No production writes.
