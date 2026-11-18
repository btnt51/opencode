# M0.34.r03 public tester brief v1.0

MSR01 verifies eight stream identities from M0.34.r01 accepted attempt 2 against baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

MSR02 and MSR03 verify the fixture request/framing and ordered decoder projections against the public contract, including the normal EOF and each selected error condition. Synthetic audio and image bytes establish decoder mapping.

MSR04 verifies that all eight cards describe shared early termination, skip normal finish and expose no protocol-level cancel operation. MSR06 verifies that MS07 is the only route with a literal physical observation.

MSR05 verifies real OpenAI Speech cancellation. Apply the lifecycle, strict package and timestamp requirements in [OpenAI Chat prefix cancellation public operation v1.0](rust-m0r3-openai-stream-public-operation-v1.0.md), with these operation substitutions:

- Use Auth, Speech and SpeechClient from @opencode/ai, RequestExecutor from @opencode/ai/route and OpenAISpeech from @opencode/ai/protocols/openai-speech.
- Use model gpt-4o-mini-tts with loopback baseURL ending /v1 and auth Auth.none. Request text Hi, voice alloy and format pcm. Provide SpeechClient.layer with RequestExecutor.fetchLayer.
- Expect the single POST /v1/audio/speech with JSON model gpt-4o-mini-tts, input Hi, voice alloy, response_format pcm and stream_format sse. Serve one SSE JSON object {"type":"speech.audio.delta","audio":"AQI="} and keep the response open.
- Run Speech.stream with take(1) in the real Effect scope and collect exactly one projected {type: "audio-delta", chunk: [1,2]}. Observe real request abort or body cancellation before disposal and explicit stop. Case MS07.CANCEL, protocol media:openai-speech. Require successful scope disposal, TCP refusal, child reap and removal of an opencode-local-prefixed root.

Tester writes are limited to rust/e2e/tests/media-stream-cancel. Read only the individually approved public inputs, hash opaque bindings as bytes, and await gate dispatch after submitting a plan. Do not use provider endpoints, credentials or live sessions.
