# M1c public admission contract v3

Applies identically to both briefs, replacing conflicting admission statements.

Legacy envelopes execute in arrival order: default open, omitted-instance
agents.list/rpc.call, model/stream operations, and their validation/error replies.
Pipelining does not produce RESOURCE_BUSY merely because preceding legacy work
is pending. Lifecycle state is evaluated when the queued operation executes.

Unknown operations return UNKNOWN_OP before operation-field validation.
Recognized operations validate fields before lifecycle/handle checks.

Explicit-instance ordinary operations retain busy-on-contention semantics:
instance.open and instance-selected agents.list/rpc.call return RESOURCE_BUSY if
ordinary work is executing or earlier legacy work is queued. Explicit
reload/dispose remain independently admitted and cancel only their targeted
explicit-instance RPC.

Close is a barrier after all preceding accepted legacy envelopes. It never
cancels a preceding default-host open or RPC. Upon reaching the barrier, it
cancels remaining explicit-instance RPC, awaits cleanup, acknowledges close and
exits. Later external requests are ignored. EOF likewise drains preceding legacy
envelopes before cancellation and cleanup. Reverse traffic remains serviceable.

stream.cancel may bypass the legacy queue only when that queue is empty and an
earlier stream-start acknowledgement was emitted; otherwise it retains arrival
order.

Pending legacy queue bounds: 32 entries and 8 MiB of original UTF-8 frame bytes,
excluding LF and the executing entry. Exceeding either is fatal:
{id:null,ok:false,error:{code:"LIMIT_EXCEEDED",message:NONEMPTY_STRING}}.
Stop external admission and terminate/reap the host nonzero within five seconds.
Fatal overflow does not promise replies for outstanding requests. Existing frame
limits remain applicable.

RPC/construction deadlines begin at execution; cleanup deadlines begin when
cleanup starts. Queue waiting does not consume those deadlines.

Compatibility examples: pipeline valid default open, fixture echo RPC, and close
without awaiting individual replies. Expect successful replies in that order,
echoed input, awaited cleanup and exit0. Repeat Effect mode with EOF instead of
close; open/RPC replies precede exit and completed finalization.
