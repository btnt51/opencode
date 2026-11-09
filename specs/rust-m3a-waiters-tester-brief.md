# M3A-WAITERS public tester brief v1.0

Task WAIT01–04; plan before edits. Own only `rust/e2e/test_m3a_recovery.py`.
No production inspection/edits or other fixture/dependency changes.

- WAIT01: Preserve Serve timeout default5000; make it optionally configurable.
  Only the affected recovery/waiter case uses60000 for both launches and existing
  explicit-release provider mode. Hold gates until intentional release/cleanup.
- WAIT02: After managed recovery, observe Session s/root text.delta and matching
  running history. Start one session.resume and seven session.awaitIdle requests
  for s. Require the ninth valid wait-class probe on known idle Session idle-probe
  to return409/BUSY while s remains running. Thread creation is not admission
  evidence. awaitIdle requires inherited sessionID and is Session-scoped; the
  outstanding waiter quota is process-wide. Retain the public witness.
- WAIT03: Preserve responsive history/inbox/admission/cancellation controls.
  Interrupt s and require HTTP200 `{interrupted:true}`, matching root reason user,
  same-period settlement outcome interrupted/code null/reason user, resume501
  returning409/INTERRUPTED, and all seven awaitIdle replies returning200/ok:true/
  result null with exact correlation. Preserve retained inbox and no additional
  provider requests.
- WAIT04: Client deadlines must cover the bounded admission/interruption sequence.
  On every outcome interrupt/close owned work as appropriate, release gates and
  join all threads/processes. Preserve other fixtures and disconnect coverage.

Coordinator owns runtime. Use supplied OPENCODE_RUST_BIN, OPENCODE_BUN and
OPENCODE_BRIDGE_HOST, from rust/: `PYTHONPATH=e2e python3 -m unittest -v
test_m3a_recovery.RecoveryTests.test_http_recovery_busy_controls_and_named_interrupt`.
Return plan, syntax results and source hash; no runtime during authoring.
Previous150 passing cases do not turn the failed full run into a pass.
