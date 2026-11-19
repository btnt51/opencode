# Public pending mutation receipt scenario v1.0

Story 1-134/M0.44.r06. Plan first. Own only `rust/e2e/tests/pending-mutation/run_scenario.py`; read this, approved public cases/runtime binding, and `rust/e2e/tests/first-admission/run_scenario.py` / `rust/e2e/tests/durable-delivery/run_scenario.py` only. Probe and production source opaque. Runner flags --binding --binary --owned-root --server-entrypoint. Coordinator launches. Child [binary,"--no-env-file","run",entrypoint] from owned-root/workspace, no listener, no model. Write owned result.json with cleanup.pid for launcher. Author syntax only.

**CU01–02** Public case IDs and payloads in `specs/evidence/rust-m0r6-pending-mutation/cases.json`. Initial both messages empty; primary events created0/U enqueued1/S enqueued2, other created0/O enqueued1. Receipt {probe:"pending-mutation",pid,initial,phases:[Phase x9],finalPublicMessages,wakes:[{sessionID}],resumes:0}. Phase {id,before,after,result}. State {primary:Snapshot,other:Snapshot}; snapshot {inbox,messages,events,watermark}, row schemas per approved FI/DD public helper. result {kind:"success",value:null|number|Info} or {kind:"failure",error:{_tag,sessionID,inboxID}}.

**CU03–04** Each prior state exactly equals next before; other exactly initial through all phases. Same/foreign/repeat/delivered errors exact _tag Session.InboxConflictError, matched session and item, before=after. Every successful phase preserves previous event prefix, unrelated rows/watermark fields and no unauthorized changes.

| Phase | Expected |
|---|---|
| CU-STEER | S queue→steer, delivery event seq3, null |
| CU-QUEUE | S steer→queue, delivery event seq4, null |
| CU-SAME | queue S again, conflict(primary,S), unchanged |
| CU-FOREIGN | other cancel S, conflict(other,S), unchanged |
| CU-CANCEL | cancel U, remove only U, cancel event seq5, null |
| CU-REPEAT | cancel U, conflict(primary,U), unchanged |
| CU-READMIT | first input return for U with new bound queue payload, enqueue seq6 |
| CU-DELIVER | promote S, success1, visible original S and delivered seq7, U remains pending |
| CU-DELIVERED | queue delivered S, conflict(primary,S), unchanged |

**CU05** On changes S retains timestamp/sequence/ID/metadata/description. Cancelled initial U never visible; re-admitted U exact bound new payload and remains pending. Final original S sole message, DB independent row identity and time agree with public and delivery event. Final ordered events seq0–7 and watermark7. Wakes [{sessionID:primary}], resumes0.

**CU06** Verify bind/executable/Bun version, operation <=40s/disposal <=10s/outer <=65s, natural child exit0/reap, exact before-app-disposal/after-app-disposal markers and PID. Retain public observations and first failure; no rerun, HTTP conflict equivalence, restart, model, or parent claim.
