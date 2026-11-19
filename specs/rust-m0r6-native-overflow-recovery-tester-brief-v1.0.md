# Public acceptance brief v1.0 — 1-164 / M0.47.r06

- **OR01**. Exact Original case and accepted usage/checkpoint prerequisite.
- **OR02**. Automatic rate-limit and explicit interruption preserve the prior checkpoint; interruption records compaction.interrupted.
- **OR03**. Known overflow reaches local recovery from durable history. Failed recovery preserves the previously installed checkpoint. At that point count five provider calls and confirm the local request includes the durable user without the superseded encrypted window.
- **OR04**. Successful known-overflow recovery returns recoveredOverflow=true, reaches seven calls and stores the exact local summary.
- **OR05**. Review accepted case evidence and scope. Canonical checks pass and no new Original execution is needed.
