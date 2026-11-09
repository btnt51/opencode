# RETAINED-COMPAT — public tester brief v1.2

COMPAT05 is superseded by the [public v1.3 addendum](rust-retained-compat-cross-accounting-tester-brief.md).

Stable COMPAT01–07; replaces v1.1. Plan first. Preserve already-correct tests;
correct only missing/incorrect coverage. Public JSONL m2a/2, HTTP m2b/2 and host
operations, synthetic loopback providers and temporary profiles remain unchanged.

COMPAT01: preserve abandoned ordinary attempt11→managed failure LIMIT_EXCEEDED,
steps1/physicalAttempts11, eleven requests/no12. Keep separate rebuild allowances
and root128; no universal physical11 ceiling.

COMPAT02 requires four independent chains:

| Public scenario | Steps/Attempts | Requests and schedules |
| --- | --- | --- |
| M3B pre-output EOF→success | 1/2 | two, one mode retry |
| M3B partial EOF→success | 1/2 | two, one mode continue; these two sessions total4 |
| M3D HTTP503→partial EOF→success | 1/3 | three; steps[1,1], attempts/retryAttempts[2,3], modes[retry,continue] |
| M3D completed echo Step1→partial EOF Step2→successful continuation Step2 | 2/3 | three; completed first-Step echo call/result once, never replayed |

Separate EOF sessions cannot replace the mixed503 chain. Same-attempt echo+partial
cannot replace completed-prior-Step coverage; it may remain separately.

For every partial continuation assert ordered settled history: original input and
prior completed spans, failed partial assistant with failure annotation, applicable
linked tool result, synthetic user, distinct successful assistant. Exact synthetic:
"The previous response was interrupted. Continue from where you left off without repeating completed content."
Capture next provider request and assert settled partial assistant/call/result before
that exact synthetic user. Preserve distinct assistant IDs. Preset responses before
release; await matching terminal, period settlement and settled history. Preserve
corrected SSE continuation, terminal protocol/deadline/tool protections, veto and
exhaustion assertions.

COMPAT03: preserve explicit gates and case-specific300000ms caller timeout. Original
root physical steps3/LIMIT_EXCEEDED excludes user33; distinct successor promotes once
afterStep0 with fresh steps1. Exactly4 requests, inputs each once.

COMPAT04: preserve preset responses, interrupted/user original, distinct successful
steer period, parked queue and two requests.

COMPAT05: preserve direct graceful close/EOF→managed recovery. Separate SIGKILL
with stdin open→physical/off: interrupted/restart→managed inert. Separate graceful
shutdown→physical/off: interrupted/shutdown→managed inert. Off consumes the claim.
For close send {"id":"close-control","op":"close"}, observe correlated success and
await exit. For EOF close stdin without close, then await exit. Do not use an
EOF-only helper for close. Never interchange reasons.

COMPAT06: preserve construction setup above60s plus bounded cleanup margin, reload
replacement and exact stale-handle rejection. COMPAT07: preserve fixed fragments,
all other retained assertions and unrelated frozen inputs; no unrelated rewrites.

Own only rust/e2e/test_m3a_recovery.py, test_m3b_retry.py, test_m3c_execution.py,
test_m3d_recovery.py. No production inspection, SQL or opaque-fixture changes.
Python stdlib; coordinator supplies absolute runtime paths and runs tests. From
rust/: PYTHONPATH=e2e python3 -m unittest -v test_m3a_recovery test_m3b_retry
test_m3c_execution test_m3d_recovery. Syntax checks safe. Clean owned gates/processes;
report actual results and hashes.
