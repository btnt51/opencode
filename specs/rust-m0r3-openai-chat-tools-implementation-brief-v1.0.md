# M0.33.r03 / story 1-020 — v1.0

- TC01 binds TC01, protocol:openai-chat, baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a and accepted M0.33.r01 attempt 7.
- TC02 fixes one first request with compatibility maxTokensField=max_tokens, supportsStore=false, supportsStrictMode=false, model gpt-4o-mini, max_tokens 80 and temperature 0.
- TC03 requires get_weather with ID call_tyZNHs2AudCbG4XJUEmX5Waw, five ordered fragments and final input city Paris. The literal fragment list is ["{\"", "city", "\":\"", "Paris", "\"}"]. First reason tool_calls, usage 64/14/78 and 11 projected events.
- TC04 carries the same ID, JSON arguments and exact tool result content {"temperature":22,"condition":"sunny"} in interaction 2. Same initial messages, tool declaration and generation settings.
- TC05 retains fourteen ordered fragments, final text The weather in Paris is sunny with a temperature of 22°C., stop reason, usage 96/15/111 and 19 projected events. Preserve raw usage and omit optional absent counts.
- TC06 covers two ordered interactions from one historical recording. Source-derived output excludes actual tool invocation, autonomous orchestration, permissions, errors and cleanup. Whole protocol parent and Epic remain open.

Root owns only evidence/reference outputs. Use the pinned single drives-a-tool-loop-end-to-end recording and source contracts for request lowering, argument accumulation, tool finalization and late usage. Preserve order and historical provenance. Independently review source expectations before public QA. No production or test code, runtime or network.
