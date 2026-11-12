# Public native-agent test operation

This companion documents test transport and lifecycle only. It does not expose
production source or require a particular test implementation. The feature's
public tester brief overrides earlier experimental protocol versions.

## Inputs and ownership

The coordinator supplies an absolute built Rust executable, Bun executable,
bridge entry, persistent artifact directory and persistent owned project directory.
The project used for original comparison is outside the repository so upward
project instructions cannot accidentally enter the fixture. Do not delete it
before the coordinator has run the original comparison.

Each launched agent needs a distinct fresh database path. Temporary databases
may be removed after close. Never inspect their contents directly: use
`session.history`. Register cleanup for every spawn before waiting for readiness.
Read only approved public contracts and fixture data; do not inspect other tests,
production modules, helper internals or runtime through a debugger.

## JSONL driving

Readiness is the flat event `{"event":"ready","protocol":"m2a/2"}`.
Requests/replies/events are documented in M2A and M3C public contracts. M3C
supersedes earlier interruption and execution-period rules.

A single reader consumes stdout and dispatches **all** frames, including READY,
replies and events. Preserve request IDs and keep replies until their matching
waiter consumes them. Timestamp receipt before expensive persistence. Do not
have a separate READY reader compete with the main dispatcher.

`session.resume` replies after settlement. To interrupt active execution, send
resume without blocking the caller that must send interrupt. Keep both replies
correlated. Do not conclude that an old cached terminal event is a new success:
use the current Session ID, item ID and an event window for that request.

For same-process recovery, require the new admission, fresh provider request,
expected new text/history and continued liveness of the original process.
A prior successful terminal or a retained old tool message is insufficient.

The local provider's fixtures must select behavior using the current request's
messages. Old tool history must not accidentally satisfy another case. Capture
per-case request windows and verify expected continuation counts and call IDs.

## Evidence and cleanup

Save actual inputs and observed replies/events/results before assertions. Keep
expected fixture values separate from observations. Persist each comparison
case as it is exercised, not only after the entire suite succeeds. Runtime
output and provider/history bodies remain private; public reports may contain
outcomes, lengths and hashes. Never include actual user credentials or `.env`.

The comparison manifest contains exact paths/arguments/environment, filesystem
fixture description, independently expected values and native observations.
The coordinator drives original public interfaces with these same cases after
Rust works. Permission/API differences must be disclosed explicitly.

Attempt cleanup independently for every agent/provider after failures. Use the
public close operation and an overall ten-second agent-close deadline. Record
actual close reply, exit/reap, elapsed time and any fallback. Close all owned
stdin/stdout/stderr wrappers and bound reader/dispatcher shutdown. Keep original
partial output when an operation times out; do not replace an initial failure
with a later cleanup error or silently treat forced kill as natural close.

No external model, actual user database, global installation or live server is
needed for these tests. Root runs the applications; the tester writes tests and
performs AST/static checks according to the current task's role instructions.

## None-policy protocol control

When a local provider deliberately returns an unadvertised native tool under
`--tool-policy none`, the initial root makes one provider request, fails with
`PROVIDER_PROTOCOL` (both resume error reply and `execution.failed`), and does
not execute or persist a tool result. Tool content must not leak. A fresh admitted
text item in that same process/session is permitted: it makes one new provider
request and may complete with NEXT_DONE. This is a new root, not retry or tool
continuation of the failed root. Error messages must be nonempty and sanitized;
exact wording is not fixed by the experimental public protocol.
