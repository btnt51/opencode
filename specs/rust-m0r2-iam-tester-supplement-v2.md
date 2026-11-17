# Public operation supplement v2 — IAM01–06

The 16-case/13-request oracle is unchanged. Begin only after coordinator reserves
attempt2. Correct only your owned iam-resolution files.

Factory options must retain the public literal type: use
`satisfies AmazonBedrock.Config` or `AmazonBedrockMantle.Config`, or the corresponding
explicit public type. Keep auth `"sigv4"`, not arbitrary string; no unsafe assertions
or any. Save server.port before stopping; guard `typeof port === "number"` before
number-only use and reuse the saved port for TCP. For node:net callback use a public
error-property guard, such as `"code" in error && error.code === "ECONNREFUSED"`,
or valid NodeJS.ErrnoException narrowing. Never fabricate Error fields.

Full-parent 210s includes root cleanup. Implement the owned public function
`finalize_root_cleanup(root, prior_failure, evidence_path, *, deadline)`, with an
absolute Python time.monotonic() deadline passed by the actual parent. Always attempt
owned-root removal even with a prior failure. Use an owned remover child process,
for example `/usr/bin/rm -rf -- <owned-root>`, never unowned paths. Bound waits by
remaining time while reserving TERM/KILL/reap/evidence time. Do not block indefinitely
in synchronous recursive deletion. Timeout, nonzero exit, unreaped remover or root
still present means rootFailure/cleanup failure, never PASS.

Return and persist rootRemoved, rootFailure, cleanupFailure, rootRemoverReaped.
Prior nonnull cleanupFailure wins first-error selection without skipping removal.
Keep primary operation failure separate. Regression in test_cleanup.py uses a real
temporary directory with a file, prior failure and future monotonic deadline. Call
the SAME finalizer as actual finally; assert root gone, prior failure unchanged,
rootFailure null, remover reaped and persisted result. No mocks/SDK/model calls or
production reads. Operation: `python3 -m unittest test_cleanup.py` from own directory.

Finish all corrections and report before coordinator gates. First failed gate STOP;
no retry in the same attempt.
