# Implementation brief v1.1 — M1F

Analyst clarification v1.1 (supersedes ambiguity, same requirement IDs):
M1F-02 validates public reply OR event. Extra id does not disqualify an event:
{stream:"s",seq:0,event:{},id:"metadata"} is valid. Recognized private namespace
retains protection. M1F-03 controlled SIGINT/TERM requires terminated AND REAPED:
same-identity zombie fails. Match /proc PID start identity. Protocol close/EOF
preserve60s constructor+separate5scleanup, not signalpath5s fromadmission; qualify
6s delayed legacy factory with pipelined close and EOF, successfulopen/drain,
awaiteddispose/exit0. M1F-04 forcedparentdeath still permits zombie, identitymatched.

Crash/lifetime qualification of experimental Rust/Bun supervisor.

M1F-01 Unexpected host loss: preserve CLI and110 retained tests. Unexpected direct
host exit, including exit0 before requested close/EOF, is fatal. Best-effort single
{id:null,ok:false,error:{code:"HOST_FAILED",message:NONEMPTY_STRING}}, nonzero exit
within5s of observable host loss. Preserve previous replies; outstanding operations
fail with transport. No restart/replay. Existing terminal OPEN_FAILED/CLOSE_FAILED
etc must not acquire duplicate fatal replies.

M1F-02 Child protocol: accept UTF-8 JSONL public replies/events or recognized
existing private traffic. Invalid UTF8/JSON, nonobject, invalid public envelopes
-> sanitized null-ID HOST_PROTOCOL_ERROR and nonzero exit within5s, never offending
bytes. Reply minimum: id null/string/safeinteger, boolean ok, result on success or
error object with string code/message on failure. Event minimum string stream,
nonnegative safeinteger seq, object event. Extra fields compatible. Valid final
JSON without LF accepted/LF-normalized; incomplete JSON at EOF fails. Existing
1MiB excludingLF bound stays FRAME_TOO_LARGE. Private traffic remains private.

M1F-03 Linux SIGINT/SIGTERM abort/nonzero and terminate/reap direct owned host
within5s. No signal-path reply/finalizer promise. Protocol close/EOF preserve
graceful ordering/bounded cleanup/finalizers. Broken/unread downstream pipe must
not strand host; diagnostics best effort. Detect child loss independently of
inherited descriptors and pending reader/writer.

M1F-04 Linux SIGKILL only supervisor must leave direct Bun host nonrunning within5s
including CPUbusy. No finalizer/reaping-by-dead-parent promise. Configure parent
death beforeexec, close setup race, fail spawn on required setup failure. Spawning
thread stays alive. Preserve nonLinux compilation, no forceddeath claim there.
Use safe postfork operations (Linux PR_SET_PDEATHSIG; Rust CommandExt). Arbitrary
plugin/detached descendants notowned: explicit M4/M6 blocker, not sandbox coverage.

M1F-05 Implementer owns rust/cli/src/main.rs and rust/bridge-host/**, no tests/docs.
Tester owns rust/e2e/test_m1f_supervisor.py and fixtures/m1f/**. Preserve existing
framing/backpressure/deadlines/provider scrub. No providers/secrets/newdeps by
default. New/full110 retained suites, Rust fmt/check/clippy/test/release locked
offline, hosttypecheck/rootBuncheck and review. Not alone; preserve edits.
