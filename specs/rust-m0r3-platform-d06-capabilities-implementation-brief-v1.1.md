# D06 runtime diagnostic implementation amendment v1.1

DC03–DC06, 1-032 / M0.36.r03 attempt15. Keep the same production AppImage, bundled CLI, scoped assertions and owned namespace. Raise HTTP request cap to 15s subject to a 90s helper deadline. Allow 260s for the public Desktop adapter, 290s for the parent wait and 345s for the outer launch and independent cleanup. Keep private devpts/ptmx, same PID/hash and natural exit/cleanup checks.

Record sanitized phase, method, route without query, time elapsed, response status and media type, or safe name/code/cause-code and abort/timeout flag. Keep response decoding/validation distinct. Never repeat uncertain writes or creates. The earlier generic error is unresolved. Preserve frozen runners and artifacts. Own only new adapter and evidence files.
