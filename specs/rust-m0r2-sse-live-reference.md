# Durable SSE replay and live delivery

The positive observation used the pinned OpenCode 2.0.16 source through the public server-process entrypoint on Bun 1.4.2. The host explicitly enabled `events.persist`. Its HTTP listener was confined to loopback in a private network namespace.

The client created a session and renamed it before subscribing with `follow=true`. After reading sequence 0, it submitted another rename. The stream then delivered sequence 1, `log.synced` at watermark 1, and sequence 2. After reading the marker and sequence 2, the client submitted a Unicode rename and received sequence 3. The stored request and frame timings establish these client-side observation points.

A separate compiled CLI launch with default event settings accepted the two mutations and emitted only the watermark 1 in the captured stream prefix. It did not reach the selected live assertions. That attempt remains distinct from the persistent profile.

The successful run shut down after stdin EOF. The host scope closed, the server process was reaped, the listener refused connections, and the temporary root was removed. Reconnect, cancellation and backpressure have separate qualification tasks.
