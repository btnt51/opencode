# Public supplement v1e — normal parent receipt chronology

Accepted process driver reports root-cleanup completion before its nested remover-reap
receipt timestamp. Validate exact normal-success ordering with parsed UTC timestamps:
```
copiedResult.completedAt <= child.observedExitAt <= child.reapedAt <= evidenceCopiedAt
<= rootCleanup.startedAt <= rootCleanup.completedAt <= rootCleanup.remover.reapedAt
<= parent.completedAt
```
No tolerance. For Console implement owned validate_parent(case,parent_path,owned_root,
copied_result_completed_at) instead of calling External.validate_parent. Do not edit
helpers/evidence timestamps. Other selected process/watch APIs remain unchanged.
Retain one child, positive matching PID/PGID, OWNED_PROCESS, exit0/no signal/reaped,
no unexpected signals/errors, actual copied result/stream files, rootallocated/removed/
actually absent (including symlink), remover positivePID/exit0/no signal/reaped, deadlines.
Missing/late reap, remaining root, failed remover still fails.
Revalidate saved public OC04 parent/result before native dispatch. OC01–04 observations
remain bounded; OC05/06 unobserved. Full sixcase/21request aggregate plus explicit reuse
provenance required for acceptance. No other oracle/lifecycle change or generic probes.
