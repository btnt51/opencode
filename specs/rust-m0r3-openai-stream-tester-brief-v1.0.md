# M0.33.r06 OpenAI Chat EOF and cancellation v1.0

SC01 fixes `protocol:openai-chat`, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, accepted M0.33.r01 attempt 7.

SC02 documents expected normal EOF without a sentinel. The input has three JSON SSE records: choices index 0 with delta {role:"assistant",content:"Hello"} and null end reason, {content:" world"} and null reason, then an empty delta and finish_reason "stop". Expected ordered step-start, text-start text-0, two matching text-delta records, text-end, step-finish and finish. Text Hello world, normalized stop/raw stop, usage absent. This variant is documentary, not executed.

SC03 cancellation runner receives one actual POST /v1/chat/completions on owned loopback. Expect model gpt-4o-mini, messages [{role:"system",content:"You are concise."},{role:"user",content:"Say hello."}], stream true, stream_options {include_usage:true}, max_completion_tokens 20, temperature 0, store false. Receiver sends only initial frame over HTTP 200 text/event-stream with genuine ReadableStream and holds it open. Public consumption via Stream.take(1) yields exactly [{type:"step-start",index:0}], successful consumer and no finish or usage.

SC04 Record actual request.signal abort and ReadableStream cancel callbacks. At least one is required before explicit receiver stop and no later than three seconds after consumer completion. Cancellation may precede consumer completion. No normal end or synthetic markers before observing release.

SC05 Use true scoped execution and latest actual clock markers. Stop only owned receiver, await settlement, obtain real TCP ECONNREFUSED within 3s, clear listeners/timers/socket when done. Record primary and cleanup errors separately. Parent attests child exit/reap, copied result and owned root deletion.

SC06 Document K EOF separately from observed native N loopback cancellation. No actual provider, credentials, model generation, Session interruption, signal equivalence, other-platform or whole-parent qualification.

Plan first; no writes until dispatch. Own only rust/e2e/tests/protocol-eof-cancel/{runner.ts,package.json,tsconfig.json,owned import symlinks}. No production files, other fixture source, introspection, mock, network except owned loopback, user credentials or runtime launches. Public module imports allowed per supplied operation. Parent runs strict and parse and real loopback independently. Use public operation v1.0 alongside this brief. Fail structured and stop on first actual required failure.
