# Public SSE reconnect test v1.0

RC01–06. Return plan first. Own rust/e2e/tests/sse-reconnect/ only. Approved public artifacts and test helper allow authenticated localhost HTTP to an owned persistent server process. No production inspection.

Use titles from binding. Create session200, PATCH before204. Open durable after=0&follow=true; require rename1 and synced1. Open volatile /api/event, require server.connected. Close both responses/connections before PATCH disconnected204. Open new durable after=1&follow=true; require exact rename2 and synced2, no replayed seq1. Open new volatile, require fresh connected. PATCH after204. Receive seq3 in both transports with shared ID and exact owning session and title. The new volatile prefix contains no seq2 of this session. Selected events use JSON data.sessionID, durable.aggregateID, durable.seq, id; sync records use top-level aggregateID, seq.

Capture four bounded response prefixes and timestamps, close client sockets, dispose server by stdin EOF, require actual exit0/reap/refusal and coordinator root cleanup. Match status and media types, retain only sanitized public output. No cancellation/backpressure/retry claim.
