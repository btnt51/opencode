# M0-R1 lifecycle v1.5 — evidence boundary clarification

Analyst public clarification; no API/schema/paired-brief revision.

Snapshot database paths identify namespace locations. Cleanup.owned_paths records
owned host backing paths; no textual mapping between them is prescribed publicly.
L09 tests require its database-path directory present/directory/0700 through final,
then declared complete cleanup with all declared paths removed and generations
stopped. Do not require the namespace path or invented host-layout suffix in
cleanup.owned_paths. Root must separately attest mapped host fixture removal using
captured namespace/mount provenance and actual host cleanup audit. That physical
proof remains mandatory for acceptance.

Ended generations retain measured identity/established role and truthful
alive:false. Do not require one fixed state/executable/argv combination. Measured
zombie state or remaining metadata may be valid; unavailable fields may be
null/empty as allowed. Root separately proves eventual reaping and process absence
during cleanup. No invented current metadata or success is permitted.
