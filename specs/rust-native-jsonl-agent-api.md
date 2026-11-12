# Public JSONL test transport — Agent v1

Approved test-support API, imported by fresh-context testers without opening,
searching or introspecting its implementation. Importing/calling this documented
API is allowed; no production state/source is exposed. This is a shared-workspace
role restriction, not an OS/source-isolation guarantee.

Module file: `/home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-search/test_search.py`.
Export: `Agent`. Use normal Python import loading (including importlib path loader
if needed), then call only this API. Import does not start an app or unittest.
SHA-256 of approved module: ae98b48c53f3645ced56ee024f6b71e2f749ac98427414b6995f9b7b1081fa12.

- `Agent(command, artifacts, policy)`: command is complete argv list, artifacts is
  an existing pathlib.Path, policy is a unique artifact-label string. Constructor
  opens capture files but does not start the process. Register ownership/cleanup
  immediately before calling start.
- `start()`: launches the supplied CLI with stdin/stdout pipes and captured stderr,
  starts one JSONL dispatcher, waits for ready/protocol m2a/2 (bounded70s), returns self.
- `send(op, _deadline=None, **fields)`: assigns a correlated ID, sends JSONL and
  returns the actual flat reply `{id,ok,result}` or `{id,ok:false,error}`. Optional
  `_deadline` is an ABSOLUTE time.monotonic() deadline, not a duration. Timeout raises
  TimeoutError; current parsed records and capture files remain available. Use
  public opcodes such as session.create/session.prompt/session.resume/session.history.
- `events`: chronological event-only records `{at:receipt_wall_time,frame:JSON}`.
- `frames`: chronological parsed stdout records in the same shape, including replies.
  Copy the lists to capture observations. Record each case's start window/session/item;
  an old event must not qualify as current success.
- `replies`: pending ID-to-receipt-record map; send consumes its matching reply.
  Retain send's return value yourself. Do not mutate these observation collections.
- `process`: owned subprocess.Popen handle after start; process.poll() may be used
  for public OS liveness. No debugger/introspection or private application state.
- `output`, `error_output`: pathlib.Path stdout JSONL/stderr artifacts. Retain actual
  paths/sizes/partial content after failures; never replace missing data with expected.
- `close()`: attempts public close, then independently fallback/reap/pipes/readers/
  capture-file cleanup under one10s deadline. Returns actual reply, exit, elapsed,
  fallback, errors, reaped, readerStopped, stdinClosed, stdoutClosed. Natural success
  requires reply.ok, exit0, elapsed<=10, fallbackNone, emptyerrors, and all boolean
  cleanup statuses true. A fallback/error/deadline may not pass. Continue other
  agent/provider cleanup regardless of previous failures.

The importer owns its local provider, fixture, expected values, per-case observations,
finally snapshots and manifest. This transport does not replace those checks. Tester
writes runnable integration tests, performs AST checks only; coordinator runs apps.
