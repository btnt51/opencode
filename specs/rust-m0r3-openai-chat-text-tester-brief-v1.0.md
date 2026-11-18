# M0.33.r02 OpenAI Chat text reference — v1.0

- TX01: One case TX01, `protocol:openai-chat`, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. R01 inventory qualification accepted on attempt 7.
- TX02: The public caller is source-constructed with compatibility maxTokensField=max_tokens and supportsStore=false. Expected POST JSON preserves the fixed prompt, max_tokens 20, temperature 0, streaming and include_usage. Omit store and max_completion_tokens under this compatibility choice.
- TX03: HTTP 200, five ordered SSE JSON frames then [DONE]. Expected decoded text is Hello! and the ordered events are step-start, text-start, delta Hello, delta !, text-end, step-finish, finish.
- TX04: Expected normalized input22/output2/nonCached22/cacheRead0/reasoning0/total24 with complete recorded OpenAI usage. Cache-write and context counts are absent.
- TX05: Empty initial content emits no text, stop sets reason, late usage is retained and finalization closes text before step-finish/finish. Expected source contract only.
- TX06: Single text witness. Zero Original executions or new runtime results. Tools, errors, interruption and other protocols remain open.

Public review only, plan first. Use the supplied public manifest and files. Read hashOnly paths only as opaque bytes for hashing. Compare exact expected/candidate structural values including modality and ordered event records, inspect the text case limitations manually. No production source reads, introspection, test writes, application/module execution or external calls. Report actual checks and first required failure.
