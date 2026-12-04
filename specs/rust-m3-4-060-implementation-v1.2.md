# 4-060 — continuation scope v1.2

Attempt 3, MV-R02/04/06. A root that still owes a model continuation after a tool span uses Steer selection at its safe boundary both before and after the move transaction. A following queued move waits for a true idle/Input boundary. For [steer to B, queue to A], the same root must make its next model request in B before the queue returns placement to A. Preserve this across recovery and reselect after cancel or delivery changes. Earlier tool results remain in the same Session's cumulative history. Other v1.1 requirements apply.
