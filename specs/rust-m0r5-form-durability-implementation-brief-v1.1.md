# Form durable history and restart implementation brief v1.1

FD01–06, M0.41.r05, 1-101. M0.41.r02–r04 accepted. Form events and current state are ephemeral in the direct HTTP API. Test the durable session boundary with one genuine two-process run using the pinned persistent server-process profile and the exact same owned SQLite path.

Create a session and capture export plus snapshot log. Expect empty exported messages, session.created seq0 and log.synced0. Create four synthetic forms, leave P pending, answer A, reject R and retain pending, cancel C. Check detail states/P and R pending membership, then compare export and log to the initial baseline. Stop and reap process 1 before starting process 2 with the same owned path/configuration. Session survives with exact initial export/log; old form details 404 and both pending lists empty. Capture unique PIDs, namespace, version and actual scope/EOF/refusal for both processes. Keep prior runtime qualifications immutable. The conclusion concerns direct Form effects, within the observed fixture.

FD02–FD04 public interface and literals are frozen in the v1.1 tester brief. Require full decoded history comparisons and exact old-form 404 responses. The collector validates process 2 scope separately after process 1 markers are retained in the result.
