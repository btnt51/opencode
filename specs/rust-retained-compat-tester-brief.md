# RETAINED-COMPAT — public tester brief v1.4

Stable COMPAT01–07; plan first. Preserve reviewed coverage. Public JSONL m2a/2,
HTTP m2b/2/host operations unchanged. HTTP SSE is live-only; no startup replay.

COMPAT01: logical/managed root, ten ordinary decisions, held admitted request11.
Assert running steps1/physicalAttempts11 and eleven requests. SIGKILL actual agent,
stdin open; await death. Make independent temporary opaque copies without SQL.
Keep identical endpoint/model/policy/project directory; only DB paths differ, same
provider remains alive. HTTP managed reopen: poll matching root to failed/
LIMIT_EXCEEDED, counters1/11, successful awaitIdle/null and count11. JSONL managed
reopen: capture stdout from process creation; require root execution.failed/
LIMIT_EXCEEDED plus matching-period settlement/outcome failed, same terminal
counters, awaitIdle/null. Total provider count11 after both. Do not require late
HTTP startup replay; keep mandatory JSONL terminals and separate rebuild/root128
protections. Public evidence example: coordinator supplies probe R2 summary.

COMPAT02: partial text→eligible SSE503→success and complete valid echo→eligible
SSE503→success are separate phases. Each requires one Step/two Attempts, one
schedule attempt2/retryAttempt2/mode continue/code PROVIDER_PROTOCOL; together4
requests. Consume/assert both request records per phase before the next, matching
scenario input/history; never discard unmatched evidence. Text failure stays SSE503.
Capture each second request and its ordered continuation history. Preserve:

| Separate chain | Steps/Attempts | Schedules |
| --- | --- | --- |
| M3B pre-output EOF→success | 1/2 | retry |
| M3B partial EOF→success | 1/2 | continue; these sessions total4 requests |
| M3D503→partialEOF→success | 1/3 | steps[1,1], attempts/retryAttempts[2,3], retry then continue |
| M3D completed echo Step1→partialEOF Step2→continue Step2 | 2/3 | prior committed echo/result once; no replay |

Every partial continuation retains failed assistant/failure annotation, applicable
linked result, exact synthetic user and successful assistant with distinct ID in
history order. Prior completed spans stay before the failed later Step. Synthetic:
"The previous response was interrupted. Continue from where you left off without repeating completed content."
Exact next request contains settled failed span/applicable result before that user.
Await terminal, settlement and settled history; preserve terminal/veto/exhaustion.

COMPAT03: caller timeout60000 (300000 invalid). Explicit-release-only gates until
release/cleanup; no timed completion. Bound controls within accepted deadline.
Keep31 acks/exact batch, original-root physical steps3/LIMIT_EXCEEDED, no user33
promotion there, distinct successor afterStep0/fresh steps1, exact history/four
requests. COMPAT04: preserve preset responses, interrupted/user original, distinct
successful steer period, parked queue/two requests.

COMPAT05: preserve v1.3 logical/managed→physical/off→physical/managed sequences:
SIGKILL gives exact restart; public correlated acknowledged close gives shutdown;
counters1/1 and one request persist. Direct close/EOF→managed still recovers when
no off reopen consumed claim. Close is acknowledged command; EOF closes stdin.
COMPAT06–07: preserve construction deadlines/reload/stale handles, fixed fragments,
all other retained assertions and unrelated frozen work.

Own four dedicated M3A/B/C/D test modules only; no production inspection, SQL or
committed opaque-fixture changes. Python stdlib, temporary profiles and synthetic
loopback providers. Coordinator supplies runtime paths and runs tests. Clean all
owned resources; report actual results/hashes.

## v1.4 operation clarification

Update the existing M3B attempt11 HTTP case too: durable failed/LIMIT_EXCEEDED,
steps1/physicalAttempts11, awaitIdle/null and exactly11 requests, without late
startup-SSE waits. It may use acknowledged graceful close while request11 is held
then managed reopening; mandatory actual SIGKILL/independent HTTP copy/byte-zero
JSONL failure and settlement remain in the new case. Do not leave, skip or disable
the known failing old case. Release-only gates apply specifically to the promotion
fixture mode; preserve other M3A gate behavior. Requirements/version unchanged.
