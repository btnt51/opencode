# M3D-CANCEL-QUAL public tester brief v1.1

Independently qualify M3D04/06/07 with CANCEL01–07. Plan first. Public authority:
`rust-m3d-public-contract.md` cancellation v1.3, `rust-m1c-tester-brief.md`,
`rust-m1c-admission.md`, and public fixture guides M1C/M3D. Their public authoring
examples may be read; no production, private helpers or existing-test imports.

Launch `BIN bridge --bun ABS_BUN --host ABS_HOST`; exchange UTF-8 JSONL.
Explicit `instance.open` takes mode promise/effect, existing absolute directory
and absolute plugin paths, returning `result.instance`.

Retry example:

```json
{"id":17,"op":"session.retry","instance":"HANDLE","event":{"sessionID":"S","agent":"m2a","model":{"id":"MODEL","providerID":"native"},"error":{"type":"provider.invalid-output","message":"PROVIDER_PROTOCOL"},"attempt":2,"decision":{"retry":false}}}
```

Control: `{"id":"cancel-18","op":"session.retry.cancel","requestID":17}`.

- CANCEL01: malformed JSON/envelopes while idle; missing requestID; null, boolean,
  fractional, unsafe-integer and object IDs; equal control/target IDs. Malformed
  envelope gives null-ID INVALID_REQUEST. Valid envelope/invalid fields gives
  control-correlated INVALID_REQUEST. Strings including empty and safe integers
  are valid; numeric17 differs from string"17". Ignore extras. Invalid controls
  during a held retry leave it active; release it and require normal success.
- CANCEL02: unknown/completed/nonretry/already-cancelled targets succeed
  `{cancelled:false}`. Include before any SDK/instance. Hold a public nonretry
  RPC, cancel its requestID and release it; require its normal result. Cancelling
  completed retry must not replace or duplicate its prior reply.
- CANCEL03: Effect fixture records entry, holds interruptible work, then records
  finalizer entry and waits on a separate cleanup gate. Cancel without releasing
  work; require finalizer entry. While cleanup is held, neither original terminal
  reply nor successful acknowledgement arrives. Release cleanup; exact order:

```json
{"id":17,"ok":false,"error":{"code":"CALL_FAILED","message":"RPC call failed"}}
{"id":"cancel-18","ok":true,"result":{"cancelled":true}}
```

  No plugin text or stack may leak.
- CANCEL04: send additional same-target controls during held cleanup. Require
  no acknowledgement before cleanup; one original, then acknowledgements in
  arrival order. First accepting control true, later already-cancelled controls
  false. Release all gates and verify no late duplicate.
- CANCEL05: controls stay responsive while ordinary work is busy. Explicit
  ordinary requests retain RESOURCE_BUSY; accepted legacy ordinary work retains
  FIFO. Invalid/unmatched controls neither unblock nor interrupt ordinary work.
  Preserve reservation through cleanup, original reply and accepting ack.
- CANCEL06: same handle/registrations work after cancellation. Distinct instance
  retains behavior; unrelated nonretry invocation completes normally. Promise
  work is cooperative: release its gate before expecting cleanup; no new signal
  parameter or assumed forced termination.
- CANCEL07: complete ordered replies plus fixture-owned markers, bounded waits,
  and release gates in teardown. Preserve frozen inputs.

Own only `rust/e2e/test_m3d_cancel.py` and new
`rust/e2e/fixtures/m3d/cancel-*`. Python stdlib/public plugin APIs only. No SQL,
external services, production inspection or dependency edits. Construction may
take60s plus bounded cleanup margin. Use temporary synthetic profiles; fixtures
must separately link public plugin packages and `effect` in temporary node_modules;
use worktree packages/plugin and packages/plugin/node_modules/effect. Verify targets
exist; do not change shared dependencies.

Coordinator supplies OPENCODE_RUST_BIN/OPENCODE_BUN/OPENCODE_BRIDGE_HOST and owns
runtime. From `rust/`: `PYTHONPATH=e2e python3 -m unittest -v test_m3d_cancel`.
Return hashes, syntax results and selectors; report actual runtime only if run
by coordinator. No runtime during authoring; report plan before edits.

## Operational amendment v1.1

CANCEL01–07 are unchanged. Malformed envelopes retain ordinary FIFO; only
recognized controls with invalid fields are tested during held work. Equal empty
control/target IDs return correlated INVALID_REQUEST. Effect ensuring also runs
on normal completion: release both work/cleanup gates for expected normal success.
Another explicit RPC while one is held returns RESOURCE_BUSY; test unrelated work
with controls then exercise handles sequentially. Require correlated open success
before handle use and close/reap owned children on every setup failure.
Read fixture JSONL markers. Promise callbacks need their own try/finally cleanup
gate/markers and every invoked RPC registration; instance-disposal cleanup must
not run on retry cancellation. Add missing requestID, completed retry and
already-cancelled-after-terminal false results, same-handle successful retry reuse,
no late duplicates, and exact sanitized Promise original/ack with no ack before
cooperative release. Updated plan first; root owns runtime.
