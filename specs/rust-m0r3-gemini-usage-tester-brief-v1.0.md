# M0.33.r04 Gemini usage, cache and reasoning v1.0

- UC01: One case GEMINI_USAGE_CACHE_REASONING_1, protocol:gemini, baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, accepted M0.33.r01 attempt 7.
- UC02: Exact pinned source-defined synthetic fixture with four ordered JSON SSE chunks and helper-added [DONE]. Request is the documentary POST to the specified .test model endpoint, body with user Say hello., concise system message, maxOutputTokens 20 and temperature 0.
- UC03: Input 5, inclusive output 3, noncached 4, cache-read 1, reasoning 1 and provider total 7. Preserve complete Google usage metadata. Cache-write and context counts are absent.
- UC04: Reasoning block reasoning-0 has thinking, text block text-0 has Hello! through Hello and !. Preserve ten projected events and ordering.
- UC05: STOP normalizes to stop; later usage-only frame updates usage; framing drops [DONE] and normal EOF finalizes.
- UC06: K-only documentary mapping. One synthetic fixture, no provider/cache observation, actual reasoning generation, measured token use, interruption or cleanup qualification. Parent and epic remain open.

Plan first. Read only manifest-declared public artifacts and hash hashOnly inputs as opaque bytes. Compare exact keys, typed values and ordered records; inspect prose scope manually. Use Python3 standard library, no jq, writes, code imports or executions. Stop at the first required failure.
