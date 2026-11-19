# Native WebSocket handshake and authentication

OpenCode 2.0.16 exposed two WebSocket routes in this qualification, one for ordinary PTY and one for persistent PTY. The runner created one owned terminal of each type. On each route, Basic credentials, the supported credential query and a freshly issued ticket produced HTTP 101 with the expected handshake response. The ordinary route emitted cursor metadata and the persistent route sent an attachment acknowledgement.

The tests used an isolated native Linux ARM64 loopback and the pinned 0.1.13 persistent PTY companion. Application cleanup deleted both terminals and shut down the companion. Server stdin EOF then returned exit 0. The namespace check found no remaining companion process and the outer temporary root was removed.

Plugin RPC has a separate HTTP POST route with the shared server authorization contract. This story records that transport and authentication placement from the pinned source. Request correlation and outcome, application errors, and disconnect/reconnect have separate tasks.
