# D06 packaged capabilities public tester brief v1.0

1-032 / M0.36.r03, attempt13. Public tests under rust/e2e/tests/platform-capabilities/d06/. No production inspection.

- **DC01.** Production AppImage public packaged window, OpenCode2.0.16/Electron44.4.3 and real backend. This test uses the Desktop-created backend only.
- **DC02.** Provided pinned @opencode/client/service public module and owned service file. Service.discover with version2.0.16 and Service.headers. GET /api/info before/after capability batch returns200 and identical version/PID matching expected backend. Never print credentials or include them in artifacts.
- **DC03.** POST /api/experimental/fs/write?path=dc/data.txt with owned location[directory], octet-stream bytes D06_FS LF. Expect200 JSON with absolute owned path. GET /api/fs/read/dc/data.txt with same location returns200, text/plain essence and exact raw bytes.
- **DC04.** POST /api/pty on same location, command /bin/sh and owned cwd. Script verifies stdin/stdout terminal, prints D06_READY, reads D06_INPUT, prints D06_OK, exits0. Authenticated WebSocket /api/pty/<id>/connect with cursor0. Wait for READY before sending D06_INPUT LF, then require OK. Exclude cursor-control frames and tolerate terminal CRLF. GET confirms exited/exitCode0, DELETE204, subsequent GET404 and exact child PID absent. PTY20s, HTTP2s.
- **DC05.** Checker45s before natural Desktop quit. Existing public Electron test may be reused via a separate version which accommodates the helper and normal runtime deadline. Later independently observe Desktop exit0/PID absent, public backend stop/reaping/refusal, Xvfb and private devpts cleanup.
- **DC06.** Emit JSON without secrets with exact backend PID, raw FS match, ordered duplex markers, status codes, child PID/absence and evidence limits. A failing check must return nonzero and preserve bounded cleanup. Return a test plan before edits and freeze checker paths/hashes. Do not launch application before coordinator binds inputs.
