# M3D public testcase corrections — v1.5

Companion tester briefv1.5/publicschedulev1.3. Existing requirements unchanged.

- Every successful/partial OpenAI Chat SSE choice, including tool/finish chunks,
  includes index:0. Example: data: {"choices":[{"index":0,"delta":{"content":"Partial"},"finish_reason":null}]}.
- HTTP503 → partialEOF → success: one Step, three Physical Attempts, two
  retry.scheduled events with steps[1,1], modes retry then continue.
- Requestcount/hookentry alone is not completion. Await matching terminal and
  period settlement, then settled history for post-request assertions.
- Ignored SSE fields plus EOF are incomplete, not malformed. Use genuinely
  malformed JSON data such as data: {broken for terminal-protocol protection;
  plugins must not enable recovery from that terminal failure.
- Native mixed exhaustion: one pre-output failure then ten partialEOF failures,
  plugins accepting zero delay: eleven Physical Attempts in one Step, ten
  schedules/hook ordinals2–11, no eleventh dispatch/twelfth request. Underlying
  error remains; final partial settles with no further synthetic continuation.
- Final permitted Step: every request, including recovery, uses tool_choice none.
  Returned call fails before JS/tool-pair persistence; no extra summary request.
- Post-output Deciding crash: settle complete valid echo plus partial output,
  hold hook after entry, kill/reopen. Replay same ordinal/proposal/fallback with
  unchanged admitted attempt count, one failed assistant/result, no repeated echo
  and no synthetic until accepted decision plus completed wait. Hook effects may
  repeat (at-least-once).
- Direct/native Effect interruption: hold interruptible work/finalizer marker;
  cancel without releasing hold. Cleanup precedes acknowledgement/settlement;
  same host handle/registrations remain usable; no next provider attempt.

No production/private report access. Use only public fixture APIs and owned tests.

## Public overflow fixture correction

At now_ms=u64::MAX-1, a returned Retry delay0 does not overflow. Explicitly
return delay>=2.0 for LimitExceeded and keep zero-delay behavior separate.
Bound coordinator/case waits so script exhaustion or unsupported callback panic
fails promptly. On timeout release held gates/await cooperative cleanup where
possible. Preserve the expected LimitExceeded outcome with corrected input.

## RETAINED-COMPAT setup clarification

COMPAT06: instance.open setup must accommodate the inherited60-second construction window plus a documented bounded cleanup/transport margin. Keep successful reload replacement, retry behavior and exact stale-handle rejection assertions. A shorter client setup timeout is not evidence of a reload registration defect.
