# M0-R1 lifecycle v1.4 — runtime evidence clarifications

Analyst recheck for R1L01/R1L03/R1L05/R1L07, 2026-11-10.
No scope/schema change or paired-brief revision is required.

- L05 initial/pre-start registration is exact raw bytes `{` plus LF. Successful
  start's output binds to its post-start valid registration. A malformed healthy
  registration must still fail validation.
- Registration/API PIDs are namespace PIDs. Match `namespace_pid`, then retain
  the measured report-visible `(pid,start_identity)` through later snapshots.
- Missing required evidence is an assertion failure. Registration absence after
  stop is expected. File presence, discovery outcome and process liveness differ.
- L09's failed daemon stays alive and registered through status and repeated
  failed start. `stopped` describes failed discovery. Validate failed-health
  authentication and the500 identity envelope.
- L07's stopped old generation remains alive until recovery; that exact generation
  must end afterward. PTY checks likewise track original terminal/helper generations.
- Readiness retains all polling attempts. Require a bounded sequence ending in200
  with matching live identity; preceding attempts may fail.
- L03/C03 paired CLI intervals overlap and share snapshots. Later sequential
  actions occur after both group members complete.

Run may read an unchanged manifest copied to another absolute readable file.
The frozen SHA, exact build records, absolute binary paths and identity bindings
remain unchanged. Run records the actual manifest input path. Run's manifest
need not be colocated with the original OUTPUT directory; binary paths come
from validated frozen build records.
