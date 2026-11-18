# Legacy API operation contracts

The [catalog](evidence/rust-m0r2-legacy-api/catalog.json) contains 127 Legacy operation leaves from pinned OpenCode source revision e51fc3232e41bfaa73e7d324f0d40112337b04a0. Each leaf carries its method, path, request parameters and body declaration, success responses and declared errors. It links to the original OpenAPI operation by JSON Pointer. The catalog includes the 294 schemas reachable from the Legacy operations.

The pin's published OpenAPI declares 188 operations. The catalog lists 61 V2 operations separately, including the three V2 project-copy operations under /experimental/project/{projectID}/copy. The raw /doc route serves the OpenAPI document, the catch-all serves UI and static assets, and proxy middleware forwards requests. These hosting surfaces have no additional operation IDs.

| Operation | Public contract |
| --- | --- |
| event.subscribe | GET /event, SSE with Event schema |
| global.event | GET /global/event, SSE with GlobalEvent schema |
| vcs.diff.raw | GET /vcs/diff/raw, text/x-diff; charset=utf-8 |
| pty.connect | GET /pty/{ptyID}/connect, SDK 200 Boolean declaration and a source-derived WebSocket upgrade overlay |

The generated Legacy SDK removes 401 declarations, security metadata and request body requiredness. The server still applies conditional authorization and validates request payloads. The PTY overlay retains the source-derived empty 404, 400 and 403 outcomes in handler order. Browser origin restrictions and routing behavior remain subject to configuration and server policy.

All evidence in this qualification comes from the pinned source and public declarations. It records no server startup, HTTP execution, browser access, event delivery or WebSocket handshake.
