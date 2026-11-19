# Implementation brief v1.0 — 1-164 / M0.47.r06

- **OR01**. Accepted M0.47.r04 prerequisite. Bind pinned Original compaction source, exact accepted NF-AUTO runtime case and source assertions.
- **OR02**. In the automatic path, rate-limit and interruption leave the installed checkpoint intact. An interrupted compaction records compaction.interrupted. These cases do not enter overflow recovery.
- **OR03**. Known native overflow falls back through local compaction using durable history. A failed local attempt retains the installed checkpoint, five calls are observed at that phase, and the local request contains Original durable request without encrypted_1.
- **OR04**. The successful local recovery completes with recoveredOverflow=true, seven calls in the test sequence and a durable summary with Recovered locally. Keep scoped automatic native path; unrelated runner rebuilds and profile changes stay separate.
- **OR05**. Project the existing accepted evidence and canonical check and obtain independent review. New Original runs zero.
