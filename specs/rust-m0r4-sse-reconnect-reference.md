# SSE disconnect and reconnect

The native test opened a durable subscription with `after=0&follow=true` and received sequence 1 followed by its sync marker. It also opened a volatile stream and received a connected event. The client closed both before sending an update that produced sequence 2.

A new durable subscription using `after=1&follow=true` replayed sequence 2 and synced through it. A fresh volatile subscription announced its own connection. The subsequent update produced sequence 3 on both streams with the same application event ID and title. The new volatile response prefix through sequence 3 omitted the disconnected update.

The run used the pinned public server-process profile with event persistence enabled. It retained all four bounded HTTP entity-body prefixes and the client-side timings. The host scope closed after stdin EOF, the process was reaped, the listener refused connections, and the temporary root was removed.
