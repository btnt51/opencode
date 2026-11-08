# Public steering correction subbrief v1.1 — M3C02/03/04/07

Requirements remain public v1.2. Own only `rust/e2e/test_m2g_steering.py` for this
batch. Other three retained modules are frozen under root's native run. Plan first;
root owns runs. Read only owned tests and public contracts. No production, private
reviews, diffs, SQL, credentials or external calls. Syntax-check and freeze hashes.

1. HTTP admission/promotion: retain period-start, root-start and initial `[root]`
   promotion/afterStep0 separately. After step1 response, select `[next,direct]`
   promotion/afterStep1 and text by period/root/step. Preserve request contents,
   allowance and settlement.
2. HTTP invalid delivery: retain period payload from its first read, then select
   root-start and initial promotion. Do not consume three frames while expecting
   only two. Keep rejection/mode assertions while held; match terminal/text later.
3. Distinct-Session reservation: start the first root through `session.steer`,
   producing steer-scoped intent. Keep queued-reservation cancellation for the
   other Session. Admit `next`, demote to queue, finish first root and await idle;
   `next` remains queued/no provider. Default input-scoped prompt could consume it.
4. Echo-once rejection: select `[next]`/afterStep1, excluding initial `[root]`.
   Request1 must force echo and commit exactly one completion for `first-call`.
   Request2 requires tool_choice none; forbidden `second-call` yields
   PROVIDER_PROTOCOL with no second tool execution/pair. Preserve steps2 and
   committed first-pair history. Do not relax first-call count if it still fails;
   report matching public call/period observations.
5. Promotion-budget atomicity: original root's initial promotion counts1.
   Attempted batch32 yields LIMIT_EXCEEDED without later promotion or step2 for
   that root. Its surviving wake may start distinct successor period/root `s0`.
   Require successor's initial promotion to contain all32 IDs atomically/in order;
   finish its held request and await idle. Root+32 inputs across two roots is valid.
6. Idle steer priority: preserve steer-only `[a,b]` and parked-q checks. Activate
   final q with acknowledged input wake, observe request, provide response, then
   await completion/settlement; or async resume whose reply is collected afterward.
7. Max-step reset: require initial `[root]`/afterStep0 and later `[next]`/afterStep1.
   Compare tool completion/pair ordering against the later promotion only. Keep
   echo policy, step2, history and no duplicate later promotion assertions.
8. Whole initial-batch preflight: preserve passing rejection/state checks. After
   cancelling `big-b`, use acknowledged steer wake, observe `big-a` start/promotion/
   request, reply, then await settlement before next phase. Match exact root/period
   instead of old buffered promotions. Do not change production bounds.
9. Modified failed-successor assertion: prohibit promotion of the pending item into
   the failed period, but allow its required initial root promotion. Require original
   settlement failed/PROVIDER_FAILED and distinct successor single delivery and
   completion. This strengthened case changed after the earlier run imported its
   source and must receive actual affected validation.

Use bounded waits, preserve all captured records, and keep the file frozen until
root completes validation. Report source-derived changes, syntax and SHA256.

## Preserved HTTP ordering supplement — M3C04/07

Requirements and payload/count assertions remain unchanged; initial promotion versus
root-start stays unconstrained. Retain inherited model-span ordering:

- M2B echo continuation: period start < root start < tool completion(step1) <
  text(step2) < root completion < period settlement. Initial promotion precedes
  tool completion.
- M2G admission: period start precedes root start/initial promotion; root start <
  step1 text < later promotion < step2 text < root completion < settlement.
  Initial promotion precedes step1 text.
- M2G invalid delivery: period start precedes both roots' events; each root start <
  its text < its completion; first root completion < queued root start; queued
  completion < settlement.

Keep identities, modes, tool linkage, history, provider counts and raw capture.
Validate affected methods after restoring these assertions.
