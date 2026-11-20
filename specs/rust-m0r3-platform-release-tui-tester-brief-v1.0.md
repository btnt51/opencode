# ARM64 released CLI TUI public tester brief v1.0

TU01–TU06. Exact provided B01, N01 or B04 released CLI or qualified Alpine launcher starts an owned loopback server with serve --stdio --hostname 127.0.0.1 --port 0. Authenticate with private fixture credentials. GET /api/info returns 200, version2.0.16 and the direct server PID.

Run the same CLI with --server followed by the owned URL and workspace. On a real 120x30 parent PTY, a decoded screen contains Ask anything…, commands and the exact workspace. Use incremental UTF-8/VT decoding and ordinary terminal query responses. No prompt or model calls. Ctrl-X then q gives natural client exit0 and no signal. GET /api/info still returns the same PID/version. Close stdin, require natural server exit0, reap and listener refusal.

Record frame, raw stream digest, safe failure stage, verified identities, elapsed phases and cleanup. Preserve separate stderr. Timeout and forced cleanup do not pass. Never print private credentials. Tester owns only new public test paths under rust/e2e/tests/platform-capabilities/tui/.
