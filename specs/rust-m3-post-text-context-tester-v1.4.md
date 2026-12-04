# Public fixture cleanup v1.4 — PT-R02/03

Attempt 5, test only. Both public scenarios passed, but Python reported unclosed TextIOWrapper resources for owned subprocess stdout pipes after owner reopen/cleanup. Close those pipes when their owned processes are reaped, including the already-exited and normal close_owner paths. Keep bounded graceful shutdown/fallback, real behavior checks and event subscriptions. Change only the existing owned Python test file. Coordinator reruns both public cases.
