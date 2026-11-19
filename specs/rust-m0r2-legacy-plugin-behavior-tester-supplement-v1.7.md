# Legacy natural shell.env public tester supplement v1.7

1-078 / M0.54.r02, attempt9. Requirements SL01–SL06.

- **SL01.** One actual case “observes plugin shell environment through a real PTY child marker”, Legacy historical-lock/Bun1.3.14. Prior WebSocket timeout remains independently open.
- **SL02.** Real host loaded one owned local plugin. Naturally invoke hook on HTTP PTY creation; no manual call. Exact leaf legacy-plugin:hook:shell.env.
- **SL03.** POST /api/pty with JSON, x-opencode-directory owned project, command /bin/sh with child cwd, caller env CALLER=caller, SHARED=caller, TERM=caller. Local plugin sets SHARED=plugin, PLUGIN=plugin, TERM=plugin and HOOK_CWD to requested hook cwd. Script checks stdin/stdout terminals and writes marker to a separately supplied owned output path.
- **SL04.** Expect200 envelope {location,data}, exact directory, id and positive child PID. GET reaches data.status exited and exitCode0. Exact marker is caller|plugin|plugin|xterm-256color|<ownedChild> followed by one LF, verified byte-for-byte.
- **SL05.** DELETE204, subsequent GET404, child PID absent, instance/DB cleanup and owned mount/root teardown. No WebSocket claim or FS API qualification.
- **SL06.** Receipt with statuses, independent child PID observation, exact marker, cleanup and evidence references. Actual 1 pass, 0 fail, test30s/wrapper180s, unchanged input hashes. Whole story remains open.

Canonical route clarification for SL02–SL05. Use /api/pty for all calls and keep the same owned directory header. Record exitCode only from the actual GET200 response. The legacy compatibility /pty route is outside this case.
