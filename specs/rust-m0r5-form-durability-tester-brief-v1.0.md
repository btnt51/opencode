# Public Form durability test v1.0

FD01–06. Plan before writing. Own rust/e2e/tests/form-durability/. Bind the supplied public persistent native host, synthetic auth and owned same workspace/database.

POST /api/session with binding title and location.directory, require200/data.id. GET /api/experimental/session/<id>/export returns data.info and data.messages empty. GET /api/experimental/session/<id>/log?follow=false contains session.created durable.seq0 and marker log.synced seq0. Capture exact bodies.

Create P/A/R/C using supplied fixed IDs and required string field. P left pending, reply A with bound answer204, reply R with {}400 and exact bound rejection, DELETE C204. Owner details data.state pending/answered/pending/cancelled, both owner/location pending lists exactly P/R. Compare current export/log exactly to initial bodies.

Close process1 EOF, exit0/reap/ECONNREFUSED. Start process2 with same stable SQLite/workspace/configuration. Session read200, exact equal export/log, four old details404 and owner/location lists empty. Require unique child PIDs and each real scope/EOF/exit/reap/refusal. Coordinator independently checks final root. Use only approved public tests and artifact bindings, sanitized receipts and exact cases.
