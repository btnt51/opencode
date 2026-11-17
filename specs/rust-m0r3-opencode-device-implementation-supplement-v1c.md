# Implementation supplement v1c

OC01–06 contract unchanged. Public Authorization failure exposes .message directly,
not .error.message. No .cause serialization. LocationServiceMap.get returns Layer;
case finalizer precedes Location-layer disposal, which precedes application disposal.
Fully scoped graph captured by Effect.exit observes defects without leaking private
causes. Real end marker follows settlement. Local driver writes evidence/<case>.spawn.json
and evidence/<case>.parent.json. Public appendix includes canonical nesting. No runs.
