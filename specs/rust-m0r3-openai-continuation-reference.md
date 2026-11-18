# OpenAI Responses continuation rejection and full retry

EC01 follows one pinned WebSocket recording. The composed route transport ID is `http-json/sse`. The supplied WebSocket carrier selects the channel branch, and the checkpoint protocol is `open-responses.websocket.v1`.

The initial request produces `Ready.` and a response ID. The incremental request sends only the new user input and references that ID with `previous_response_id`. The provider returns `previous_response_not_found`. The expected error is a WebSocket receive-side Transport rejection with the `retry-full` recovery hint. The rejected step has no successful result or usage.

The caller explicitly makes a third request. It includes the original user input, opaque reasoning, prior assistant output and new user input, with no previous response ID. Opaque reasoning is represented by its UTF-8 length and SHA-256. The successful response gives `Recovered.`. Each success carries its own usage. Both completion frames project normalized `stop` and omit the raw finish reason.

The exchange is historical wire evidence. The readback is an expected source projection. The case covers the error mapping and request linkage. Current automatic retry, timing, connection reuse, session accounting and physical cleanup remain outside its scope.
