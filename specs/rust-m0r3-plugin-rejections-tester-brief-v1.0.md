# Public acceptance brief v1.0 — 1-038 / M0.53.r03

- **RE01**. Selected public Effect plugin subpath define and Context.rpc.register only. Exact inventory identity and unchanged pinned Original test.
- **RE02**. RE-HANDLER "returns HTTP 500 without exposing the handler defect" and RE-SCHEMA "returns HTTP 500 without exposing the schema defect" both execute once and pass.
- **RE03**. POST /api/rpc/broken/handler or /api/rpc/broken/schema with owned location query and JSON {"input":"hello"} returns 500 with exact JSON {"_tag":"RpcInternalError","type":"rpc.internal","message":"RPC call failed"}. No private details. These observe invocation after registration through in-process HTTP.
- **RE04**. Two passed, zero failed, process exit0 and reaped, private owned root removed, exact runtime/binding. No TCP listener claimed for embedded HTTP.
- **RE05**. Scope is selected error invocations; registration rejection, ordering, other facades and missing unchanged user corpus remain open. Independent review and canonical required.
