# M0.45.r01 physical streams and logical Step record v1.0

Story 1-138. Accepted M0.44.r01–r08 prerequisite gates. Use accepted final M0G r4 source corpus and closure/freeze. No Original rerun or production edits.

- **SA01** Confirm final freeze acceptance/CLEAR, same source baseline and Bun1.4.2, report/exit/cleanup digests, data status pass and no errors. Treat retained provenance as archival where exact original tooling has moved.
- **SA02** G01 normal: actual primary POST /v1/responses stream true, one response200, one durable Step start/streamed/end followed by execution success, seq7/10/11/12.
- **SA03** G02 retry: two primary requests, first 503 x-should-retry true, second200, two starts same assistant ID and one ended. Filter received/response pair as one call and title requests separate.
- **SA04** One visible final assistant per case, exact persisted time and finish, fixture answer and input20/output4, cost0. G02 projection uses the second start payload timestamp as message creation time. Do not manufacture physical attempt ID or numeric Step field.
- **SA05** G02 durable seq7/8/9/12/13/14 exactly, retry attempt2/error status503 and matching aggregate/shown assistant. G01 rereads dedup durable identities.
- **SA06** Publish bounded operation-linked projection without raw instructions/headers. Use final exit0/non-watchdog/cleanup. Reuse exact native source evidence and independently review. Separate r02 allowance, r03 history continuation, restart and claims.

Coordinator owns documentary projection and ledger. No application or test changes.
