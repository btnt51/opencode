# D06 runtime diagnostic public tester amendment v1.1

DC03–DC06, attempt15. Existing public FS byte/path/MIME checks, PTY READY/INPUT/OK, exited status, deletion and PID cleanup apply unchanged. This run uses frozen 2.0.16/Electron44.4.3 on native ARM64.

Use a 15s HTTP per-request cap and one 90s checker deadline. The Desktop adapter has a 260s total cap and a 95s checker-child bound. Preserve public arguments, sibling checker.mjs and diagnostic result file. For each request show phase, method, pathname only, elapsed time, status/media type on response, or sanitized exception name/code/cause-code and abort/timeout indication. Do not print arbitrary error messages, URLs with queries, headers, credentials or traces. Keep body validation separate. Never automatically repeat an uncertain write or create. Maintain natural exit and separate cleanup assertions. Own only a versioned new subdirectory of the existing public tester path.
