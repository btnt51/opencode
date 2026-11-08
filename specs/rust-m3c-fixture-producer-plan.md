# M3C opaque legacy fixture producer plan

Public operation details for M3C06/07, with product contract v1.2; fixture operations unchanged.
M3B is qualified and committed as `27691cd394`. The preserved producer is
`/tmp/opencode-m3b-qualified`, SHA-256
`9daa52a1492d5c689ac9635a73c5de0cb131eb5fbbd0d3bcb73291ebe8203599`.
Verify that identity before generation. Never substitute a current M3C executable.

All providers are synthetic loopback servers. Use Bun
`/home/btnt51/.bun/bin/bun` and bridge host
`/home/btnt51/ai/opencode/rust/bridge-host/main.ts`. No SQL inspection/editing,
storage decoding or open-to-checkpoint manipulation is permitted. Wait for actual
process death before opaque copying; preserve any extant sidecars with their
names and hash every committed artifact. Routine CI uses committed copies only,
without an old executable, regeneration dependency or skips.

## Held-root physical and logical profiles

The tester's exact held-root plan is approved. Generate separately:

| Mode | Fixed port | Model | Session | Artifact |
| --- | --- | --- | --- | --- |
| physical | 18082 | m3c-legacy-physical | m3c_legacy_physical | m3c-m3b-physical.sqlite |
| logical | 18083 | m3c-legacy-logical | m3c_legacy_logical | m3c-m3b-logical.sqlite |

Launch the preserved executable's public `agent` command with unique temporary
DB, `--directory /tmp`, matching `http://127.0.0.1:PORT/v1` and model,
the absolute Bun/host above, `--max-steps 4 --tool-policy none
--restart-recovery managed --recovery-max-attempts 10 --max-active-sessions 1
--timeout-ms 60000 --step-accounting MODE`. Port occupation is a setup failure.

Await `m2a/1` readiness. Send matching public JSONL commands and await replies:

```json
{"id":"c","op":"session.create","sessionID":"SESSION"}
{"id":"p","op":"session.prompt","sessionID":"SESSION","itemID":"root","text":"m3c legacy MODE root"}
{"id":"h","op":"session.history","sessionID":"SESSION"}
```

Hold the first named provider request before the history command. Require history
running/steps1 and the exact committed user input; logical mode also requires
physicalAttempts1. SIGKILL, wait, then capture bytes. Release/close the provider
after death. Commit under `rust/e2e/fixtures/` with hashes and producer evidence.

New-candidate tests copy the artifacts, retain identical project/model/endpoint
and policy, and recover the same root without another user admission. Physical
accounting continues at step2; logical at Step1/Physical Attempts2. Check committed
history, terminal outcome and selected-period lifecycle with a fresh periodID.

## Old bounded-drain frontier: approved capture

This recipe is an analyst-supplied public operation. The tester's completed plan
was approved after M3B qualification. Final artifact names are
`m3c-m3b-frontier-physical.sqlite` and `m3c-m3b-frontier-logical.sqlite`, with any
same-named sidecars. A held-root artifact or current-format-only recovery does
not prove this old-format frontier.

Generate physical and logical frontier artifacts sequentially. Bind exactly
`127.0.0.1:18085`, model `m3c-old-frontier`, and use the same launch flags as above
with matching accounting mode. Use a Linux stdout pipe explicitly sized and
verified as4096 bytes. Raw reads are bounded; no background reader or buffered
read-ahead may cross capture barriers. Unsupported sizing is a setup failure.

### Stage A: provisional candidate

1. Await old readiness. Create `m3c_frontier`; enqueue items `a`, `b`, `c` with
   distinct texts. Submit `session.drain`, maxItems2, public request ID consisting
   of131072 ASCII D characters. Verify the complete input frame is below1MiB.
2. Consume admission reply, oversized drain.started, execution.started for `a`
   and applicable attempt events. Hold its first provider request. Query history:
   running root `a`, steps1, queued `b`,`c`. Consume the complete reply and verify
   the stdout pipe is empty.
3. Prepare one ASCII text delta whose complete public compact JSONL text.delta
   frame is exactly4096 bytes, including LF. Its content length is4096 minus
   UTF8 bytes of the empty-content event minus1. Use no escapable characters;
   record content length/hash.

   The public event has fields event="text.delta", sessionID="m3c_frontier",
   itemID="a", step=1 and content. A disposable public rehearsal may measure
   overhead. JSON key order does not change total length.
4. Stop stdout reads. Release a valid provider response with that delta, normal
   stop, DONE and EOF. Require completed sending and a full pipe. After a short
   bounded settling interval, SIGKILL/wait and copy bytes opaquely.

Stage A does not qualify the candidate. It may retry fresh profiles at most five
times; failure is reported, not relabeled as successful held-root coverage.

### Stage B: witnessed old frontier

1. Reopen a disposable candidate copy through the same qualified executable,
   configuration and fresh4096-byte pipe.
2. Require recovery.started for `m3c_frontier`, itemID null, attempt1. A non-null
   itemID rejects the candidate.
3. Read at most1024 bytes of the following oversized drain-start frame. Require
   an unterminated frame consistent with the original long drain ID. Do not read
   its remainder. Require kernel write backpressure, a live process and zero
   provider requests. Verify backpressure by polling POLLOUT on a retained parent
   duplicate of the write FD, without ever writing to it. After a partial read,
   FIONREAD may be below4096 despite backpressure; record it, do not require exact
   byte occupancy. Close the duplicate during cleanup after kill/wait and before
   EOF-dependent reads.
4. SIGKILL/wait, then copy this DB as final provisional bytes. The oversized frame
   must be much larger than all drained bytes plus pipe capacity.

Pipe fullness and elapsed time alone prove neither persistence nor frontier
identity. Keep final provisional bytes untouched and qualify disposable copies.

### Mandatory opaque qualification

**Exhaustion copy:** reopen the old executable with recovery-max-attempts1.
Require recovery.failed attempt2/RECOVERY_EXHAUSTED, no provider request or replay
of `a`, and drain.stopped with original ID, delivered1, failed/RECOVERY_EXHAUSTED.
History keeps `a` completed/steps1 (logical also physicalAttempts1), exactly one
assistant span, and queued `b`,`c`. Later managed reopening stays inert.

**Continuation copy:** reopen with limit10 and hold the next response. Require
recovery attempt2 and only root `b`; provider history contains `a` and its
completed assistant span exactly once. Finish `b`: original drain ID,
delivered2/reason limit; `c` stays queued and gets no request. Subsequent managed
reopening stays inert.

Only artifacts passing both checks may be committed as opaque `m3c-*` fixtures.
Routine CI repeats these public exhaustion/continuation predicates on fresh copies
with the new M3C executable. No current-format fixture can substitute for them.
