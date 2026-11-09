# M3D-CANCEL-QUAL implementation brief v1.0

Qualify existing M3D04/06/07 cancellation requirements. Stable IDs CANCEL01–07.
Authority: `rust-m3d-public-contract.md`, nondestructive cancellation v1.3,
and retained M1C admission/lifecycle contracts. No protocol change.

Production ownership: **no production writes**. If public tests expose a defect,
return consolidated observations to coordinator/analyst before assigning a
narrow production correction. Existing frozen222 inputs remain unchanged.

- CANCEL01 Validation: string/JSON-safe-integer IDs include empty strings;
  control and target IDs differ by JSON type/value. Malformed envelope gives
  null-ID INVALID_REQUEST. Valid envelope with missing/invalid requestID or equal
  IDs gives control-correlated INVALID_REQUEST. Ignore extras. Invalid controls
  must not interrupt or change ongoing work.
- CANCEL02 Unmatched targets: unknown/completed/nonretry/already-cancelled requests
  return success `{cancelled:false}`. No NOT_FOUND. No default SDK/instance is
  required. Active nonretry cancellation leaves its normal result intact.
- CANCEL03 Active Effect: interrupt held retry work and await a separately held
  finalizer. No original terminal reply or successful acknowledgement before
  cleanup. Afterwards emit one sanitized CALL_FAILED original before the accepting
  `{cancelled:true}` acknowledgement.
- CANCEL04 Repeated controls: same-target controls during finalization all await
  cleanup/original; one original and acknowledgements in control arrival order.
  First accepting control returns true, later already-cancelled controls false.
  Include typed-ID distinction and cancellation after an observed terminal reply.
- CANCEL05 Admission: controls bypass ordinary queue/busy handling. Preserve M1C
  FIFO/RESOURCE_BUSY and target reservation through cleanup, original reply and
  accepting acknowledgement. Invalid/unmatched controls neither unblock ordinary
  work nor interrupt unrelated work.
- CANCEL06 Isolation: preserve identity/registrations/other invocations; same
  handle dispatches successfully again and another instance retains behavior.
  No disposal/reload substitute. Promise work remains cooperative, without a new
  signal parameter.
- CANCEL07 Qualification: bounded gates, synthetic fixtures, raw ordered replies,
  focused completed run and independent review; report hashes/exit/count/duration.

Tester owns only `rust/e2e/test_m3d_cancel.py` and new
`rust/e2e/fixtures/m3d/cancel-*`. No changes to existing tests, fixtures,
production, briefs or dependencies. Coordinator supplies binary/Bun/host paths
and owns runtime. Plan acceptance and disjoint-path confirmation precede writes.
Uncooperative cleanup retains bounded nonzero termination, never invented success.
