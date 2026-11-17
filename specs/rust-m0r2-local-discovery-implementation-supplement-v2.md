# Implementation supplement v2 — LOCAL01–06

Four scenarios/17 first-cycle requests unchanged; production NONE. Keep Effect.gen
synchronous; yield JS async work through Effect.promise(async()=>...). shutdown is
an Effect waiting for shutdown,not callable/disposal. Actual enclosing Effect.scoped
completion disposes server. Return validated app port with observations instead of
optional outer binding; separately validate/save numeric Bun receiver port.

Attempt1 failed strict gate,target not run. Preserve evidence; reserve2 before
corrections. Strict typing next; all previous cleanup/isolation/immutable evidence
requirements stay unchanged.
