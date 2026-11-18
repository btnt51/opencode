# OpenAI Chat normal EOF and stream cancellation

SC01 uses OpenAI Chat at baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. The normal EOF variant sends the three selected fixture records, which contain `Hello`, ` world` and `stop`, then ends without the helper's sentinel. The decoder contract emits step-start, text-start, both text deltas, text-end, step-finish and finish. The resulting text is `Hello world`. Both terminal events carry normalized and raw `stop`; usage is absent.

The prefix cancellation variant sends only the initial text frame and keeps an owned loopback response open. The client consumes one step-start event through its public stream. The observation must show that the receiver sees request abort or body cancellation before being explicitly stopped. The test also records scope disposal, server stop, TCP refusal and parent cleanup. The isolated runtime test observed both cancellation callbacks before stop, one step-start event, scope disposal, TCP refusal, child exit and reap, and removal of the owned root. The full launcher finished in 1.685 seconds.

The EOF variant documents the source contract. The cancellation qualification will cover the actual local HTTP response boundary only.
