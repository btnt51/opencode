# Experimental M1c instance and callback bridge

M1c extends the M1a/M1b JSONL interface with explicit SDK-host instances. Promise
and Effect plugins continue using public Plugin Context and RPC APIs. Their
callbacks can await SDK operations and Rust-owned state without blocking the
protocol reader. This state is ephemeral bridge state, not durable PluginStorage
or Rust Session Core.

## Instances

No default open is needed for an explicit instance:

```json
{"id":1,"op":"instance.open","mode":"promise","directory":"/absolute/workspace","plugins":["/absolute/plugin.ts"]}
```

Reply: `{id:1,ok:true,result:{instance:"HANDLE"}}`. Mode may also be effect.
Directory must exist; paths are absolute. At most four explicit instances are
live. Each owns its SDK context and registrations; imported JavaScript module
globals retain normal module-cache semantics and are not isolated.

```json
{"id":2,"op":"rpc.call","instance":"HANDLE","rpcID":"fixture.m1c","method":"roundtrip","input":{"key":"a","value":"hi"},"timeoutMs":5000}
{"id":3,"op":"agents.list","instance":"HANDLE"}
{"id":4,"op":"instance.reload","instance":"HANDLE"}
{"id":5,"op":"instance.dispose","instance":"NEW_HANDLE"}
```

Reload awaits cleanup and reactivation of the same modules. It returns a fresh
handle, invalidates the old handle, and retains Rust state/revisions. Dispose
awaits cleanup, deletes state, and returns null. Failed construction/reload uses
INSTANCE_FAILED, invalidates affected handles/state, and preserves unrelated
instances after cooperative cleanup. Unknown, disposed, or foreign handles use
INVALID_HANDLE. The fifth explicit instance uses LIMIT_EXCEEDED.

Only rpc.call and agents.list gain instance routing. Without instance they select
the legacy default host. Model/stream operations remain default-only and reject
any instance property, including null. Other unrelated extra fields are ignored.

## Reentrant state RPC

Each explicit instance provides public RPC service `opencode.bridge.state`:

| Method | Input | Result |
| --- | --- | --- |
| get | `{key}` | `{revision,value}` for that key; missing is zero/null |
| put | `{key,value}` | Updated `{revision,value}` |

Put increments an instance-wide revision; get returns the key's last revision.
Value is any JSON value, including null. Inputs are objects; key is a nonempty
string of at most 128 UTF-8 bytes. Put requires an explicit value property.
There are at most 64 keys and 1 MiB of compact serialized value bytes per instance.
Replacing a value subtracts its old size. Failed writes leave state and revisions
unchanged. Reload retains state; disposal followed by open starts empty.

Methods declare INVALID_REQUEST, LIMIT_EXCEEDED, INVALID_HANDLE and TIMEOUT with
null error data. Uncaught method errors at the outer rpc.call boundary become
sanitized CALL_FAILED. A plugin can catch public method errors and inspect type.
The plugin ID and RPC definition ID `opencode.bridge.state` are reserved;
attempted replacement causes INSTANCE_FAILED.

[Public fixtures](rust-m1c-public-fixtures.md) show Promise/Effect callbacks that
await agent.list and then call ctx.rpc(state).put/get, plus asynchronous cleanup
and finalizers. The state service remains available throughout user cleanup.

## Admission and deadlines

The [shared admission contract](rust-m1c-admission.md) defines the full ordering.
Legacy default envelopes and their errors retain FIFO order, including pipelined
open/RPC/close and queued work followed by EOF. State checks occur at execution.
Explicit ordinary requests return RESOURCE_BUSY while ordinary work or earlier
legacy work is pending. Explicit reload/dispose remain responsive and cancel
their targeted explicit RPC with CALL_CANCELLED before control completion.

Close/EOF drain prior accepted legacy work, cancel remaining explicit RPC, await
started lifecycle operations and resource cleanup, then exit. Late RPC completion
cannot produce duplicate replies. stream.cancel retains the M1b responsive path
when no earlier legacy work is queued.

RPC timeoutMs is integer 1–45000, default 5000; timeout returns TIMEOUT. Explicit
construction/reconstruction has a 60-second execution deadline; expiry becomes
INSTANCE_FAILED after bounded teardown. Cleanup has a separate five-second
bound. Uncooperative teardown terminates/reaps the host nonzero. Queue waiting
does not consume execution deadlines.

Pending legacy input is bounded to 32 entries and 8 MiB of original UTF-8 frames,
excluding LF and executing work, regardless of which lane occupies execution.
Overflow is fatal null-ID LIMIT_EXCEEDED and nonzero termination within five
seconds; pending replies are not promised after fatal overflow. Existing 1 MiB
frame limits and M1b stream bounds remain. External envelopes containing bridge
are rejected; private control records do not reach public stdout.

This stage does not qualify Session-metadata instance placement, durable storage,
legacy-plugin adapters, embedded/Workerd, or complete M1 compatibility.
